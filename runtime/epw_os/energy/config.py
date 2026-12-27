"""Configuration of the energy manager: defaults and validation.

    {"enabled": true,
     "sources": {"grid_power": "Ext.METER.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER", "ess_power": "Ext.ESS1.ESS.ACTIVE_POWER",
                 "soc": "Ext.ESS1.ESS.SOC", "grid_present": null, "voltages": [...], "frequency": null, "island": null},
     "limits": {"import_max_w": 11000, "soc_reserve_pct": 30, ...},
     "loads": [{"id": "CWU", "name": "Grzałka CWU", "power_w": 2000, "priority": 10, "output": {"target": "ADA01.DO.5"},
                "surplus": true, "comfort": {"tag": "...", "min": 40, "max": 55}, "min_run_s": 300, "min_off_s": 300},
               {"id": "PC", "power_w": 2500, "output": {"device": "PC1", "command": "sg_ready", "on": 3, "off": 2}, "surplus": true,
                "min_run_s": 1200, "min_off_s": 1200, "protect_min_run": true}]}
Signs as in connect/model.py: grid > 0 import, ess > 0 discharge.
"""
import copy
import re

SOURCES = ("grid_power", "pv_power", "ess_power", "soc", "grid_present", "frequency", "island", "emergency_stop")
LIMITS = {                       # default, low, high
    "import_max_w": (None, 100, 200_000),          # demand limit; None = not managed
    "import_delay_s": (10, 0, 600), "soc_reserve_pct": (20, 0, 100), "soc_hysteresis_pct": (5, 1, 50), "battery_first_soc_pct": (90, 0, 100),
    "surplus_margin_w": (200, 0, 20_000), "deficit_tolerance_w": (100, 0, 20_000), "on_delay_s": (120, 0, 3600), "off_delay_s": (60, 0, 3600), "settle_s": (30, 0, 600),
    "stale_off_s": (60, 0, 3600), "grid_lost_confirm_s": (3, 0, 600), "grid_restore_delay_s": (300, 0, 7200), "voltage_min": (50, 1, 400), "frequency_min": (45, 1, 60),
    "manual_override_s": (3600, 60, 86400),
}
LOAD_DEFAULTS = {"enabled": True, "priority": 50, "surplus": False, "schedule": [], "schedule_needs_surplus": False, "min_soc": None, "require": [], "comfort": None, "sheddable": True,
                 "allowed_on_backup": False, "min_run_s": 300, "min_off_s": 300, "max_starts_per_hour": 6, "protect_min_run": False, "feedback": None}
_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")
_HM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def normalize(raw) -> dict:
    """Full configuration with defaults, or ValueError listing every fault."""
    out, bad = copy.deepcopy(raw) if isinstance(raw, dict) else {}, []
    if raw is not None and not isinstance(raw, dict):
        raise ValueError("energy: an object is expected")
    out["enabled"] = out.get("enabled") is True
    out["resume_automatic"] = out.get("resume_automatic") is True
    src = out.setdefault("sources", {})
    if not isinstance(src, dict):
        raise ValueError("sources: an object is expected")
    for k in list(src):
        if k == "voltages":
            if not isinstance(src[k], list) or not all(isinstance(v, str) for v in src[k]):
                bad.append("sources.voltages: a list of tag names")
        elif k not in SOURCES:
            bad.append(f"sources.{k}: unknown source")
        elif src[k] is not None and not isinstance(src[k], str):
            bad.append(f"sources.{k}: a tag name")
    src.setdefault("voltages", [])
    if out["enabled"] and not src.get("grid_power"):
        bad.append("sources.grid_power is required - without the grid meter there is no balance")
    lim = out.setdefault("limits", {})
    for k in lim if isinstance(lim, dict) else []:
        if k not in LIMITS:
            bad.append(f"limits.{k}: unknown limit")
    for k, (d, lo, hi) in LIMITS.items():
        v = lim.setdefault(k, d)
        if v is not None and (not _is_num(v) or not lo <= v <= hi):
            bad.append(f"limits.{k}: {lo}..{hi}")
        if v is None and d is not None:
            bad.append(f"limits.{k}: must not be empty")
    loads, ids, outs = out.setdefault("loads", []), set(), set()
    if not isinstance(loads, list):
        raise ValueError("loads: a list is expected")
    for i, l in enumerate(loads):
        w = f"loads[{i}]"
        if not isinstance(l, dict):
            bad.append(f"{w}: an object is expected")
            continue
        for k, v in LOAD_DEFAULTS.items():
            l.setdefault(k, copy.deepcopy(v))
        if not isinstance(l.get("id"), str) or not _ID.match(l["id"]) or l["id"] in ids:
            bad.append(f"{w}: id missing, malformed or repeated")
        ids.add(l.get("id"))
        l.setdefault("name", l.get("id"))
        if not _is_num(l.get("power_w")) or not 0 < l["power_w"] <= 100_000:
            bad.append(f"{w}: power_w is required (rated power, W)")
        for k, lo, hi in (("min_run_s", 0, 86400), ("min_off_s", 10, 86400), ("max_starts_per_hour", 1, 60), ("priority", 0, 1000)):
            if not _is_num(l[k]) or not lo <= l[k] <= hi:
                bad.append(f"{w}: {k} {lo}..{hi}")
        for k in ("enabled", "surplus", "schedule_needs_surplus", "sheddable", "allowed_on_backup", "protect_min_run"):
            if not isinstance(l[k], bool):
                bad.append(f"{w}: {k} must be true or false")
        o = l.get("output")
        if isinstance(o, dict) and isinstance(o.get("target"), str):
            key = o["target"]
        elif isinstance(o, dict) and all(isinstance(o.get(k), str) for k in ("device", "command")) and _is_num(o.get("on")) and _is_num(o.get("off")) and o["on"] != o["off"]:
            key = (o["device"], o["command"])
        else:
            key = None
            bad.append(f"{w}: output is {{target}} or {{device, command, on, off}}")
        if key is not None and key in outs:
            bad.append(f"{w}: output {key} already belongs to another load")
        outs.add(key)
        c = l["comfort"]
        if c is not None and not (isinstance(c, dict) and isinstance(c.get("tag"), str) and all(c.get(k) is None or _is_num(c[k]) for k in ("min", "max"))
                                  and (c.get("min") is None or c.get("max") is None or c["min"] < c["max"])):
            bad.append(f"{w}: comfort is {{tag, min, max}} with min < max")
        for s in l["schedule"] if isinstance(l["schedule"], list) else [None]:
            if not (isinstance(s, dict) and isinstance(s.get("from"), str) and _HM.match(s["from"]) and isinstance(s.get("to"), str) and _HM.match(s["to"])
                    and isinstance(s.get("days", []), list) and all(d in range(1, 8) for d in s.get("days", []))):
                bad.append(f"{w}: schedule entry is {{from: HH:MM, to: HH:MM, days: [1..7]}}")
        for r in l["require"] if isinstance(l["require"], list) else [None]:
            if not (isinstance(r, dict) and isinstance(r.get("tag"), str) and "equals" in r):
                bad.append(f"{w}: require entry is {{tag, equals}}")
        if l["min_soc"] is not None and (not _is_num(l["min_soc"]) or not 0 <= l["min_soc"] <= 100):
            bad.append(f"{w}: min_soc 0..100")
    if bad:
        raise ValueError("\n".join(bad))
    return out
