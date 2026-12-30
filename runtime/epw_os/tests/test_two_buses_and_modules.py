"""Etap 2 of the CORE01 hardware work: two Modbus buses in EPW OS and the
modules of the new generation (ADA-16, KARIS-8) on them - against the
emulated modules of tools/device_emulation.py on the virtual bus of
tools/modbus_sim.py. Nothing here touched hardware; the register map is
the proposal in shared/docs/MODULE_REGISTER_MAP.md.

Proven here:
  - one bus dead, the other keeps polling (two drivers, two threads);
  - a silent module costs a short, backed-off probe, not a full timeout
    every cycle - the cycle time with and without a dead module;
  - a module that lost its settings gets them again by itself, exactly
    the words the project derives, committed and confirmed;
  - a controller restart writes no output - a coil the module holds
    stays as it was;
  - a broken 4-20 mA loop is BAD quality on the tag, never a zero;
  - discovery finds the emulated modules and tells them apart from an
    old card, while polling goes on;
  - a module of the wrong type under an address is an alarm and gets no
    settings; LEDs are written once, and again only on a change.
"""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

os.environ["EPW_TESTING"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from epw_os.core import project_format as pf  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.drivers import modbus_driver as mb  # noqa: E402
from epw_os.drivers.modbus_driver import MC, ModbusDriver  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_bus_tests", _TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sim = _load_tool("modbus_sim")
emu = _load_tool("device_emulation")


def _wait(predicate, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


class _Events:
    def __init__(self, bus):
        self.updates = {}
        self.comm_ok = []
        self.module_states = []
        bus.subscribe("driver_update", self._update)
        bus.subscribe("driver_comm_ok", self.comm_ok.append)
        bus.subscribe("module_state", lambda card, report: self.module_states.append((card, dict(report))))

    def _update(self, tag, value, quality):
        self.updates[tag] = (value, quality)


def _tcp(bus):
    return {"transport": "TCP", "host": "127.0.0.1", "tcp_port": bus.port}


def _settings(**extra):
    return {"poll_interval_ms": 30, "timeout_s": 0.25, "retries": 0, "silent_retry_max_s": 1.0,
            "diag_interval_s": 0.5, "settings_retry_max_s": 4.0, **extra}


def _project():
    """ADA-16 "ADA1" (unit 1) with a maintained contactor on DO.1 (CLOSE on
    link loss), a 300 ms pulse pair on DO.2/DO.3 and a bare DO.4 held;
    KARIS-8 "K1" (unit 2) with 4-20 mA on AI.1 (filter 100 ms) and 0-10 V
    on AI.2."""
    project = pf.new_project("Etap 2")
    project.cards = [
        pf.Card("ADA1", "ADA-16", channel_kinds=dict(MC.module_spec("ADA-16").channel_kinds), modbus_unit_id=1,
                link_loss_ms=400, di_stretch_ms=20,
                rgb=[pf.RgbRule(on_true=pf.RgbEffect(mode="ON", green=255, brightness=100)),
                     pf.RgbRule(tag="ADA1.DI.1", on_true=pf.RgbEffect(mode="ON", red=255),
                                on_false=pf.RgbEffect(mode="BLINK", blue=255, period_ms=500))]),
        pf.Card("K1", "KARIS-8", channel_kinds={"AI": 8}, modbus_unit_id=2, link_loss_ms=0, bus="B"),
    ]
    project.points = [pf.Point(address=f"ADA1.DI.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"ADA1.DO.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"K1.AI.{n}") for n in range(1, 9)]
    project.points[16 + 3].on_link_loss = "HOLD"                     # ADA1.DO.4
    k1 = {p.address: p for p in project.points}
    k1["K1.AI.1"].signal_type, k1["K1.AI.1"].filter_ms = "4-20mA", 100
    k1["K1.AI.1"].raw_min, k1["K1.AI.1"].raw_max, k1["K1.AI.1"].eng_min, k1["K1.AI.1"].eng_max = 4.0, 20.0, 0.0, 100.0
    k1["K1.AI.2"].signal_type = "0-10V"
    project.devices = [
        pf.Device(id="KM1", behavior="SWITCHED", feedback=["ADA1.DI.1"], command=["ADA1.DO.1"],
                  safe_state={"onLinkLoss": "CLOSE"}),
        pf.Device(id="Q1", behavior="SWITCHED", feedback=["ADA1.DI.2"], command=["ADA1.DO.2", "ADA1.DO.3"],
                  command_style="PULSE", pulse_ms=300),
    ]
    return project


def _view(project):
    from epw_os.core.project_epw import build_project_view
    return build_project_view(project)


def _modules(view):
    return {"settings": view["module_settings"], "rgb": view["module_rgb"]}


@pytest.fixture
def two_buses():
    bus_a = sim.VirtualBus({1: {"di": 16, "do": 16}})
    bus_b = sim.VirtualBus({2: {}})
    disp_a = emu.EmulationDispatcher(bus_a)
    disp_b = emu.EmulationDispatcher(bus_b)
    ada = emu.Ada16Emulator(bus_a, 1)
    karis = emu.Karis8Emulator(bus_b, 2)
    disp_a.attach(ada)
    disp_b.attach(karis)
    yield bus_a, bus_b, ada, karis
    bus_a.close()
    bus_b.close()


# --- the modules through the driver ------------------------------------------------------

def test_the_derived_settings_reach_the_module_and_come_back_by_themselves_after_a_loss(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    driver = ModbusDriver(events_bus, bus_name="A")
    polled = driver.configure(_tcp(bus_a), view["devices"], _settings(), _modules(view))
    assert polled == ["ADA1"]                                        # K1 is on bus B
    assert ada.accepted is False
    driver.start()
    try:
        expected = {int(a): v for a, v in view["module_settings"]["ADA1"].items()}
        assert _wait(lambda: ada.accepted and ada.applied == expected)
        assert ada.commits == 1
        assert expected[MC.SETTINGS_LINK_LOSS] == 4 and expected[MC.SETTINGS_DI_STRETCH] == 20
        assert expected[MC.SETTINGS_DO_PULSE_BASE + 1] == 300 and expected[MC.SETTINGS_DO_LINK_LOSS_BASE] == MC.LINK_LOSS_ON
        assert expected[MC.SETTINGS_DO_LINK_LOSS_BASE + 3] == MC.LINK_LOSS_HOLD
        assert _wait(lambda: events.updates.get(mb.module_tag("ADA1", "SettingsOk")) == (True, "GOOD"))
        assert _wait(lambda: mb.module_tag("ADA1", "Supply24V") in events.updates)
        assert events.updates[mb.module_tag("ADA1", "Supply24V")] == (24.0, "GOOD")
        status = driver.module_status()[0]
        assert status["settings_state"] == "OK" and status["ident"]["model"] == "ADA-16"
        assert status["ident"]["board_revision_letter"] == "G" and status["settings_crc_module"] == ada.crc

        # The module loses its settings (a replaced board): the next image
        # carries another checksum, the driver sends them again, unasked.
        ada.forget_settings()
        assert ada.accepted is False
        assert _wait(lambda: ada.accepted and ada.applied == expected and ada.commits == 2)
        assert _wait(lambda: driver.module_status()[0]["settings_state"] == "OK")
        assert all(state != "MISMATCH" for _c, r in events.module_states for state in [r["settings_state"]])
    finally:
        driver.stop()


def test_inputs_outputs_and_analog_values_flow_through_the_image_block(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    driver_a = ModbusDriver(events_bus, bus_name="A")
    driver_b = ModbusDriver(events_bus, bus_name="B")
    driver_a.configure(_tcp(bus_a), view["devices"], _settings(), _modules(view))
    assert driver_b.configure(_tcp(bus_b), view["devices"], _settings(), _modules(view)) == ["K1"]
    ada.set_input(3, True)
    karis.set_ai_ma(1, 12.0)
    karis.set_ai_v(2, 7.5)
    driver_a.start()
    driver_b.start()
    try:
        assert _wait(lambda: events.updates.get("ADA1.DI.3") == (True, "GOOD")
                     and events.updates.get("K1.AI.2", (None, None))[1] == "GOOD")
        # Before the module ran the project's modes, no analog VALUE was published (a 0 is not a reading).
        assert karis.accepted is True
        assert events.updates["ADA1.DI.1"] == (False, "GOOD")
        # 12000 uA -> 12.0 mA, 7500 mV -> 7.5 V: the units the project's scaling expects
        assert events.updates["K1.AI.1"] == (pytest.approx(12.0), "GOOD")
        assert events.updates["K1.AI.2"] == (pytest.approx(7.5), "GOOD")
        assert events.updates[mb.ai_status_tag("K1", 1)] == (0, "GOOD")
        # No signal type: the input is off - refreshed as "not read", never left to go STALE
        # (a stale tag makes the SafetyKernel call the module unhealthy and block every command).
        assert events.updates["K1.AI.3"] == (0.0, "NOT_INITIALIZED")
        assert _wait(lambda: karis.accepted and karis.mode(1) == MC.AI_MODE_4_20MA and karis.mode(2) == MC.AI_MODE_0_10V)
        assert karis.applied[MC.SETTINGS_AI_FILTER_BASE] == 100

        # A coil written the usual way (FC5) shows up in the measured image.
        assert driver_a.write_tag("ADA1.DO.4", True) is True
        assert _wait(lambda: events.updates.get("ADA1.DO.4") == (True, "GOOD") and ada.coil(4))
        # A pulsed output drops by itself after its 300 ms.
        assert driver_a.write_tag("ADA1.DO.2", True) is True
        assert ada.coil(2) is True
        assert _wait(lambda: ada.coil(2) is False, timeout=2.0)
        assert _wait(lambda: events.updates.get("ADA1.DO.2") == (False, "GOOD"))

        # The constant LED 1 was written once; LED 2 follows ADA1.DI.1 - with
        # no tag reader at all the tag is unknown and the LED stays DARK
        # (review 912dcba, point 10), not on_false.
        words_before = dict(ada.rgb)
        assert words_before[1] == MC.rgb_words(pf.RgbEffect(mode="ON", green=255, brightness=100))
        assert words_before[2] == [0, 0, 0, 0]
        writes_before = len([w for w in bus_a.writes if w[1] == "register" and MC.RGB_BASE < w[2] <= MC.RGB_BASE + 20])
        time.sleep(0.3)
        writes_after = len([w for w in bus_a.writes if w[1] == "register" and MC.RGB_BASE < w[2] <= MC.RGB_BASE + 20])
        assert writes_after == writes_before, "LED registers must be written only on a change"
        driver_a._tag_reader = lambda tag: False if tag == "ADA1.DI.1" else None
        assert _wait(lambda: ada.rgb[2] == MC.rgb_words(pf.RgbEffect(mode="BLINK", blue=255, period_ms=500)))
        driver_a._tag_reader = lambda tag: True if tag == "ADA1.DI.1" else None
        assert _wait(lambda: ada.rgb[2] == MC.rgb_words(pf.RgbEffect(mode="ON", red=255)))
        assert ada.rgb[1] == words_before[1]
    finally:
        driver_a.stop()
        driver_b.stop()


def test_a_broken_loop_is_bad_quality_and_never_a_zero(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    driver = ModbusDriver(events_bus, bus_name="B")
    driver.configure(_tcp(bus_b), view["devices"], _settings(), _modules(view))
    karis.set_ai_ma(1, 8.0)
    driver.start()
    try:
        assert _wait(lambda: events.updates.get("K1.AI.1") == (pytest.approx(8.0), "GOOD"))
        karis.open_loop(1)
        assert _wait(lambda: events.updates.get(mb.ai_status_tag("K1", 1)) == (MC.AI_STATUS_OPEN_LOOP, "GOOD"))
        assert _wait(lambda: events.updates.get("K1.AI.1")[1] == "BAD")
        assert events.updates["K1.AI.1"][0] == pytest.approx(8.0), "the last good value stays - never 0"
        karis.set_ai_status(1, MC.AI_STATUS_UNCALIBRATED)
        karis.set_ai_ma(1, 9.0)
        assert _wait(lambda: events.updates.get("K1.AI.1") == (pytest.approx(9.0), "UNCERTAIN"))
        karis.set_ai_status(1, None)
        karis.open_loop(1, False)
        assert _wait(lambda: events.updates.get("K1.AI.1") == (pytest.approx(12.0), "GOOD"))
    finally:
        driver.stop()


def test_link_loss_is_handled_by_the_module_itself_not_the_controller(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    view = _view(project)
    events_bus = EventBus()
    driver = ModbusDriver(events_bus, bus_name="A")
    driver.configure(_tcp(bus_a), view["devices"], _settings(), _modules(view))
    driver.start()
    try:
        assert _wait(lambda: ada.accepted)
        assert driver.write_tag("ADA1.DO.4", True) and driver.write_tag("ADA1.DO.5", True)
        assert _wait(lambda: ada.coil(4) and ada.coil(5))
    finally:
        driver.stop()
    # The controller is gone. After the module's own 400 ms: DO.1 (CLOSE
    # on link loss) ON, DO.4 (HOLD) kept, DO.5 (nothing configured) OFF.
    assert _wait(lambda: ada.link_lost, timeout=3.0)
    assert ada.coil(1) is True and ada.coil(4) is True and ada.coil(5) is False
    assert ada.coil(2) is False and ada.coil(3) is False                 # pulsed outputs: always off
    assert dict(ada.link_loss_applied)[1] == MC.LINK_LOSS_ON and dict(ada.link_loss_applied)[4] == MC.LINK_LOSS_HOLD


# --- the buses ------------------------------------------------------------------------------

def test_one_dead_bus_does_not_stop_the_other_and_a_silent_module_is_asked_less_often(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    # A long link-loss time, so the probe pause is bounded by silent_retry_
    # max_s (1 s here) and not by a third of the link-loss time (review
    # 912dcba, point 14) - this test is about the backoff itself.
    project.cards[0].link_loss_ms = 6000
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    cycles = {"A": [], "B": []}
    events_bus.subscribe("driver_scan_cycle", lambda name, ms: cycles["B" if name.endswith("B") else "A"].append(ms))
    driver_a = ModbusDriver(events_bus, bus_name="A")
    driver_b = ModbusDriver(events_bus, bus_name="B")
    driver_a.configure(_tcp(bus_a), view["devices"], _settings(timeout_s=0.2), _modules(view))
    driver_b.configure(_tcp(bus_b), view["devices"], _settings(timeout_s=0.2), _modules(view))
    driver_a.start()
    driver_b.start()
    try:
        assert _wait(lambda: events.comm_ok.count("ADA1") >= 3 and events.comm_ok.count("K1") >= 3)
        healthy_cycle = sorted(cycles["A"][-10:])[len(cycles["A"][-10:]) // 2]
        assert healthy_cycle < 150, f"a healthy cycle took {healthy_cycle:.0f} ms"

        # Bus A dies (its only module stops answering). Bus B keeps going.
        bus_a.silence(1)
        k1_before = events.comm_ok.count("K1")
        assert _wait(lambda: driver_a.get_comm_stats()["ADA1"].total_errors >= 2, timeout=4.0)
        assert driver_a.is_alive() and driver_b.is_alive()
        assert _wait(lambda: events.comm_ok.count("K1") >= k1_before + 10)
        b_cycles = cycles["B"][-10:]
        assert sorted(b_cycles)[len(b_cycles) // 2] < 150, "bus B slowed down because bus A is dead"

        # The dead module is probed with a backoff: after the first attempts the
        # probes come at most every silent_retry_max_s (1 s here), each costing
        # one timeout - not a timeout every 30 ms cycle.
        errors_a = driver_a.get_comm_stats()["ADA1"].total_errors
        time.sleep(2.2)
        probes = driver_a.get_comm_stats()["ADA1"].total_errors - errors_a
        assert 1 <= probes <= 4, f"{probes} probes of a dead module in 2.2 s - the backoff is not working"
        # ...and the cycles that do not probe it are short again.
        quiet_cycles = [ms for ms in cycles["A"][-20:] if ms < 50]
        assert quiet_cycles, "every cycle of bus A still waits for the dead module"

        # It comes back: noticed by itself, settings checked, polled every cycle again.
        bus_a.silence(1, False)
        ok_before = events.comm_ok.count("ADA1")
        assert _wait(lambda: events.comm_ok.count("ADA1") >= ok_before + 5, timeout=4.0)
        assert driver_a.module_status()[0]["online"] is True
    finally:
        driver_a.stop()
        driver_b.stop()


def test_discovery_finds_the_modules_and_tells_an_old_card_apart_while_polling_goes_on(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    bus_a.units[5] = sim.VirtualUnit(di=8, do=8)       # a first-generation card: answers, has no IDENT
    project = _project()
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    driver = ModbusDriver(events_bus, bus_name="A")
    driver.configure(_tcp(bus_a), view["devices"], _settings(timeout_s=0.1), _modules(view))
    driver.start()
    try:
        assert _wait(lambda: events.comm_ok.count("ADA1") >= 2)
        status = driver.start_discovery(1, 8)
        assert status["running"] is True and status["total"] == 8
        with pytest.raises(RuntimeError):
            driver.start_discovery(1, 8)
        before = events.comm_ok.count("ADA1")
        assert _wait(lambda: driver.discovery_status()["running"] is False, timeout=10.0)
        assert events.comm_ok.count("ADA1") > before, "polling must go on during a discovery"
        found = {f["unit"]: f for f in driver.discovery_status()["found"]}
        assert sorted(found) == [1, 5]
        assert found[1]["model"] == "ADA-16" and found[1]["in_project"] == "ADA1"
        assert found[1]["ident"]["channels"] == {"DI": 16, "DO": 16, "AI": 0, "AO": 0}
        assert found[5]["ident"] is None and found[5]["responds"] is True and found[5]["in_project"] is None
        # Nothing was written to any unit by the sweep.
        assert not [w for w in bus_a.writes if w[0] == 5]
    finally:
        driver.stop()


def test_a_module_of_another_type_under_the_address_is_reported_and_gets_no_settings(two_buses):
    bus_a, bus_b, ada, karis = two_buses
    project = _project()
    project.cards[0].model = "KARIS-8"                 # the project says KARIS-8 at unit 1, the module is an ADA-16
    project.cards[0].channel_kinds = {"AI": 8}
    view = _view(project)
    events_bus = EventBus()
    events = _Events(events_bus)
    driver = ModbusDriver(events_bus, bus_name="A")
    driver.configure(_tcp(bus_a), view["devices"], _settings(), _modules(view))
    driver.start()
    try:
        assert _wait(lambda: any(r["type_mismatch"] for _c, r in events.module_states))
        time.sleep(0.3)
        assert ada.commits == 0 and ada.accepted is False
        assert driver.module_status()[0]["settings_state"] == "TYPE_MISMATCH"
    finally:
        driver.stop()


# --- the whole controller ----------------------------------------------------------------------

def _controller(directory: Path, bus_a_port: int, bus_b_port: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    project = _project()
    project.modules = ["analog_inputs"]
    project.cards[1].bus = "B"
    project.modbus_bus = pf.ModbusBusConfig(transport="TCP", host="127.0.0.1", tcp_port=bus_a_port)
    project.modbus_bus_b = pf.ModbusBusConfig(transport="TCP", host="127.0.0.1", tcp_port=bus_b_port)
    path = directory / "projekt.epw"
    pf.save_project(project, path)
    (directory / "controller.local.json").write_text(json.dumps({
        "format": "EPW_CONTROLLER_SETTINGS", "schema_version": 1,
        "io_driver": {"driver": "MODBUS", "poll_interval_ms": 40, "timeout_s": 0.3, "retries": 0,
                      "silent_retry_max_s": 1.0, "diag_interval_s": 0.5}}), encoding="utf-8")
    return path


def test_the_controller_runs_both_buses_and_a_restart_switches_no_output(tmp_path, two_buses, db):
    from epw_os.core.epw_core import EPWCore
    from epw_os.drivers.modbus_driver import DRIVER_ID, DRIVER_ID_B

    bus_a, bus_b, ada, karis = two_buses
    karis.set_ai_ma(1, 16.0)
    project_path = _controller(tmp_path / "controller", bus_a.port, bus_b.port)

    def start():
        core = EPWCore()
        core.project_manager.project_file = str(project_path)
        core.startup()
        return core

    core = start()
    try:
        assert core.modbus_driver is not None and core.modbus_driver_b is not None
        assert core.driver_manager.get_driver(DRIVER_ID) is core.modbus_driver
        assert core.driver_manager.get_driver(DRIVER_ID_B) is core.modbus_driver_b
        assert core.device_manager.devices["ADA1"]["driver_id"] == DRIVER_ID
        assert core.device_manager.devices["K1"]["driver_id"] == DRIVER_ID_B
        assert [i["id"] for i in core.startup_issues] == []
        read = core.logic_engine._io.read_system_signal
        assert _wait(lambda: read("COMM.ADA1.ONLINE") and read("COMM.K1.ONLINE"))
        assert _wait(lambda: ada.accepted and karis.accepted)
        assert _wait(lambda: core.tag_manager.get_tag("K1.AI.1").value == pytest.approx(16.0))
        assert core.tag_manager.get_tag("K1.AI.1").quality.value == "GOOD"
        assert _wait(lambda: core.tag_manager.get_value("Device.ADA1.SettingsOk") is True)
        assert _wait(lambda: core.tag_manager.get_value("Device.K1.Supply24V") == pytest.approx(24.0))
        assert core.tag_manager.get_value("Device.K1.AI1.Status") == 0
        # The unused KARIS inputs must not make the SafetyKernel call K1 unhealthy (and block commands).
        assert _wait(lambda: core.tag_manager.get_value("Safety.K1.Healthy") is True, timeout=8.0)
        time.sleep(6.5)      # longer than the 5 s tag watchdog
        assert core.tag_manager.get_value("Safety.K1.Healthy") is True and core.tag_manager.get_value("Safety.System.Healthy") is True
        assert core.tag_manager.get_tag("Device.ADA1.ComAReversed").value is False

        # The apparatus command goes to bus A the usual way (CommandManager -> driver).
        assert core.driver_manager.route_command(DRIVER_ID, "ADA1.DO.4", True) is True
        assert _wait(lambda: ada.coil(4) and core.tag_manager.get_value("ADA1.DO.4") is True)
        coil_writes = len([w for w in bus_a.writes if w[1] == "coil"])

        # Bus B goes dead: K1 offline, COMM.BUS_FAULT (one bus in fault is a fault), ADA1 untouched.
        bus_b.silence(2)
        assert _wait(lambda: read("COMM.K1.ONLINE") is False, timeout=12.0)
        assert read("COMM.ADA1.ONLINE") is True and read("COMM.BUS_FAULT") is True and read("COMM.ETHERNET_FAULT") is True
        assert core.tag_manager.get_tag("K1.AI.1").value == pytest.approx(16.0)   # the last value, not 0
        bus_b.silence(2, False)
        assert _wait(lambda: read("COMM.K1.ONLINE") is True and read("COMM.BUS_FAULT") is False)

        # Discovery through the core's drivers (what the API calls).
        status = core.modbus_driver_b.start_discovery(1, 3)
        assert status["bus"] == "B"
        assert _wait(lambda: core.modbus_driver_b.discovery_status()["running"] is False, timeout=8.0)
        assert [f["model"] for f in core.modbus_driver_b.discovery_status()["found"]] == ["KARIS-8"]
    finally:
        core.shutdown()

    # The module is still holding DO.4 ON (the controller said so before it
    # went away; within the module's link-loss time). A controller restart
    # must write no output image: the coil stays exactly as it was.
    assert ada.coil(4) is True
    writes_before = len(bus_a.writes)
    core = start()
    try:
        assert _wait(lambda: core.tag_manager.get_value("COMM.ADA1.ONLINE") is not None or
                     core.logic_engine._io.read_system_signal("COMM.ADA1.ONLINE"))
        assert _wait(lambda: core.logic_engine._io.read_system_signal("COMM.ADA1.ONLINE"))
        time.sleep(0.5)
        assert ada.coil(4) is True
        assert not [w for w in bus_a.writes[writes_before:] if w[1] == "coil"], "a restart switched an output"
        # The settings were already right: no second commit either.
        assert ada.commits == 1
        assert _wait(lambda: core.tag_manager.get_value("ADA1.DO.4") is True)   # read back from the module
    finally:
        core.shutdown()


def test_a_card_on_bus_b_without_a_bus_b_is_reported_not_guessed(tmp_path, two_buses, db):
    from epw_os.core.epw_core import EPWCore

    bus_a, bus_b, ada, karis = two_buses
    project_path = _controller(tmp_path / "controller", bus_a.port, bus_b.port)
    project = pf.load_project(project_path)
    project.modbus_bus_b = pf.ModbusBusConfig()         # bus B not configured, K1 still says "B"
    pf.save_project(project, project_path)
    core = EPWCore()
    core.project_manager.project_file = str(project_path)
    core.startup()
    try:
        assert core.modbus_driver_b is None
        assert "MODBUS_BUS_B_MISSING.K1" in [i["id"] for i in core.startup_issues]
        assert core.modbus_driver.polled_card_ids() == ["ADA1"]
        assert core.device_manager.devices["K1"]["driver_id"] == "SIM_DRIVER"
    finally:
        core.shutdown()


def test_the_api_exposes_the_modules_and_runs_a_discovery_for_an_engineer(tmp_path, two_buses, db):
    from fastapi.testclient import TestClient

    from epw_os.backend.api import app
    from epw_os.core.epw_core import EPWCore

    bus_a, bus_b, ada, karis = two_buses
    project_path = _controller(tmp_path / "controller", bus_a.port, bus_b.port)
    core = EPWCore()
    core.project_manager.project_file = str(project_path)
    core.startup()
    app.state.core = core
    client = TestClient(app)
    # The real tokens live hashed in a gitignored file; plant a known
    # Engineer token for this test the way the auth module stores them.
    core.api_auth._token_hashes["Engineer"] = core.api_auth._hash_token("etap-2-engineer")
    headers = {"Authorization": "Bearer etap-2-engineer"}
    try:
        assert _wait(lambda: all(m["settings_state"] == "OK"
                                 for d in core.modbus_drivers for m in d.module_status()))
        body = client.get("/api/v1/modules", headers=headers).json()
        assert [b["bus"] for b in body["buses"]] == ["A", "B"]
        modules = {m["id"]: m for m in body["modules"]}
        assert modules["ADA1"]["bus"] == "A" and modules["K1"]["bus"] == "B"
        assert modules["ADA1"]["ident"]["model"] == "ADA-16" and modules["K1"]["settings_state"] == "OK"
        # Etap D: the front picture Studio draws from - image words, LED image, traffic.
        front = modules["ADA1"]["front"]
        assert front["online"] is True and str(MC.IMAGE_DI) in {str(k) for k in front["image"]}
        assert front["leds"] is not None and set(front["traffic"]) == {"tx", "rx"}

        assert client.post("/api/v1/modules/discover", json={"bus": "A", "first": 1, "last": 2}).status_code == 401
        assert client.post("/api/v1/modules/discover", json={"bus": "C"}, headers=headers).status_code == 404
        started = client.post("/api/v1/modules/discover", json={"bus": "A", "first": 1, "last": 2}, headers=headers)
        assert started.status_code == 200 and started.json()["running"] is True
        assert _wait(lambda: client.get("/api/v1/modules/discover", params={"bus": "A"}, headers=headers).json()["running"] is False,
                     timeout=8.0)
        result = client.get("/api/v1/modules/discover", headers=headers).json()
        assert [f["model"] for f in result["A"]["found"]] == ["ADA-16"]
        assert result["B"]["running"] is False and result["B"]["found"] == []
    finally:
        core.shutdown()
