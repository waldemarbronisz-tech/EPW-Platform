"""EPW CONNECT against simulated devices only (tools/connect_sim.py).
No test here talks to, or proves anything about, real equipment."""
import json
import struct
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from epw_os.connect import adapters as ad
from epw_os.connect.commands import ENERGY_MANAGER
from epw_os.connect.device import OFFLINE, ONLINE, WRONG_DEVICE
from epw_os.connect.manager import ConnectManager
from epw_os.connect.profile import ProfileError, validate
from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager, TagQuality
from tools.connect_sim import ESS, HP, METER, PV, SimulatedHouse

RANK = ["User", "Operator", "Engineer"]
KEYS = {"PV1": ("epw_sim_pv_inverter", PV), "MET": ("epw_sim_meter", METER), "ESS1": ("epw_sim_ess", ESS), "PC": ("epw_sim_heat_pump", HP)}


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


class Rig:
    def __init__(self, tmp_path, **device):
        self.house, self.clock, self.audit, self.flags, self.states = SimulatedHouse(), Clock(), [], {"remote": True, "sim": False}, []
        self.tags = TagManager(EventBus())
        self.dir = tmp_path
        self.device = device
        self.m = self.make()

    def make(self):
        m = ConnectManager(self.tags, lambda *a, success=True: self.audit.append((*a, success)), lambda have, need: have in RANK and RANK.index(have) >= RANK.index(need),
                           lambda: self.flags["remote"], lambda: self.flags["sim"], self.dir, self.clock, on_state=lambda d, before: self.states.append((d.id, before, d.state)))
        m.configure(self.config())
        return m

    def config(self):
        return {"enabled": True, "devices": [{"id": i, "profile": p, "connection": {"host": "127.0.0.1", "tcp_port": self.house.port, "unit": u, "timeout_s": 0.15, "retries": 0}, **self.device}
                                             for i, (p, u) in KEYS.items()]}

    def go(self, seconds=0):
        self.clock.t += seconds
        self.m.poll_all()

    def tag(self, name):
        return self.tags.get_tag(name)

    def close(self):
        self.m.stop()
        self.house.close()


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path, allow_control=True)
    yield r
    r.close()


# --- reading --------------------------------------------------------------------------------

def test_values_signs_units_and_tags(rig):
    rig.house.pv_w = 6000
    rig.house.step(0)
    rig.go()
    assert rig.tag("Ext.PV1.PV.ACTIVE_POWER").value == 6000 and rig.tag("Ext.PV1.PV.ACTIVE_POWER").quality == TagQuality.GOOD
    assert rig.tag("Ext.ESS1.ESS.ACTIVE_POWER").value == -5000        # charging is negative
    assert rig.tag("Ext.MET.GRID.ACTIVE_POWER").value == -500         # export is negative
    assert rig.tag("Ext.PC.HEATPUMP.OUTDOOR_TEMPERATURE").value == -5.0
    assert rig.tag("Ext.PV1.ONLINE").value is True
    v = next(x for x in rig.m.values("PV1") if x["point"] == "PV.ACTIVE_POWER")
    assert (v["unit"], v["quality"], v["source"], v["comm_status"], v["origin"], v["age_s"]) == ("W", "GOOD", "PV1", "ONLINE", "MEASURED", 0)


def test_nothing_is_known_before_the_first_answer(rig):
    assert rig.tag("Ext.PV1.PV.ACTIVE_POWER").quality == TagQuality.NOT_INITIALIZED
    assert rig.tag("Ext.PV1.ONLINE").value is False


def test_an_address_that_answers_is_not_yet_the_device(rig):
    rig.house.bus.units[PV].holding[0] = 0x1234
    rig.go()
    d = rig.m.devices["PV1"]
    assert d.state == WRONG_DEVICE and "register 0" in d.last_error
    assert rig.tag("Ext.PV1.PV.ACTIVE_POWER").quality == TagQuality.BAD
    assert rig.m.devices["MET"].state == ONLINE


def test_communication_loss_goes_stale_keeps_the_value_and_recovers(rig):
    rig.house.pv_w = 3000
    rig.house.step(0)
    rig.go()
    rig.house.silence(PV)
    rig.go(5)
    assert rig.tag("Ext.PV1.PV.ACTIVE_POWER").quality == TagQuality.GOOD      # one lost frame is not a failure
    for _ in range(4):
        rig.go(10)
    t = rig.tag("Ext.PV1.PV.ACTIVE_POWER")
    assert t.quality == TagQuality.STALE and t.value == 3000                 # never a made-up zero
    assert rig.m.devices["PV1"].state == OFFLINE and rig.m.devices["MET"].state == ONLINE
    assert ("PV1", ONLINE, OFFLINE) in rig.states
    rig.house.silence(PV, False)
    rig.go(300)
    assert rig.tag("Ext.PV1.PV.ACTIVE_POWER").quality == TagQuality.GOOD and rig.m.devices["PV1"].reconnects == 1


def test_backoff_grows_and_is_limited(rig):
    rig.house.silence(PV)
    d, asked = rig.m.devices["PV1"], []
    for _ in range(1200):
        before = d.requests
        d.poll(rig.clock())
        if d.requests > before:
            asked.append(rig.clock.t)
        rig.clock.t += 1
    gaps = [b - a for a, b in zip(asked, asked[1:])]
    assert gaps[:4] == [2, 4, 8, 16] and max(gaps) <= 300 and len(asked) < 12


def test_identity_is_checked_again_after_a_device_reboot(rig):
    rig.go()
    rig.house.silence(PV)
    for _ in range(4):
        rig.go(20)
    rig.house.silence(PV, False)
    rig.house.bus.units[PV].holding[0] = 7          # somebody swapped the device
    rig.go(300)
    assert rig.m.devices["PV1"].state == WRONG_DEVICE


@pytest.mark.parametrize("raw,quality", [(-32768, TagQuality.BAD), (3000, TagQuality.BAD), (412, TagQuality.GOOD)])
def test_invalid_marker_and_impossible_values_are_bad(rig, raw, quality):
    rig.go()                                        # 35.0 degrees
    rig.house.put(PV, 7, [raw & 0xFFFF])
    rig.go(10)
    t = rig.tag("Ext.PV1.PV.TEMPERATURE")
    assert t.quality == quality and t.value == (35.0 if quality == TagQuality.BAD else 41.2)


def test_wrong_scale_is_caught_by_the_possible_range(rig):
    p = json.loads(json.dumps(rig.m.profiles()["epw_sim_meter"]))
    p["id"] = "wrong_scale"
    next(d for d in p["points"] if d["point"] == "GRID.FREQUENCY")["scale"] = 0.1     # 500 Hz
    rig.m.import_profile(p)
    cfg = rig.config()
    cfg["devices"] = [dict(cfg["devices"][1], profile="wrong_scale")]
    rig.m.configure(cfg)
    rig.go()
    assert rig.tag("Ext.MET.GRID.FREQUENCY").quality == TagQuality.BAD and rig.tag("Ext.MET.GRID.VOLTAGE_L1").quality == TagQuality.GOOD


def test_registers_that_do_not_exist_spoil_only_themselves(rig):
    p = json.loads(json.dumps(rig.m.profiles()["epw_sim_meter"]))
    p["id"] = "too_long"
    p["points"].append({"point": "GRID.POWER_FACTOR", "fc": 4, "address": 19, "type": "i32"})
    p["points"].append({"point": "GRID.CURRENT_L1", "fc": 4, "address": 14, "type": "u16"})
    rig.m.import_profile(p)
    cfg = rig.config()
    cfg["devices"] = [dict(cfg["devices"][1], profile="too_long")]
    rig.m.configure(cfg)
    rig.go()
    assert rig.tag("Ext.MET.GRID.POWER_FACTOR").quality == TagQuality.BAD
    assert rig.tag("Ext.MET.GRID.FREQUENCY").value == 50.0 and rig.m.devices["MET"].state == ONLINE


@pytest.mark.parametrize("t,words,value", [("i32", [0xFFFF, 0xFFFE], -2), ("u32", [1, 0], 65536), ("i16", [0xFFFF], -1), ("f32", list(struct.unpack(">HH", struct.pack(">f", 1.5))), 1.5),
                                           ("f32", [0x7FC0, 0], None), ("str2", [0x4142, 0x4300], "ABC"), ("u64", [0, 0, 0, 9], 9)])
def test_decode(t, words, value):
    assert ad.decode(words, t) == value
    if t in ("i32", "u32"):
        assert ad.decode(words[::-1], t, "little") == value
        assert ad.encode(value, t, "little") == words[::-1]


def test_no_reading_waits_for_a_silent_device(rig):
    import time
    d = rig.m.devices["PV1"]
    entered, release = threading.Event(), threading.Event()

    def slow():
        entered.set()
        release.wait(5)
        return True, ""
    d.adapter.identify = slow
    t = threading.Thread(target=d.poll)
    t.start()
    entered.wait(5)
    start = time.perf_counter()
    d.snapshot(), d.diagnostics(), rig.m.status()
    took = time.perf_counter() - start
    release.set()
    t.join()
    assert took < 0.5


# --- commands -----------------------------------------------------------------------------------

def cmd(rig, command="dhw_setpoint", value=50.0, level="Engineer", device="PC", **k):
    return rig.m.commands.execute(device, command, value, actor="test", level=level, **k)


def test_command_is_written_read_back_and_audited(rig):
    rig.go()
    assert cmd(rig)["result"] == "OK"
    assert rig.house.bus.units[HP].holding[10] == 500
    assert rig.audit[-1][0] == "CONNECT_COMMAND" and rig.audit[-1][-1] is True


@pytest.mark.parametrize("change,why", [
    ({"level": "Operator"}, "requires Engineer"), ({"level": None}, "requires"), ({"value": 60}, "outside"), ({"value": float("nan")}, "not a number"), ({"value": True}, "not a number"),
    ({"command": "off_grid"}, "no such command"), ({"device": "XX"}, "unknown device"), ({"device": "PV1"}, "no such command")])
def test_refused_commands_reach_no_wire(rig, change, why):
    rig.go()
    r = cmd(rig, **change)
    assert r["result"] == "REFUSED" and why in r["reason"] and rig.house.bus.writes == []
    assert rig.audit[-1][0] == "CONNECT_COMMAND_REFUSED"


def test_local_control_simulation_mode_offline_and_rate(rig):
    assert "CONNECTING" in cmd(rig)["reason"]
    rig.go()
    rig.flags["remote"] = False
    assert "LOCAL" in cmd(rig, remote=True)["reason"]
    rig.flags.update(remote=True, sim=True)
    assert "SIMULATION" in cmd(rig)["reason"]
    rig.flags["sim"] = False
    assert cmd(rig)["result"] == "OK"
    rig.clock.t += 30
    assert "too soon" in cmd(rig, value=48)["reason"]          # conflicting command right behind
    rig.clock.t += 31
    assert cmd(rig, value=48)["result"] == "OK"


def test_control_is_off_unless_switched_on(tmp_path):
    r = Rig(tmp_path)
    try:
        r.go()
        assert "switched off" in cmd(r)["reason"] and r.house.bus.writes == []
    finally:
        r.close()


def test_readback_mismatch_and_lost_answer_are_failures(rig):
    rig.go()
    rig.m.devices["PC"].adapter.read_raw = lambda c: 1
    assert cmd(rig)["result"] == "FAILED"
    rig.house.silence(HP)
    rig.clock.t += 100
    assert cmd(rig, value=49)["result"] == "FAILED"


def test_a_held_value_is_given_back(rig):
    rig.go()
    assert cmd(rig, value=55, level=ENERGY_MANAGER, hold_s=600)["result"] == "OK"
    rig.go(500)
    assert rig.house.bus.units[HP].holding[10] == 550
    rig.go(101)
    assert rig.house.bus.units[HP].holding[10] == 450 and rig.m.commands.holds() == []


# --- profiles and configuration ---------------------------------------------------------------------

def test_profile_faults_are_all_reported():
    with pytest.raises(ProfileError) as e:
        validate({"schema": 1, "id": "X", "manufacturer": "a", "model": "", "category": "PV_INVERTER", "protocol": "modbus",
                  "points": [{"point": "PV.NONSENSE", "address": 1}, {"point": "PV.ACTIVE_POWER", "address": 40001 + 40000}],
                  "commands": [{"id": "go", "address": 1, "level": "User"}]})
    text = str(e.value)
    for part in ("id:", "model", "source_document", "unknown point", "address", "identity", "min and max", "level must be"):
        assert part in text


def test_profile_import_export_and_never_verified(rig):
    p = dict(rig.m.profiles()["epw_sim_ess"], id="copy_of_ess", verified=True)
    rig.m.import_profile(p, "me")
    again = rig.m.profiles()["copy_of_ess"]
    assert again["verified"] is False and again["points"] == p["points"] and rig.audit[-1][0] == "CONNECT_PROFILE_IMPORTED"


def test_one_bad_device_leaves_the_others_working(rig):
    cfg = rig.config()
    cfg["devices"][0]["profile"] = "missing"
    cfg["devices"][2]["connection"]["unit"] = 999
    rig.m.configure(cfg)
    rig.go()
    assert len(rig.m.issues) == 2 and rig.m.devices["MET"].state == ONLINE and set(rig.m.devices) == {"MET", "PC"}
    assert rig.tag("Ext.PV1.ONLINE") is None


def test_secrets_are_not_accepted_in_the_configuration(rig):
    cfg = rig.config()
    cfg["devices"][0]["connection"]["password"] = "x"
    with pytest.raises(ValueError):
        rig.m.save_config(cfg)
    rig.m.configure(cfg)
    assert rig.m.enabled is False


def test_card_bus_port_is_not_shared(rig):
    rig.m._busy_ports = lambda: ["/dev/ttyAMA0"]
    cfg = {"enabled": True, "devices": [{"id": "A", "profile": "epw_sim_meter", "connection": {"transport": "RTU", "port": "/dev/ttyAMA0", "unit": 1}}]}
    rig.m.configure(cfg)
    assert "already belongs" in rig.m.issues[0]


def test_threads_start_and_stop(rig):
    import time
    rig.m.clock = time.time
    for d in rig.m.devices.values():
        d.clock = time.time
    rig.m.start()
    end = time.time() + 5
    while time.time() < end and rig.m.devices["MET"].state != ONLINE:
        time.sleep(0.05)
    assert rig.m.devices["MET"].state == ONLINE
    rig.m.stop()
    assert not [t for t in threading.enumerate() if t.name.startswith("connect-")] and rig.tag("Ext.MET.ONLINE") is None


# --- Modbus RTU over a pseudo terminal ------------------------------------------------------------------

def test_modbus_rtu_frames_over_a_pty(tmp_path):
    pytest.importorskip("serial")
    import os
    import pty
    import tty

    from epw_os.drivers.modbus_driver import build_rtu_frame, parse_rtu_frame
    house = SimulatedHouse()
    master, slave = pty.openpty()
    tty.setraw(slave)
    corrupt = []

    def device():
        while True:
            try:
                frame = os.read(master, 8)
                while len(frame) < 8:
                    frame += os.read(master, 8 - len(frame))
            except OSError:
                return
            unit, pdu = parse_rtu_frame(frame)
            answer = bytearray(build_rtu_frame(unit, house.bus.respond(unit, pdu)))
            if corrupt:
                answer[-1] ^= 0xFF
                corrupt.pop()
            os.write(master, bytes(answer))
    threading.Thread(target=device, daemon=True).start()
    clock = Clock()
    m = ConnectManager(None, config_dir=tmp_path, clock=clock)
    try:
        m.configure({"enabled": True, "devices": [{"id": "MET", "profile": "epw_sim_meter", "connection": {"transport": "RTU", "port": os.ttyname(slave), "unit": METER, "timeout_s": 0.5, "retries": 0}}]})
        assert m.issues == []
        m.poll_all()
        assert m.devices["MET"].state == ONLINE and m.reading("MET", "GRID.ACTIVE_POWER").value == 0
        corrupt.append(1)
        clock.t += 2
        m.poll_all()
        assert "CRC" in m.devices["MET"].last_error
        clock.t += 5
        m.poll_all()
        assert m.devices["MET"].last_error == ""
    finally:
        m.stop()
        os.close(master)
        os.close(slave)
        house.close()


# --- SunSpec, REST, MQTT -----------------------------------------------------------------------------------

def sunspec_registers(maker="Acme"):
    s = lambda t, n: list(struct.unpack(f">{n}H", t.encode().ljust(2 * n, b"\0")))
    common = [1, 66] + s(maker, 16) + s("SunBox 10", 16) + s("", 8) + s("1.0", 8) + s("SN42", 16) + [1, 0]
    inv = [0] * 52
    inv[0], inv[1] = 103, 50
    for o, v in {10: 2301, 11: 2302, 12: 2303, 13: 0xFFFF, 14: 512, 15: 1, 16: 5001, 17: 0xFFFE, 24: 1, 25: 0, 26: 0, 27: 0xFFFF, 28: 0, 29: 650, 30: 0, 31: 530, 32: 1, 38: 4}.items():
        inv[o] = v
    return [0x5375, 0x6E53] + common + inv + [0xFFFF, 0]


class FakeClient:
    def __init__(self, base, regs):
        self.base, self.regs = base, regs

    def read_registers(self, unit, fc, start, count):
        i = start - self.base
        if i < 0 or i + count > len(self.regs):
            raise ad.ModbusError("INVALID_RESPONSE", "Modbus exception 2")
        return self.regs[i:i + count]


def test_sunspec_scale_factors_and_not_implemented_values():
    a = ad.SunSpecAdapter({"id": "sunspec_inverter", "match": {"manufacturer": "acme"}}, FakeClient(40000, sunspec_registers()), 1)
    assert a.identify()[0] is True
    v = a.read([])
    assert v["PV.ACTIVE_POWER"] == 5120 and v["GRID.FREQUENCY"] == 50.01 and v["GRID.VOLTAGE_L2"] == 230.2 and v["PV.TOTAL_ENERGY"] == 65.536
    assert v["PV.DC_CURRENT"] is None and v["PV.INVERTER_STATUS"] == "RUNNING" and v["DEVICE.SERIAL"] == "SN42"
    other = ad.SunSpecAdapter({"id": "s", "match": {"manufacturer": "acme"}}, FakeClient(40000, sunspec_registers("Other")), 1)
    assert other.identify()[0] is False
    assert ad.SunSpecAdapter({"id": "s"}, FakeClient(40000, [1, 2, 3, 4]), 1).identify()[0] is False


REST = {"schema": 1, "id": "rest_meter", "manufacturer": "T", "model": "R", "category": "METER", "protocol": "rest", "source_document": "test", "identity": [{"path": "device.type", "equals": "meter"}],
        "points": [{"point": "GRID.ACTIVE_POWER", "path": "p.total", "scale": 1000}, {"point": "GRID.FREQUENCY", "path": "f"}]}


def test_rest_reading_wrong_structure_and_error(tmp_path):
    answer = {"body": {"device": {"type": "meter"}, "p": {"total": -1.5}}, "code": 200}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(answer["code"])
            self.end_headers()
            self.wfile.write(json.dumps(answer["body"]).encode())

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        a = ad.RestAdapter(validate(REST), f"http://127.0.0.1:{server.server_port}/s")
        assert a.identify()[0] is True and a.read(REST["points"]) == {"GRID.ACTIVE_POWER": -1500.0, "GRID.FREQUENCY": None}
        answer["body"]["device"]["type"] = "toaster"
        assert a.identify()[0] is False
        answer["code"] = 500
        with pytest.raises(ad.AdapterError, match="HTTP 500"):
            a.read(REST["points"])
    finally:
        server.shutdown()
        server.server_close()


def test_rest_token_never_over_plain_http():
    with pytest.raises(ad.AdapterError):
        ad.RestAdapter(REST, "http://192.168.1.5/x", token="secret")
    with pytest.raises(ad.AdapterError):
        ad.RestAdapter(REST, "file:///etc/passwd")


def test_mqtt_messages_silence_and_rubbish():
    p = validate({"schema": 1, "id": "mqtt_meter", "manufacturer": "T", "model": "M", "category": "METER", "protocol": "mqtt", "source_document": "test",
                  "points": [{"point": "GRID.ACTIVE_POWER", "topic": "e/state", "path": "p"}, {"point": "GRID.FREQUENCY", "topic": "e/f", "path": ""}]})
    calls = []

    class C:
        def __getattr__(self, n):
            return lambda *a, **k: calls.append((n, a))
    a = ad.MqttAdapter(p, {"host": "broker", "username": "u", "password": "p"}, "home/", client_factory=C)
    with pytest.raises(ad.AdapterError):
        a.identify()
    a._client.on_connect(a._client)
    assert ("subscribe", ("home/e/state",)) in calls and ("username_pw_set", ("u", "p")) in calls
    a.handle("home/e/state", b'{"p": 250}')
    a.handle("home/e/f", b"50.02")
    a.handle("home/other", b"1")
    assert a.identify()[0] is True and a.read(p["points"]) == {"GRID.ACTIVE_POWER": 250, "GRID.FREQUENCY": 50.02}
    with pytest.raises(ad.AdapterError):
        a.read(p["points"])                                # nothing new = nothing to report
    a.handle("home/e/state", b"not json")
    assert a.read(p["points"]) == {"GRID.ACTIVE_POWER": None}
