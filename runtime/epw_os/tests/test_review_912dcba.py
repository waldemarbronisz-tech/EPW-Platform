"""Review of 912dcba (owner, 2026-12), the runtime points - each test was
written before its fix and failed then:

   1  the watchdog sees a HUNG loop (a blocked thread is still "alive"):
      every supervised loop stamps the end of its cycle, the service
      judges the stamp's age against that loop's longest legitimate
      cycle; the process loop (Qt / headless) is supervised too;
   2  the service starts and kicks while the LED driver (powered by the
      watchdog's own CORE_OK) is still dead; open() never touches it;
   3  a dead LED driver never blocks the safe shutdown - every part of a
      tick fails on its own;
   4  I2C work runs in its own thread: a blocking sensor read does not
      stop the kicks; the LED driver is probed at most once a second;
   5  PWR_OK_N is an edge event that suspends writes at once;
   6  the fan runs at full speed after the service stops / the backend closes;
   7  the PWM chip is chosen by its device, not by order;
   8  the NET LED looks at the interfaces, not at the hostname;
   9  one transient Modbus exception does not make a module "legacy" for
      ever; a legacy verdict is rechecked;
  10  a CORE RGB rule with an unknown tag value lights nothing;
  14  a silent module's probe pause stays under a third of its link-loss
      time, 2 s at most;
  15  discovery sweeps 1..127;
  16  a connect.local.json / energy.local.json hiding the project's own
      section is reported.
"""
import importlib.util
import inspect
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
from epw_os.core.tag_manager import TagManager, TagQuality, TagType  # noqa: E402
from epw_os.drivers import modbus_driver as mb  # noqa: E402
from epw_os.drivers.modbus_driver import MC, ModbusDriver  # noqa: E402
from epw_os.hardware import core_board as cb  # noqa: E402
from epw_os.hardware.backend import HardwareBackend, SensorError  # noqa: E402
from epw_os.hardware.fake_backend import FakeBackend  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_review_tests", _TOOLS / f"{name}.py")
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


def _fake_core(drivers=()):
    events = EventBus()
    core = SimpleNamespace(
        is_running=True, event_bus=events, tag_manager=TagManager(events), alarm_manager=AlarmManager(events),
        audit_logger=_Audit(), device_manager=SimpleNamespace(devices={}),
        health_manager=SimpleNamespace(get_health=lambda: {"API": "RUNNING"}),
        last_authenticated_api_access=0.0, requests=[], modbus_drivers=list(drivers),
    )
    core.request_restart = lambda reason, actor="": core.requests.append(("restart", reason))
    core.request_shutdown = lambda reason, actor="": core.requests.append(("shutdown", reason))
    return core


def _ticks(service, clock, seconds, step=cb.TICK_S, slow=True):
    for _ in range(int(round(seconds / step))):
        clock.advance(step)
        service.tick(clock())
        if slow:
            service.slow_tick(clock())


def _tcp(bus):
    return {"transport": "TCP", "host": "127.0.0.1", "tcp_port": bus.port}


def _settings(**extra):
    return {"poll_interval_ms": 30, "timeout_s": 0.1, "retries": 0, "silent_retry_max_s": 2.0,
            "diag_interval_s": 0.5, **extra}


def _ada_view(link_loss_ms=400):
    project = pf.new_project("Review")
    project.cards = [pf.Card("ADA1", "ADA-16", channel_kinds={"DI": 16, "DO": 16}, modbus_unit_id=1,
                             link_loss_ms=link_loss_ms)]
    project.points = [pf.Point(address=f"ADA1.DI.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"ADA1.DO.{n}") for n in range(1, 17)]
    from epw_os.core.project_epw import build_project_view
    view = build_project_view(project)
    return view, {"settings": view["module_settings"], "rgb": view["module_rgb"]}


# --- 1: hung loops ------------------------------------------------------------------------------------

def test_p1_a_hung_bus_poll_thread_stops_the_kicks_although_the_thread_is_alive():
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    dispatcher = emu.EmulationDispatcher(bus)
    dispatcher.attach(emu.Ada16Emulator(bus, 1))
    events = EventBus()
    driver = ModbusDriver(events, bus_name="A")
    view, modules = _ada_view()
    driver.configure(_tcp(bus), view["devices"], _settings(), modules)
    driver.start()
    core = _fake_core(drivers=[driver])
    backend = FakeBackend()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"})
    service.backend.open()
    try:
        assert _wait(lambda: driver.is_responsive())
        assert driver.max_cycle_s() < 2.0, f"one module, 100 ms timeout: the bound is {driver.max_cycle_s():.2f} s"
        for _ in range(10):
            service.tick(time.monotonic())
        assert service.state["kicking"] is True and service.state["liveness"]["bus_A"] is True

        # The polling thread HANGS inside poll_card (a stuck transport, a
        # deadlock) - it is still a living thread.
        release = threading.Event()
        original = driver.poll_card

        def hung(card, client=None):
            release.wait(6.0)
            return original(card, client)

        driver.poll_card = hung
        assert _wait(lambda: not driver.is_responsive(), timeout=4.0), "the hung loop was still judged alive"
        assert driver.is_alive(), "the thread IS alive - that is exactly why is_alive() was not enough"
        kicks = len(backend.kicks)
        for _ in range(10):
            service.tick(time.monotonic())
        assert len(backend.kicks) == kicks, "WD_KICK kept kicking with a hung bus thread"
        assert service.state["liveness"]["bus_A"] is False
        release.set()
        driver.poll_card = original
        assert _wait(lambda: driver.is_responsive(), timeout=8.0)
        for _ in range(3):
            service.tick(time.monotonic())
        assert len(backend.kicks) > kicks
    finally:
        driver.stop()
        bus.close()


def test_p1_a_silent_module_does_not_lower_the_bus_loops_liveness():
    """The bound is computed from the worst legitimate cycle - with every
    card timing out - so a silent module alone never fails the check."""
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    events = EventBus()
    driver = ModbusDriver(events, bus_name="A")
    view, modules = _ada_view()
    driver.configure(_tcp(bus), view["devices"], _settings(timeout_s=0.3, retries=1), modules)
    bus.silence(1)
    driver.start()
    try:
        time.sleep(2.5)
        assert driver.is_responsive(), "a silent module is an alarm, not a hung loop"
        assert driver.get_comm_stats()["ADA1"].total_errors >= 1
    finally:
        driver.stop()
        bus.close()


def test_p1_a_hung_kernel_loop_a_hung_logic_scan_and_a_silent_process_loop_stop_the_kicks(monkeypatch):
    from epw_os.core.device_manager import DeviceManager
    from epw_os.core.safety_kernel import SafetyKernel

    core = _fake_core()
    devices = DeviceManager(core.event_bus)
    devices.register_device("DEV1", "SIM_DRIVER", timeout=5.0)      # the kernel publishes its tags per device
    core.device_manager = devices
    kernel = SafetyKernel(core.tag_manager, device_manager=devices, alarm_manager=core.alarm_manager,
                          poll_interval=0.05)
    kernel.start()
    core.safety_kernel = kernel
    backend = FakeBackend()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"})
    service.backend.open()
    try:
        # The kernel has done at least one cycle (TagManager stamped its call).
        assert _wait(lambda: core.tag_manager.safety_kernel_cycle_at is not None, timeout=3.0)
        assert service.default_liveness().get("main") is True
        # The kernel's thread hangs inside its own check: alive, but not working.
        release = threading.Event()
        monkeypatch.setattr(kernel, "check_system_health", lambda: release.wait(6.0))
        assert _wait(lambda: service.default_liveness().get("main") is False, timeout=4.0), \
            "a hung SafetyKernel loop was still judged alive"
        assert kernel._thread.is_alive()
        release.set()
    finally:
        kernel.stop()

    # The logic scan: a loaded program whose last scan is old.
    core.logic_engine = SimpleNamespace(get_status=lambda: {"loaded": True, "cycle_time_ms": 100}, is_running=True,
                                        _scan_thread=threading.current_thread(), last_scan_at=time.monotonic())
    assert service.default_liveness()["logic"] is True
    core.logic_engine.last_scan_at = time.monotonic() - 10.0
    assert service.default_liveness()["logic"] is False, "a stale logic scan stamp must fail the check"

    # The process loop (Qt / headless), once main.py registers it.
    core.process_heartbeat_max_age_s = 1.0
    core.process_heartbeat_at = time.monotonic()
    assert service.default_liveness()["process"] is True
    core.process_heartbeat_at = time.monotonic() - 5.0
    assert service.default_liveness()["process"] is False


def test_p1_epwcore_supervises_its_process_loop_through_heartbeat(tmp_path, db):
    from epw_os.core.epw_core import EPWCore

    project = pf.new_project("hb")
    project.core = pf.CoreBoardConfig(board="CORE01-D")
    directory = tmp_path / "c"
    directory.mkdir()
    pf.save_project(project, directory / "projekt.epw")
    (directory / "controller.local.json").write_text(json.dumps({"format": "EPW_CONTROLLER_SETTINGS", "schema_version": 1}))
    backend = FakeBackend()
    core = EPWCore()
    core.hardware_backend = backend
    core.project_manager.project_file = str(directory / "projekt.epw")
    core.startup()
    try:
        assert _wait(lambda: core.core_board is not None and core.core_board.state["kicking"])
        liveness = core.core_board.state["liveness"]
        assert liveness["main"] is True and "process" not in liveness     # nobody registered a process loop yet
        core.supervise_process_loop(max_age_s=0.5)
        core.heartbeat()
        assert _wait(lambda: core.core_board.state["liveness"].get("process") is True)
        time.sleep(1.2)                                                   # ...and nobody beats
        assert core.core_board.state["liveness"]["process"] is False and core.core_board.state["kicking"] is False
        core.heartbeat()
        assert _wait(lambda: core.core_board.state["kicking"] is True)
    finally:
        core.shutdown()


# --- 2, 3, 4: the LED driver and the tick ---------------------------------------------------------------------

class _DeadRgbBackend(FakeBackend):
    """The LP5012 is powered from CORE_OK: dead until the watchdog runs."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.rgb_online = False
        self.rgb_probes = []

    def _check(self):
        if not self.rgb_online:
            raise OSError(121, "Remote I/O error")

    def rgb_needs_init(self):
        self.rgb_probes.append(self.clock())
        self._check()
        return super().rgb_needs_init()

    def rgb_init(self):
        self._check()
        return super().rgb_init()

    def set_rgb(self, *a):
        self._check()
        return super().set_rgb(*a)


def test_p2_the_service_starts_and_kicks_while_the_led_driver_is_still_dead_then_initialises_it():
    clock = _Clock()
    backend = _DeadRgbBackend(clock=clock)
    core = _fake_core()
    rules = [{"tag": "", "on_true": {"mode": "ON", "red": 0, "green": 0, "blue": 255, "brightness": 255, "period_ms": 1000}}]
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D", "rgb": rules}, clock=clock,
                                  liveness=lambda: {"main": True})
    service.start()                     # must not raise although the LP5012 is dead
    try:
        _ticks(service, clock, 1.0)
        assert len(backend.kicks) >= 40, "kicking must start before the LED driver answers"
        assert backend.rgb[1] is None
        backend.rgb_online = True           # CORE_OK rose: the chip is alive 500 us later
        _ticks(service, clock, 2.5)
        assert backend.rgb_inits >= 1 and backend.rgb[1] == (0, 0, 255, 255)
    finally:
        service.stop()


def test_p2_open_never_touches_the_led_driver():
    from epw_os.hardware.core01_backend import Core01Backend
    source = inspect.getsource(Core01Backend.open)
    assert "rgb_init" not in source and "_i2c_rgb.write" not in source and "LP5012" not in source


def test_p3_a_dead_led_driver_does_not_block_the_safe_shutdown():
    clock = _Clock()
    backend = _DeadRgbBackend(clock=clock)
    core = _fake_core()
    rules = [{"tag": "", "on_true": {"mode": "ON", "red": 255, "green": 0, "blue": 0, "brightness": 255, "period_ms": 1000}}]
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D", "battery_shutdown_s": 5, "rgb": rules},
                                  clock=clock, liveness=lambda: {"main": True})
    service.backend.open()
    service._add_tags()
    backend.inputs["on_battery"] = True
    _ticks(service, clock, 20.0)
    assert core.requests and core.requests[0][0] == "shutdown", "the shutdown never came - the dead LED driver blocked the tick"
    assert len(backend.kicks) >= 900, "kicks must not stop because of the LED driver either"


def test_p4_a_blocking_sensor_read_does_not_stop_the_kicks_and_runs_off_the_fast_thread():
    backend = FakeBackend()
    blocker = threading.Event()

    class _Blocking(FakeBackend):
        def read_sht41(self):
            blocker.wait(3.0)             # a hung I2C bus
            return (25.0, 40.0)

    backend = _Blocking()
    core = _fake_core()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"}, liveness=lambda: {"main": True})
    service.start()
    try:
        time.sleep(1.5)
        t0 = time.monotonic()
        time.sleep(1.0)
        kicks = backend.kicks_since(t0)
        # 50/s nominal; the board needs 20; Windows' 15.6 ms timer gives ~32 here.
        assert kicks >= 25, f"only {kicks} kicks in a second while a sensor read blocked"
        blocker.set()
    finally:
        service.stop()


def test_p4_the_led_driver_is_probed_at_most_once_a_second():
    clock = _Clock()
    backend = _DeadRgbBackend(clock=clock)
    backend.rgb_online = True
    core = _fake_core()
    rules = [{"tag": "", "on_true": {"mode": "BLINK", "red": 255, "green": 0, "blue": 0, "brightness": 255, "period_ms": 400}}]
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D", "rgb": rules}, clock=clock,
                                  liveness=lambda: {"main": True})
    service.backend.open()
    _ticks(service, clock, 1.0)
    backend.rgb_probes.clear()
    _ticks(service, clock, 10.0)
    assert len(backend.rgb_probes) <= 11, f"{len(backend.rgb_probes)} LED-driver probes in 10 s"
    assert len([w for w in backend.rgb_writes if w[0] == 1]) >= 20, "but the blink itself keeps being written"


# --- 5: PWR_OK_N as an edge -----------------------------------------------------------------------------------

def test_p5_a_power_edge_suspends_writes_at_once_before_any_tick(tmp_path):
    from epw_os.core.local_json import atomic_write_json
    clock = _Clock()
    backend = FakeBackend(clock=clock)
    core = _fake_core()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"}, clock=clock, liveness=lambda: {"main": True})
    service.start()
    try:
        assert write_gate.writes_allowed()
        backend.trigger_power(False)          # the gpiod edge event, no tick in between
        assert not write_gate.writes_allowed()
        with pytest.raises(OSError):
            atomic_write_json(tmp_path / "x.json", {})
        backend.trigger_power(True)
        assert write_gate.writes_allowed()
        assert [e[0] for e in core.audit_logger.entries if e[0] == "POWER_DIP"] == ["POWER_DIP"]
    finally:
        write_gate.resume_writes()
        service.stop()


# --- 6, 7, 8: fan, PWM chip, NET ---------------------------------------------------------------------------

def test_p6_the_fan_runs_at_full_speed_after_the_service_stops_and_when_the_backend_closes(tmp_path):
    from epw_os.hardware.core01_backend import Core01Backend, fan_duty_ns
    clock = _Clock()
    backend = FakeBackend(clock=clock)
    backend.sht41 = (20.0, 30.0)
    core = _fake_core()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"}, clock=clock, liveness=lambda: {"main": True})
    service.start()
    time.sleep(0.3)
    service.stop()
    assert backend.fan_speed == 1.0, "a stopped program must leave the fan at full speed"

    pwm = tmp_path / "pwm0"
    pwm.mkdir()
    (pwm / "duty_cycle").write_text(str(fan_duty_ns(0.0)))
    real = Core01Backend()
    real._pwm_dir = pwm
    real.close()
    assert (pwm / "duty_cycle").read_text() == str(fan_duty_ns(1.0)) == "0"
    unit = (Path(__file__).resolve().parents[2] / "deploy" / "rpi5" / "epw-os.service").read_text(encoding="utf-8")
    assert "duty_cycle" in unit and "ExecStopPost" in unit, "the unit must force the fan on after the process ends"


def test_p7_the_pwm_chip_is_chosen_by_its_device_not_by_order(tmp_path):
    from epw_os.hardware.core01_backend import RP1_PWM0_DEVICE, select_pwm_chip
    sys_pwm = tmp_path / "pwm"
    sys_pwm.mkdir()
    devices = tmp_path / "devices"
    devices.mkdir()
    for name, device in (("pwmchip0", "1f0009c000.pwm"), ("pwmchip1", RP1_PWM0_DEVICE)):   # the Pi's own fan first
        chip = sys_pwm / name
        chip.mkdir()
        target = devices / device
        target.mkdir()
        try:
            (chip / "device").symlink_to(target, target_is_directory=True)
        except OSError:
            (chip / "device").write_text(str(target))             # no symlink rights: the helper reads the text too
    assert select_pwm_chip(sys_pwm).name == "pwmchip1"
    only_fan = tmp_path / "pwm_fan"
    (only_fan / "pwmchip0").mkdir(parents=True)
    (only_fan / "pwmchip0" / "device").write_text(str(devices / "1f0009c000.pwm"))
    assert select_pwm_chip(only_fan) is None


def test_p8_the_net_led_reads_the_interfaces_not_the_hostname(tmp_path, monkeypatch):
    net = tmp_path / "net"
    (net / "lo").mkdir(parents=True)
    (net / "lo" / "operstate").write_text("unknown\n")
    (net / "eth0").mkdir()
    (net / "eth0" / "operstate").write_text("down\n")
    (net / "eth0" / "carrier").write_text("0\n")
    assert cb.network_up(net) is False
    (net / "eth0" / "operstate").write_text("up\n")
    (net / "eth0" / "carrier").write_text("1\n")
    assert cb.network_up(net) is True
    assert cb.network_up(tmp_path / "missing") is False
    # The service uses the interfaces - the hostname (127.0.1.1 on Raspberry Pi OS) is never consulted.
    monkeypatch.setattr(cb, "SYS_CLASS_NET", net)
    assert "gethostname" not in inspect.getsource(cb) and "getaddrinfo" not in inspect.getsource(cb)
    clock = _Clock()
    backend = FakeBackend(clock=clock)
    core = _fake_core()
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D"}, clock=clock, liveness=lambda: {"main": True})
    service.backend.open()
    _ticks(service, clock, 1.1)
    assert backend.leds["NET"] is True
    (net / "eth0" / "carrier").write_text("0\n")
    _ticks(service, clock, cb.NET_CHECK_PERIOD_S + 1.1)
    assert backend.leds["NET"] is False


# --- 9, 14, 15: the modules ---------------------------------------------------------------------------------

def test_p9_a_busy_module_is_not_legacy_and_a_legacy_verdict_is_rechecked(monkeypatch):
    monkeypatch.setattr(mb, "UNSUPPORTED_BLOCK_RETRY_S", 0.6)
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    dispatcher = emu.EmulationDispatcher(bus)
    ada = emu.Ada16Emulator(bus, 1)
    dispatcher.attach(ada)
    bus.set_exception(1, 6)                        # SLAVE_DEVICE_BUSY: the module is starting up
    events = EventBus()
    driver = ModbusDriver(events, bus_name="A")
    view, modules = _ada_view()
    driver.configure(_tcp(bus), view["devices"], _settings(), modules)
    driver.start()
    try:
        time.sleep(0.6)
        state = driver._state["ADA1"]
        assert state["legacy"] is False, "a BUSY exception was taken for a missing block"
        assert driver.get_comm_stats()["ADA1"].total_errors >= 1          # it is counted as a comm error
        bus.set_exception(1, None)
        assert _wait(lambda: ada.accepted and driver.module_status()[0]["settings_state"] == "OK")

        # Now a genuine "illegal address" on IDENT: legacy for a while, then rechecked.
        bus.set_exception(1, 2)
        state["ident_checked"] = False
        assert _wait(lambda: state["legacy"] is True, timeout=3.0)
        bus.set_exception(1, None)
        assert _wait(lambda: state["legacy"] is False, timeout=3.0), "the legacy verdict was never rechecked"
        assert _wait(lambda: driver.module_status()[0]["settings_state"] == "OK")
    finally:
        driver.stop()
        bus.close()


def test_p14_a_silent_modules_probe_pause_stays_under_a_third_of_its_link_loss_time():
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    dispatcher = emu.EmulationDispatcher(bus)
    dispatcher.attach(emu.Ada16Emulator(bus, 1))
    events = EventBus()
    driver = ModbusDriver(events, bus_name="A")
    view, modules = _ada_view(link_loss_ms=1500)       # the module drops its outputs after 1.5 s of silence
    driver.configure(_tcp(bus), view["devices"], _settings(timeout_s=0.05, silent_retry_max_s=5.0), modules)
    attempts = []
    original = driver.poll_card

    def timed(card, client=None):
        attempts.append(time.monotonic())
        return original(card, client)

    driver.poll_card = timed
    driver.start()
    try:
        assert _wait(lambda: len(attempts) >= 5)
        bus.silence(1)
        time.sleep(4.0)
        gaps = [b - a for a, b in zip(attempts[-15:], attempts[-14:])]
        # 1500 ms / 3 = 500 ms of pause, plus the 50 ms timeout, plus a margin for a loaded test machine.
        assert gaps and max(gaps) <= 0.5 + 0.4, f"the longest pause between probes was {max(gaps):.2f} s"
        assert driver._state["ADA1"]["backoff"] <= 0.5
    finally:
        driver.stop()
        bus.close()


def test_p15_discovery_sweeps_1_to_127_by_default_and_never_beyond():
    bus = sim.VirtualBus({1: {"di": 8}})
    events = EventBus()
    driver = ModbusDriver(events, bus_name="A")
    driver.configure(_tcp(bus), [], _settings())
    try:
        status = driver.start_discovery()
        assert (status["first"], status["last"]) == (1, 127)
        driver._discovery["running"] = False
        status = driver.start_discovery(100, 247)
        assert status["last"] == 127
    finally:
        bus.close()


# --- 10: CORE RGB with an unknown tag ----------------------------------------------------------------------

def test_p10_a_core_rgb_rule_with_an_unknown_or_bad_tag_lights_nothing():
    clock = _Clock()
    backend = FakeBackend(clock=clock)
    core = _fake_core()
    rules = [{"tag": "COMM.X", "on_true": {"mode": "ON", "red": 0, "green": 255, "blue": 0, "brightness": 255, "period_ms": 1000},
              "on_false": {"mode": "ON", "red": 255, "green": 0, "blue": 0, "brightness": 255, "period_ms": 1000}}]
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D", "rgb": rules}, clock=clock,
                                  liveness=lambda: {"main": True})
    service.backend.open()
    _ticks(service, clock, 1.1)
    assert backend.rgb[1] == (0, 0, 0, 0), "no such tag: the LED must be dark, not red"
    core.tag_manager.add_tag("COMM.X", False, TagType.BOOL, quality=TagQuality.NOT_INITIALIZED)
    _ticks(service, clock, 1.1)
    assert backend.rgb[1] == (0, 0, 0, 0), "a tag nobody has read yet: dark"
    core.tag_manager.update_tag("COMM.X", False, TagQuality.GOOD)
    _ticks(service, clock, 1.1)
    assert backend.rgb[1] == (255, 0, 0, 255)
    core.tag_manager.update_tag("COMM.X", True, TagQuality.BAD)
    _ticks(service, clock, 1.1)
    assert backend.rgb[1] == (0, 0, 0, 0), "bad quality: dark"
    core.tag_manager.update_tag("COMM.X", True, TagQuality.GOOD)
    _ticks(service, clock, 1.1)
    assert backend.rgb[1] == (0, 255, 0, 255)


def test_p10_a_module_rgb_rule_with_an_unknown_tag_lights_nothing():
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    dispatcher = emu.EmulationDispatcher(bus)
    ada = emu.Ada16Emulator(bus, 1)
    dispatcher.attach(ada)
    project = pf.new_project("rgb")
    project.cards = [pf.Card("ADA1", "ADA-16", channel_kinds={"DI": 16, "DO": 16}, modbus_unit_id=1,
                             rgb=[pf.RgbRule(tag="ALARM.NONE", on_true=pf.RgbEffect(mode="ON", green=255),
                                             on_false=pf.RgbEffect(mode="ON", red=255))])]
    from epw_os.core.project_epw import build_project_view
    view = build_project_view(project)
    events = EventBus()
    tags = TagManager(events)
    from epw_os.core.epw_core import EPWCore
    driver = ModbusDriver(events, bus_name="A", tag_reader=EPWCore.rgb_tag_reader(tags))
    driver.configure(_tcp(bus), view["devices"], _settings(), {"settings": view["module_settings"], "rgb": view["module_rgb"]})
    driver.start()
    try:
        assert _wait(lambda: ada.rgb[1] != [0, 0, 0, 0] or ada.frames > 20)
        time.sleep(0.2)
        assert ada.rgb[1] == [0, 0, 0, 0], "unknown tag: the module LED must stay dark"
        tags.add_tag("ALARM.NONE", True, TagType.BOOL, quality=TagQuality.GOOD)
        assert _wait(lambda: ada.rgb[1][0] == MC.RGB_MODE_CODES["ON"] and ada.rgb[1][1] == 255)
    finally:
        driver.stop()
        bus.close()


# --- 16: a local file hiding the project's section -------------------------------------------------------------

def test_p16_a_local_file_overriding_the_projects_section_is_reported(tmp_path):
    from epw_os.connect.manager import ConnectManager
    from epw_os.energy.manager import EnergyManager
    (tmp_path / "connect.local.json").write_text(json.dumps({"enabled": False}), encoding="utf-8")
    manager = ConnectManager(config_dir=tmp_path)
    manager.configure({"enabled": True, "devices": [{"id": "PV1", "profile": "epw_sim_pv_inverter",
                                                      "connection": {"host": "127.0.0.1", "tcp_port": 1, "unit": 1}}]})
    assert manager.enabled is False                                    # the local file still wins (a bench override)
    assert any("connect.local.json" in text and "project" in text for text in manager.issues), manager.issues
    manager.issues = []
    manager.configure({"enabled": False, "devices": []})               # nothing in the project to hide: no report
    assert manager.issues == []

    (tmp_path / "energy.local.json").write_text(json.dumps({"enabled": False}), encoding="utf-8")
    energy = EnergyManager(TagManager(EventBus()), lambda t, on: (True, ""), lambda *a, **k: None, None, None, lambda: True,
                           config_dir=tmp_path) if "config_dir" in inspect.signature(EnergyManager.__init__).parameters \
        else None
    if energy is None:
        pytest.skip("EnergyManager has no config_dir parameter")
    energy.configure({"enabled": True, "sources": {"grid_power": "Ext.M.P"}, "loads": []})
    assert any("energy.local.json" in text and "project" in text for text in energy.issues), energy.issues
