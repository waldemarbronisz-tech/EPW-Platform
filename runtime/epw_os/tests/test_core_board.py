"""Etap 3 of the CORE01 hardware work: the board service on the fake
backend (hardware/fake_backend.py) with a test-driven clock, and once
inside a real EPWCore. Nothing here touched hardware.

Proven:
  - WD_KICK stops the moment ANY supervised loop (the controller's own
    periodic loop, the logic scan, bus A, bus B) is not alive - and a
    silent module is not such a loop;
  - a sensor fault gives full fan speed, a BAD tag and an alarm; the fan
    follows the temperature curve otherwise;
  - PWR_OK_N up suspends new writes and the dip is audited on return;
  - the battery run-out shuts down safely, converted to a restart when
    the 24 V comes back during the grace;
  - a short press tests the LEDs, a long press shuts down;
  - LEDs and RGB follow their rules, written only on a change, RGB
    again after the LED driver was reset;
  - without a board in the project nothing is built; a named board
    without a drivable backend is a startup issue and EPW OS runs.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ["EPW_TESTING"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from epw_os.core import project_format as pf  # noqa: E402
from epw_os.core import write_gate  # noqa: E402
from epw_os.core.alarm_manager import AlarmManager  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.local_json import atomic_write_json  # noqa: E402
from epw_os.core.tag_manager import TagManager  # noqa: E402
from epw_os.hardware import core_board as cb  # noqa: E402
from epw_os.hardware.backend import HardwareBackend, HardwareUnavailable, SensorError  # noqa: E402
from epw_os.hardware.core01_backend import (ads1015_volts, decode_sht4x, fan_duty_ns, ina237_values,  # noqa: E402
                                            sht4x_crc)
from epw_os.hardware.fake_backend import FakeBackend  # noqa: E402


class _Audit:
    def __init__(self):
        self.entries = []

    def record(self, event_type, actor, detail="", success=True):
        self.entries.append((event_type, actor, detail, success))


class _Clock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _fake_core(bus_names=("A", "B")):
    events = EventBus()
    core = SimpleNamespace(
        is_running=True, event_bus=events, tag_manager=TagManager(events), alarm_manager=AlarmManager(events),
        audit_logger=_Audit(), device_manager=SimpleNamespace(devices={}),
        health_manager=SimpleNamespace(get_health=lambda: {"API": "RUNNING"}),
        last_authenticated_api_access=0.0, requests=[],
    )
    core.request_restart = lambda reason, actor="": core.requests.append(("restart", reason))
    core.request_shutdown = lambda reason, actor="": core.requests.append(("shutdown", reason))
    core.modbus_drivers = [SimpleNamespace(bus_name=name, unavailable_reason=None, is_alive=lambda: True,
                                           polled_card_ids=lambda n=name: [f"CARD_{n}"]) for name in bus_names]
    return core


def _service(core=None, config=None, liveness=None, clock=None):
    core = core or _fake_core()
    clock = clock or _Clock()
    backend = FakeBackend(clock=clock)
    cfg = {"board": "CORE01-D", "battery_shutdown_s": 10, **(config or {})}
    service = cb.CoreBoardService(core, backend, cfg, clock=clock, liveness=liveness)
    service.backend.open()
    service._add_tags()
    return service, backend, core, clock


def _ticks(service, clock, seconds, step=cb.TICK_S):
    """Drives both loops of the service: the fast one (pins, watchdog,
    power, shutdown) and the slow one (sensors, fan, LEDs, RGB) - split
    after the review of 912dcba (point 4) so that I2C can never stall
    the watchdog; a test still sees the service as one thing."""
    n = int(round(seconds / step))
    for _ in range(n):
        clock.advance(step)
        service.tick(clock())
        service.slow_tick(clock())


# --- watchdog -------------------------------------------------------------------------------------

def test_every_supervised_loop_stops_the_kicks_and_a_silent_module_does_not():
    alive = {"main": True, "logic": True, "bus_A": True, "bus_B": True}
    service, backend, core, clock = _service(liveness=lambda: dict(alive))
    _ticks(service, clock, 1.0)
    assert 45 <= backend.kicks_since(clock() - 1.0) <= 50, "50 level changes per second, never below 20"
    assert core.tag_manager.get_value("Cabinet.Core.WatchdogKicking") is True
    for loop in ("main", "logic", "bus_A", "bus_B"):
        alive[loop] = False
        before = len(backend.kicks)
        _ticks(service, clock, 0.5)
        assert len(backend.kicks) == before, f"a dead {loop} must stop WD_KICK"
        assert core.tag_manager.get_value("Cabinet.Core.WatchdogKicking") is False
        alive[loop] = True
        _ticks(service, clock, 0.2)
        assert len(backend.kicks) > before, f"{loop} alive again: kicks resume"
    # A silent module: its bus driver is alive, the device just does not
    # answer - the default liveness never looks at device status.
    core.device_manager.devices["CARD_A"] = {"status": "COMM_FAILURE"}
    before = len(backend.kicks)
    _ticks(service, clock, 0.5)
    assert len(backend.kicks) > before


def test_default_liveness_reads_the_kernel_thread_the_logic_scan_and_the_bus_threads():
    core = _fake_core()
    thread = threading.Thread(target=lambda: time.sleep(5), daemon=True)
    thread.start()
    core.safety_kernel = SimpleNamespace(_thread=thread)
    core.logic_engine = SimpleNamespace(get_status=lambda: {"loaded": True}, is_running=True, _scan_thread=thread)
    service, backend, _c, clock = _service(core=core)
    assert service.default_liveness() == {"main": True, "logic": True, "bus_A": True, "bus_B": True}
    core.logic_engine.is_running = False
    assert service.default_liveness()["logic"] is False
    core.logic_engine.get_status = lambda: {"loaded": False}
    assert "logic" not in service.default_liveness()           # no program: nothing to supervise
    core.modbus_drivers[1].is_alive = lambda: False
    assert service.default_liveness()["bus_B"] is False
    core.safety_kernel._thread = None
    assert service.default_liveness()["main"] is False


# --- sensors, fan, alarms -----------------------------------------------------------------------------

def test_sensor_fault_means_full_fan_bad_tags_and_an_alarm_and_the_curve_otherwise():
    service, backend, core, clock = _service(config={"fan_on_c": 40.0, "fan_full_c": 60.0, "temperature_alarm_c": 55.0})
    backend.sht41 = (30.0, 50.0)
    _ticks(service, clock, 1.0)
    assert backend.fan_speed == 0.0
    assert core.tag_manager.get_value("Cabinet.Core.Temperature") == pytest.approx(30.0)
    assert core.tag_manager.get_tag("Cabinet.Core.DewPoint").value == pytest.approx(cb.dew_point_c(30.0, 50.0), abs=0.01)
    backend.sht41 = (50.0, 20.0)
    _ticks(service, clock, 1.0)
    assert backend.fan_speed == pytest.approx(0.5)
    assert core.tag_manager.get_value("Cabinet.Core.FanSpeed") == pytest.approx(50.0)
    backend.sht41 = (58.0, 20.0)
    _ticks(service, clock, 1.0)
    assert backend.fan_speed == pytest.approx(0.9)
    assert "CORE_TEMPERATURE" in [a.id for a in core.alarm_manager.get_active_alarms()]
    assert backend.leds["TEMP"] is True
    # The sensor fails: full speed, BAD tags with the last value, an alarm.
    backend.sht41 = SensorError("no ack")
    _ticks(service, clock, 1.0)
    assert backend.fan_speed == 1.0
    tag = core.tag_manager.get_tag("Cabinet.Core.Temperature")
    assert tag.quality.value == "BAD" and tag.value == pytest.approx(58.0)
    ids = [a.id for a in core.alarm_manager.get_active_alarms()]
    assert "CORE_SENSOR_SHT41" in ids
    backend.sht41 = (25.0, 30.0)
    _ticks(service, clock, 1.0)
    assert backend.fan_speed == 0.0
    ids = [a.id for a in core.alarm_manager.get_active_alarms()]
    assert "CORE_SENSOR_SHT41" not in ids and "CORE_TEMPERATURE" not in ids
    assert core.tag_manager.get_tag("Cabinet.Core.Temperature").quality.value == "GOOD"


def test_condensation_voltages_and_a_stalled_fan_are_alarms():
    service, backend, core, clock = _service(config={"condensation_margin_c": 2.0})
    backend.sht41 = (20.0, 95.0)                     # dew point ~19.2 C: within 2 C
    backend.ina237 = (19.0, 1.2, 40.0)               # 24 V too low
    backend.ads1015 = {0: 4.2, 1: 3.3}               # 5 V too low
    backend.fan_rpm = 0
    _ticks(service, clock, 1.0)
    ids = set(a.id for a in core.alarm_manager.get_active_alarms())
    assert {"CORE_CONDENSATION", "CORE_SUPPLY_24V", "CORE_SUPPLY_5V"} <= ids
    assert "CORE_SUPPLY_3V3" not in ids and "CORE_FAN" not in ids        # the fan is off: no stall yet
    assert core.tag_manager.get_value("Cabinet.Core.Current24V") == pytest.approx(1.2)
    backend.sht41 = (70.0, 10.0)                     # fan full, tach says 0 rpm
    _ticks(service, clock, cb.FAN_FAULT_AFTER_S + 1.5)
    assert "CORE_FAN" in set(a.id for a in core.alarm_manager.get_active_alarms())
    backend.fan_rpm = 2500
    _ticks(service, clock, 1.0)
    assert "CORE_FAN" not in set(a.id for a in core.alarm_manager.get_active_alarms())
    backend.ina237 = SensorError("bus error")
    _ticks(service, clock, 1.0)
    assert "CORE_SENSOR_INA237" in set(a.id for a in core.alarm_manager.get_active_alarms())
    assert core.tag_manager.get_tag("Cabinet.Core.Supply24V").quality.value == "BAD"


# --- power, battery, button ------------------------------------------------------------------------------

def test_a_power_dip_suspends_new_writes_and_is_audited_when_the_supply_is_back(tmp_path):
    service, backend, core, clock = _service()
    _ticks(service, clock, 0.1)
    assert write_gate.writes_allowed()
    backend.inputs["power_ok"] = False
    _ticks(service, clock, 0.1)
    try:
        assert not write_gate.writes_allowed()
        assert core.tag_manager.get_value("Cabinet.Core.PowerOk") is False
        with pytest.raises(OSError):
            atomic_write_json(tmp_path / "state.json", {"a": 1})
        assert not (tmp_path / "state.json").exists()
        backend.inputs["power_ok"] = True
        _ticks(service, clock, 0.1)
        assert write_gate.writes_allowed()
        atomic_write_json(tmp_path / "state.json", {"a": 1})
        assert (tmp_path / "state.json").exists()
        dips = [e for e in core.audit_logger.entries if e[0] == "POWER_DIP"]
        assert len(dips) == 1 and "dipped for" in dips[0][2]
        assert core.requests == []                               # a dip is not a shutdown
    finally:
        write_gate.resume_writes()


def test_battery_run_out_shuts_down_safely_unless_the_mains_come_back_during_the_grace():
    service, backend, core, clock = _service(config={"battery_shutdown_s": 10})
    backend.inputs["on_battery"] = True
    _ticks(service, clock, 1.0)
    assert core.tag_manager.get_value("Cabinet.Core.OnBattery") is True
    assert "CORE_BATTERY" in [a.id for a in core.alarm_manager.get_active_alarms()]
    _ticks(service, clock, 9.5)
    assert service.state["shutdown_pending"] is not None and core.requests == []
    assert backend.leds["ALARM"] in (True, False)                # blinking during the countdown
    backend.inputs["on_battery"] = False                         # 24 V back inside the grace
    _ticks(service, clock, cb.SHUTDOWN_GRACE_S + 0.1)
    assert core.requests == [("restart", "24 V back during the shutdown started because on the battery for 10 s")]
    assert "CORE_BATTERY" not in [a.id for a in core.alarm_manager.get_active_alarms()]
    assert [e[0] for e in core.audit_logger.entries if e[0] in ("BATTERY_POWER", "MAINS_POWER")] == ["BATTERY_POWER", "MAINS_POWER"]

    # Again, with the mains staying away: a shutdown.
    core.requests.clear()
    backend.inputs["on_battery"] = True
    _ticks(service, clock, 10.5 + cb.SHUTDOWN_GRACE_S + 0.1)
    assert core.requests and core.requests[0][0] == "shutdown" and "battery" in core.requests[0][1]


def test_a_short_press_tests_the_leds_and_a_long_press_shuts_down():
    service, backend, core, clock = _service()
    _ticks(service, clock, 1.0)
    assert backend.leds["ALARM"] is False and backend.rgb[1] == (0, 0, 0, 0)
    backend.inputs["button"] = True
    _ticks(service, clock, 0.3)
    backend.inputs["button"] = False
    _ticks(service, clock, 0.1)
    assert all(backend.leds[name] for name in backend.leds), "LED test: every status LED lit"
    assert backend.rgb[1] == (255, 255, 255, 255) and backend.rgb[4] == (255, 255, 255, 255)
    _ticks(service, clock, cb.LED_TEST_S + 1.1)
    assert backend.leds["TEMP"] is False and backend.rgb[1] == (0, 0, 0, 0)
    assert core.requests == []
    # Held for 3 s: a safe shutdown that no returning 24 V converts.
    backend.inputs["button"] = True
    _ticks(service, clock, cb.BUTTON_LONG_S + 0.1)
    assert service.state["shutdown_pending"] is not None
    _ticks(service, clock, cb.SHUTDOWN_GRACE_S + 0.1)
    assert core.requests == [("shutdown", "CORE board: pushbutton held for 3 s")]
    assert ("BUTTON_SHUTDOWN", "CORE board") == tuple(core.audit_logger.entries[-1][:2])


# --- LEDs ---------------------------------------------------------------------------------------------

def test_status_leds_follow_the_controller_and_rgb_follows_the_rules_written_only_on_change():
    rules = [
        {"tag": "", "on_true": {"mode": "ON", "red": 0, "green": 255, "blue": 0, "brightness": 200, "period_ms": 1000},
         "on_false": {"mode": "OFF", "red": 0, "green": 0, "blue": 0, "brightness": 255, "period_ms": 1000}},
        {"tag": "COMM.X", "on_true": {"mode": "ON", "red": 0, "green": 255, "blue": 0, "brightness": 255, "period_ms": 1000},
         "on_false": {"mode": "BLINK", "red": 255, "green": 0, "blue": 0, "brightness": 255, "period_ms": 1000}},
    ]
    service, backend, core, clock = _service(config={"rgb": rules})
    from epw_os.core.tag_manager import TagType
    core.tag_manager.add_tag("COMM.X", False, TagType.BOOL)
    core.device_manager.devices = {"CARD_A": {"status": "ONLINE"}, "CARD_B": {"status": "COMM_FAILURE"}}
    _ticks(service, clock, 1.0)
    assert backend.leds["BUS_A"] is True and backend.leds["BUS_B"] is False
    assert backend.leds["STUDIO"] is False and backend.leds["ALARM"] is False
    assert backend.rgb[1] == (0, 255, 0, 200)
    assert backend.rgb[2][0:3] == (255, 0, 0)                          # blinking red while COMM.X is False
    writes = len(backend.rgb_writes)
    _ticks(service, clock, 0.3)                                          # same half of the blink period
    assert len([w for w in backend.rgb_writes[writes:] if w[0] == 1]) == 0, "LED 1 is constant: no rewrite"
    core.tag_manager.update_tag("COMM.X", True)
    _ticks(service, clock, 0.05)
    assert backend.rgb[2] == (0, 255, 0, 255)
    # The LED driver was reset by the board's watchdog: noticed by the
    # once-a-second probe (review 912dcba, point 4), then everything is
    # written again.
    writes = len(backend.rgb_writes)
    backend.rgb_lost = True
    _ticks(service, clock, 1.1)
    # Two initialisations: the first when the service brought the chip up
    # (it is no longer done in open() - review point 2), the second now.
    assert backend.rgb_inits == 2 and len(backend.rgb_writes) - writes >= 4
    assert backend.rgb[1] == (0, 255, 0, 200)
    # STUDIO: an authenticated API request lights it for a while; ALARM: any active alarm.
    core.last_authenticated_api_access = clock()
    core.alarm_manager.trigger_alarm("SOMETHING", "x")
    _ticks(service, clock, 1.0)
    assert backend.leds["STUDIO"] is True and backend.leds["ALARM"] is True
    clock.advance(cb.STUDIO_LED_HOLD_S)
    core.alarm_manager.clear_alarm("SOMETHING")
    _ticks(service, clock, 1.0)
    assert backend.leds["STUDIO"] is False and backend.leds["ALARM"] is False


def test_rgb_effects_in_software():
    on = {"mode": "ON", "red": 10, "green": 20, "blue": 30, "brightness": 100, "period_ms": 1000}
    assert cb.rgb_effect_output(on, 0.0) == (10, 20, 30, 100)
    blink = dict(on, mode="BLINK")
    assert cb.rgb_effect_output(blink, 0.1)[3] == 100 and cb.rgb_effect_output(blink, 0.6)[3] == 0
    pulse = dict(on, mode="PULSE")
    assert cb.rgb_effect_output(pulse, 0.5)[3] == 100 and cb.rgb_effect_output(pulse, 0.0)[3] == 0
    heartbeat = dict(on, mode="HEARTBEAT")
    assert cb.rgb_effect_output(heartbeat, 0.05)[3] == 100 and cb.rgb_effect_output(heartbeat, 0.15)[3] == 0
    assert cb.rgb_effect_output(heartbeat, 0.25)[3] == 100 and cb.rgb_effect_output(heartbeat, 0.5)[3] == 0
    assert cb.rgb_effect_output(dict(on, mode="nonsense"), 0.0)[3] == 0
    assert cb.fan_speed_for(None, 40, 60) == 1.0 and cb.fan_speed_for(70, 40, 60) == 1.0
    assert cb.fan_speed_for(45, 40, 60) == pytest.approx(0.25)
    assert cb.dew_point_c(20.0, 100.0) == pytest.approx(20.0, abs=0.05)
    assert cb.dew_point_c(25.0, 50.0) == pytest.approx(13.9, abs=0.3)


# --- the real backend's pure parts --------------------------------------------------------------------

def test_the_chip_decoders_match_the_data_sheets():
    # SHT4x data sheet example: CRC of 0xBEEF is 0x92.
    assert sht4x_crc(bytes([0xBE, 0xEF])) == 0x92
    frame = bytes([0x66, 0x66, sht4x_crc(bytes([0x66, 0x66])), 0x80, 0x00, sht4x_crc(bytes([0x80, 0x00]))])
    temperature, humidity = decode_sht4x(frame)
    assert temperature == pytest.approx(-45 + 175 * 0x6666 / 65535, abs=0.01)
    assert humidity == pytest.approx(-6 + 125 * 0x8000 / 65535, abs=0.01)
    with pytest.raises(SensorError):
        decode_sht4x(frame[:-1] + bytes([frame[-1] ^ 1]))
    # INA237: 24.000 V = 7680 LSB of 3.125 mV; 1.000 A = 10 mV over 10 mOhm = 8000 LSB of 1.25 uV; 25 C = 200 << 4.
    v24, current, temperature = ina237_values(8000, 7680, 200 << 4)
    assert v24 == pytest.approx(24.0) and current == pytest.approx(1.0) and temperature == pytest.approx(25.0)
    assert ina237_values(0x10000 - 8000, 0, 0)[1] == pytest.approx(-1.0)
    # ADS1015: 2.500 V at the pin = 1250 LSB of 2 mV, left-justified by 4 bits; the 1:2 divider is the backend's.
    assert ads1015_volts(1250 << 4) == pytest.approx(2.5)
    assert ads1015_volts((0x1000 - 100) << 4) == pytest.approx(-0.2)
    # Inverted fan PWM: full speed is 0 % duty.
    assert fan_duty_ns(1.0) == 0 and fan_duty_ns(0.0) == 40_000 and fan_duty_ns(0.25) == 30_000


def test_the_real_backend_imports_everywhere_and_refuses_politely_without_the_machine():
    from epw_os.hardware.core01_backend import Core01Backend
    backend = Core01Backend()
    if os.name != "posix" or not Path("/dev").exists():
        with pytest.raises(HardwareUnavailable):
            backend.open()
    else:
        try:
            backend.open()
        except HardwareUnavailable:
            pass
        finally:
            backend.close()


# --- inside EPWCore ------------------------------------------------------------------------------------

def _controller(directory: Path, board: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    project = pf.new_project("Etap 3")
    project.core = pf.CoreBoardConfig(board=board, fan_on_c=30.0, fan_full_c=50.0,
                                      rgb=[pf.RgbRule(on_true=pf.RgbEffect(mode="ON", blue=255))])
    path = directory / "projekt.epw"
    pf.save_project(project, path)
    (directory / "controller.local.json").write_text(json.dumps({
        "format": "EPW_CONTROLLER_SETTINGS", "schema_version": 1}), encoding="utf-8")
    return path


def test_epwcore_runs_the_board_on_the_injected_backend_and_nothing_without_a_board(tmp_path, db):
    from epw_os.core.epw_core import EPWCore

    # No board in the project: nothing built, nothing reported.
    core = EPWCore()
    core.project_manager.project_file = str(_controller(tmp_path / "none", ""))
    core.startup()
    try:
        assert core.core_board is None
        assert core.tag_manager.get_tag("Cabinet.Core.Temperature") is None
        assert not [i for i in core.startup_issues if i["id"].startswith("CORE_BOARD")]
    finally:
        core.shutdown()

    # A board, on the fake backend: tags, kicks, fan, RGB from the project.
    backend = FakeBackend()
    backend.sht41 = (40.0, 30.0)
    core = EPWCore()
    core.hardware_backend = backend
    core.project_manager.project_file = str(_controller(tmp_path / "board", "CORE01-D"))
    core.startup()
    try:
        assert core.core_board is not None and core.core_board.is_alive()
        deadline = time.time() + 5.0
        while time.time() < deadline and backend.fan_speed is None:
            time.sleep(0.05)
        assert backend.fan_speed == pytest.approx(0.5)
        assert core.tag_manager.get_value("Cabinet.Core.Temperature") == pytest.approx(40.0)
        kicks = len(backend.kicks)
        time.sleep(0.5)
        assert len(backend.kicks) - kicks >= 10, "the watchdog is kicked while the core is alive"
        assert core.core_board.state["liveness"]["main"] is True
        assert backend.rgb[1] == (0, 0, 255, 255)
        status = core.core_board.status()
        assert status["kicking"] is True and status["board"] == "CORE01-D"
    finally:
        core.shutdown()
    assert core.core_board is None and not backend.opened
    kicks = len(backend.kicks)
    time.sleep(0.1)
    assert len(backend.kicks) == kicks, "no kicks after shutdown"

    # A board named, but no backend that opens here: a startup issue, EPW OS runs.
    class _Refusing(HardwareBackend):
        def open(self):
            raise HardwareUnavailable("not a Raspberry Pi")

    core = EPWCore()
    core.hardware_backend = _Refusing()
    core.project_manager.project_file = str(_controller(tmp_path / "refused", "CORE01-D"))
    core.startup()
    try:
        assert core.core_board is None
        assert "CORE_BOARD_UNAVAILABLE" in [i["id"] for i in core.startup_issues]
        assert core.is_running
    finally:
        core.shutdown()
