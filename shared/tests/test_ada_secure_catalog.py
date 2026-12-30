"""Etap B, "pięć płytek": ADA Secure (SEC01 rev. A) w katalogu modułów,
w formacie projektu i w nastawach.

Nic poniżej nie jest sprawdzone na sprzęcie — płytki i firmware nie ma.
To jest sprawdzenie, że kontrakt z `shared/docs/MODULE_REGISTER_MAP.md`
jest tym samym, co liczy kod: te testy padną, gdy jedno z dwóch ruszy
bez drugiego.
"""
import dataclasses

import pytest

from shared import module_catalog as mc
from shared.project_format import (
    Card, Line, Point, Project, ProjectMetadata, Zone, duplicate_unit_ids,
    load_project, required_schema_version, save_project, settings_hash,
)


def _project(**overrides):
    project = Project(metadata=ProjectMetadata(name="Obiekt testowy"))
    for name, value in overrides.items():
        setattr(project, name, value)
    return project


def _sec_card(**overrides):
    fields = dict(id="SEC1", model="ADA-SEC", channel_kinds={"DI": 24}, modbus_unit_id=3)
    fields.update(overrides)
    return Card(**fields)


# --- katalog ----------------------------------------------------------------

def test_ada_sec_is_type_3_with_24_lines_and_no_other_channel_kinds():
    spec = mc.module_spec("ADA-SEC")
    assert spec is not None, "ADA-SEC musi być w katalogu"
    assert spec.type_code == 3, "rejestr 902: 1 = ADA-16, 2 = KARIS-8, 3 = ADA-SEC"
    assert spec.channel_kinds == {"DI": 24}
    assert spec.di_count == 24
    # Wyjścia zasilania czujek i sygnalizatorów NIE są kanałami projektu -
    # nie wolno ich wpuścić do channel_kinds jako DO, bo wtedy rodziłyby
    # punkty w rejestrze punktów i dałoby się na nich postawić aparat.
    assert "DO" not in spec.channel_kinds
    assert "AO" not in spec.channel_kinds


def test_the_old_ada_card_is_still_not_a_catalog_model():
    """Stare projekty: `ADA` bez przyrostka to karta 16 DO + 8 AO, inny
    moduł. Gdyby `ADA-SEC` zaczął się pod nią podszywać, stary projekt
    zacząłby znaczyć co innego, niż znaczył."""
    assert mc.module_spec("ADA") is None
    assert mc.module_spec("ADA-SEC") is not None
    assert mc.normalize_model("ADA") != mc.MODEL_SEC


def test_epm_is_blocked_and_deliberately_outside_the_catalogue():
    assert mc.module_spec("EPM") is None
    assert mc.MODEL_EPM == "EPM"
    assert "BLOCKED" in mc.EPM_BLOCKED and "MISSING SOURCE" in mc.EPM_BLOCKED
    assert mc.MODEL_EPM not in mc.CATALOG


@pytest.mark.parametrize("unit, ok", [(0, False), (1, True), (4, True), (7, True),
                                      (8, False), (9, False), (127, False),
                                      (None, False), (True, False), ("3", False)])
def test_sec_answers_only_on_addresses_1_to_7(unit, ok):
    """S301 to trzy mikroprzełączniki, więc 1-7 to wszystko, czym moduł
    może być; 8 jest adresem fabrycznym/serwisowym."""
    assert mc.valid_sec_unit_id(unit) is ok


def test_sec_image_and_settings_blocks_do_not_collide_with_the_other_models():
    sec = mc.module_spec("ADA-SEC")
    for other_model in ("ADA-16", "KARIS-8"):
        other = mc.module_spec(other_model)
        sec_settings = {a for start, count in sec.settings_blocks
                        for a in range(start, start + count)}
        other_settings = {a for start, count in other.settings_blocks
                          for a in range(start, start + count)}
        shared_addresses = sec_settings & other_settings
        # Blok wspólny (300-303) jest wspólny celowo: wersja układu
        # i czas utraty łączności są te same dla każdego modułu.
        assert shared_addresses == set(range(mc.SETTINGS_BASE, mc.SETTINGS_BASE + 4)), (
            f"ADA-SEC dzieli z {other_model} rejestry nastaw poza blokiem wspólnym: "
            f"{sorted(shared_addresses - set(range(mc.SETTINGS_BASE, mc.SETTINGS_BASE + 4)))}"
        )
    # Diody linii SEC muszą leżeć poza filtrami AI KARIS-8 (830-837).
    last_sec_led = mc.RGB_SEC_LINE_BASE + mc.RGB_STRIDE * (mc.SEC_LINE_COUNT - 1) + mc.RGB_STRIDE - 1
    assert mc.RGB_SEC_LINE_BASE > mc.SETTINGS_AI_FILTER_BASE + 7, (
        "baza diod linii weszłaby na filtry AI KARIS-8")
    assert last_sec_led < 1300


def test_line_state_names_are_the_runtime_s_own_words():
    """Mapa i `intrusion_manager.LineState` mają mówić jednym słownikiem -
    inaczej ekran pokaże inny stan, niż zgłosił moduł."""
    assert mc.SEC_STATE_NAMES == {
        0: "SECURE", 1: "VIOLATED", 2: "TAMPER", 3: "SHORT",
        4: "FAULT_OPEN", 5: "UNDETERMINED",
    }
    # Stan 5 jest stanem "nie wiem", nie "dozorowana": zła jakość tagu,
    # nigdy spokojny obiekt tam, gdzie leży komunikacja.
    assert mc.SEC_STATE_NAMES[mc.SEC_STATE_UNDETERMINED] == "UNDETERMINED"
    assert mc.SEC_STATE_SECURE != mc.SEC_STATE_UNDETERMINED


# --- typ linii --------------------------------------------------------------

@pytest.mark.parametrize("line_kwargs, expected, label", [
    (dict(normal_state="NC"), mc.SEC_LINE_NC, "NC"),
    (dict(normal_state="NO"), mc.SEC_LINE_NO, "NO"),
    (dict(input_mode="PARAMETRIZED", parametrization="EOL"), mc.SEC_LINE_EOL, "EOL"),
    (dict(input_mode="PARAMETRIZED", parametrization="DEOL"), mc.SEC_LINE_2EOL, "2EOL"),
])
def test_the_project_s_own_line_description_becomes_the_module_s_line_type(line_kwargs, expected, label):
    line = Line(id="L", name="L", zone_id="Z", tag="SEC1.DI.1", **line_kwargs)
    assert mc.sec_line_type(line) == expected
    assert mc.SEC_LINE_TYPE_CODES[expected] == label


def test_a_parametrized_line_with_no_parametrization_falls_back_to_nc_not_to_a_guess():
    """Przecięty kabel ma się nadal czytać jako naruszenie. Funkcja nie
    zgaduje sieci rezystorów - od zgłoszenia braku jest kontrola projektu."""
    line = Line(id="L", name="L", zone_id="Z", tag="SEC1.DI.1", input_mode="PARAMETRIZED")
    assert mc.sec_line_type(line) == mc.SEC_LINE_NC


# --- numer strefy -----------------------------------------------------------

def test_a_zone_s_register_number_is_its_position_in_the_project():
    project = _project(zones=[Zone(id="PARTER", name="Parter"), Zone(id="PIETRO", name="Piętro")])
    assert mc.sec_zone_number(project, "PARTER") == 1
    assert mc.sec_zone_number(project, "PIETRO") == 2
    assert mc.sec_zone_number(project, "PIWNICA") == 0, "strefa, której nie ma, to 0"
    assert mc.sec_zone_number(project, "") == 0
    assert mc.sec_zone_number(project, None) == 0


def test_renaming_a_zone_keeps_its_number_but_reordering_changes_it():
    """Numer jest pozycją, nie nazwą - tak samo dla Studia, sterownika
    i symulatora, bo wszyscy trzej czytają go z tej jednej funkcji."""
    project = _project(zones=[Zone(id="PARTER", name="Parter"), Zone(id="PIETRO", name="Piętro")])
    project.zones[0].name = "Parter zachodni"
    assert mc.sec_zone_number(project, "PARTER") == 1
    project.zones.reverse()
    assert mc.sec_zone_number(project, "PARTER") == 2


# --- nastawy ----------------------------------------------------------------

def test_settings_words_put_every_line_type_and_zone_where_the_map_says():
    card = _sec_card(sec_detector_supply=[True, False, True, False],
                     sec_sounders=[True, True, False], sec_detector_warmup_s=45)
    project = _project(
        cards=[card],
        zones=[Zone(id="PARTER", name="Parter"), Zone(id="PIETRO", name="Piętro")],
        lines=[
            Line(id="L1", name="Drzwi", zone_id="PIETRO", tag="SEC1.DI.1", normal_state="NC"),
            Line(id="L2", name="Okno", zone_id="PARTER", tag="SEC1.DI.2",
                 input_mode="PARAMETRIZED", parametrization="DEOL"),
            Line(id="L24", name="Brama", zone_id="PARTER", tag="SEC1.DI.24", normal_state="NO"),
        ],
    )
    words = mc.settings_words(project, card)

    assert words[mc.SETTINGS_SEC_LINE_TYPE_BASE + 0] == mc.SEC_LINE_NC
    assert words[mc.SETTINGS_SEC_LINE_TYPE_BASE + 1] == mc.SEC_LINE_2EOL
    assert words[mc.SETTINGS_SEC_LINE_TYPE_BASE + 23] == mc.SEC_LINE_NO
    assert words[mc.SETTINGS_SEC_LINE_ZONE_BASE + 0] == 2, "linia 1 jest w strefie PIETRO"
    assert words[mc.SETTINGS_SEC_LINE_ZONE_BASE + 1] == 1
    assert words[mc.SETTINGS_SEC_LINE_ZONE_BASE + 23] == 1
    assert [words[mc.SETTINGS_SEC_DETECTOR_SUPPLY_BASE + i] for i in range(4)] == [1, 0, 1, 0]
    assert [words[mc.SETTINGS_SEC_SOUNDER_BASE + i] for i in range(3)] == [1, 1, 0]
    assert words[mc.SETTINGS_SEC_DETECTOR_WARMUP] == 45
    assert words[mc.SETTINGS_SEC_RESERVED_396] == 0
    assert words[mc.SETTINGS_LINK_LOSS] == mc.link_loss_register(card), "czas utraty łączności wspólny"


def test_a_terminal_with_no_line_is_nc_zone_0_and_never_dropped_from_the_block():
    """Zacisk bez linii nie jest "wyłączony": moduł nadzoruje wszystkie 24
    obwody, a pusty zacisk czyta się jako FAULT_OPEN. Rejestr musi istnieć,
    bo inaczej CRC nastaw nie zgodzi się z tym, co liczy moduł."""
    card = _sec_card()
    words = mc.settings_words(_project(cards=[card]), card)
    for channel in range(1, 25):
        assert words[mc.SETTINGS_SEC_LINE_TYPE_BASE + channel - 1] == mc.SEC_LINE_NC
        assert words[mc.SETTINGS_SEC_LINE_ZONE_BASE + channel - 1] == 0
    expected = {a for start, count in mc.SETTINGS_BLOCKS_SEC for a in range(start, start + count)}
    assert set(words) == expected, "blok nastaw ma być kompletny, z rezerwami jako 0"


def test_a_line_on_another_card_is_not_this_module_s_business():
    card = _sec_card()
    other = _sec_card(id="SEC2", modbus_unit_id=4)
    project = _project(cards=[card, other], zones=[Zone(id="PARTER", name="Parter")],
                       lines=[Line(id="L", name="Obca", zone_id="PARTER", tag="SEC2.DI.1",
                                   normal_state="NO")])
    words = mc.settings_words(project, card)
    assert words[mc.SETTINGS_SEC_LINE_TYPE_BASE] == mc.SEC_LINE_NC, "SEC1 nie bierze linii z SEC2"
    assert mc.settings_words(project, other)[mc.SETTINGS_SEC_LINE_TYPE_BASE] == mc.SEC_LINE_NO


def test_fewer_declared_outputs_than_the_module_has_leaves_the_rest_off():
    card = _sec_card(sec_detector_supply=[True], sec_sounders=[])
    words = mc.settings_words(_project(cards=[card]), card)
    assert [words[mc.SETTINGS_SEC_DETECTOR_SUPPLY_BASE + i] for i in range(4)] == [1, 0, 0, 0]
    assert [words[mc.SETTINGS_SEC_SOUNDER_BASE + i] for i in range(3)] == [0, 0, 0]


def test_the_settings_crc_changes_when_a_line_type_changes():
    """CRC nastaw jest tym, co sterownik porównuje z rejestrem 1001 -
    zmiana typu linii, której CRC nie zauważa, to nastawa, której moduł
    nigdy nie dostanie."""
    card = _sec_card()
    project = _project(cards=[card], zones=[Zone(id="Z", name="Z")],
                       lines=[Line(id="L", name="L", zone_id="Z", tag="SEC1.DI.5")])
    before = mc.settings_crc(mc.settings_words(project, card))
    project.lines[0].normal_state = "NO"
    after = mc.settings_crc(mc.settings_words(project, card))
    assert before != after


# --- format projektu --------------------------------------------------------

def test_a_project_with_an_ada_sec_card_opens_and_saves_without_losing_anything(tmp_path):
    card = _sec_card(sec_detector_supply=[True, False, True, False],
                     sec_sounders=[True, True, False], sec_detector_warmup_s=45,
                     sec_detector_volts=12, sec_sounder_volts=24, location="Rozdzielnia")
    project = _project(cards=[card], zones=[Zone(id="PARTER", name="Parter")],
                       points=[Point(address="SEC1.DI.1", description="Drzwi wejściowe")],
                       lines=[Line(id="L1", name="Drzwi", zone_id="PARTER", tag="SEC1.DI.1")])
    path = tmp_path / "obiekt.epw"
    save_project(project, str(path))
    back = load_project(str(path))

    assert dataclasses.asdict(back.cards[0]) == dataclasses.asdict(card)
    assert [z.id for z in back.zones] == ["PARTER"]
    assert [(l.id, l.tag, l.zone_id) for l in back.lines] == [("L1", "SEC1.DI.1", "PARTER")]
    # Drugi obieg: zapis odczytanego projektu daje ten sam plik.
    again = tmp_path / "obiekt2.epw"
    save_project(back, str(again))
    assert dataclasses.asdict(load_project(str(again)).cards[0]) == dataclasses.asdict(card)


def test_sec_declarations_raise_the_schema_version_only_when_they_are_used(tmp_path):
    bare = _project(cards=[_sec_card()])
    assert required_schema_version(bare) == 2, (
        "sama karta ADA-SEC bez deklaracji nie potrzebuje nowszego czytnika")
    configured = _project(cards=[_sec_card(sec_detector_supply=[True, False, False, False])])
    assert required_schema_version(configured) == 4
    assert required_schema_version(_project(cards=[_sec_card(sec_detector_volts=24)])) == 4
    assert required_schema_version(_project(cards=[_sec_card(sec_detector_warmup_s=30)])) == 4


def test_two_ada_sec_cards_with_one_address_on_one_bus_are_reported_as_a_collision():
    """Dwa moduły pod jednym adresem na jednej magistrali odpowiadają naraz."""
    project = _project(cards=[_sec_card(id="SEC1", modbus_unit_id=3),
                              _sec_card(id="SEC2", modbus_unit_id=3)])
    collisions = duplicate_unit_ids(project)
    assert len(collisions) == 1
    bus, unit, card_ids = collisions[0]
    assert (bus, unit) == ("A", 3)
    assert sorted(card_ids) == ["SEC1", "SEC2"]


def test_the_same_address_on_bus_a_and_bus_b_is_two_wires_and_stays_allowed():
    project = _project(cards=[_sec_card(id="SEC1", modbus_unit_id=3, bus="A"),
                              _sec_card(id="SEC2", modbus_unit_id=3, bus="B")])
    assert duplicate_unit_ids(project) == []


def test_an_old_project_with_an_ada_card_still_means_what_it_meant(tmp_path):
    """Granica "stare projekty i karty ELA / ADA / EPM działają jak dotąd":
    karta `ADA` ma dalej nie mieć wpisu w katalogu, dalej zapisywać się
    jako schemat 2 i dalej nie dostawać żadnej nastawy modułu."""
    old = Card(id="ADA1", model="ADA", channel_kinds={"DO": 16, "AO": 8}, modbus_unit_id=10)
    project = _project(cards=[old], points=[Point(address="ADA1.DO.1", description="Pompa")])
    before = settings_hash(project)

    path = tmp_path / "stary.epw"
    save_project(project, str(path))
    raw = path.read_bytes()
    back = load_project(str(path))

    assert dataclasses.asdict(back.cards[0]) == dataclasses.asdict(old)
    assert required_schema_version(back) == 2
    assert b"sec_detector_supply" not in raw, (
        "schemat 2 nie może nieść pól, których czytnik tej wersji nie zna")
    assert mc.settings_words(project, old) == {}, "karta spoza katalogu nie dostaje nastaw"
    assert settings_hash(back) == before, "suma kontrolna nastaw starego projektu bez zmian"
