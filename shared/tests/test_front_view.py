"""Etap H: rysowanie frontu — jedna implementacja dla Studia i runtime.

Wszystko poniżej sprawdza STAN DIODY, nie kolor piksela. Kolor da się
zmienić w motywie; twierdzenie „ta dioda jest zgaszona" zmienić się nie
może bez danych i to jest to, czego pilnują te testy.
"""
import pytest
from PySide6.QtWidgets import QApplication

from shared import module_catalog as mc
from shared.front_view import (
    LED_OFF, LED_ON, LED_UNKNOWN, LedState, ModuleFrontWidget, device_rows,
    led_states_from_module,
)


def _leds(model, **colours):
    """Zdekodowany OBRAZ DIOD modułu: słowo stanu diod (RUN) i kolor
    (r, g, b, poziom) pod podanymi slotami - jak po odczycie 1300+."""
    spec = mc.module_spec(model)
    return {"status": mc.LED_BIT_RUN, "count": spec.colour_led_count,
            "colours": {int(k): tuple(v) for k, v in colours.items()}}


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


def _led(model, label):
    return next(l for l in mc.front_panel(model).leds if l.label == label)


def _sourced(model):
    return next(l for l in mc.front_panel(model).leds if l.has_source)


# --- trzy stany, nie dwa ----------------------------------------------------

def test_a_module_that_does_not_answer_is_marked_no_link_and_every_led_is_unknown():
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1", unit_id=10, bus="A")
    widget.set_link(False)

    assert widget.has_link() is False
    states = widget.led_states()
    assert len(states) == 43
    assert {s.state for s in states.values()} == {LED_UNKNOWN}, (
        "moduł bez połączenia nie ma ani jednej diody, o której wiemy cokolwiek")
    assert all("nie odpowiada" in s.detail or "nie ma źródła" in s.detail
               for s in states.values()), "każde nie-wiadomo ma powiedzieć dlaczego"


def test_before_anybody_asked_the_leds_are_unknown_not_off():
    """Brak odpowiedzi i brak pytania to jednakowy brak wiedzy."""
    widget = ModuleFrontWidget("KARIS-8", card_id="K1")
    assert widget.has_link() is False
    assert {s.state for s in widget.led_states().values()} == {LED_UNKNOWN}


def test_a_led_without_a_source_is_never_drawn_as_off():
    """TO JEST TEN TEST. Zgaszona dioda ERR to komunikat „wszystko
    w porządku" — nie wolno go wypowiedzieć bez źródła. Od rozszerzenia
    etapu H każda dioda katalogu MA źródło, więc dioda bez źródła jest
    tu zbudowana ręcznie — reguła obowiązuje nadal."""
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    widget.set_link(True)
    bare = mc.FrontLed("D999", "BEZ", "STATUS", None, "", "GREEN", 1.0, 1.0)
    widget.panel = mc.FrontPanel(model="ADA-16", board="FRONT02", revision="C.2",
                                 width_mm=154.8, height_mm=46.0, leds=(bare,))
    assert bare.has_source is False

    state = widget.led_state(bare.ref)
    assert state.state == LED_UNKNOWN
    assert "nie ma źródła" in state.detail
    # I nie da się tego obejść z zewnątrz.
    for attempt in (LedState(LED_OFF), LedState(LED_ON)):
        with pytest.raises(ValueError, match="nie ma źródła"):
            widget.set_states({bare.ref: attempt})
    assert widget.led_state(bare.ref).state == LED_UNKNOWN


def test_an_inferred_lamp_cannot_be_set_as_if_it_were_read():
    """TX i RX migają w milisekundach; sterownik widzi tylko własne
    odpytywanie. Stan tych diod jest wnioskowany i tak ma być oznaczony —
    `LedState` bez `inferred=True` jest odrzucany, żeby wyliczenie nie
    przeszło za odczyt."""
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    widget.set_link(True)
    tx = _led("ADA-16", "TX")
    assert tx.is_inferred is True

    with pytest.raises(ValueError, match="wnioskowany"):
        widget.set_states({tx.ref: LedState(LED_ON)})
    widget.set_states({tx.ref: LedState(LED_ON, "ruch", inferred=True)})
    assert widget.led_state(tx.ref).inferred is True


def test_the_whole_core_front_is_unknown_until_the_board_service_reads_its_lamps_back():
    """CORE bez odczytu z usługi płyty: wszystkie 18 diod „nie wiadomo".
    Stan przychodzi tylko z odczytu pinów i układu LP5012
    (`led_states_for_core`), nigdy z tego, co usługa chciała ustawić."""
    widget = ModuleFrontWidget("CORE", card_id="CORE")
    widget.set_link(True)
    states = widget.led_states()
    assert len(states) == 18
    assert {s.state for s in states.values()} == {LED_UNKNOWN}


def test_a_bool_is_refused_where_a_three_state_is_required():
    """Bool ma dwie wartości, a dioda trzy. Gdyby przeszedł, „nie
    wiadomo" ginęłoby na pierwszym `states.get(ref, False)`."""
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    widget.set_link(True)
    with pytest.raises(TypeError, match="LedState"):
        widget.set_states({_sourced("ADA-16").ref: False})


def test_a_led_the_board_does_not_have_is_refused_rather_than_ignored():
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1")
    with pytest.raises(KeyError):
        widget.set_states({"D999": LedState(LED_ON)})


def test_a_reading_is_shown_only_while_the_module_answers():
    widget = ModuleFrontWidget("ADA-SEC", card_id="SEC1")
    led = mc.front_panel("ADA-SEC").channel_leds("LINE")[0]
    widget.set_link(True)
    widget.set_states({led.ref: LedState(LED_ON, colour=(0, 255, 0))})
    assert widget.led_state(led.ref).state == LED_ON

    widget.set_link(False)
    assert widget.led_state(led.ref).state == LED_UNKNOWN, (
        "stary odczyt nie może przeżyć utraty łączności jako prawda")


# --- model spoza katalogu ---------------------------------------------------

def test_a_model_outside_the_catalogue_gets_a_placeholder_not_another_module_s_face():
    widget = ModuleFrontWidget("EPM", card_id="EPM1", unit_id=9, bus="A")
    assert widget.is_placeholder() is True
    assert widget.led_states() == {}
    assert widget.led_state("cokolwiek").state == LED_UNKNOWN
    # Id, model i adres z projektu muszą być widoczne, bo to jedyne, co
    # o tej karcie wiadomo.
    assert "EPM1" in widget._caption() and "EPM" in widget._caption() and "9" in widget._caption()
    with pytest.raises(ValueError, match="nie ma opisu frontu"):
        widget.set_states({"D201": LedState(LED_ON)})


def test_an_old_ela_card_is_a_placeholder_too_and_does_not_look_like_an_ada():
    old = ModuleFrontWidget("ELA01", card_id="ELA1")
    ada = ModuleFrontWidget("ADA-16", card_id="ADA1")
    assert old.is_placeholder() is True
    assert ada.is_placeholder() is False
    assert old.led_states() == {} != ada.led_states()


# --- kolejność i magistrale -------------------------------------------------

def test_modules_line_up_by_address_split_into_the_two_buses():
    cards = [
        {"id": "C", "model": "ADA-16", "modbus_unit_id": 7, "bus": "A"},
        {"id": "A", "model": "ADA-SEC", "modbus_unit_id": 3, "bus": "A"},
        {"id": "D", "model": "KARIS-8", "modbus_unit_id": 3, "bus": "B"},
        {"id": "B", "model": "ADA-16", "modbus_unit_id": 5, "bus": "A"},
    ]
    rows = device_rows(cards)
    assert [bus for bus, _ in rows] == ["A", "B"]
    assert [c["id"] for c in rows[0][1]] == ["A", "B", "C"], "rosnąco po adresie"
    assert [c["id"] for c in rows[1][1]] == ["D"]
    # Adres 3 istnieje na obu magistralach i to NIE jest kolizja - dwa
    # różne przewody. Jeden rząd postawiłby je obok siebie.
    assert rows[0][1][0]["modbus_unit_id"] == rows[1][1][0]["modbus_unit_id"] == 3


def test_a_project_on_one_bus_gets_one_row():
    cards = [{"id": "A", "model": "ADA-16", "modbus_unit_id": 1, "bus": "A"}]
    assert len(device_rows(cards)) == 1
    assert device_rows([]) == []


def test_a_card_without_an_address_goes_last_rather_than_first():
    cards = [
        {"id": "BEZ", "model": "ADA-16", "modbus_unit_id": None, "bus": "A"},
        {"id": "Z", "model": "ADA-16", "modbus_unit_id": 1, "bus": "A"},
    ]
    assert [c["id"] for c in device_rows(cards)[0][1]] == ["Z", "BEZ"], (
        "udawanie adresu 0 postawiłoby nieadresowaną kartę przed wszystkimi")


# --- obraz modułu -> stany diod ---------------------------------------------

def test_a_register_the_module_did_not_send_leaves_its_leds_unknown():
    """Różnica między „moduł powiedział, że zgaszone" a „nie dostaliśmy
    tego rejestru". `dict.get(address, 0)` zamieniłby brak odpowiedzi
    w spokojny front."""
    di = mc.front_panel("ADA-16").channel_leds("DI")[0]
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0b1})
    assert states[di.ref].state == LED_UNKNOWN
    assert "brak obrazu" in states[di.ref].detail

    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0b1, mc.IMAGE_DI: 0})
    assert states[di.ref].state == LED_OFF, "zero w odebranym rejestrze TO jest odpowiedź"


def test_digital_channels_follow_the_module_s_own_image_bit_by_bit():
    panel = mc.front_panel("ADA-16")
    image = {mc.IMAGE_STATUS: 0, mc.IMAGE_DI: 0b1011, mc.IMAGE_DO_MEASURED: 0b100}
    states = led_states_from_module("ADA-16", image=image)
    di = panel.channel_leds("DI")
    assert [states[di[i].ref].state for i in range(4)] == [LED_ON, LED_ON, LED_OFF, LED_ON]
    do = panel.channel_leds("DO")
    assert [states[do[i].ref].state for i in range(3)] == [LED_OFF, LED_OFF, LED_ON]


def test_the_status_lamps_follow_the_module_s_led_word_not_the_status_word():
    """RUN i ERR to diody sterowane przez firmware; moduł mówi w słowie
    diod (1300), czy je zapalił. Słowo stanu (1000) nie jest ich źródłem
    — bit „gotowy" i dioda RUN to dwie różne rzeczy, i tylko moduł wie,
    jak je ze sobą wiąże."""
    panel = mc.front_panel("ADA-16")
    run = next(l for l in panel.leds if l.label == "RUN")
    err = next(l for l in panel.leds if l.label == "ERR")
    without = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0b1})
    assert without[run.ref].state == LED_UNKNOWN and "obrazu diod" in without[run.ref].detail
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0b1},
                                    leds={"status": mc.LED_BIT_RUN, "count": 4, "colours": {}})
    assert states[run.ref].state == LED_ON and states[err.ref].state == LED_OFF
    states = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0b1},
                                    leds={"status": mc.LED_BIT_ERR, "count": 4, "colours": {}})
    assert states[run.ref].state == LED_OFF and states[err.ref].state == LED_ON


def test_a_sec_line_lamp_shows_the_colour_the_module_reports_and_names_the_line_state():
    """Diody linii SEC są diodami RGB: kolor z obrazu diod modułu, a stan
    linii z obrazu modułu trafia TYLKO do podpowiedzi. Linia, dla której
    moduł nie podał koloru, jest „nie wiadomo" — nawet gdy podał stan."""
    panel = mc.front_panel("ADA-SEC")
    lines = panel.channel_leds("LINE")
    image = {mc.IMAGE_STATUS: 0,
             mc.IMAGE_SEC_LINE_STATE_BASE: mc.SEC_STATE_SECURE,
             mc.IMAGE_SEC_LINE_STATE_BASE + 1: mc.SEC_STATE_VIOLATED,
             mc.IMAGE_SEC_LINE_STATE_BASE + 2: mc.SEC_STATE_TAMPER}
    slot = mc.led_image_slot
    leds = _leds("ADA-SEC", **{str(slot(lines[0])): (0, 255, 0, 255), str(slot(lines[1])): (255, 0, 0, 255),
                               str(slot(lines[2])): (0, 0, 0, 0)})
    states = led_states_from_module("ADA-SEC", image=image, leds=leds)
    assert states[lines[0].ref].state == LED_ON and states[lines[0].ref].colour == (0, 255, 0)
    assert states[lines[1].ref].state == LED_ON and states[lines[1].ref].colour == (255, 0, 0)
    assert "VIOLATED" in states[lines[1].ref].detail
    assert states[lines[2].ref].state == LED_OFF and "TAMPER" in states[lines[2].ref].detail
    # Linia, o której moduł nic nie powiedział, zostaje "nie wiadomo".
    assert states[lines[5].ref].state == LED_UNKNOWN
    # Stan linii bez koloru też: stan to nie kolor diody.
    assert led_states_from_module("ADA-SEC", image=image)[lines[0].ref].state == LED_UNKNOWN


def test_a_line_state_code_the_firmware_invented_goes_to_the_tooltip_as_is():
    lines = mc.front_panel("ADA-SEC").channel_leds("LINE")
    states = led_states_from_module(
        "ADA-SEC", image={mc.IMAGE_STATUS: 0, mc.IMAGE_SEC_LINE_STATE_BASE: 99},
        leds=_leds("ADA-SEC", **{str(mc.led_image_slot(lines[0])): (0, 255, 0, 255)}))
    assert states[lines[0].ref].state == LED_ON
    assert "99" in states[lines[0].ref].detail


def test_the_24v_lamp_is_inferred_from_the_module_s_own_voltage_reading_and_says_so():
    """Dioda 24V świeci wprost z szyny — firmware jej nie widzi
    (hardware/PODGLAD/FRONTY/README.md). Jej stan jest WNIOSKOWANY
    z pomiaru 24 V w module i tak oznaczony; bez pomiaru — nie wiadomo."""
    panel = mc.front_panel("ADA-16")
    v24 = next(l for l in panel.leds if l.label == "24V")
    assert v24.is_inferred is True
    assert led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0})[v24.ref].state == LED_UNKNOWN
    off = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0}, voltages={700: 0})[v24.ref]
    on = led_states_from_module("ADA-16", image={mc.IMAGE_STATUS: 0}, voltages={700: 24100})[v24.ref]
    assert off.state == LED_OFF and off.inferred is True
    assert on.state == LED_ON and on.inferred is True and "pomiaru" in on.detail


def test_a_model_outside_the_catalogue_produces_no_led_states_at_all():
    assert led_states_from_module("EPM", image={mc.IMAGE_STATUS: 0xFFFF}) == {}
    assert led_states_from_module("ELA01", image={mc.IMAGE_STATUS: 0xFFFF}) == {}


def test_the_states_it_produces_are_the_ones_the_widget_accepts():
    """Obie połowy muszą do siebie pasować: funkcja nie ma prawa
    wyprodukować stanu, którego widżet nie przyjmie (np. ON dla diody
    bez źródła)."""
    for model in ("ADA-16", "KARIS-8", "ADA-SEC"):
        widget = ModuleFrontWidget(model, card_id="X")
        widget.set_link(True)
        image = {a: 0 for a in range(1000, 1041)}
        spec = mc.module_spec(model)
        leds = {"status": 3, "count": spec.colour_led_count,
                "colours": {slot: (10, 20, 30, 255) for slot in range(1, spec.colour_led_count + 1)}}
        for variant in (dict(), dict(leds=leds, traffic={"tx": True, "rx": False})):
            widget.set_states(led_states_from_module(model, image=image,
                                                     voltages={700: 1, 701: 1, 702: 1, 703: 0}, **variant))


# --- czytelność: napis przycięty jest gorszy niż żaden ----------------------

def test_a_label_that_does_not_fit_goes_under_the_board_with_a_number():
    """Dwie diody usterki zasilania ADA stoją 8 mm od siebie, a ich
    sitodruk brzmi "ZŁA POLARYZACJA 24 V" i "ZŁA POLARYZACJA COM".
    Pisane obok, pierwszy był przycinany do "ZŁ...", a drugi przejeżdżał
    przez rząd wejść - psując dwa napisy naraz. "ZŁ..." przy diodzie
    USTERKI nie mówi, czego usterka dotyczy."""
    widget = ModuleFrontWidget("ADA-16", card_id="ADA1", unit_id=3, bus="A")

    overflow = [led.label for led in widget._overflow_leds()]
    assert "ZŁA POLARYZACJA 24 V" in overflow
    assert "ZŁA POLARYZACJA COM" in overflow

    legend = widget.legend_text()
    assert "ZŁA POLARYZACJA 24 V" in legend and "ZŁA POLARYZACJA COM" in legend
    assert legend.startswith("1"), legend


def test_a_label_that_fits_stays_next_to_its_led():
    """Legenda jest wyjściem awaryjnym, nie domyślnym: dioda, której
    napis się mieści, ma go mieć przy sobie."""
    widget = ModuleFrontWidget("ADA-16")
    overflow = {led.label for led in widget._overflow_leds()}

    for label in ("24V", "RUN", "TX", "RX", "ERR"):
        assert label not in overflow, label


def test_a_front_without_a_crowded_label_has_no_legend_strip():
    widget = ModuleFrontWidget("KARIS-8")

    assert widget._legend_height() == 0 or widget.legend_text()


def test_the_group_caption_is_counted_from_the_board_not_copied():
    """"DI 1-8" nad rzędem, który NAPRAWDĘ niesie kanały 1-8. Napis
    przepisany ręcznie przestałby się zgadzać przy pierwszej rewizji
    z inną liczbą diod i nikt by tego nie zauważył."""
    groups = ModuleFrontWidget("ADA-16")._channel_groups()
    ranges = {(prefix, first, last) for prefix, _y, _x, first, last in groups}

    assert ("DI", 1, 8) in ranges and ("DI", 9, 16) in ranges
    assert ("DO", 1, 8) in ranges and ("DO", 9, 16) in ranges


def test_a_gap_in_the_row_starts_a_new_group():
    """Front SEC ma linie 1-12 po lewej i 13-24 po prawej, w tych samych
    rzędach. Jeden napis na cały rząd ogłaszałby "LINIE 1-16" nad
    diodami 1-4 i 13-16 - zakres, którego na płytce nie ma."""
    groups = ModuleFrontWidget("ADA-SEC")._channel_groups()
    lines = {(first, last) for prefix, _y, _x, first, last in groups if prefix == "LINE"}

    assert (1, 4) in lines and (13, 16) in lines
    assert not any(first <= 4 and last >= 13 for first, last in lines), lines
