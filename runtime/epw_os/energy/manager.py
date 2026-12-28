"""EPW ENERGY MANAGER as a service of EPWCore.

MONITOR_ONLY  calculates and publishes; switches nothing.
MANUAL        a person switches loads; limits and timers still apply.
AUTOMATIC     engine.py decides; Engineer enables it explicitly.
SAFE          everything flexible goes off; entered by a person or by
              the emergency_stop source, left only by a person.

What this manager switched on it also gives back: on leaving a
controlling mode and after a restart that found loads left on.
After a restart the mode is MONITOR_ONLY, unless the configuration says
resume_automatic - switching timers survive the restart either way.
"""
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from epw_os.connect.commands import ENERGY_MANAGER
from epw_os.core.local_json import atomic_write_json, read_json_object
from epw_os.core.logging import log
from epw_os.core.tag_manager import TagQuality, TagType
from epw_os.energy import engine as en
from epw_os.energy.config import normalize

MONITOR_ONLY, MANUAL, AUTOMATIC, SAFE = "MONITOR_ONLY", "MANUAL", "AUTOMATIC", "SAFE"
MODES = (MONITOR_ONLY, MANUAL, AUTOMATIC, SAFE)
REQUIRED = {MONITOR_ONLY: "Operator", MANUAL: "Operator", SAFE: "Operator", AUTOMATIC: "Engineer"}
CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
TICK_S, RETRY_S, FEEDBACK_GRACE_S = 2.0, 60.0, 15.0
ACTOR = "ENERGY MANAGER"


class LoadState:
    def __init__(self, cfg, now, saved=None):
        self.cfg, self.on, self.reason = cfg, False, "START"
        # With no history the load is treated as switched off just now, so
        # a reboot can never shorten a compressor's rest.
        self.changed = min(float((saved or {}).get("changed", now)), now)
        self.starts = deque((t for t in (saved or {}).get("starts", []) if now - 3600 < t <= now), maxlen=60)
        self.retry_at, self.error = 0.0, ""
        self.manual = None               # (value, until)
        self.owned = bool((saved or {}).get("on"))       # left on by us before the restart
        self.on = self.owned
        self.restored = self.owned       # to be compared with the real output once

    def blocked_for(self, want, urgent, now):
        """(seconds, why) until the change is allowed."""
        c, since = self.cfg, max(0.0, now - self.changed)
        if want:
            if since < c["min_off_s"]:
                return c["min_off_s"] - since, "MIN_OFF_TIME"
            recent = [t for t in self.starts if now - 3600 < t <= now]
            if len(recent) >= c["max_starts_per_hour"]:
                return recent[0] + 3600 - now, "STARTS_PER_HOUR"
        elif since < c["min_run_s"] and (not urgent or c["protect_min_run"]):
            return c["min_run_s"] - since, "MIN_RUN_TIME"
        return 0, ""


class EnergyManager:
    def __init__(self, tag_manager, switch, connect_command, audit=None, has_level=None, remote_allowed=lambda: True, config_dir=None, clock=time.time):
        """switch(target, on) -> (ok, reason); connect_command = CommandGateway.execute."""
        self.tags, self._switch, self._connect = tag_manager, switch, connect_command
        self._audit, self._has_level, self._remote_allowed, self.clock = audit, has_level, remote_allowed, clock
        self.dir = Path(config_dir or CONFIG_DIR)
        self.lock = threading.RLock()
        self.cfg, self.engine, self.loads, self.issues = normalize({}), None, {}, []
        self.mode, self.grid_state, self.island = MONITOR_ONLY, en.GRID_UNKNOWN, "UNKNOWN"
        self.last, self.day, self.events, self._status = {}, {}, deque(maxlen=200), None
        self._t_lost, self._t_back, self._last_tick = en.Timer(), en.Timer(), None
        self._thread, self._stop, self._tag_names, self._saved_at = None, threading.Event(), [], 0.0

    # --- configuration and memory --------------------------------------------------------

    def configure(self, project_section=None):
        self.stop()
        with self.lock:
            self.issues, self.loads, self.engine = [], {}, None
            local, why = read_json_object(self.dir / "energy.local.json")
            project = project_section if isinstance(project_section, dict) else {}
            if local is not None and (project.get("enabled") or project.get("loads")):
                # Review 912dcba, point 16: a local file hiding the project's
                # section is reported, not silently honoured.
                self.issues.append("energy.local.json on this controller overrides the project's energy section "
                                   f"({len(project.get('loads') or [])} load(s) in the project are ignored)")
                log.warning(f"ENERGY MANAGER: {self.issues[-1]}")
            try:
                if why == "corrupt":
                    raise ValueError("energy.local.json is damaged")
                self.cfg = normalize(local if local is not None else project)
            except ValueError as e:
                self.issues.append(f"{e} - ENERGY MANAGER stays off")
                self.cfg = normalize({})
                log.warning(f"ENERGY MANAGER: {self.issues[-1]}")
            state, _ = read_json_object(self.dir / "energy_state.local.json")
            state, now = state or {}, self.clock()
            saved = state.get("loads") if isinstance(state.get("loads"), dict) else {}
            if not self.cfg["enabled"]:
                return
            self.engine = en.Engine(self.cfg)
            for l in self.cfg["loads"]:
                if l["enabled"]:
                    self.loads[l["id"]] = LoadState(l, now, saved.get(l["id"]))
            self.day = state.get("day") if isinstance(state.get("day"), dict) else {}
            mode = state.get("mode")
            self.mode = SAFE if mode == SAFE else AUTOMATIC if mode == AUTOMATIC and self.cfg["resume_automatic"] else MONITOR_ONLY
            self._event("START", ACTOR, f"mode {self.mode} (before the restart: {mode or 'none'})")
            self._add_tags()

    def save_config(self, raw, actor=""):
        cfg = normalize(raw)
        atomic_write_json(self.dir / "energy.local.json", raw)
        self._event("ENERGY_CONFIG_CHANGED", actor, f"{len(cfg['loads'])} load(s), enabled={cfg['enabled']}")

    def _save(self):
        self._saved_at = self.clock()
        try:
            atomic_write_json(self.dir / "energy_state.local.json", {"mode": self.mode, "day": self.day, "loads": {
                i: {"on": l.on and l.owned, "changed": l.changed, "starts": list(l.starts)} for i, l in self.loads.items()}})
        except OSError as e:
            log.error(f"ENERGY MANAGER: state not saved: {e}")

    def _event(self, kind, actor, text, success=True):
        self.events.append({"time": self.clock(), "type": kind, "actor": actor, "text": text, "success": success})
        if self._audit:
            self._audit(kind if kind.startswith("ENERGY") else f"ENERGY_{kind}", actor, text, success=success)

    # --- people ------------------------------------------------------------------------------

    def _may(self, level, required, remote):
        if self._has_level is None or not self._has_level(level, required):
            return f"requires {required} level"
        return "the controller is in LOCAL control" if remote and not self._remote_allowed() else ""

    def set_mode(self, mode, actor="", level=None, remote=False):
        with self.lock:
            why = "unknown mode" if mode not in MODES else "ENERGY MANAGER is not configured" if not self.engine else self._may(level, REQUIRED[mode], remote)
            if why:
                self._event("MODE_REFUSED", actor, f"{mode}: {why}", False)
                return False, why
            if mode != self.mode:
                self._event("MODE", actor, f"{self.mode} -> {mode}")
                self.mode, self.engine = mode, en.Engine(self.cfg)
                for l in self.loads.values():
                    l.manual = None
                self._save()
            return True, ""

    def set_load(self, load_id, value, actor="", level=None, remote=False, duration_s=None):
        """Manual switching; value None = back to automatic. In AUTOMATIC
        it is an override that expires by itself."""
        with self.lock:
            l = self.loads.get(load_id)
            why = "unknown load" if l is None else "value: true, false or null" if value not in (True, False, None) else self._may(level, "Operator", remote)
            if not why and self.mode not in (MANUAL, AUTOMATIC):
                why = f"not possible in {self.mode}"
            if why:
                self._event("LOAD_REFUSED", actor, f"{load_id} = {value}: {why}", False)
                return False, why
            hold = min(86400.0, max(60.0, float(duration_s or self.cfg["limits"]["manual_override_s"])))
            l.manual = None if value is None else (value, float("inf") if self.mode == MANUAL else self.clock() + hold)
            l.retry_at = 0.0
            self._event("LOAD_MANUAL", actor, f"{load_id} = {'automatic' if value is None else 'on' if value else 'off'}")
            return True, ""

    # --- measuring ------------------------------------------------------------------------------

    def _good(self, name):
        tag = self.tags.get_tag(name) if name else None
        return tag.value if tag is not None and tag.quality == TagQuality.GOOD else None

    def _snapshot(self, now):
        src, lim = self.cfg["sources"], self.cfg["limits"]
        num = lambda k: (lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None)(self._good(src.get(k)))
        present, volts, freq = self._good(src.get("grid_present")), [self._good(v) for v in src["voltages"]], num("frequency")
        if src.get("grid_present"):
            alive = present if isinstance(present, bool) else None
        elif volts:
            alive = None if any(v is None for v in volts) else max(volts) >= lim["voltage_min"] and (not src.get("frequency") or (freq is not None and freq >= lim["frequency_min"]))
        else:
            alive = None
        lost, back = self._t_lost.update(alive is False, now, lim["grid_lost_confirm_s"]), self._t_back.update(alive is True, now, lim["grid_lost_confirm_s"])
        state = en.LOST if lost else en.PRESENT if back else en.GRID_UNKNOWN if alive is None else self.grid_state
        if state != self.grid_state:
            self._event("GRID", ACTOR, f"{self.grid_state} -> {state}")
            self.grid_state = state
        # Island operation is REPORTED by the equipment that made it, never concluded.
        isl = self._good(src.get("island"))
        self.island = "NOT_MONITORED" if not src.get("island") else "UNKNOWN" if not isinstance(isl, bool) else "ISLAND" if isl else "ON_GRID"
        tags = {}
        for l in self.cfg["loads"]:
            for name in ([l["comfort"]["tag"]] if l["comfort"] else []) + [r["tag"] for r in l["require"]]:
                v = self._good(name)
                if v is not None:
                    tags[name] = v
        return en.Snapshot(now, num("grid_power"), num("pv_power"), num("ess_power"), num("soc"), bool(src.get("pv_power")), bool(src.get("ess_power")), bool(src.get("soc")), state, tags)

    def _integrate(self, s, bal, now):
        """Daily energy in kWh, integrated from GOOD samples only;
        `covered_s` says how much of the day was really measured."""
        date = datetime.fromtimestamp(now).date().isoformat()
        if self.day.get("date") != date:
            self.day = {"date": date, "pv": 0.0, "import": 0.0, "export": 0.0, "load": 0.0, "covered_s": 0.0}
        dt = now - self._last_tick if self._last_tick is not None else 0
        self._last_tick = now
        if not 0 < dt <= 5 * TICK_S or bal["load_w"] is None:
            return
        for key, w in (("pv", s.pv_w or 0.0), ("import", bal["import_w"]), ("export", bal["export_w"]), ("load", max(0.0, bal["load_w"]))):
            self.day[key] = self.day.get(key, 0.0) + w * dt / 3.6e6
        self.day["covered_s"] = self.day.get("covered_s", 0.0) + dt

    # --- acting -----------------------------------------------------------------------------------

    def _execute(self, l, on):
        o = l.cfg["output"]
        try:
            if "target" in o:
                return self._switch(o["target"], on)
            r = self._connect(o["device"], o["command"], o["on"] if on else o["off"], actor=ACTOR, level=ENERGY_MANAGER)
            return r["result"] == "OK", r["reason"]
        except Exception as e:  # noqa: BLE001 - a failed output is a refused output
            log.error(f"ENERGY MANAGER {l.cfg['id']}: {e}", exc_info=True)
            return False, f"{type(e).__name__}: {e}"

    def _apply(self, l, wish, now):
        if wish.on == l.on:
            l.reason, l.error = wish.reason, ""
            return
        wait, why = l.blocked_for(wish.on, wish.urgent, now)
        if wait > 0:
            l.reason = why
            return
        if now < l.retry_at:
            return
        ok, reason = self._execute(l, wish.on)
        text = f"{l.cfg['id']} -> {'on' if wish.on else 'off'} ({wish.reason})"
        if not ok:
            # an unconfirmed switch-off stays "on" in our books and is repeated
            if reason != l.error:
                self._event("LOAD", ACTOR, f"{text}: {reason}", False)
            l.error, l.reason, l.retry_at = reason, "OUTPUT_REFUSED", now + RETRY_S
            return
        l.on, l.owned, l.changed, l.reason, l.error = wish.on, wish.on, now, wish.reason, ""
        if wish.on:
            l.starts.append(now)
        self._event("LOAD", ACTOR, text)
        self._save()

    def _external(self, l, now):
        """Somebody else moved the output: accept the real state and leave
        the load alone for manual_override_s."""
        real = self._good(l.cfg["feedback"])
        if l.restored and isinstance(real, bool):
            # the output card may have dropped its outputs while the controller was down
            l.restored = False
            if not real and l.on:
                l.on, l.owned, l.changed = False, False, now
                return
        if isinstance(real, bool) and real != l.on and now - l.changed > FEEDBACK_GRACE_S:
            l.on, l.owned, l.changed = real, False, now
            l.manual = (real, now + self.cfg["limits"]["manual_override_s"])
            self._event("LOAD_EXTERNAL", "?", f"{l.cfg['id']} found {'on' if real else 'off'} - switched outside the energy manager")

    def tick(self):
        with self.lock:
            if self.engine is None:
                return
            now = self.clock()
            s = self._snapshot(now)
            bal = en.balance(s)
            self._integrate(s, bal, now)
            if self._good(self.cfg["sources"].get("emergency_stop")) is True and self.mode != SAFE:
                self._event("MODE", ACTOR, f"{self.mode} -> SAFE (emergency stop)")
                self.mode = SAFE
                self._save()
            for l in self.loads.values():
                self._external(l, now)
                if l.manual and now >= l.manual[1]:
                    self._event("LOAD_MANUAL", ACTOR, f"{l.cfg['id']}: override expired")
                    l.manual = None
            on = {i: l.on for i, l in self.loads.items()}
            manual = {i: l.manual[0] for i, l in self.loads.items() if l.manual}
            if self.mode == MONITOR_ONLY:
                wishes = {i: en.Wish(False, "MONITOR_ONLY") for i, l in self.loads.items() if l.owned}
            else:
                if self.mode == MANUAL:
                    manual = {i: manual.get(i, on[i]) for i in self.loads}
                wishes = self.engine.decide(s, on, self.mode == SAFE, manual)
            for i, l in sorted(self.loads.items(), key=lambda x: x[1].cfg["priority"]):
                if i in wishes:
                    self._apply(l, wishes[i], now)
                else:
                    l.reason = "MONITOR_ONLY"
            free = en.surplus(s, self.cfg["limits"])
            self.last = {"time": now, "grid_w": s.grid_w, "pv_w": s.pv_w, "ess_w": s.ess_w, "soc": s.soc, **bal, "surplus_w": free}
            self._publish()
            if now - self._saved_at > 900 or now < self._saved_at:
                self._save()

    # --- tags, status, thread ---------------------------------------------------------------------------

    _TAGS = {"LOAD_POWER": ("load_w", "House load, W (CALCULATED: grid + PV + storage)"), "SURPLUS_POWER": ("surplus_w", "PV surplus available to flexible loads, W (CALCULATED)"),
             "IMPORT_POWER": ("import_w", "Import from the grid, W"), "EXPORT_POWER": ("export_w", "Export to the grid, W")}

    def _add_tags(self):
        def add(name, value, kind, text, q=TagQuality.GOOD):
            self.tags.add_tag(name, value, kind, description=text, timeout=0, source="ENERGY", quality=q)
            self._tag_names.append(name)
        for k, (_, text) in self._TAGS.items():
            add(f"Energy.{k}", 0.0, TagType.REAL, text, TagQuality.NOT_INITIALIZED)
        add("Energy.MODE", self.mode, TagType.STRING, "Energy manager mode")
        add("Energy.GRID_STATE", self.grid_state, TagType.STRING, "Grid supply: PRESENT / LOST / UNKNOWN")
        add("Energy.ISLAND_STATE", self.island, TagType.STRING, "Island operation as reported by the inverter")
        for i, l in self.loads.items():
            add(f"Energy.Load.{i}.ON", l.on, TagType.BOOL, f"{l.cfg['name']}: switched on by the energy manager")
            add(f"Energy.Load.{i}.REASON", l.reason, TagType.STRING, f"{l.cfg['name']}: why")

    def _publish(self):
        def put(name, value, q=TagQuality.GOOD):
            t = self.tags.get_tag(name)
            if t is not None and (t.value != value or t.quality != q):
                self.tags.update_tag(name, value, q)
        for k, (key, _) in self._TAGS.items():
            v, old = self.last[key], self.tags.get_value(f"Energy.{k}")
            put(f"Energy.{k}", old if v is None else float(round(v / 10) * 10), TagQuality.STALE if v is None else TagQuality.GOOD)
        put("Energy.MODE", self.mode)
        put("Energy.GRID_STATE", self.grid_state)
        put("Energy.ISLAND_STATE", self.island)
        for i, l in self.loads.items():
            put(f"Energy.Load.{i}.ON", l.on)
            put(f"Energy.Load.{i}.REASON", l.reason)

    def status(self):
        """Never waits for a device: while a command is on the wire the
        previous status is returned."""
        if not self.lock.acquire(timeout=0.05 if self._status is not None else -1):
            return self._status
        try:
            self._status = self._build_status()
            return self._status
        finally:
            self.lock.release()

    def _build_status(self):
        with self.lock:
            now = self.clock()
            r = lambda v: None if v is None else round(v, 1)
            return {"enabled": self.cfg["enabled"], "issues": list(self.issues), "mode": self.mode, "grid_state": self.grid_state, "island_state": self.island,
                    "values": {k: r(v) for k, v in self.last.items()}, "calculated": ["load_w", "surplus_w"],
                    "day": {k: round(v, 3) if isinstance(v, float) else v for k, v in self.day.items()},
                    "loads": [{"id": i, "name": l.cfg["name"], "power_w": l.cfg["power_w"], "priority": l.cfg["priority"], "on": l.on, "reason": l.reason, "error": l.error,
                               "since_s": round(max(0.0, now - l.changed)), "manual": None if l.manual is None else l.manual[0]} for i, l in self.loads.items()],
                    "events": list(self.events)[-50:]}

    def _loop(self):
        while not self._stop.wait(TICK_S):
            try:
                self.tick()
            except Exception as e:  # noqa: BLE001 - the loop must survive; outputs keep their own guards
                log.error(f"ENERGY MANAGER tick: {e}", exc_info=True)

    def start(self):
        if self.engine is None or self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="energy-manager", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
        if self.engine is not None:
            self._save()
        for t in self._tag_names:
            self.tags.remove_tag(t)
        self._tag_names = []
