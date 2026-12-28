"""Protocol adapters. One contract, used by device.py:

    identify()          -> (ok, text)     is this the device the profile describes?
    read(points)        -> {point: value} None = the device says "not available"
    write(command, raw) -> None           raises on refusal
    close()

An adapter raises AdapterError when it could not talk to the device; the
values it did not deliver simply grow old (device.py marks them STALE).
"""
import json
import math
import struct
import threading
import time
import urllib.error
import urllib.request

from epw_os.connect.profile import words_of
from epw_os.drivers.modbus_driver import ModbusClient, ModbusError, make_transport

MAX_BLOCK = 100         # registers in one request (the standard allows 125)
MAX_GAP = 8             # unused registers worth reading through


class AdapterError(Exception):
    def __init__(self, text, answered=False):
        super().__init__(text)
        self.answered = answered      # the device replied, with a refusal


def decode(words, type_name, word_order="big", byte_order="big"):
    """Registers -> value. Non-finite floats become None."""
    if byte_order == "little":
        words = [((w & 0xFF) << 8) | (w >> 8) for w in words]
    if type_name.startswith("str"):
        raw = b"".join(struct.pack(">H", w) for w in words)
        return raw.split(b"\0")[0].decode("ascii", "replace").strip()
    if word_order == "little":
        words = list(reversed(words))
    raw = b"".join(struct.pack(">H", w) for w in words)
    v = struct.unpack({"u16": ">H", "i16": ">h", "u32": ">I", "i32": ">i", "f32": ">f", "u64": ">Q"}[type_name], raw)[0]
    return None if isinstance(v, float) and not math.isfinite(v) else v


def encode(value: int, type_name, word_order="big", byte_order="big"):
    raw = struct.pack({"u16": ">H", "i16": ">h", "u32": ">I", "i32": ">i"}[type_name], int(value))
    words = [struct.unpack(">H", raw[i:i + 2])[0] for i in range(0, len(raw), 2)]
    if word_order == "little":
        words.reverse()
    return [((w & 0xFF) << 8) | (w >> 8) for w in words] if byte_order == "little" else words


def finish(d: dict, raw):
    """invalid markers, enumeration map, scale and offset - in that order."""
    if raw is None or raw in d.get("invalid", []):
        return None
    if "map" in d:
        return d["map"].get(str(raw), f"UNKNOWN({raw})")
    if "bit" in d and isinstance(raw, int):
        return bool((raw >> int(d["bit"])) & 1)
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        scale, offset = d.get("scale", 1), d.get("offset", 0)
        return raw if scale == 1 and offset == 0 else round(raw * scale + offset, 6)
    return raw


class ModbusAdapter:
    def __init__(self, profile: dict, client: ModbusClient, unit: int):
        self.p, self.client, self.unit = profile, client, int(unit)
        self.orders = (profile.get("word_order", "big"), profile.get("byte_order", "big"))

    def _regs(self, fc, start, count):
        try:
            return self.client.read_registers(self.unit, fc, start, count)
        except ModbusError as e:
            raise AdapterError(str(e), answered="exception" in str(e)) from e

    def _value(self, d):
        return decode(self._regs(d.get("fc", 3), d["address"], words_of(d.get("type", "u16"))), d.get("type", "u16"), *self.orders)

    def identify(self):
        for d in self.p.get("identity", []):
            try:
                v = self._value(d)
            except AdapterError as e:
                if not e.answered:
                    raise
                return False, f"register {d['address']}: {e}"
            ok = (v == d["equals"] if "equals" in d else v in d["one_of"] if "one_of" in d else str(d["contains"]).lower() in str(v).lower() if "contains" in d
                  else isinstance(v, (int, float)) and d["min"] <= v <= d.get("max", float("inf")))
            if not ok:
                return False, f"register {d['address']} holds {v!r}, not what {self.p['manufacturer']} {self.p['model']} reports"
        return True, "identity confirmed"

    def read(self, points):
        out, regs = {}, sorted((d for d in points if d.get("fc", 3) in (3, 4)), key=lambda d: (d.get("fc", 3), d["address"]))
        blocks = []
        for d in regs:
            fc, a, n = d.get("fc", 3), d["address"], words_of(d.get("type", "u16"))
            b = blocks[-1] if blocks else None
            if b and b["fc"] == fc and a - b["end"] <= MAX_GAP and a + n - b["start"] <= MAX_BLOCK:
                b["end"] = max(b["end"], a + n)
                b["items"].append(d)
            else:
                blocks.append({"fc": fc, "start": a, "end": a + n, "items": [d]})
        for b in blocks:
            try:
                words = self._regs(b["fc"], b["start"], b["end"] - b["start"])
            except AdapterError as e:
                if not e.answered:
                    raise
                words = None                # a hole in the map: ask one by one, once
            for d in b["items"]:
                n, t = words_of(d.get("type", "u16")), d.get("type", "u16")
                try:
                    w = words[d["address"] - b["start"]:][:n] if words is not None else self._regs(b["fc"], d["address"], n)
                    out[d["point"]] = finish(d, decode(w, t, *self.orders))
                except AdapterError as e:
                    if not e.answered:
                        raise
                    out[d["point"]] = None
        for d in points:
            if d.get("fc", 3) in (1, 2):
                try:
                    out[d["point"]] = finish(d, bool(self.client.read_bits(self.unit, d["fc"], d["address"], 1)[0]))
                except ModbusError as e:
                    raise AdapterError(str(e), answered="exception" in str(e)) from e
        return out

    def write(self, command, raw: int):
        words = encode(raw, command.get("type", "u16"), *self.orders)
        try:
            if len(words) == 1 and command.get("write_fc", 6) == 6:
                self.client.write_register(self.unit, command["address"], words[0])
            else:
                body = struct.pack(">BHHB", 16, command["address"], len(words), 2 * len(words)) + struct.pack(">" + "H" * len(words), *words)
                self.client._request(self.unit, body)
        except ModbusError as e:
            raise AdapterError(str(e), answered="exception" in str(e)) from e

    def read_raw(self, command) -> int:
        return self._value(dict(command, fc=3))

    def close(self):
        pass                                 # the client belongs to the bus, not to one device


# --- SunSpec: self-describing maps of public models, read only --------------------------------
# Offsets from the model's own ID register, SunSpec information models 1, 101-103, 124, 201-204.
_INV = {"PV.ACTIVE_POWER": (14, "i16", 15), "GRID.FREQUENCY": (16, "u16", 17), "PV.TOTAL_ENERGY": (24, "u32", 26), "PV.DC_CURRENT": (27, "u16", 28), "PV.DC_VOLTAGE": (29, "u16", 30),
        "PV.DC_POWER": (31, "i16", 32), "GRID.VOLTAGE_L1": (10, "u16", 13), "GRID.VOLTAGE_L2": (11, "u16", 13), "GRID.VOLTAGE_L3": (12, "u16", 13)}
_INV_STATE = {1: "OFF", 2: "SLEEPING", 3: "STARTING", 4: "RUNNING", 5: "THROTTLED", 6: "SHUTTING_DOWN", 7: "FAULT", 8: "STANDBY"}
_NOT_IMPL = {"i16": -0x8000, "u16": 0xFFFF, "u32": 0xFFFFFFFF}


class SunSpecAdapter(ModbusAdapter):
    BASES = (40000, 50000, 0)

    def __init__(self, profile, client, unit):
        super().__init__(profile, client, unit)
        self.models, self.info = {}, {}

    def identify(self):
        self.models, base = {}, None
        for b in self.BASES:
            try:
                if self._regs(3, b, 2) == [0x5375, 0x6E53]:       # "SunS"
                    base = b
                    break
            except AdapterError as e:
                if not e.answered:
                    raise
        if base is None:
            return False, "no SunSpec marker at 40000, 50000 or 0"
        a = base + 2
        for _ in range(40):
            mid, length = self._regs(3, a, 2)
            if mid == 0xFFFF:
                break
            self.models.setdefault(mid, (a, length))
            a += length + 2
        if 1 not in self.models:
            return False, "SunSpec common model (1) missing"
        c = self.models[1][0]
        self.info = {k: decode(self._regs(3, c + o, n), f"str{n}") for k, o, n in (("manufacturer", 2, 16), ("model", 18, 16), ("serial", 50, 16))}
        for key in ("manufacturer", "model"):
            want = self.p.get("match", {}).get(key)
            if want and want.lower() not in self.info[key].lower():
                return False, f"device says {self.info[key]!r}, expected {want!r}"
        if not any(m in self.models for m in (101, 102, 103)):
            return False, f"no inverter model 101-103 (found {sorted(self.models)})"
        return True, f"SunSpec {self.info['manufacturer']} {self.info['model']}"

    def read(self, points):
        base, length = next(self.models[m] for m in (101, 102, 103) if m in self.models)
        w = self._regs(3, base, min(length + 2, 52))
        sf = lambda o: decode([w[o]], "i16")
        out = {"DEVICE.MODEL": f"{self.info['manufacturer']} {self.info['model']}", "DEVICE.SERIAL": self.info["serial"]}
        for name, (o, t, s) in _INV.items():
            raw, k = decode(w[o:o + words_of(t)], t), sf(s)
            out[name] = None if raw == _NOT_IMPL[t] or not -10 <= k <= 10 else round(raw * 10.0 ** k, 6)
        if out["PV.TOTAL_ENERGY"] is not None:
            out["PV.TOTAL_ENERGY"] = round(out["PV.TOTAL_ENERGY"] / 1000.0, 3)      # Wh -> kWh
        out["PV.INVERTER_STATUS"] = _INV_STATE.get(w[38], f"UNKNOWN({w[38]})")
        return out

    def write(self, command, raw):
        raise AdapterError("SunSpec devices are read only in this version")


SUNSPEC_POINTS = [{"point": n, "poll_s": 5} for n in [*_INV, "PV.INVERTER_STATUS", "DEVICE.MODEL", "DEVICE.SERIAL"]]


# --- JSON over MQTT / REST ----------------------------------------------------------------------

def dig(doc, path):
    """'a.b.0.c' into nested JSON; KeyError when it is not there."""
    for part in [q for q in path.split(".") if q]:
        doc = doc[int(part)] if isinstance(doc, list) else doc[part]
    return doc


class RestAdapter:
    """GET <url>, one JSON document per cycle. HTTPS certificates are
    verified; a token comes from the controller's local secrets file and
    never appears in an error text."""
    MAX_BYTES = 1_000_000

    def __init__(self, profile, url, token=None, timeout=5.0):
        if not str(url).startswith(("http://", "https://")):
            raise AdapterError("REST needs an http:// or https:// address")
        if token and not str(url).startswith("https://"):
            raise AdapterError("a token is sent over https:// only")
        self.p, self.url, self.token, self.timeout = profile, url, token, timeout

    def _get(self):
        req = urllib.request.Request(self.url, headers={"Accept": "application/json", **({"Authorization": f"Bearer {self.token}"} if self.token else {})})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                body = r.read(self.MAX_BYTES + 1)
            if len(body) > self.MAX_BYTES:
                raise AdapterError("answer too long", answered=True)
            return json.loads(body)
        except urllib.error.HTTPError as e:
            raise AdapterError(f"HTTP {e.code}", answered=True) from None
        except (OSError, ValueError) as e:
            raise AdapterError(f"{type(e).__name__}: no usable answer") from None

    def identify(self):
        doc = self._get()
        for d in self.p.get("identity", []):
            try:
                v = dig(doc, d["path"])
            except (KeyError, IndexError, TypeError, ValueError):
                return False, f"{d['path']} missing in the answer"
            if "equals" in d and v != d["equals"]:
                return False, f"{d['path']} = {v!r}, expected {d['equals']!r}"
        try:
            dig(doc, self.p["points"][0]["path"])
        except (KeyError, IndexError, TypeError, ValueError):
            return False, "the answer does not contain the profile's data"
        return True, "expected JSON structure"

    def read(self, points):
        doc, out = self._get(), {}
        for d in points:
            try:
                out[d["point"]] = finish(d, dig(doc, d["path"]))
            except (KeyError, IndexError, TypeError, ValueError):
                out[d["point"]] = None
        return out

    def write(self, command, raw):
        raise AdapterError("REST devices are read only in this version")

    def close(self):
        pass


class MqttAdapter:
    """Reads what a device publishes. Own subscriber, separate from
    core/mqtt_manager.py (which publishes EPW's state): the two never
    share topics or rights. read() returns only what arrived since the
    last call, so silence ages into STALE like on any other protocol."""

    def __init__(self, profile, broker: dict, prefix="", client_factory=None):
        self.p, self.broker, self.prefix = profile, broker, prefix
        self._lock, self._new, self._seen = threading.Lock(), {}, 0.0
        self._factory, self._client, self._error = client_factory, None, ""

    def _topic(self, d):
        return self.prefix + d["topic"]

    def _open(self):
        if self._client is not None:
            return
        factory = self._factory
        if factory is None:
            try:
                import paho.mqtt.client as mqtt
            except ImportError:
                raise AdapterError("paho-mqtt is not installed") from None
            factory = lambda: mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c = factory()
        if self.broker.get("username"):
            c.username_pw_set(self.broker["username"], self.broker.get("password"))
        if self.broker.get("tls"):
            c.tls_set()
        c.on_connect = lambda cl, *_: [cl.subscribe(t) for t in sorted({self._topic(d) for d in self.p["points"]})]
        c.on_message = lambda cl, u, m: self.handle(m.topic, m.payload)
        try:
            c.connect_async(self.broker["host"], int(self.broker.get("port", 1883)))
            c.loop_start()
        except (OSError, ValueError, KeyError) as e:
            raise AdapterError(f"broker: {type(e).__name__}") from None
        self._client = c

    def handle(self, topic, payload):
        for d in self.p["points"]:
            if self._topic(d) != topic:
                continue
            try:
                doc = json.loads(payload) if d["path"] else payload.decode("utf-8")
                raw = dig(doc, d["path"]) if d["path"] else doc
                if isinstance(raw, str) and "map" not in d:
                    try:
                        raw = float(raw)
                    except ValueError:
                        pass
                value = finish(d, raw)
            except (KeyError, IndexError, TypeError, ValueError, UnicodeDecodeError):
                value = None
            with self._lock:
                self._new[d["point"]], self._seen = value, time.time()

    def identify(self):
        self._open()
        if not self._seen:
            raise AdapterError("no message from the device yet")
        return True, "messages arrive on the profile's topics"

    def read(self, points):
        with self._lock:
            out, self._new = self._new, {}
        if not out:
            raise AdapterError("no new message")
        return out

    def write(self, command, raw):
        raise AdapterError("MQTT devices are read only in this version")

    def close(self):
        c, self._client = self._client, None
        if c is not None:
            c.loop_stop()
            c.disconnect()


def modbus_client(connection: dict) -> ModbusClient:
    return ModbusClient(make_transport(connection, timeout=float(connection.get("timeout_s", 1.0))), retries=int(connection.get("retries", 1)))
