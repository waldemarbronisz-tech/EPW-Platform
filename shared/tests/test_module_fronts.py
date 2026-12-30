"""Etap H: opis frontów w katalogu, trzymany przy płytce.

Te testy mają PADAĆ, gdy ktoś zmieni liczbę kanałów modułu i zapomni
o froncie - po to opis frontu jest danymi, a nie obrazkiem. Obrazek nie
potrafi powiedzieć, że jest nieaktualny.

Liczby pochodzą z plików `.kicad_pcb` płytek frontowych (`hardware/`,
gałąź `feature/sprzet-i-mapa-rejestrow`). Nic tu nie jest sprawdzone na
sprzęcie - płytek nie ma.
"""
import re

import pytest

from shared import module_catalog as mc


FRONT_MODELS = ("CORE", "ADA-16", "KARIS-8", "ADA-SEC")


def test_every_catalogue_model_has_a_front_and_core_has_one_too():
    for model in mc.MODELS:
        assert mc.front_panel(model) is not None, f"model {model} nie ma opisu frontu"
    assert mc.front_panel(mc.FRONT_CORE) is not None
    assert set(mc.FRONTS) == set(FRONT_MODELS)


def test_a_model_outside_the_catalogue_has_no_front_and_never_borrows_another_s():
    """Zastępczy prostokąt bierze się stąd: None znaczy „nie wiem, jak to
    wygląda". Gdyby EPM dostał front ADA, ktoś w szafie szukałby diody,
    której tam nie ma."""
    for unknown in ("EPM", "ADA", "ADA01", "ELA01", "ADA-17", "", None, "cokolwiek"):
        assert mc.front_panel(unknown) is None, f"{unknown!r} nie ma prawa mieć frontu"


@pytest.mark.parametrize("model, prefix, kind", [
    ("ADA-16", "DI", "DI"),
    ("ADA-16", "DO", "DO"),
    ("KARIS-8", "AI", "AI"),
])
def test_the_front_has_exactly_as_many_channel_leds_as_the_module_has_channels(model, prefix, kind):
    """TO JEST TEN TEST. Zmiana liczby kanałów w katalogu bez poprawienia
    frontu kończy się tutaj, a nie na oglądaniu płytki w szafie."""
    spec = mc.module_spec(model)
    panel = mc.front_panel(model)
    expected = spec.channel_kinds[kind]
    leds = panel.channel_leds(prefix)
    assert len(leds) == expected, (
        f"{model}: moduł ma {expected} kanałów {kind}, a front opisuje {len(leds)} diod")
    assert [led.channel for led in leds] == list(range(1, expected + 1)), (
        f"{model}: numery kanałów diod {prefix} nie są kompletne 1..{expected}")


def test_ada_secure_has_one_led_per_line_and_the_count_follows_the_module():
    panel = mc.front_panel(mc.MODEL_SEC)
    leds = panel.channel_leds("LINE")
    assert len(leds) == mc.SEC_LINE_COUNT == 24
    assert len(leds) == mc.module_spec(mc.MODEL_SEC).channel_kinds["DI"]
    assert [led.channel for led in leds] == list(range(1, 25))
    assert [led.label for led in leds[:3]] == ["LINIA 1", "LINIA 2", "LINIA 3"]


def test_every_board_has_its_four_rgb_leds():
    for model in FRONT_MODELS:
        rgb = mc.front_panel(model).leds_of_kind("RGB")
        assert len(rgb) == mc.RGB_COUNT == 4, f"{model}: {len(rgb)} diod RGB zamiast 4"
        assert sorted(led.channel for led in rgb) == [1, 2, 3, 4]


def test_every_led_has_a_source_and_the_inferred_ones_are_exactly_the_declared_set():
    """Rozszerzenie etapu H: każda dioda na każdym froncie ma źródło —
    odczytane z obrazu modułu albo WNIOSKOWANE i tak oznaczone. Lista
    wnioskowanych ma być DOKŁADNIE ta (diody zasilane wprost z szyny,
    których firmware nie widzi, i TX/RX migające w milisekundach), a nie
    rosnąć po cichu, gdy ktoś doda diodę i da jej "wnioskowane", bo tak
    było najprościej."""
    for model in FRONT_MODELS:
        without = [led.label for led in mc.front_panel(model).leds if not led.has_source]
        assert without == [], f"{model}: diody bez źródła: {without}"
    inferred = {model: sorted(led.label for led in mc.front_panel(model).leds if led.is_inferred)
                for model in FRONT_MODELS}
    assert inferred["ADA-16"] == ["24V", "RX", "TX", "ZŁA POLARYZACJA 24 V", "ZŁA POLARYZACJA COM"]
    assert inferred["KARIS-8"] == ["24V", "RX", "TX", "ZŁA POLARYZACJA 24 V"]
    assert inferred["ADA-SEC"] == ["24V", "RX", "TX", "ZŁA POLARYZACJA 24 V"]
    assert inferred["CORE"] == ["24V", "5V", "RUN", "RX A", "RX B", "TX A", "TX B", "ZŁA POLARYZACJA 24 V"]


def test_every_source_is_one_the_renderer_knows_how_to_read():
    for model in FRONT_MODELS:
        for led in mc.front_panel(model).leds:
            if not led.has_source:
                continue
            kind = mc.led_source_kind(led)
            assert kind in mc.LED_SOURCES, f"{model}/{led.ref}: nieznane źródło {led.source!r}"
            assert mc.led_source_index(led) is not None, (
                f"{model}/{led.ref}: źródło {led.source!r} bez liczby")


def test_a_led_word_bit_source_points_inside_the_led_word():
    for model in FRONT_MODELS:
        for led in mc.front_panel(model).leds:
            if mc.led_source_kind(led) == "LEDBIT":
                bit = mc.led_source_index(led)
                assert 0 <= bit <= 15, f"{model}/{led.ref}: bit {bit} poza słowem diod"


def test_every_colour_led_has_a_slot_in_the_led_image_and_the_slots_are_the_block():
    """Każda dioda RGB (ogólna, kanał KARIS, linia SEC) ma miejsce w bloku
    obrazu diod 1300+, sloty są kolejne od 1 i jest ich tyle, ile mówi
    katalog — żeby moduł i sterownik liczyli ten sam blok."""
    for model in ("ADA-16", "KARIS-8", "ADA-SEC"):
        spec = mc.module_spec(model)
        slots = sorted(mc.led_image_slot(led) for led in mc.front_panel(model).leds if led.is_rgb)
        assert slots == list(range(1, spec.colour_led_count + 1)), f"{model}: {slots}"
        assert spec.leds_block == (mc.LEDS_BASE, 2 + 2 * spec.colour_led_count)
    assert mc.module_spec("ADA-16").colour_led_count == 4
    assert mc.module_spec("KARIS-8").colour_led_count == 12
    assert mc.module_spec("ADA-SEC").colour_led_count == 28


def test_board_designators_are_unique_and_look_like_designators():
    for model in FRONT_MODELS:
        refs = [led.ref for led in mc.front_panel(model).leds]
        assert len(refs) == len(set(refs)), f"{model}: powtórzone oznaczenie diody"
        for ref in refs:
            assert re.fullmatch(r"D\d+", ref), f"{model}: {ref!r} nie wygląda na oznaczenie z płytki"


def test_no_led_sits_outside_its_own_board():
    """Pozycje pochodzą z płytki; dioda poza obrysem znaczyłaby, że opis
    i płytka rozjechały się przy przepisywaniu."""
    for model in FRONT_MODELS:
        panel = mc.front_panel(model)
        for led in panel.leds:
            assert 0 <= led.x_mm <= panel.width_mm, f"{model}/{led.ref}: x={led.x_mm}"
            assert 0 <= led.y_mm <= panel.height_mm, f"{model}/{led.ref}: y={led.y_mm}"


def test_the_boards_are_named_and_revisioned_the_way_the_hardware_is():
    """Rewizje z hardware/README.md (gałąź sprzętowa scalona do tej):
    FRONT01 B.2, FRONT02 C.2, FRONT03 A.2, FRONT04 A.2. Opis miał A/C/A/A
    — poprawiony opis, nie render."""
    assert (mc.front_panel("CORE").board, mc.front_panel("CORE").revision) == ("FRONT01", "B.2")
    assert (mc.front_panel("ADA-16").board, mc.front_panel("ADA-16").revision) == ("FRONT02", "C.2")
    assert (mc.front_panel("KARIS-8").board, mc.front_panel("KARIS-8").revision) == ("FRONT03", "A.2")
    assert (mc.front_panel(mc.MODEL_SEC).board, mc.front_panel(mc.MODEL_SEC).revision) == ("FRONT04", "A.2")
    for model in FRONT_MODELS:
        assert re.fullmatch(r"[A-Z](\.\d+)?", mc.front_panel(model).revision)


def test_a_channel_led_always_names_its_channel_and_a_status_led_never_does():
    for model in FRONT_MODELS:
        for led in mc.front_panel(model).leds:
            if led.kind == "CHANNEL":
                assert led.channel is not None, f"{model}/{led.ref}: kanałowa bez numeru"
            elif led.kind == "STATUS":
                assert led.channel is None, f"{model}/{led.ref}: stanowa z numerem kanału"


def test_the_core_front_carries_the_lamps_the_board_really_has():
    """Lista z płytki, nie z pamięci: cztery zasilania/stan, trzy
    systemowe, po trzy na magistralę, zła polaryzacja i cztery RGB."""
    labels = {led.label for led in mc.front_panel("CORE").leds}
    for expected in ("24V", "5V", "RUN", "ALARM", "NET", "STUDIO", "TEMP",
                     "BUS A", "TX A", "RX A", "BUS B", "TX B", "RX B"):
        assert expected in labels, f"brak diody {expected} na froncie CORE"
    assert any("POLARYZACJA" in label for label in labels)


def test_the_ada_front_distinguishes_the_two_reverse_polarity_lamps():
    """ADA ma dwie: 24 V i COM. Jedna byłaby cichym zgubieniem drugiej."""
    labels = [led.label for led in mc.front_panel("ADA-16").leds if "POLARYZACJA" in led.label]
    assert sorted(labels) == ["ZŁA POLARYZACJA 24 V", "ZŁA POLARYZACJA COM"]
