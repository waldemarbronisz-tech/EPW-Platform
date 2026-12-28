"""The decision, without I/O: snapshot in, wishes out.

Order of arbitration for one load, highest first:
  1 EMERGENCY / SAFE           off
  2 grid lost, no backup right off (and until grid_restore_delay_s after it returns)
  3 demand limit, SOC reserve  off
  4 required conditions, comfort maximum   off
  5 manual override            as the person set it - 1..4 still win
  6 comfort minimum            on
  7 schedule                   on
  8 verified PV surplus        on
  9 nothing wants it           off
A source that is not GOOD is None here, and None never starts anything.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

MIN_PV_W = 50.0            # below this it is night, whatever the meter says
PRESENT, LOST, GRID_UNKNOWN = "PRESENT", "LOST", "UNKNOWN"


@dataclass
class Snapshot:
    now: float
    grid_w: Optional[float] = None
    pv_w: Optional[float] = None
    ess_w: Optional[float] = None
    soc: Optional[float] = None
    has_pv: bool = False
    has_ess: bool = False
    has_soc: bool = False
    grid_state: str = GRID_UNKNOWN
    tags: dict = field(default_factory=dict)       # comfort / require tags; missing = not GOOD


@dataclass
class Wish:
    on: bool
    reason: str
    urgent: bool = False       # may cut min_run_s short (never when protect_min_run)


def balance(s: Snapshot) -> dict:
    """Calculated values; None when any configured input is missing."""
    parts = [s.grid_w] + ([s.pv_w] if s.has_pv else []) + ([s.ess_w] if s.has_ess else [])
    load = None if any(p is None for p in parts) else sum(parts)
    return {"load_w": load, "import_w": None if s.grid_w is None else max(0.0, s.grid_w), "export_w": None if s.grid_w is None else max(0.0, -s.grid_w)}


def surplus(s: Snapshot, limits: dict) -> Optional[float]:
    """Power that would otherwise leave the house (negative = shortage),
    counted at the grid meter. Energy going into the battery is surplus
    only above battery_first_soc_pct; energy coming out of it never is.
    Limited to the PV power: only the sun counts as surplus."""
    if s.grid_w is None or not s.has_pv or s.pv_w is None or (s.has_ess and s.ess_w is None):
        return None
    free = -s.grid_w
    if s.has_ess:
        if s.ess_w > 0:
            free -= s.ess_w
        elif s.soc is not None and s.soc >= limits["battery_first_soc_pct"]:
            free -= s.ess_w                         # ess_w < 0: charging power is available
    return min(free, max(0.0, s.pv_w))


def in_schedule(entries, now: float) -> bool:
    """Local time; a window may cross midnight and then belongs to the
    day it started on."""
    t = datetime.fromtimestamp(now)
    minute, today = t.hour * 60 + t.minute, t.isoweekday()
    m = lambda x: int(x[:2]) * 60 + int(x[3:])
    for e in entries:
        a, b, days = m(e["from"]), m(e["to"]), e.get("days") or range(1, 8)
        if a < b and today in days and a <= minute < b:
            return True
        if a >= b and ((today in days and minute >= a) or ((today - 2) % 7 + 1 in days and minute < b)):
            return True
    return False


class Timer:
    """True once a condition has held without a break for `delay`."""

    def __init__(self):
        self.since = None

    def update(self, condition, now, delay) -> bool:
        if not condition:
            self.since = None
            return False
        if self.since is None or now < self.since:
            self.since = now
        return now - self.since >= delay


class Engine:
    def __init__(self, config: dict):
        self.cfg, self.lim = config, config["limits"]
        self.loads = sorted((l for l in config["loads"] if l["enabled"]), key=lambda l: l["priority"])
        self.t_on, self.t_off, self.t_import, self.t_stale = Timer(), Timer(), Timer(), Timer()
        self.surplus_on = []        # ids started by surplus, in order
        self.shed = []              # ids held off by the demand limit
        self.last_change = float("-inf")
        self.last_shed = float("-inf")
        self.reserve = False
        self.restore_until = float("-inf")

    # --- the shared states ------------------------------------------------------------

    def _reserve(self, s):
        if not s.has_soc:
            return False
        if s.soc is None:
            return True             # an unknown battery is treated as an empty one
        low, h = self.lim["soc_reserve_pct"], self.lim["soc_hysteresis_pct"]
        self.reserve = s.soc <= low or (self.reserve and s.soc < low + h)
        return self.reserve

    def _demand(self, s, on):
        """Which loads are held off so that import stays under the limit."""
        limit = self.lim["import_max_w"]
        if limit is None or s.grid_w is None:
            self.t_import.since = None
            return
        now = s.now
        if self.t_import.update(s.grid_w > limit, now, self.lim["import_delay_s"]) and now - self.last_shed >= self.lim["settle_s"]:
            for l in reversed(self.loads):
                if l["sheddable"] and on.get(l["id"]) and l["id"] not in self.shed:
                    self.shed.append(l["id"])
                    self.last_shed = now
                    break
        elif self.shed and s.grid_w <= limit and now - self.last_shed >= max(60, self.lim["settle_s"]):
            back = next(l for l in self.loads if l["id"] == self.shed[-1])
            if s.grid_w + back["power_w"] <= limit * 0.95:
                self.shed.pop()
                self.last_shed = now

    def _surplus(self, s, on, eligible):
        """Adds or removes ONE load per settle_s, by measured result."""
        self.surplus_on = [i for i in self.surplus_on if i in eligible]
        free, now = surplus(s, self.lim), s.now
        if free is None:
            self.t_on.since = self.t_off.since = None
            if self.t_stale.update(bool(self.surplus_on), now, self.lim["stale_off_s"]):
                self.surplus_on = []
            return free
        self.t_stale.since = None
        # The meter does not know yet about a load that waits for its minimum
        # off (or run) time - count it as if it had already switched, or the
        # same power would be given away (taken away) twice.
        chosen = [l for l in self.loads if l["id"] in eligible]
        leaving = [l for l in chosen if on.get(l["id"]) and l["id"] not in self.surplus_on]
        sun = s.pv_w >= MIN_PV_W
        if sun and free >= 0 and leaving:
            self.surplus_on.append(leaving.pop(0)["id"])        # still running and the sun is back: let it run
        spare = free - sum(l["power_w"] for l in chosen if l["id"] in self.surplus_on and not on.get(l["id"]))
        short = not sun or free + sum(l["power_w"] for l in leaving) < -self.lim["deficit_tolerance_w"]
        settled = now - self.last_change >= self.lim["settle_s"]
        nxt = next((l for l in self.loads if l["id"] in eligible and l["id"] not in self.surplus_on and not on.get(l["id"])
                    and sun and spare >= l["power_w"] + self.lim["surplus_margin_w"]), None)
        if self.t_on.update(nxt is not None, now, self.lim["on_delay_s"]) and settled:
            self.surplus_on.append(nxt["id"])
            self.last_change, self.t_on.since = now, None
        elif self.t_off.update(bool(self.surplus_on) and short, now, self.lim["off_delay_s"]) and settled:
            victim = max((l for l in self.loads if l["id"] in self.surplus_on), key=lambda l: l["priority"])
            self.surplus_on.remove(victim["id"])
            self.last_change, self.t_off.since = now, None
        return free

    # --- the decision -------------------------------------------------------------------

    def decide(self, s: Snapshot, on: dict, safe=False, manual=None) -> dict:
        """{load id: Wish}. `on` = what is running now, `manual` = {id: bool}."""
        manual, wishes, open_ = manual or {}, {}, []
        if s.grid_state == LOST:
            self.restore_until = s.now + self.lim["grid_restore_delay_s"]
        outage = s.grid_state == LOST or s.now < self.restore_until
        reserve = self._reserve(s)
        self._demand(s, on)
        limit_blind = self.lim["import_max_w"] is not None and s.grid_w is None
        for l in self.loads:
            i, c = l["id"], l["comfort"]
            temp = s.tags.get(c["tag"]) if c else None
            missing = next((r["tag"] for r in l["require"] if s.tags.get(r["tag"]) != r["equals"]), None)
            if safe:
                w = Wish(False, "SAFE_MODE", True)
            elif outage and not l["allowed_on_backup"]:
                w = Wish(False, "GRID_LOST" if s.grid_state == LOST else "GRID_RESTORE_DELAY", s.grid_state == LOST)
            elif i in self.shed:
                w = Wish(False, "DEMAND_LIMIT", True)
            elif reserve and (l["surplus"] or outage):
                w = Wish(False, "SOC_UNKNOWN" if s.soc is None else "SOC_RESERVE", outage)
            elif l["min_soc"] is not None and (s.soc is None or s.soc < l["min_soc"]):
                w = Wish(False, "MIN_SOC")
            elif missing is not None:
                w = Wish(False, "CONDITION_NOT_MET")
            elif c and c.get("max") is not None and temp is None:
                w = Wish(False, "TEMPERATURE_UNKNOWN", True)
            elif c and c.get("max") is not None and temp >= c["max"]:
                w = Wish(False, "COMFORT_MAX", True)
            elif i in manual:
                w = Wish(manual[i], "MANUAL")
            elif c and c.get("min") is not None and temp is not None and (temp <= c["min"] or (on.get(i) and temp < c["min"] + 2)):
                w = Wish(True, "COMFORT_MIN")
            elif l["schedule"] and not l["schedule_needs_surplus"] and in_schedule(l["schedule"], s.now):
                w = Wish(True, "SCHEDULE")
            else:
                w = None
                if l["surplus"] and (not l["schedule_needs_surplus"] or in_schedule(l["schedule"], s.now)):
                    open_.append(i)
            if w is not None:
                if w.on and limit_blind and not on.get(i) and w.reason != "COMFORT_MIN":
                    w = Wish(False, "IMPORT_UNKNOWN")
                wishes[i] = w
        self._surplus(s, on, open_)
        for l in self.loads:
            if l["id"] not in wishes:
                run = l["id"] in self.surplus_on
                wishes[l["id"]] = Wish(run, "PV_SURPLUS" if run else "NO_DEMAND")
        return wishes
