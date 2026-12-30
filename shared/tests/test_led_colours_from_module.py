"""Rozszerzenie etapu H: diody mają świecić NAPRAWDĘ — to, co widać
w szafie, ma być na ekranie w tym samym czasie i w tym samym kolorze.

Kolor diody RGB w danej chwili wylicza MODUŁ (reguła, stan taga, własna
faza migania). Ekran pokazuje kolor ODCZYTANY z obrazu diod modułu
(rejestry 1300+, kontrakt PROPOSED — NOT IMPLEMENTED), nigdy kolor
z reguły, którą sterownik wysłał. Dioda bez odczytu jest „nie wiadomo",
nie w kolorze domyślnym. Diody, których stanu nie da się odczytać (TX/RX
w rytmie ramek; zasilane wprost z szyny), są WNIOSKOWANE i tak oznaczone.

Opis frontów jest tu porównany z renderami płytek
(`hardware/PODGLAD/FRONTY/diody.json`, z tej samej gałęzi co źródła
KiCada): te same oznaczenia, te same rodzaje diod, ten sam układ.
Nic nie jest sprawdzone na sprzęcie — płytek i firmware nie ma.
"""
import inspect
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from shared import module_catalog as mc
from shared.front_view import (
    LED_OFF, LED_ON, LED_UNKNOWN, LedState, ModuleFrontWidget, led_states_for_core,
    led_states_from_module,
)

_REPO = Path(__file__).resolve().parents[2]
_RENDERS = _REPO / "hardware" / "PODGLAD" / "FRONTY" / "diody.json"


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


def _led(model, label):
    return next(l for l in mc.front_panel(model).leds if l.label == label)


def _image(model, **slots):
    spec = mc.module_spec(model)
    return {"status": mc.LED_BIT_RUN, "count": spec.colour_led_count,
            "colours": {int(k): tuple(v) for k, v in slots.items()}}


# --- kolor bez odczytu to „nie wiadomo" --------------------------------------

def test_a_colour_led_without_a_reading_is_unknown_not_a_default_colour():
    """TO JEST TEN TEST. Moduł odpowiada (obraz jest), ale nie zgłasza
    obrazu diod — każda dioda RGB jest „nie wiadomo" z powodem. Nie
    „niebieska", nie zgaszona."""
    for model in ("ADA-16", "KARIS-8", "ADA-SEC"):
        states = led_states_from_module(model, image={mc.IMAGE_STATUS: 1, mc.IMAGE_DI: 0, mc.IMAGE_DO_MEASURED: 0})
        rgb = [led for led in mc.front_panel(model).leds if led.is_rgb]
        assert rgb, model
        for led in rgb:
            state = states[led.ref]
            assert state.state == LED_UNKNOWN, (model, led.label, state)
            assert state.colour is None
            assert "koloru" in state.detail, state.detail
    # Obraz diod jest, ale BEZ tego slotu: też nie wiadomo, nie zero.
    states = led_states_from_module("KARIS-8", image={mc.IMAGE_STATUS: 1},
                                    leds=_image("KARIS-8", **{"1": (0, 255, 0, 255)}))
    assert states[_led("KARIS-8", "RGB1").ref].state == LED_ON
    assert states[_led("KARIS-8", "RGB2").ref].state == LED_UNKNOWN
    assert states[_led("KARIS-8", "AI1").ref].state == LED_UNKNOWN


def test_the_colour_on_screen_is_the_one_read_from_the_module_not_the_rule_sent():
    """Funkcja, która buduje stany diod, nie przyjmuje reguły w ogóle —
    nie ma którędy przeciec. Odczyt mówi „czerwona" i czerwona jest na
    ekranie, choćby projekt kazał zielone światło."""
    parameters = set(inspect.signature(led_states_from_module).parameters)
    assert parameters == {"model", "image", "voltages", "leds", "traffic"}, parameters
    assert not any("rule" in p or "rgb" in p for p in parameters)

    rule_says = (0, 255, 0)                      # projekt: zielona stale
    module_shows = (255, 0, 0)                   # moduł zgłasza: czerwona
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 1},
                                    leds=_image("ADA-16", **{"1": module_shows + (255,)}))
    led = _led("ADA-16", "RGB1")
    assert states[led.ref].state == LED_ON
    assert states[led.ref].colour == module_shows != rule_says

    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    widget.set_link(True)
    widget.set_states(states)
    assert widget.led_state(led.ref).colour == module_shows


def test_a_level_of_zero_is_off_whatever_the_colour_words_say():
    """Dioda migająca w swojej ciemnej połowie okresu zgłasza poziom 0:
    na ekranie jest ZGASZONA — dokładnie jak w szafie w tej chwili."""
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 1},
                                    leds=_image("ADA-16", **{"1": (0, 0, 255, 0), "2": (0, 0, 255, 1)}))
    assert states[_led("ADA-16", "RGB1").ref].state == LED_OFF
    assert states[_led("ADA-16", "RGB1").ref].colour is None
    assert states[_led("ADA-16", "RGB2").ref].state == LED_ON
    assert states[_led("ADA-16", "RGB2").ref].colour == (0, 0, 255)


def test_an_rgb_led_cannot_be_lit_without_a_colour_and_a_colour_must_be_a_colour():
    widget = ModuleFrontWidget("KARIS-8", card_id="K1")
    widget.set_link(True)
    ai1 = _led("KARIS-8", "AI1")
    assert ai1.is_rgb
    with pytest.raises(ValueError, match="kolor"):
        widget.set_states({ai1.ref: LedState(LED_ON)})
    with pytest.raises(ValueError, match="kolor"):
        LedState(LED_ON, colour=(300, 0, 0))
    with pytest.raises(ValueError, match="kolor"):
        LedState(LED_ON, colour=(1, 2))
    widget.set_states({ai1.ref: LedState(LED_ON, colour=(0, 255, 0))})
    assert widget.led_state(ai1.ref).colour == (0, 255, 0)


def test_the_led_image_words_round_trip_and_a_short_block_is_no_reading():
    for colour in ((0, 0, 0, 0), (255, 255, 255, 255), (1, 2, 3, 4), (200, 100, 50, 25)):
        assert mc.decode_led_colour(*mc.encode_led_colour(*colour)) == colour
    spec = mc.module_spec("ADA-16")
    words = [mc.LED_BIT_RUN | mc.LED_BIT_ERR, 4] + sum((mc.encode_led_colour(10, 20, 30, 40) for _ in range(4)), [])
    image = mc.decode_led_image(words, spec)
    assert image == {"status": 3, "count": 4, "colours": {n: (10, 20, 30, 40) for n in range(1, 5)}}
    assert mc.decode_led_image(words[:-1], spec) is None, "pół bloku to nie odczyt"


# --- wnioskowane, nie odczytane ----------------------------------------------

def test_tx_rx_is_a_traffic_indicator_from_the_polling_marked_as_inferred():
    """Prawdziwe TX/RX migają z każdą ramką — w milisekundach. Tego nie
    da się odwzorować przy odpytywaniu 2-3 razy na sekundę i widok tego
    nie udaje: pokazuje „był ruch wg odpytywania", z przerywaną obwódką
    i wpisem w legendzie. Bez informacji o ruchu — nie wiadomo."""
    tx, rx = _led("ADA-16", "TX"), _led("ADA-16", "RX")
    none = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 1})
    assert none[tx.ref].state == LED_UNKNOWN and none[rx.ref].state == LED_UNKNOWN
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 1}, traffic={"tx": True, "rx": False})
    assert (states[tx.ref].state, states[tx.ref].inferred) == (LED_ON, True)
    assert (states[rx.ref].state, states[rx.ref].inferred) == (LED_OFF, True)
    assert "odpytywania" in states[tx.ref].detail

    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    widget.set_link(True)
    widget.set_states(states)
    assert widget._legend_height() > 0
    assert "TX" in widget.legend_text() and "RX" in widget.legend_text()
    assert widget.inferred_text() in widget.legend_text()


def test_the_wired_lamps_are_inferred_from_what_the_module_does_report():
    """24V, ZŁA POLARYZACJA 24 V i ZŁA POLARYZACJA COM świecą wprost
    z szyny (README renderów: firmware ich nie widzi). Ekran nie pokazuje
    ich jako zmierzonych: 24V z pomiaru 24 V w module, polaryzacja 24 V
    z faktu, że moduł odpowiada, COM z bitów odwróconego COM — wszystko
    oznaczone jako wnioskowane."""
    v24, p24, pcom = (_led("ADA-16", label) for label in ("24V", "ZŁA POLARYZACJA 24 V", "ZŁA POLARYZACJA COM"))
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: mc.STATUS_READY | mc.STATUS_COM_B_REVERSED},
                                    voltages={mc.VOLTAGE_24V: 23900})
    for led in (v24, p24, pcom):
        assert states[led.ref].inferred is True, led.label
    assert states[v24.ref].state == LED_ON
    assert states[p24.ref].state == LED_OFF and "odpowiada" in states[p24.ref].detail
    assert states[pcom.ref].state == LED_ON
    nothing = led_states_from_module("ADA-16")
    for led in (v24, p24, pcom):
        assert nothing[led.ref].state == LED_UNKNOWN, led.label


# --- CORE: odczyt pinów i układu, nie zamiar -------------------------------

def test_the_core_front_shows_what_was_read_back_not_what_was_meant():
    """Usługa płyty chciała NET = świeci; pin przeczytany z powrotem mówi
    „zgaszona". Na ekranie jest to, co pin mówi — rozjazd ma być
    widoczny, nie wygładzony. Układ LP5012 tak samo."""
    image = {"kicking": True,
             "leds": {"NET": False, "ALARM": True, "STUDIO": False, "TEMP": False, "BUS_A": True, "BUS_B": False},
             "rgb": {1: (255, 0, 0, 255), 2: (0, 255, 0, 0), 3: None, 4: (0, 0, 255, 10)},
             "v24_ok": True, "v5_ok": False, "power_ok": True,
             "traffic": {"A": {"tx": True, "rx": True}, "B": {"tx": None, "rx": None}},
             "intended": {"leds": {"NET": True, "ALARM": False}, "rgb": {1: (0, 255, 0, 255)}}}
    states = led_states_for_core(image)
    get = lambda label: states[_led("CORE", label).ref]  # noqa: E731
    assert get("NET").state == LED_OFF and get("ALARM").state == LED_ON
    assert get("RGB1").state == LED_ON and get("RGB1").colour == (255, 0, 0)
    assert get("RGB2").state == LED_OFF
    assert get("RGB3").state == LED_UNKNOWN
    assert get("RGB4").colour == (0, 0, 255)
    assert get("24V").state == LED_ON and get("24V").inferred is True
    assert get("5V").state == LED_OFF and get("5V").inferred is True
    assert get("RUN").state == LED_ON and get("RUN").inferred is True
    assert get("TX A").state == LED_ON and get("TX A").inferred is True
    assert get("TX B").state == LED_UNKNOWN
    assert get("ZŁA POLARYZACJA 24 V").state == LED_OFF and get("ZŁA POLARYZACJA 24 V").inferred is True
    widget = ModuleFrontWidget("CORE", card_id="CORE")
    widget.set_link(True)
    widget.set_states(states)


def test_core_lamps_are_unknown_while_the_watchdog_does_not_kick_and_when_the_read_failed():
    """WD_KICK stoi: płytka przejmuje diody (gasi systemowe, zapala ALARM)
    i odcina zasilanie LP5012 — EPW OS nie wie, co świeci, i tak mówi.
    Odczyt pinów, który się nie udał, to też „nie wiadomo"."""
    silent = led_states_for_core({"kicking": False, "leds": {"NET": True}, "rgb": {1: (1, 1, 1, 1)},
                                  "v24_ok": True, "v5_ok": True, "power_ok": True})
    for label in ("NET", "ALARM", "STUDIO", "TEMP", "BUS A", "BUS B", "RGB1", "RGB2", "RGB3", "RGB4"):
        assert silent[_led("CORE", label).ref].state == LED_UNKNOWN, label
    assert silent[_led("CORE", "RUN").ref].state == LED_OFF and silent[_led("CORE", "RUN").ref].inferred
    failed = led_states_for_core({"kicking": True, "leds": None, "rgb": None})
    for label in ("NET", "ALARM", "RGB1"):
        state = failed[_led("CORE", label).ref]
        assert state.state == LED_UNKNOWN and "nie udał" in state.detail, label
    assert {s.state for s in led_states_for_core({}).values()} <= {LED_UNKNOWN, LED_OFF}
    assert {s.state for s in led_states_for_core(None).values()} == {LED_UNKNOWN}


# --- opis frontu przeciwko renderom -----------------------------------------

_RENDER_MODELS = {"CORE": "CORE", "ADA-16": "ADA-16", "KARIS-8": "KARIS-8", "ADA-SEC": "ADA Secure"}


def _render(model):
    data = json.loads(_RENDERS.read_text(encoding="utf-8"))
    return data["moduly"][_RENDER_MODELS[model]]


@pytest.mark.skipif(not _RENDERS.is_file(), reason="renderów frontów nie ma w tym drzewie")
@pytest.mark.parametrize("model", sorted(_RENDER_MODELS))
def test_the_front_description_names_the_same_lamps_as_the_render(model):
    """Te same oznaczenia z płytki (D213), tyle samo diod, te same
    rodzaje: dioda, którą render ma jako RGB, jest w katalogu RGB. Różnica
    tu to różnica między tym, co program narysuje, a tym, co stoi
    w szafie — poprawia się opis, nie render."""
    render = _render(model)
    panel = mc.front_panel(model)
    by_ref = {led.ref: led for led in panel.leds}
    assert sorted(by_ref) == sorted(d["ref"] for d in render["diody"]), model
    assert len(panel.leds) == len(render["diody"])
    for lamp in render["diody"]:
        led = by_ref[lamp["ref"]]
        assert led.is_rgb == (lamp["rodzaj"] == "RGB"), (model, lamp["ref"], led.label)
        if not led.is_rgb:
            colour = {"zielony": "GREEN", "żółty": "YELLOW", "czerwony": "RED"}[lamp["kolor"]]
            assert led.color == colour, (model, lamp["ref"], led.label)
    assert panel.board == render["plytka"]


@pytest.mark.skipif(not _RENDERS.is_file(), reason="renderów frontów nie ma w tym drzewie")
@pytest.mark.parametrize("model", sorted(_RENDER_MODELS))
def test_the_lamps_sit_in_the_same_order_on_the_description_as_on_the_render(model):
    """Położenie w katalogu jest w milimetrach płytki, na renderze w
    ułamkach obrazu z obudową — liczb nie da się porównać wprost, ale
    KOLEJNOŚĆ da się: lewo-prawo w każdym rzędzie i góra-dół rzędów.
    Rząd przesunięty o jedną diodę wyszedłby tu, nie na oglądaniu."""
    render = _render(model)
    panel = mc.front_panel(model)
    positions = {d["ref"]: (d["x"], d["y"]) for d in render["diody"]}
    for a in panel.leds:
        for b in panel.leds:
            if a is b:
                continue
            (xa, ya), (xb, yb) = positions[a.ref], positions[b.ref]
            if abs(ya - yb) < 0.02 and abs(a.y_mm - b.y_mm) < 2.0:
                assert (xa < xb) == (a.x_mm < b.x_mm), (model, a.label, b.label)
            elif abs(ya - yb) >= 0.02 and abs(a.y_mm - b.y_mm) >= 2.0:
                assert (ya < yb) == (a.y_mm < b.y_mm), (model, a.label, b.label)


def test_the_front_has_exactly_as_many_channel_lamps_as_the_module_has_channels_still():
    """Dowód z zadania, ponownie: po zmianie źródeł liczba diod kanałowych
    nadal pochodzi z liczby kanałów modułu."""
    for model, prefix, kind in (("ADA-16", "DI", "DI"), ("ADA-16", "DO", "DO"), ("KARIS-8", "AI", "AI")):
        assert len(mc.front_panel(model).channel_leds(prefix)) == mc.module_spec(model).channel_kinds[kind]
    assert len(mc.front_panel("ADA-SEC").channel_leds("LINE")) == mc.SEC_LINE_COUNT
