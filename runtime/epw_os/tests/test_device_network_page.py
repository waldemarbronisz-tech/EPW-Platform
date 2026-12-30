"""Etap H: zakładka "Device network" - fronty urządzeń z projektu.

Ten plik zastępuje test_topology_one_source.py. Tamten pilnował etapu A
na stronie Topologii systemu: że płótno, drzewko i lista urządzeń
pokazują KARTY Z PROJEKTU, a nie cztery wpisane na sztywno moduły, i że
żaden status nie jest literałem. Etap H wyciągnął tę stronę i płótno
z programu - "Device network" zastąpiła Topologię - więc te asercje
przeniosły się tutaj, na nową stronę. Usunięcie pliku, który pilnował
kodu, którego już nie ma, nie zdejmuje reguły; reguła obowiązuje nowy
ekran, i to jest sprawdzane niżej.

Dochodzi do tego reguła etapu H, mocniejsza od tamtej:

    Zgaszona dioda na ekranie to twierdzenie, że prawdziwa dioda jest
    zgaszona. Kiedy nie wiemy - a nie wiemy zawsze, gdy nie ma źródła -
    dioda musi wyglądać inaczej niż zapalona i inaczej niż zgaszona.

Dlatego testy pytają o STAN DIODY (`led_state`), nie o kolor piksela.
Kolor można poprawić w motywie; stan jest twierdzeniem o sprzęcie.
"""
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from epw_os.core.device_manager import DeviceStatus
from epw_os.core.tag_manager import TagQuality
from epw_os.gui.pages.page_device_network import CORE_CARD_ID, PageDeviceNetwork
from epw_os.gui.pages.topology_model import build_topology
from shared.front_view import LED_OFF, LED_ON, LED_UNKNOWN

_REPO = Path(__file__).resolve().parents[3]
_PAGE = _REPO / "runtime" / "epw_os" / "gui" / "pages" / "page_device_network.py"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _devices():
    """Jak ProjectManager.config["devices"]: jeden wpis na kartę I RODZAJ
    kanału, więc ADA1 jest tu dwa razy - raz za DI, raz za DO."""
    return [
        {"id": "ADA1", "kind": "DI", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "bus": "A"},
        {"id": "ADA1", "kind": "DO", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "bus": "A"},
        {"id": "KARIS1", "kind": "AI", "model": "KARIS-8", "channels": 8,
         "modbus_unit_id": 5, "bus": "A"},
        {"id": "SEC1", "kind": "DI", "model": "ADA-SEC", "channels": 24,
         "modbus_unit_id": 2, "bus": "B"},
    ]


class _Project:
    def __init__(self, devices=None):
        self.config = {"devices": list(devices or ())}


class _Devices:
    """Tyle z DeviceManagera, ile strona dotyka: `devices` to zwykły
    słownik, taki sam jak w sterowniku."""

    def __init__(self, online=()):
        self.devices = {card_id: {"status": DeviceStatus.ONLINE} for card_id in online}

    def offline(self, card_id):
        self.devices[card_id] = {"status": DeviceStatus.COMM_FAILURE}


class _Tag:
    def __init__(self, value, quality=TagQuality.GOOD):
        self.value = value
        self.quality = quality


class _Tags:
    class _Signal:
        def connect(self, *_a, **_k):
            pass

    tag_changed = _Signal()

    def __init__(self, values=None):
        self._values = dict(values or {})

    def get_tag(self, name):
        return self._values.get(name)

    def get_value(self, name):
        tag = self._values.get(name)
        return None if tag is None else tag.value

    def list_tags(self):
        return {}


def _page(devices=None, online=(), tags=None):
    return PageDeviceNetwork(project_manager=_Project(devices),
                             tag_manager=_Tags(tags),
                             device_manager=_Devices(online))


def _modules(page):
    """Id modułów bez CORE - CORE jest zawsze i nie pochodzi z projektu."""
    return [card_id for card_id in page.module_ids_in_order() if card_id != CORE_CARD_ID]


# --- etap A, przeniesiony: jedno źródło, żadnych wymyślonych modułów --------

def test_the_view_shows_the_projects_cards_and_nothing_else(app):
    page = _page(_devices())
    try:
        assert sorted(_modules(page)) == ["ADA1", "KARIS1", "SEC1"]
    finally:
        page.deleteLater()


def test_the_view_does_not_invent_ela_ada01_and_epm(app):
    """Dokładnie te moduły, które rysowało stare płótno: ELA-01, ADA-01,
    EPM-01 i "Power Measurement" - na każdej instalacji, niezależnie od
    tego, co projekt zawiera."""
    page = _page(_devices())
    try:
        drawn = " ".join(page.module_ids_in_order())
        drawn += " " + " ".join(page.front_for(c).model for c in page.module_ids_in_order())

        for invented in ("ELA-01", "EPM-01", "ADA-01", "Power Measurement"):
            assert invented not in drawn, drawn
    finally:
        page.deleteLater()


def test_an_empty_project_draws_the_controller_alone(app):
    page = _page([])
    try:
        assert page.module_ids_in_order() == [CORE_CARD_ID]
        assert _modules(page) == []
    finally:
        page.deleteLater()


def test_a_view_with_no_project_at_all_does_not_invent_one(app):
    """Testy pojedynczego widżetu budują stronę bez niczego. Pusty
    sterownik to uczciwa odpowiedź; cztery domyślne urządzenia nie były."""
    page = PageDeviceNetwork()
    try:
        assert _modules(page) == []
    finally:
        page.deleteLater()


def test_a_card_of_an_unknown_model_gets_a_placeholder_not_another_front(app):
    """Model spoza katalogu (EPM, stara karta, literówka) dostaje
    zastępczy prostokąt z własnym modelem - nigdy wygląd innego modułu.
    Ktoś z płytką w ręku musi móc polegać na tym, co widzi."""
    page = _page([{"id": "X9", "kind": "DI", "model": "COS-NOWEGO", "channels": 4,
                   "modbus_unit_id": 11, "bus": "A"}])
    try:
        front = page.front_for("X9")

        assert front.is_placeholder() is True
        assert front.model == "COS-NOWEGO"
        assert front.panel is None, "front z katalogu dla modelu spoza katalogu"
        assert front.led_states() == {}, "narysowane diody modułu, którego nie znamy"
    finally:
        page.deleteLater()


def test_a_new_project_reaches_the_view_through_one_call(app):
    page = _page([])
    try:
        assert _modules(page) == []

        page.project_manager = _Project(_devices())
        page.rebuild()

        assert len(_modules(page)) == 3
    finally:
        page.deleteLater()


def test_the_view_does_not_raise_when_there_is_nothing_to_draw(app):
    """paintEvent starego płótna zakładał węzeł nadrzędny i leciał na
    `next(...)`. Pusty projekt to normalny stan, nie wyjątek."""
    page = _page([])
    try:
        page.resize(400, 300)
        page.repaint()          # nie wolno rzucić
        page.refresh()          # ani odświeżeniu bez jednego modułu
    finally:
        page.deleteLater()


def test_the_page_reads_the_project_through_the_same_builder_as_the_tree(app):
    """Nie "daje tę samą listę" - UŻYWA tego samego czytnika. Drugi
    parser `config["devices"]` to dokładnie ta para rozjeżdżających się
    ścieżek, którą etap A tutaj zlikwidował."""
    page = _page(_devices())
    try:
        expected = build_topology(_devices()).all_cards()

        assert page.cards() == expected
        assert "config.get(\"devices\")" in _PAGE.read_text(encoding="utf-8")
        assert "build_topology" in _PAGE.read_text(encoding="utf-8")
    finally:
        page.deleteLater()


def test_the_page_holds_no_status_literal():
    """"ONLINE" / "OFFLINE" / "RUNNING" wpisane do pola Status. Żywa
    wartość przychodzi z rejestru urządzeń; karta bez niego zostaje
    „nie wiadomo"."""
    offenders = []
    pattern = re.compile(r'"Status"\s*:\s*"(ONLINE|OFFLINE|RUNNING|OK)"')
    for number, line in enumerate(_PAGE.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if pattern.search(line):
            offenders.append(f"{number}: {line.strip()}")

    assert not offenders, offenders


def test_the_page_no_longer_names_devices_that_need_not_exist():
    offenders = []
    for number, line in enumerate(_PAGE.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r'"(ELA-01|ADA-01|EPM-01)"\s*:', line):
            offenders.append(f"{number}: {line.strip()}")

    assert not offenders, offenders


# --- etap H: kolejność, magistrale, CORE ------------------------------------

def test_core_is_first_and_the_modules_follow_in_address_order(app):
    """CORE zawsze pierwszy, dalej rosnąco po adresie, w podziale na
    magistrale: A (3, 5), potem B (2). Jeden rząd posortowany po adresie
    postawiłby SEC1 o adresie 2 przed ADA1 o adresie 3, choć stoją na
    różnych magistralach i nie sąsiadują ze sobą w szafie."""
    page = _page(_devices())
    try:
        assert page.module_ids_in_order() == [CORE_CARD_ID, "ADA1", "KARIS1", "SEC1"]
    finally:
        page.deleteLater()


def test_the_same_address_on_both_buses_is_two_modules(app):
    """Adres 3 może istnieć i na A, i na B - to są dwa różne moduły
    i oba muszą być na ekranie."""
    page = _page([
        {"id": "A3", "kind": "DI", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "bus": "A"},
        {"id": "B3", "kind": "AI", "model": "KARIS-8", "channels": 8,
         "modbus_unit_id": 3, "bus": "B"},
    ])
    try:
        assert _modules(page) == ["A3", "B3"]
        assert page.front_for("A3").bus == "A"
        assert page.front_for("B3").bus == "B"
    finally:
        page.deleteLater()


def test_a_project_on_one_bus_does_not_show_the_other(app):
    page = _page([{"id": "ADA1", "kind": "DI", "model": "ADA-16", "channels": 16,
                   "modbus_unit_id": 3, "bus": "A"}])
    try:
        from PySide6.QtWidgets import QLabel
        labels = [w.text() for w in page.findChildren(QLabel)]

        assert any("A" in text for text in labels)
        assert not any(text.endswith("B") for text in labels), labels
    finally:
        page.deleteLater()


def test_core_without_a_board_service_has_its_whole_front_unknown(app):
    """CORE nie jest urządzeniem Modbus. Jego diody pochodzą z ODCZYTU
    usługi płyty CORE01 (piny i LP5012 czytane z powrotem); bez tej
    usługi - w testach, w Studiu, na sterowniku bez płyty - cały front
    zostaje „nie wiadomo" - i to jest prawda, nie usterka programu."""
    page = _page(_devices(), online=("ADA1", "KARIS1", "SEC1"))
    try:
        states = page.front_for(CORE_CARD_ID).led_states()

        assert states, "CORE nie ma w ogóle opisu frontu"
        assert {s.state for s in states.values()} == {LED_UNKNOWN}
    finally:
        page.deleteLater()


# --- etap H: trzy stany diody -----------------------------------------------

def test_a_module_that_does_not_answer_is_marked_and_every_led_is_unknown(app):
    """Wyszarzenie i napis BRAK POŁĄCZENIA to jedno; drugie i ważniejsze
    jest to, że ani jedna dioda nie jest wtedy ZGASZONA. Zgaszona dioda
    ERR to komunikat „wszystko w porządku" - dokładnie ten, którego moduł
    nie wysłał."""
    devices = _Devices(online=("ADA1", "KARIS1", "SEC1"))
    devices.offline("SEC1")
    page = PageDeviceNetwork(project_manager=_Project(_devices()),
                             tag_manager=_Tags(), device_manager=devices)
    try:
        page.refresh()
        front = page.front_for("SEC1")

        assert front.has_link() is False
        assert front.no_link_text(), "front bez napisu o braku łączności"
        states = front.led_states()
        assert len(states) == 34, f"front SEC ma 34 diody, nie {len(states)}"
        assert {s.state for s in states.values()} == {LED_UNKNOWN}
        assert all(s.detail for s in states.values()), "każde nie-wiadomo ma powiedzieć dlaczego"
    finally:
        page.deleteLater()


def test_tx_rx_and_the_wired_lamps_stay_unknown_without_a_reading_and_are_inferred_with_one(app):
    """TX i RX migają w rytmie ramek - moduł nie raportuje własnego ruchu
    na magistrali, a odpytywanie go nie widzi. Bez odczytów sterownika
    zostają „nie wiadomo" - a z odczytami są WNIOSKOWANE z odpytywania
    i tak oznaczone, nigdy jak odczyt."""
    tags = {f"ADA1.DI.{n}": _Tag(False) for n in range(1, 17)}
    tags.update({f"ADA1.DO.{n}": _Tag(False) for n in range(1, 17)})
    page = _page(_devices(), online=("ADA1",), tags=tags)
    try:
        page.refresh()
        front = page.front_for("ADA1")
        inferred = [led.ref for led in front.panel.leds if led.is_inferred]

        assert inferred, "ten test nie sprawdza niczego, jeśli front nie ma takiej diody"
        for ref in inferred:
            assert front.led_state(ref).state == LED_UNKNOWN, ref
    finally:
        page.deleteLater()
    readings = {"ADA1": {"image": {1000: 1, 1003: 0, 1004: 0}, "voltages": {700: 24000},
                         "leds": {"status": 1, "count": 4, "colours": {}}, "traffic": {"tx": True, "rx": True}}}
    page = PageDeviceNetwork(project_manager=_Project(_devices()), tag_manager=_Tags(tags),
                             device_manager=_Devices(online=("ADA1",)), module_images=readings.get,
                             refresh_period_ms=0)
    try:
        page.refresh()
        front = page.front_for("ADA1")
        tx = next(led for led in front.panel.leds if led.label == "TX")
        state = front.led_state(tx.ref)
        assert state.state == LED_ON and state.inferred is True
        assert "odpytywania" in state.detail
        assert front.inferred_text() and front.inferred_text() in front.legend_text()
    finally:
        page.deleteLater()


def test_an_input_with_a_tag_lights_and_one_without_stays_unknown(app):
    """Różnica, na której stoi cały etap: DI 1 jest zgaszone, bo moduł
    tak zgłosił; DI 2 jest „nie wiadomo", bo tagu nie ma. Gdyby strona
    czytała `get_value()` i brała None za fałsz, obie wyglądałyby
    identycznie i nikt by tego nie zauważył."""
    tags = {"ADA1.DI.1": _Tag(False), "ADA1.DI.3": _Tag(True)}
    page = _page(_devices(), online=("ADA1",), tags=tags)
    try:
        page.refresh()
        front = page.front_for("ADA1")
        by_channel = {led.channel: led.ref
                      for led in front.panel.channel_leds("DI")}

        assert front.led_state(by_channel[1]).state == LED_OFF
        assert front.led_state(by_channel[3]).state == LED_ON
        assert front.led_state(by_channel[2]).state == LED_UNKNOWN
    finally:
        page.deleteLater()


def test_a_tag_of_bad_quality_is_unknown_rather_than_off(app):
    """Zła jakość to „sterownik ma tę liczbę, ale jej nie ufa". To nie
    jest zgaszone wejście."""
    tags = {"ADA1.DI.1": _Tag(False, TagQuality.BAD),
            "ADA1.DI.2": _Tag(True, TagQuality.NOT_INITIALIZED)}
    page = _page(_devices(), online=("ADA1",), tags=tags)
    try:
        page.refresh()
        front = page.front_for("ADA1")
        by_channel = {led.channel: led.ref
                      for led in front.panel.channel_leds("DI")}

        assert front.led_state(by_channel[1]).state == LED_UNKNOWN
        assert front.led_state(by_channel[2]).state == LED_UNKNOWN
    finally:
        page.deleteLater()


def test_a_page_without_a_controller_lights_nothing(app):
    """Strona otwarta bez menedżera urządzeń - w testach, w Studiu, przy
    padniętym sterowniku - nie ma prawa zapalić ani jednej diody."""
    page = PageDeviceNetwork(project_manager=_Project(_devices()))
    try:
        page.refresh()

        for card_id in page.module_ids_in_order():
            front = page.front_for(card_id)
            if front.is_placeholder():
                continue
            assert front.has_link() is False, card_id
            assert {s.state for s in front.led_states().values()} == {LED_UNKNOWN}, card_id
    finally:
        page.deleteLater()


# --- etap H: widok nie steruje ----------------------------------------------

def test_clicking_a_module_only_navigates(app):
    """Kliknięcie prowadzi do diagnostyki modułu i tyle. Widok jest
    tylko do oglądania - żadnej komendy, żadnego zapisu."""
    page = _page(_devices(), online=("ADA1",))
    try:
        seen = []
        page.module_selected.connect(seen.append)
        page.front_for("ADA1").clicked.emit("ADA1")

        assert seen == ["ADA1"]
    finally:
        page.deleteLater()


def test_the_page_holds_no_write_path(app):
    """Żadnego `request_command`, `write`, `set_value` ani `InternalBitGate`
    w pliku strony. To jest zakaz z zadania, więc sprawdzany jest
    dosłownie - pole, przez które kiedyś przejdzie sterowanie, musi być
    widoczne w przeglądzie zmian."""
    body = [line for line in _PAGE.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")]
    text = "\n".join(body)

    for forbidden in ("request_command", "InternalBitGate", "set_value",
                      "write_register", "update_tag"):
        assert forbidden not in text, forbidden
