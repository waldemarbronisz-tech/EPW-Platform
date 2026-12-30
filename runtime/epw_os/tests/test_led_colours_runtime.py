"""Rozszerzenie etapu H w EPW OS: diody na ekranie świecą tym, co
moduł ZGŁOSIŁ, a dioda bez odczytu jest „nie wiadomo".

Sprawdzone na wirtualnej magistrali (tools/modbus_sim.py) z emulatorami
modułów (tools/device_emulation.py), które liczą kolor swoich diod
z własną fazą migania i publikują go w obrazie diod (rejestry 1300+),
oraz na atrapie płyty CORE01 (hardware/fake_backend.py), która czyta
swoje piny i układ LP5012 z powrotem. Nic tu nie dotknęło sprzętu —
kontrakt obrazu diod to PROPOSED — NOT IMPLEMENTED.

Dowody:
  - sterownik czyta obraz diod i raportuje kolor, który moduł pokazuje,
    nie kolor z reguły, którą sam wysłał;
  - moduł bez bloku obrazu diod: diody kolorowe „nie wiadomo", nie w
    kolorze reguły;
  - TX/RX to wskaźnik ruchu z odpytywania, oznaczony jako wnioskowany;
  - strona „Device network" rysuje front z odczytów sterownika;
  - front CORE pochodzi z odczytu pinów i układu, nie z zamiaru usługi;
    bez kopania watchdoga i po nieudanym odczycie — „nie wiadomo".
"""
import importlib.util
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ["EPW_TESTING"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from epw_os.core import project_format as pf  # noqa: E402
from epw_os.core.alarm_manager import AlarmManager  # noqa: E402
from epw_os.core.device_manager import DeviceStatus  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.tag_manager import TagManager  # noqa: E402
from epw_os.drivers.modbus_driver import MC, ModbusDriver  # noqa: E402
from epw_os.gui.pages.page_device_network import CORE_CARD_ID, PageDeviceNetwork  # noqa: E402
from epw_os.hardware import core_board as cb  # noqa: E402
from epw_os.hardware.fake_backend import FakeBackend  # noqa: E402
from shared.front_view import LED_OFF, LED_ON, LED_UNKNOWN  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_led_tests", _TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sim = _load_tool("modbus_sim")
emu = _load_tool("device_emulation")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _wait(predicate, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def _tcp(bus):
    return {"transport": "TCP", "host": "127.0.0.1", "tcp_port": bus.port}


def _settings(**extra):
    return {"poll_interval_ms": 30, "timeout_s": 0.25, "retries": 0, "silent_retry_max_s": 1.0,
            "diag_interval_s": 0.2, "settings_retry_max_s": 4.0, **extra}


GREEN_RULE = pf.RgbEffect(mode="ON", green=255, brightness=100)


def _project():
    """ADA1 (unit 1, bus A): LED 1 stale zielona, LED 2 od ADA1.DI.1
    (czerwona / migająca niebieska). K1 (unit 2, bus A): AI.1 w 4-20 mA,
    AI.2 w 0-10 V, reszta wyłączona."""
    project = pf.new_project("Etap H - diody")
    project.cards = [
        pf.Card("ADA1", "ADA-16", channel_kinds=dict(MC.module_spec("ADA-16").channel_kinds), modbus_unit_id=1,
                rgb=[pf.RgbRule(on_true=GREEN_RULE),
                     pf.RgbRule(tag="ADA1.DI.1", on_true=pf.RgbEffect(mode="ON", red=255),
                                on_false=pf.RgbEffect(mode="BLINK", blue=255, period_ms=400))]),
        pf.Card("K1", "KARIS-8", channel_kinds={"AI": 8}, modbus_unit_id=2),
    ]
    project.points = [pf.Point(address=f"ADA1.DI.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"ADA1.DO.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"K1.AI.{n}") for n in range(1, 9)]
    k1 = {p.address: p for p in project.points}
    k1["K1.AI.1"].signal_type = "4-20mA"
    k1["K1.AI.1"].raw_min, k1["K1.AI.1"].raw_max, k1["K1.AI.1"].eng_min, k1["K1.AI.1"].eng_max = 4.0, 20.0, 0.0, 100.0
    k1["K1.AI.2"].signal_type = "0-10V"
    return project


def _view(project):
    from epw_os.core.project_epw import build_project_view
    return build_project_view(project)


def _modules(view):
    return {"settings": view["module_settings"], "rgb": view["module_rgb"]}


@pytest.fixture
def bus():
    virtual = sim.VirtualBus({1: {"di": 16, "do": 16}, 2: {}})
    dispatcher = emu.EmulationDispatcher(virtual)
    ada = emu.Ada16Emulator(virtual, 1)
    karis = emu.Karis8Emulator(virtual, 2)
    dispatcher.attach(ada)
    dispatcher.attach(karis)
    yield virtual, ada, karis
    virtual.close()


def _driver(virtual, tag_reader=None):
    view = _view(_project())
    driver = ModbusDriver(EventBus(), bus_name="A", tag_reader=tag_reader)
    assert driver.configure(_tcp(virtual), view["devices"], _settings(), _modules(view)) == ["ADA1", "K1"]
    return driver


class _Devices:
    def __init__(self, driver):
        self._driver = driver

    @property
    def devices(self):
        return {card["id"]: {"status": DeviceStatus.ONLINE if card["online"] else DeviceStatus.COMM_FAILURE}
                for card in self._driver.module_status()}


class _Project:
    def __init__(self, view):
        self.config = {"devices": view["devices"]}


# --- sterownik: obraz diod czytany, nie wyliczany ---------------------------

def test_the_driver_reports_the_colour_the_module_shows_not_the_rule_it_sent(bus):
    virtual, ada, karis = bus
    driver = _driver(virtual)
    driver.start()
    try:
        assert _wait(lambda: ada.accepted and (driver.led_image("ADA1") or {}).get("leds") is not None)
        image = driver.led_image("ADA1")
        colours = image["leds"]["colours"]
        # LED 1: reguła "zielona, jasność 100" wysłana, moduł ją wykonuje i ZGŁASZA.
        assert ada.rgb[1] == MC.rgb_words(GREEN_RULE)
        assert colours[1] == (0, 255, 0, 100)
        # LED 2: tag nieznany -> reguła OFF -> moduł zgłasza ciemną.
        assert colours[2] == (0, 0, 0, 0)
        assert image["leds"]["status"] & MC.LED_BIT_RUN and not image["leds"]["status"] & MC.LED_BIT_ERR
        assert image["leds"]["count"] == 4
        # TO JEST TEN DOWÓD: moduł pokazuje CO INNEGO niż reguła (firmware
        # z własnym zdaniem, inna faza, usterka diody) - sterownik raportuje
        # to, co moduł zgłasza, nie to, co sam wysłał.
        ada.general_led_colour = lambda n, now=None: (255, 0, 0, 255) if n == 1 else (0, 0, 0, 0)
        assert _wait(lambda: driver.led_image("ADA1")["leds"]["colours"][1] == (255, 0, 0, 255))
        assert ada.rgb[1] == MC.rgb_words(GREEN_RULE), "reguła w module się nie zmieniła - zmienił się odczyt"
        # /api/v1/modules niesie to samo - Studio zobaczy ten sam kolor.
        status = {m["id"]: m for m in driver.module_status()}
        assert status["ADA1"]["leds"]["colours"][1] == (255, 0, 0, 255)
        assert status["ADA1"]["traffic"] == {"tx": True, "rx": True}
    finally:
        driver.stop()


def test_a_blinking_led_is_read_in_the_module_s_own_phase_dark_half_included(bus):
    """Reguła BLINK 400 ms: moduł sam przełącza między zapaloną a ciemną
    połową okresu. Odczyty w czasie łapią OBIE - ekran zobaczy to, co
    moduł pokazuje w tej chwili, a nie własne mruganie."""
    virtual, ada, karis = bus
    driver = _driver(virtual, tag_reader=lambda tag: False if tag == "ADA1.DI.1" else None)
    driver.start()
    try:
        assert _wait(lambda: ada.rgb[2] == MC.rgb_words(pf.RgbEffect(mode="BLINK", blue=255, period_ms=400)))
        seen = set()
        deadline = time.time() + 3.0
        while time.time() < deadline and len(seen) < 2:
            image = driver.led_image("ADA1")
            if image and image["leds"]:
                seen.add(image["leds"]["colours"][2])
            time.sleep(0.03)
        assert seen == {(0, 0, 255, 255), (0, 0, 255, 0)}, seen
    finally:
        driver.stop()


def test_a_module_without_the_led_block_leaves_its_colour_leds_unknown_not_in_the_rule_s_colour(bus, app):
    """Firmware starsze niż kontrakt: rejestrów 1300+ nie ma (wyjątek 2).
    Reguła poszła do modułu jak zawsze - ale ekran NIE pokazuje jej
    koloru, bo nikt go nie odczytał."""
    virtual, ada, karis = bus
    ada._publish_leds = lambda: None
    with virtual._lock:
        del virtual.units[1].input_registers[MC.LEDS_BASE:]
    driver = _driver(virtual)
    driver.start()
    try:
        assert _wait(lambda: ada.accepted and driver.led_image("ADA1") is not None)
        assert ada.rgb[1] == MC.rgb_words(GREEN_RULE)
        assert driver.led_image("ADA1")["leds"] is None
        view = _view(_project())
        page = PageDeviceNetwork(project_manager=_Project(view), device_manager=_Devices(driver),
                                 module_images=driver.led_image, refresh_period_ms=0)
        try:
            page.refresh()
            front = page.front_for("ADA1")
            assert front.has_link() is True
            rgb1 = next(led for led in front.panel.leds if led.label == "RGB1")
            run = next(led for led in front.panel.leds if led.label == "RUN")
            assert front.led_state(rgb1.ref).state == LED_UNKNOWN
            assert "koloru" in front.led_state(rgb1.ref).detail
            assert front.led_state(run.ref).state == LED_UNKNOWN
            # K1 ma blok: jego diody są odczytane.
            k1 = page.front_for("K1")
            assert k1.led_state(next(led for led in k1.panel.leds if led.label == "RUN").ref).state == LED_ON
        finally:
            page.deleteLater()
    finally:
        driver.stop()


def test_the_traffic_indicator_follows_the_polling_and_goes_quiet_with_a_silent_module(bus):
    virtual, ada, karis = bus
    driver = _driver(virtual)
    driver.start()
    try:
        assert _wait(lambda: (driver.led_image("K1") or {}).get("traffic") == {"tx": True, "rx": True})
        assert driver.bus_traffic() == {"tx": True, "rx": True}
        virtual.silence(2)
        assert _wait(lambda: driver.led_image("K1") is None, timeout=4.0), "milczący moduł nie ma odczytu"
        reports = {m["id"]: m for m in driver.module_status()}
        assert reports["K1"]["online"] is False
        assert _wait(lambda: {m["id"]: m for m in driver.module_status()}["K1"]["traffic"]["rx"] is False, timeout=3.0)
        # Magistrala jako całość nadal pracuje: ADA1 odpowiada.
        assert driver.bus_traffic()["rx"] is True
    finally:
        driver.stop()
    stopped = ModbusDriver(EventBus(), bus_name="B")
    assert stopped.bus_traffic() == {"tx": None, "rx": None}


# --- strona: front z odczytów ------------------------------------------------

def test_the_page_draws_the_module_fronts_from_the_driver_s_readings(bus, app):
    virtual, ada, karis = bus
    driver = _driver(virtual, tag_reader=lambda tag: True if tag == "ADA1.DI.1" else None)
    karis.set_ai_ma(1, 12.0)
    karis.set_ai_v(2, 7.5)
    karis.set_ai_status(2, MC.AI_STATUS_UNCALIBRATED)
    ada.set_input(3, True)
    driver.start()
    try:
        assert _wait(lambda: ada.accepted and karis.accepted
                     and (driver.led_image("K1") or {}).get("leds") is not None
                     and ada.rgb[2] == MC.rgb_words(pf.RgbEffect(mode="ON", red=255)))
        view = _view(_project())
        page = PageDeviceNetwork(project_manager=_Project(view), device_manager=_Devices(driver),
                                 module_images=driver.led_image, refresh_period_ms=0)
        try:
            page.refresh()
            ada_front, k1_front = page.front_for("ADA1"), page.front_for("K1")
            label = lambda front, name: next(led for led in front.panel.leds if led.label == name)  # noqa: E731
            assert ada_front.led_state(label(ada_front, "RGB1").ref).colour == (0, 255, 0)
            assert ada_front.led_state(label(ada_front, "RGB2").ref).colour == (255, 0, 0)
            assert ada_front.led_state(label(ada_front, "RUN").ref).state == LED_ON
            assert ada_front.led_state(label(ada_front, "ERR").ref).state == LED_OFF
            assert ada_front.led_state(label(ada_front, "DI3").ref).state == LED_ON
            assert ada_front.led_state(label(ada_front, "DI4").ref).state == LED_OFF
            tx = ada_front.led_state(label(ada_front, "TX").ref)
            assert tx.state == LED_ON and tx.inferred is True
            v24 = ada_front.led_state(label(ada_front, "24V").ref)
            assert v24.state == LED_ON and v24.inferred is True
            # KARIS: kanał 1 pracuje (zielony wg emulatora), 2 "bez kalibracji"
            # (bursztyn), 3 wyłączony (ciemny) - KOLORY Z MODUŁU, stan w podpowiedzi.
            ai1 = k1_front.led_state(label(k1_front, "AI1").ref)
            ai2 = k1_front.led_state(label(k1_front, "AI2").ref)
            ai3 = k1_front.led_state(label(k1_front, "AI3").ref)
            assert ai1.state == LED_ON and ai1.colour == emu._ModuleEmulator.LED_OK_COLOUR
            assert ai2.state == LED_ON and ai2.colour == emu._ModuleEmulator.LED_WARNING_COLOUR
            assert "UNCALIBRATED" in ai2.detail
            assert ai3.state == LED_OFF
            # Nic na tej stronie nie jest "nie wiadomo" poza tym, co nim być musi.
            unknown = [s.detail for s in ada_front.led_states().values() if s.state == LED_UNKNOWN]
            assert unknown == [], unknown
        finally:
            page.deleteLater()
    finally:
        driver.stop()


# --- CORE: odczyt z powrotem, nie zamiar --------------------------------------

class _Audit:
    def record(self, *a, **k):
        pass


class _Clock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _core_service(clock):
    events = EventBus()
    core = SimpleNamespace(
        is_running=True, event_bus=events, tag_manager=TagManager(events), alarm_manager=AlarmManager(events),
        audit_logger=_Audit(), device_manager=SimpleNamespace(devices={"CARD_A": {"status": "ONLINE"}}),
        health_manager=SimpleNamespace(get_health=lambda: {"API": "RUNNING"}), last_authenticated_api_access=0.0)
    core.modbus_drivers = [SimpleNamespace(bus_name="A", unavailable_reason=None, is_alive=lambda: True,
                                           polled_card_ids=lambda: ["CARD_A"],
                                           bus_traffic=lambda: {"tx": True, "rx": False})]
    backend = FakeBackend(clock=clock)
    rules = [{"tag": "", "on_true": {"mode": "ON", "red": 0, "green": 255, "blue": 0, "brightness": 200}}]
    alive = {"main": True, "logic": True, "bus_A": True}
    service = cb.CoreBoardService(core, backend, {"board": "CORE01-D", "rgb": rules}, clock=clock,
                                  liveness=lambda: dict(alive))
    service.backend.open()
    service._add_tags()
    return service, backend, alive


def _ticks(service, clock, seconds, step=cb.TICK_S):
    for _ in range(int(round(seconds / step))):
        clock.advance(step)
        service.tick(clock())
        service.slow_tick(clock())


def _core_page(service):
    page = PageDeviceNetwork(project_manager=SimpleNamespace(config={"devices": []}),
                             core_image=service.led_image, refresh_period_ms=0)
    page.refresh()
    return page


def _core_state(page, label):
    front = page.front_for(CORE_CARD_ID)
    return front.led_state(next(led for led in front.panel.leds if led.label == label).ref)


def test_the_core_front_comes_from_the_pins_read_back_not_from_what_the_service_meant(app):
    clock = _Clock()
    service, backend, alive = _core_service(clock)
    _ticks(service, clock, 2.5)
    assert backend.leds["BUS_A"] is True and backend.leds["ALARM"] is False, "zamiar usługi"
    assert backend.rgb[1] == (0, 255, 0, 200)
    page = _core_page(service)
    try:
        # Zgodnie: pin mówi to, co zapisano.
        assert _core_state(page, "BUS A").state == LED_ON
        assert _core_state(page, "ALARM").state == LED_OFF
        assert _core_state(page, "RGB1").colour == (0, 255, 0)
        assert _core_state(page, "RUN").state == LED_ON and _core_state(page, "RUN").inferred is True
        assert _core_state(page, "24V").state == LED_ON and _core_state(page, "24V").inferred is True
        assert _core_state(page, "TX A").state == LED_ON and _core_state(page, "RX A").state == LED_OFF
        assert _core_state(page, "TX B").state == LED_UNKNOWN
        # TO JEST TEN DOWÓD: pin przeczytany z powrotem mówi co innego niż
        # zamiar (zwarcie, uszkodzony port, cudzy zapis) - ekran pokazuje
        # pin. Układ LP5012 tak samo.
        backend.readback_leds = dict(backend.leds, BUS_A=False, ALARM=True)
        backend.readback_rgb = {**backend.rgb, 1: (255, 0, 0, 255)}
        _ticks(service, clock, 1.1)
        page.refresh()
        assert backend.leds["BUS_A"] is True and backend.rgb[1] == (0, 255, 0, 200), "zamiar bez zmian"
        assert _core_state(page, "BUS A").state == LED_OFF
        assert _core_state(page, "ALARM").state == LED_ON
        assert _core_state(page, "RGB1").colour == (255, 0, 0)
        image = service.led_image()
        assert image["leds"]["BUS_A"] is False and image["intended"]["leds"]["BUS_A"] is True
    finally:
        page.deleteLater()


def test_the_core_front_is_unknown_without_kicks_and_after_a_failed_read(app):
    clock = _Clock()
    service, backend, alive = _core_service(clock)
    _ticks(service, clock, 2.5)
    page = _core_page(service)
    try:
        assert _core_state(page, "NET").state in (LED_ON, LED_OFF)
        # Odczyt pinów padł: nie wiadomo, nie "ostatnia wartość".
        backend.readback_leds = OSError("i/o")
        _ticks(service, clock, 1.1)
        page.refresh()
        assert _core_state(page, "NET").state == LED_UNKNOWN
        assert "nie udał" in _core_state(page, "NET").detail
        assert _core_state(page, "RGB1").state == LED_UNKNOWN
        backend.readback_leds = None
        _ticks(service, clock, 1.1)
        page.refresh()
        assert _core_state(page, "NET").state in (LED_ON, LED_OFF)
        # Pętla logiki stanęła: WD_KICK ustaje, płytka przejmuje diody.
        alive["logic"] = False
        _ticks(service, clock, 1.5)
        assert service.state["kicking"] is False
        page.refresh()
        for label in ("NET", "ALARM", "BUS A", "RGB1"):
            assert _core_state(page, label).state == LED_UNKNOWN, label
            assert "watchdog" in _core_state(page, label).detail
        assert _core_state(page, "RUN").state == LED_OFF and _core_state(page, "RUN").inferred
    finally:
        page.deleteLater()


def test_a_page_without_a_board_service_keeps_the_whole_core_front_unknown(app):
    page = PageDeviceNetwork(project_manager=SimpleNamespace(config={"devices": []}), refresh_period_ms=0)
    try:
        page.refresh()
        front = page.front_for(CORE_CARD_ID)
        assert front.has_link() is False
        assert {s.state for s in front.led_states().values()} == {LED_UNKNOWN}
    finally:
        page.deleteLater()
