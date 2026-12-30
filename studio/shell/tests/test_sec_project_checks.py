"""Etap B, "pięć płytek": nowe kontrole projektu wokół magistrali modułów
— adres zdublowany, adres ADA Secure poza 1–7, za dużo kanałów dla modelu.

Harness jak w test_device_command_style.py.
"""
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from studio.shell.i18n import set_language, tr
from studio.shell.main_window import StudioMainWindow
from studio.shell.project_format import Card, new_project
from studio.shell.project_panels import validate_project


def _app():
    return QApplication.instance() or QApplication([])


def _project(*cards):
    project = new_project("Obiekt testowy")
    project.cards = list(cards)
    return project


def _sec(**overrides):
    fields = dict(id="SEC1", model="ADA-SEC", channel_kinds={"DI": 24}, modbus_unit_id=3)
    fields.update(overrides)
    return Card(**fields)


def _errors(project, needle):
    return [i for i in validate_project(project) if i.severity == "error" and needle in i.message]


# --- adres zdublowany -------------------------------------------------------

def test_two_cards_with_one_address_on_one_bus_are_an_error_naming_both():
    _app()
    project = _project(_sec(id="SEC1", modbus_unit_id=3), _sec(id="SEC2", modbus_unit_id=3))
    issues = [i for i in validate_project(project) if i.target == "cards"]
    collisions = [i for i in issues if "SEC1" in i.message and "SEC2" in i.message]
    assert len(collisions) == 1, f"spodziewany jeden błąd kolizji, jest: {[i.message for i in issues]}"
    issue = collisions[0]
    assert issue.severity == "error", "dwa moduły pod jednym adresem to błąd, nie ostrzeżenie"
    assert "3" in issue.message, "komunikat ma nazwać adres"
    assert issue.selector == "select_card"
    assert issue.arg in ("SEC1", "SEC2")


def test_the_same_address_on_the_other_bus_is_not_reported():
    _app()
    project = _project(_sec(id="SEC1", modbus_unit_id=3, bus="A"),
                       _sec(id="SEC2", modbus_unit_id=3, bus="B"))
    assert [i for i in validate_project(project) if i.target == "cards"] == []


def test_cards_without_an_address_yet_are_not_a_collision():
    _app()
    project = _project(_sec(id="SEC1", modbus_unit_id=None), _sec(id="SEC2", modbus_unit_id=None))
    assert [i for i in validate_project(project) if i.target == "cards"] == []


# --- adres SEC poza zakresem -----------------------------------------------

def test_a_sec_address_of_8_is_refused_with_the_range_in_the_message():
    _app()
    project = _project(_sec(modbus_unit_id=8))
    issues = [i for i in validate_project(project) if i.target == "cards"]
    assert len(issues) == 1, f"spodziewany jeden błąd, jest: {[i.message for i in issues]}"
    assert issues[0].severity == "error"
    assert "SEC1" in issues[0].message
    assert "8" in issues[0].message
    assert "1" in issues[0].message and "7" in issues[0].message, "komunikat ma podać zakres"


def test_every_address_above_7_is_refused_and_1_to_7_pass():
    _app()
    for unit in (8, 9, 12, 100, 127):
        project = _project(_sec(modbus_unit_id=unit))
        assert len([i for i in validate_project(project) if i.target == "cards"]) == 1, (
            f"adres {unit} miał zostać odrzucony")
    for unit in (1, 2, 7):
        project = _project(_sec(modbus_unit_id=unit))
        assert [i for i in validate_project(project) if i.target == "cards"] == [], (
            f"adres {unit} jest poprawny dla ADA Secure")


def test_an_out_of_range_address_on_a_non_sec_card_is_not_this_check_s_business():
    """ADA-16 i KARIS-8 mają zwykły zakres Modbus - ta kontrola dotyczy
    tylko modułu, który czyta adres z trzech mikroprzełączników."""
    _app()
    project = _project(Card(id="ADA1", model="ADA-16", channel_kinds={"DI": 16, "DO": 16},
                            modbus_unit_id=20))
    assert [i for i in validate_project(project) if i.target == "cards"] == []


# --- za dużo kanałów --------------------------------------------------------

def test_a_card_claiming_more_channels_than_the_model_has_is_an_error():
    _app()
    project = _project(_sec(channel_kinds={"DI": 32}))
    issues = [i for i in validate_project(project) if i.target == "cards"]
    assert len(issues) == 1
    assert issues[0].severity == "error"
    assert "32" in issues[0].message and "24" in issues[0].message, (
        "komunikat ma podać i deklarację, i to, co model ma naprawdę")


def test_a_channel_kind_the_model_does_not_have_is_an_error():
    _app()
    project = _project(_sec(channel_kinds={"DI": 24, "AO": 2}))
    issues = [i for i in validate_project(project) if i.target == "cards"]
    assert len(issues) == 1
    assert "AO" in issues[0].message


def test_an_old_ela_card_with_any_channel_count_is_left_alone():
    """Granica "stare karty działają jak dotąd": modele spoza katalogu nie
    mają zadeklarowanej liczby kanałów, więc nie ma czego sprawdzać."""
    _app()
    project = _project(Card(id="ELA1", model="ELA01", channel_kinds={"DI": 64, "AI": 9},
                            modbus_unit_id=5))
    assert [i for i in validate_project(project) if i.target == "cards"] == []


# --- jeden język ------------------------------------------------------------

def test_the_new_messages_are_translated_in_both_languages():
    _app()
    try:
        for language in ("pl", "en"):
            set_language(language)
            project = _project(_sec(modbus_unit_id=8), _sec(id="SEC2", modbus_unit_id=8))
            for issue in validate_project(project):
                assert "validation." not in issue.message, (
                    f"{language}: brak tłumaczenia — {issue.message}")
                assert "{" not in issue.message, (
                    f"{language}: nierozwinięte pole w komunikacie — {issue.message}")
    finally:
        set_language("en")


def test_the_card_registry_is_a_navigation_target_of_the_validation_report(tmp_path):
    """Błąd o karcie musi dać się otworzyć - raport, który nigdzie nie
    prowadzi, zostawia szukanie użytkownikowi."""
    _app()
    assert "cards" in StudioMainWindow._VALIDATION_TARGETS
    panel_attr, opener = StudioMainWindow._VALIDATION_TARGETS["cards"]
    assert panel_attr == "_cards_panel"
    assert hasattr(StudioMainWindow, opener)
    from studio.shell.project_panels import CardsPanel
    assert hasattr(CardsPanel, "select_card")
