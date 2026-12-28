"""EPW CONNECT as a service of EPWCore.

Configuration: the project's `connect` section (projekt.epw /
project.json), or config/connect.local.json on the controller, which
wins. Secrets (broker password, REST token) only in
config/connect_secrets.local.json - gitignored, never in the project,
never returned by the API.

    {"enabled": true, "devices": [
      {"id": "PV1", "name": "Falownik PV", "profile": "epw_sim_pv_inverter",
       "connection": {"transport": "TCP", "host": "192.168.1.50", "tcp_port": 502, "unit": 1},
       "allow_control": false}]}

One thread per physical connection: a bus carries one question at a
time, and a silent inverter must not hold up the heat pump on another
address. Values appear as tags Ext.<device>.<POINT> with the platform's
own TagQuality, so logic, historian, trends, MQTT and Synoptic see them
like any other tag; they are read-only for all of those.
"""
import json
import re
import threading
import time
from pathlib import Path

from epw_os.connect import adapters
from epw_os.connect.commands import CommandGateway
from epw_os.connect.device import ConnectedDevice
from epw_os.connect.model import BAD, BOOL, GOOD, NUMBER, STALE, UNKNOWN, point_def
from epw_os.connect.profile import ProfileError, dump, load_file, validate
from epw_os.core.local_json import atomic_write_json, read_json_object
from epw_os.core.logging import log
from epw_os.core.tag_manager import TagQuality, TagType

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
BUILTIN_PROFILES = Path(__file__).resolve().parent / "profiles"
_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")
_QUALITY = {GOOD: TagQuality.GOOD, STALE: TagQuality.STALE, BAD: TagQuality.BAD, UNKNOWN: TagQuality.NOT_INITIALIZED}
_TYPE = {NUMBER: (TagType.REAL, 0.0), BOOL: (TagType.BOOL, False)}


def bus_key(protocol, connection) -> tuple:
    if protocol in ("modbus", "sunspec"):
        if str(connection.get("transport", "TCP")).upper() == "RTU":
            return "rtu", connection.get("port")
        return "tcp", connection.get("host"), int(connection.get("tcp_port") or 502)
    return protocol, connection.get("url") or connection.get("host"), connection.get("prefix", "")


class ConnectManager:
    def __init__(self, tag_manager=None, audit=None, has_level=None, remote_allowed=lambda: True, simulated=lambda: False, config_dir=None, clock=time.time,
                 busy_ports=lambda: (), on_state=None):
        self.tags, self.clock, self.dir = tag_manager, clock, Path(config_dir or CONFIG_DIR)
        self.audit, self._busy_ports, self._on_state = audit, busy_ports, on_state
        self.devices, self.issues, self._buses, self._threads, self._tag_names = {}, [], {}, [], []
        self._published = {}
        self.enabled, self.config = False, {}
        self._stop = threading.Event()
        self.commands = CommandGateway(self.devices.get, audit, has_level, remote_allowed, simulated, clock)

    # --- profiles ---------------------------------------------------------------------

    @property
    def profile_dir(self):
        return self.dir / "connect_profiles"

    def profiles(self) -> dict:
        """Built in, then the controller's own (which win by id)."""
        out = {}
        for folder in (BUILTIN_PROFILES, self.profile_dir):
            for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                try:
                    p = load_file(f)
                    out[p["id"]] = p
                except ProfileError as e:
                    log.warning(f"EPW CONNECT: profile {f.name} rejected: {e}")
        return out

    def import_profile(self, profile: dict, actor="") -> str:
        """An imported profile is never 'verified', whatever it claims -
        that is decided at the device, not in a file from outside."""
        p = dict(validate(profile), verified=False)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        (self.profile_dir / f"{p['id']}.json").write_text(dump(p), encoding="utf-8")
        if self.audit:
            self.audit("CONNECT_PROFILE_IMPORTED", actor, f"{p['id']} ({p['manufacturer']} {p['model']}, {len(p.get('commands', []))} commands)", success=True)
        return p["id"]

    # --- configuration ------------------------------------------------------------------

    def load_config(self, project_section=None) -> dict:
        local, why = read_json_object(self.dir / "connect.local.json")
        if why == "corrupt":
            self.issues.append("connect.local.json is damaged - EPW CONNECT stays off")
            return {"enabled": False}
        project = project_section if isinstance(project_section, dict) else {}
        if local is not None:
            if project.get("enabled") or project.get("devices"):
                # A bench override hiding the project's own section is worth
                # saying out loud (review 912dcba, point 16): the project in
                # Studio says one thing, the controller does another.
                self.issues.append("connect.local.json on this controller overrides the project's connect section "
                                   f"({len(project.get('devices') or [])} device(s) in the project are ignored)")
            return local
        return project

    def save_config(self, config: dict, actor=""):
        self.check_config(config)
        atomic_write_json(self.dir / "connect.local.json", config)
        if self.audit:
            self.audit("CONNECT_CONFIG_CHANGED", actor, f"{len(config.get('devices', []))} device(s): " + ", ".join(
                f"{d['id']}{' [control]' if d.get('allow_control') else ''}" for d in config.get("devices", [])), success=True)

    def check_config(self, config):
        if not isinstance(config, dict) or not isinstance(config.get("devices", []), list):
            raise ValueError("connect: an object with a list of devices is expected")
        seen = set()
        for d in config.get("devices", []):
            if not isinstance(d, dict) or not isinstance(d.get("id"), str) or not _ID.match(d["id"]):
                raise ValueError("connect: device id - a letter, then letters, digits or _")
            if d["id"] in seen:
                raise ValueError(f"connect: device id {d['id']} used twice")
            seen.add(d["id"])
            if any(k in json.dumps(d).lower() for k in ('"password"', '"token"')):
                raise ValueError(f"{d['id']}: secrets belong in connect_secrets.local.json, not in the configuration")

    def _adapter(self, d, profile, secrets):
        proto, c = profile["protocol"], d.get("connection") or {}
        if proto in ("modbus", "sunspec"):
            c = dict(c, transport=str(c.get("transport", "TCP")).upper())
            key = bus_key(proto, c)
            if c["transport"] == "RTU" and c.get("port") in set(self._busy_ports()):
                raise adapters.AdapterError(f"serial port {c.get('port')} already belongs to the EPW card bus")
            if not isinstance(c.get("unit"), int) or not 0 <= c["unit"] <= 247:
                raise adapters.AdapterError("Modbus unit id 0..247 is required")
            if key not in self._buses:
                self._buses[key] = {"client": adapters.modbus_client(c), "devices": []}
            cls = adapters.SunSpecAdapter if proto == "sunspec" else adapters.ModbusAdapter
            return key, cls(profile, self._buses[key]["client"], c["unit"])
        s = secrets.get(d["id"], {})
        if proto == "rest":
            return bus_key(proto, c), adapters.RestAdapter(profile, c.get("url", ""), s.get("token"), float(c.get("timeout_s", 5)))
        if not c.get("host"):
            raise adapters.AdapterError("MQTT needs a broker host")
        return bus_key(proto, c), adapters.MqttAdapter(profile, {**c, **{k: s[k] for k in ("username", "password") if k in s}}, c.get("prefix", ""))

    def configure(self, project_section=None):
        """Stops, forgets the old devices, builds the new ones. start()
        is the caller's."""
        self.stop()
        self.issues = []
        self.config = self.load_config(project_section)
        self.enabled = bool(self.config.get("enabled"))
        if not self.enabled:
            return
        try:
            self.check_config(self.config)
        except ValueError as e:
            self.issues.append(str(e))
            self.enabled = False
            return
        secrets, _ = read_json_object(self.dir / "connect_secrets.local.json")
        profiles = self.profiles()
        for d in self.config.get("devices", []):
            profile = profiles.get(d.get("profile"))
            if profile is None:
                self.issues.append(f"{d['id']}: profile {d.get('profile')!r} not found")
                continue
            try:
                key, adapter = self._adapter(d, profile, secrets or {})
            except Exception as e:  # noqa: BLE001 - one bad entry must not take the others down
                self.issues.append(f"{d['id']}: {e}")
                continue
            dev = ConnectedDevice(d["id"], d.get("name") or d["id"], profile, adapter, d.get("enabled", True) is True, d.get("allow_control") is True, self.clock)
            self.devices[d["id"]] = dev
            self._buses.setdefault(key, {"client": None, "devices": []})["devices"].append(dev)
            self._add_tags(dev)
        for text in self.issues:
            log.warning(f"EPW CONNECT: {text}")

    # --- tags -----------------------------------------------------------------------------

    def _add_tags(self, dev):
        if self.tags is None:
            return
        for name, r in dev.readings.items():
            pd = point_def(name)
            t, v = _TYPE.get(pd.kind, (TagType.STRING, ""))
            tag = f"Ext.{dev.id}.{name}"
            # timeout 0: freshness is judged here, per point, not by the 5 s tag watchdog
            self.tags.add_tag(tag, v, t, description=f"{dev.name}: {name}" + (f" [{r.unit}]" if r.unit else ""), timeout=0, source="CONNECT", quality=TagQuality.NOT_INITIALIZED)
            self._tag_names.append(tag)
        tag = f"Ext.{dev.id}.ONLINE"
        self.tags.add_tag(tag, False, TagType.BOOL, description=f"{dev.name}: communication and identity confirmed", timeout=0, source="CONNECT")
        self._tag_names.append(tag)

    def publish(self, dev):
        if self.tags is None:
            return
        for name, r in dev.snapshot().items():
            tag, state = f"Ext.{dev.id}.{name}", (r.value, r.quality)
            if self._published.get(tag) != state:
                self._published[tag] = state
                pd = point_def(name)
                v = r.value if r.value is not None else _TYPE.get(pd.kind, (None, ""))[1]
                self.tags.update_tag(tag, float(v) if pd.kind == NUMBER else v, _QUALITY[r.quality])
        tag, online = f"Ext.{dev.id}.ONLINE", dev.state == "ONLINE"
        if self._published.get(tag) != online:
            self._published[tag] = online
            self.tags.update_tag(tag, online, TagQuality.GOOD)

    # --- running ----------------------------------------------------------------------------

    def poll_bus(self, key):
        for dev in self._buses[key]["devices"]:
            if self._stop.is_set():
                return
            before = dev.state
            try:
                dev.poll()
                self.publish(dev)
                if dev.state != before and self._on_state is not None:
                    self._on_state(dev, before)
            except Exception as e:  # noqa: BLE001 - one device's fault must not stop the bus
                dev.last_error = f"internal: {type(e).__name__}: {e}"
                dev.next_poll = self.clock() + 60
                log.error(f"EPW CONNECT {dev.id}: {e}", exc_info=True)

    def poll_all(self):
        """One pass over everything (tests, 'read now')."""
        for key in list(self._buses):
            self.poll_bus(key)
        self.commands.expire()

    def _loop(self, key, first):
        while not self._stop.wait(0.2):
            self.poll_bus(key)
            if first:
                self.commands.expire()

    def start(self):
        if not self.enabled or self._threads:
            return
        self._stop.clear()
        for i, key in enumerate(self._buses):
            t = threading.Thread(target=self._loop, args=(key, i == 0), name=f"connect-{key[0]}-{i}", daemon=True)
            self._threads.append(t)
            t.start()

    def stop(self):
        self._stop.set()
        for t in self._threads:
            t.join(timeout=5)
        self._threads = []
        for dev in self.devices.values():
            dev.adapter.close()
        for b in self._buses.values():
            if b["client"] is not None:
                b["client"].close()
        self.devices.clear()
        self._buses.clear()
        for t in self._tag_names:
            self.tags.remove_tag(t)
        self._tag_names, self._published = [], {}
        self._stop.clear()

    # --- what others see -----------------------------------------------------------------------

    def reading(self, device_id, point):
        dev = self.devices.get(device_id)
        return dev.snapshot().get(point) if dev else None

    def test_connection(self, device_id) -> dict:
        """Identity and one read, now. Never writes."""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "text": "unknown device"}
        with dev.io:
            dev.next_poll = 0.0
            dev._due = dict.fromkeys(dev._due, 0.0)
            dev.poll()
        self.publish(dev)
        return {"ok": dev.state == "ONLINE", "state": dev.state, "text": dev.identity if dev.state == "ONLINE" else dev.last_error}

    def status(self) -> dict:
        return {"enabled": self.enabled, "issues": list(self.issues), "devices": [d.diagnostics() for d in self.devices.values()], "holds": self.commands.holds()}

    def values(self, device_id) -> list:
        dev = self.devices.get(device_id)
        return [] if dev is None else [r.as_dict(self.clock()) for r in dev.snapshot().values()]
