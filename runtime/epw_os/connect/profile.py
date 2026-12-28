"""Device profile - what ONE model of a device offers, as data.

JSON, so it can be exported, sent and imported (POST
/api/v1/connect/profiles). Nothing is assumed: `source_document` names
the manual the registers come from and is mandatory, `identity` says how
the driver recognises that it really talks to that model, and a command
exists only when the manual documents it.

    {
      "schema": 1, "id": "acme_inv_x", "manufacturer": "...", "model": "...",
      "category": "PV_INVERTER", "protocol": "modbus",
      "source_document": "Acme Modbus manual v1.4, 2026", "verified": false,
      "word_order": "big",
      "identity": [{"fc": 3, "address": 0, "type": "u16", "equals": 1234}],
      "points": [{"point": "PV.ACTIVE_POWER", "fc": 4, "address": 30, "type": "i32", "scale": 0.1,
                  "invalid": [2147483647], "poll_s": 5}],
      "commands": [{"id": "dhw_setpoint", "point": "HEATPUMP.DHW_SETPOINT", "address": 40, "type": "u16", "scale": 0.1,
                    "min": 40, "max": 55, "min_interval_s": 60, "readback": true}]
    }
"""
import json
import re
from pathlib import Path

from epw_os.connect.model import point_def

SCHEMA = 1
CATEGORIES = ("PV_INVERTER", "ESS", "HYBRID_INVERTER", "HEAT_PUMP", "HEATING", "VENTILATION", "METER", "OTHER")
PROTOCOLS = ("modbus", "sunspec", "mqtt", "rest")
WORDS = {"u16": 1, "i16": 1, "u32": 2, "i32": 2, "f32": 2, "u64": 4}
_ID = re.compile(r"^[a-z0-9][a-z0-9_]{1,63}$")
_STR = re.compile(r"^str(\d{1,2})$")          # strN: N registers of ASCII


class ProfileError(ValueError):
    """Every fault of the profile at once, one per line."""


def words_of(type_name: str) -> int:
    m = _STR.match(type_name or "")
    return int(m.group(1)) if m else WORDS.get(type_name, 0)


def _num(d, key, where, out, default=None, low=None, high=None):
    v = d.get(key, default)
    if v is None:
        return
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        out.append(f"{where}: {key} must be a number")
    elif (low is not None and v < low) or (high is not None and v > high):
        out.append(f"{where}: {key} = {v} outside {low}..{high}")


def _register(d, where, out, functions=(1, 2, 3, 4)):
    if not isinstance(d, dict):
        out.append(f"{where}: must be an object")
        return False
    if d.get("fc", 3) not in functions:
        out.append(f"{where}: fc must be one of {functions}")
    a = d.get("address")
    if isinstance(a, bool) or not isinstance(a, int) or not 0 <= a <= 65535:
        out.append(f"{where}: address must be 0..65535 (PDU address, not 4xxxx)")
    if d.get("fc", 3) in (3, 4) and not 1 <= words_of(d.get("type", "u16")) <= 32:
        out.append(f"{where}: unknown type {d.get('type')!r}")
    return True


def validate(p) -> dict:
    """Returns the profile unchanged or raises ProfileError."""
    out = []
    if not isinstance(p, dict):
        raise ProfileError("profile must be a JSON object")
    if p.get("schema") != SCHEMA:
        out.append(f"schema must be {SCHEMA}")
    if not isinstance(p.get("id"), str) or not _ID.match(p["id"]):
        out.append("id: lower case letters, digits and _, 2-64 characters")
    for k in ("manufacturer", "model", "source_document"):
        if not isinstance(p.get(k), str) or not p[k].strip():
            out.append(f"{k} is required")
    if p.get("category") not in CATEGORIES:
        out.append(f"category must be one of {CATEGORIES}")
    if p.get("protocol") not in PROTOCOLS:
        out.append(f"protocol must be one of {PROTOCOLS}")
    if p.get("word_order", "big") not in ("big", "little") or p.get("byte_order", "big") not in ("big", "little"):
        out.append("word_order / byte_order must be big or little")
    proto, points, seen = p.get("protocol"), p.get("points", []), set()
    if not isinstance(points, list) or (not points and proto != "sunspec"):
        out.append("points: at least one point is required")
        points = []
    for i, d in enumerate(points):
        where = f"points[{i}]"
        if not isinstance(d, dict):
            out.append(f"{where}: must be an object")
            continue
        name = d.get("point")
        if point_def(name) is None:
            out.append(f"{where}: unknown point {name!r}")
        if name in seen:
            out.append(f"{where}: {name} defined twice")
        seen.add(name)
        if proto == "modbus":
            _register(d, where, out)
        elif proto in ("mqtt", "rest") and not isinstance(d.get("path"), str):
            out.append(f"{where}: path is required")
        if proto == "mqtt" and not isinstance(d.get("topic"), str):
            out.append(f"{where}: topic is required")
        _num(d, "scale", where, out, 1)
        _num(d, "offset", where, out, 0)
        _num(d, "poll_s", where, out, 5, 0.2, 86400)
        _num(d, "max_age_s", where, out, None, 1, 7 * 86400)
        if "map" in d and not isinstance(d["map"], dict):
            out.append(f"{where}: map must be an object")
        if not isinstance(d.get("invalid", []), list):
            out.append(f"{where}: invalid must be a list of raw values")
    ident = p.get("identity", [])
    if proto == "modbus" and (not isinstance(ident, list) or not ident):
        out.append("identity: at least one check is required - an address that answers is not yet the right device")
    for i, d in enumerate(ident if isinstance(ident, list) else []):
        if proto != "modbus":
            if not isinstance(d, dict) or not isinstance(d.get("path"), str):
                out.append(f"identity[{i}]: path is required")
        elif _register(d, f"identity[{i}]", out, (3, 4)) and not any(k in d for k in ("equals", "one_of", "min", "contains")):
            out.append(f"identity[{i}]: needs equals, one_of, min/max or contains")
    cmds, ids = p.get("commands", []), set()
    if cmds and proto != "modbus":
        out.append("commands are supported for protocol modbus only")
    for i, d in enumerate(cmds if isinstance(cmds, list) else []):
        where = f"commands[{i}]"
        if not _register(dict(d, fc=3) if isinstance(d, dict) else d, where, out):
            continue
        if not isinstance(d.get("id"), str) or not _ID.match(d["id"]) or d["id"] in ids:
            out.append(f"{where}: id missing, malformed or repeated")
        ids.add(d.get("id"))
        if d.get("type", "u16") not in ("u16", "i16", "u32", "i32"):
            out.append(f"{where}: a command is written as u16, i16, u32 or i32")
        if d.get("level", "Engineer") not in ("Operator", "Engineer"):
            out.append(f"{where}: level must be Operator or Engineer")
        lo, hi = d.get("min"), d.get("max")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lo, hi)) or lo > hi:
            out.append(f"{where}: min and max from the manual are required")
        _num(d, "min_interval_s", where, out, 60, 1, 86400)
        _num(d, "scale", where, out, 1)
        if d.get("scale", 1) == 0:
            out.append(f"{where}: scale must not be 0")
    if out:
        raise ProfileError("\n".join(out))
    return p


def load_file(path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise ProfileError(f"{Path(path).name}: {e}") from e
    return validate(data)


def dump(p: dict) -> str:
    return json.dumps(validate(p), indent=2, ensure_ascii=False) + "\n"
