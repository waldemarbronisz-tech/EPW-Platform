"""User report 2026-12-30: "zła możliwość wybrania nadzoru zasilania -
wchodzą do KARIS, a powinien pilnować tego ADA-SEC lub ADA-SEC i CORE,
dowolne wejście logiczne lub jakiś bit - swobodnie konfigurowalne".

The controller's supervision (intrusion_manager._recompute_power_state)
compares bool(tag value) with the configured OK state - a LOGICAL
source. The picker offered analog inputs. Now it offers every digital
input of every card (an ADA-SEC line included), the CORE board's supply
tags, the logic's BOOL bits, and takes any tag typed by hand; "Sprawdź
projekt" names an analog point as an error and an unknown tag as a
warning. The CORE tag names are checked against the controller's file.
"""
import re
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from shared import module_catalog as MC  # noqa: E402
from studio.shell import i18n  # noqa: E402
from studio.shell.hardware_panels import new_card_for_model  # noqa: E402
from studio.shell.project_format import Card, PowerSupervision, Zone, new_project  # noqa: E402
from studio.shell.project_panels import (  # noqa: E402
    CORE_POWER_TAGS, CORE_TAG_PREFIX, ZonesPanel, power_source_candidates, power_source_kind, sync_points_for_card,
    validate_project,
)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


class FakeStudioWindow:
    def __init__(self, project):
        self._project = project
        self._lines_panel = None
        self._logic_panel = None
        self.changes = 0

    def _on_project_changed(self):
        self.changes += 1


def _project(board="CORE01-D"):
    project = new_project("Zasilanie")
    project.zones.append(Zone(id="PARTER", name="Parter"))
    ada = new_card_for_model(project, MC.MODEL_ADA16)      # <ada>.DI.1-16, <ada>.DO.1-16
    karis = new_card_for_model(project, MC.MODEL_KARIS8)   # <karis>.AI.1-8
    sec = new_card_for_model(project, MC.MODEL_SEC)        # <sec>.DI.1-24
    ada.id, karis.id, sec.id = "ADA1", "KARIS1", "SEC1"    # the ids the assertions below read
    for card in (ada, karis, sec):
        for point in list(project.points):
            if point.address.startswith(("ADA-", "KARIS-", "ADA-SEC")):
                project.points.remove(point)
        sync_points_for_card(project, card)
    old = Card(id="ELA1", model="ELA01", channel_kinds={"DI": 8, "AI": 4}, modbus_unit_id=9)
    project.cards.append(old)
    sync_points_for_card(project, old)
    for point in project.points:
        if point.address == f"{sec.id}.DI.7":
            point.description = "Przekaźnik sieci 230 V"
    project.core.board = board
    project.logic = {"settings": {"internal_bits": [
        {"name": "ZASILANIE_OK", "type": "BOOL", "direction": "OUT", "description": "PWR.MAINS_OK z EPM"},
        {"name": "AKU_OK", "type": "BOOL", "direction": "IN"},
        {"name": "TEMP", "type": "REAL", "direction": "OUT"},
    ]}}
    return project


@pytest.fixture
def pl():
    before = i18n.get_language()
    i18n.set_language("pl")
    yield
    i18n.set_language(before)


# --- the candidates ---------------------------------------------------------

def test_the_sources_are_every_digital_input_the_core_board_and_the_bool_bits_and_never_an_analog_input():
    project = _project()
    candidates = power_source_candidates(project)
    tags = [tag for _kind, tag, _label, _hint in candidates]
    assert "ADA1.DI.1" in tags and "ADA1.DI.16" in tags
    assert "SEC1.DI.1" in tags and "SEC1.DI.24" in tags, "an ADA-SEC line is a digital input a contact sits on"
    assert "ELA1.DI.8" in tags, "an old card's input too"
    assert not any(".AI." in tag for tag in tags), "KARIS-8 and ELA analog inputs are not logical sources"
    assert not any(".DO." in tag for tag in tags)
    assert "Cabinet.Core.PowerOk" in tags and "Cabinet.Core.OnBattery" in tags
    assert "M.ZASILANIE_OK" in tags and "M.AKU_OK" in tags, "IN and OUT BOOL bits alike"
    assert "MW.TEMP" not in tags, "a REAL word is not a logical state"
    kinds = {tag: kind for kind, tag, _label, _hint in candidates}
    assert (kinds["SEC1.DI.7"], kinds["Cabinet.Core.OnBattery"], kinds["M.AKU_OK"]) == ("di", "core", "bit")
    labels = {tag: label for _kind, tag, label, _hint in candidates}
    assert labels["SEC1.DI.7"] == "SEC1.DI.7 - Przekaźnik sieci 230 V"
    assert labels["M.ZASILANIE_OK"] == "M.ZASILANIE_OK - PWR.MAINS_OK z EPM"
    hints = {tag: hint for _kind, tag, _label, hint in candidates}
    assert hints["Cabinet.Core.PowerOk"] is True and hints["Cabinet.Core.OnBattery"] is False, \
        "OnBattery is TRUE when the supply is GONE - the OK state is low"
    # no board in the project: no CORE tags, the rest unchanged
    without = [tag for _k, tag, _l, _h in power_source_candidates(_project(board=""))]
    assert not any(tag.startswith("Cabinet.Core.") for tag in without) and "SEC1.DI.1" in without


def test_the_core_tag_names_are_the_controllers_own():
    source = (_REPO_ROOT / "runtime" / "epw_os" / "hardware" / "core_board.py").read_text(encoding="utf-8")
    assert f'TAG_PREFIX = "{CORE_TAG_PREFIX}"' in source
    for suffix, _ok_high in CORE_POWER_TAGS:
        assert re.search(rf'"{suffix}":\s*\("BOOL"', source), f"{suffix} is not a BOOL tag of the CORE board service"


# --- the panel ---------------------------------------------------------------

def test_the_panel_offers_the_sources_by_kind_and_saves_a_sec_line_a_core_tag_and_a_bit(app, pl):
    project = _project()
    window = FakeStudioWindow(project)
    panel = ZonesPanel(window)
    try:
        items = [panel.mains_tag_combo.itemText(i) for i in range(panel.mains_tag_combo.count())]
        assert items[0] == "(brak nadzoru)"
        assert "DI: SEC1.DI.7 - Przekaźnik sieci 230 V" in items and "DI: ADA1.DI.1" in items
        assert "CORE: Cabinet.Core.OnBattery - CORE01-D" in items
        assert "bit: M.ZASILANIE_OK - PWR.MAINS_OK z EPM" in items
        assert not any("KARIS1" in text or ".AI." in text for text in items)
        assert panel.mains_tag_combo.isEditable()

        panel.mains_tag_combo.setCurrentIndex(panel.mains_tag_combo.findData("SEC1.DI.7"))
        assert project.power_supervision.mains_tag == "SEC1.DI.7" and window.changes == 1
        panel.battery_tag_combo.setCurrentIndex(panel.battery_tag_combo.findData("Cabinet.Core.OnBattery"))
        panel.battery_ok_check.setChecked(False)
        assert project.power_supervision == PowerSupervision(mains_tag="SEC1.DI.7", mains_ok_state=True,
                                                             battery_tag="Cabinet.Core.OnBattery", battery_ok_state=False)
        panel.mains_tag_combo.setCurrentIndex(panel.mains_tag_combo.findData("M.ZASILANIE_OK"))
        assert project.power_supervision.mains_tag == "M.ZASILANIE_OK"
        # the project reloads into the panel exactly as saved
        panel.refresh()
        assert panel.mains_tag_combo.currentData() == "M.ZASILANIE_OK"
        assert panel.battery_tag_combo.currentData() == "Cabinet.Core.OnBattery" and not panel.battery_ok_check.isChecked()
    finally:
        panel.deleteLater()


def test_a_tag_typed_by_hand_is_kept_as_typed_and_shown_as_another_tag(app, pl):
    project = _project()
    window = FakeStudioWindow(project)
    panel = ZonesPanel(window)
    try:
        panel.mains_tag_combo.setEditText("Security.Module.SEC1.LinkOk")
        panel.mains_tag_combo.lineEdit().editingFinished.emit()
        assert project.power_supervision.mains_tag == "Security.Module.SEC1.LinkOk"
        changes = window.changes
        panel.mains_tag_combo.lineEdit().editingFinished.emit()
        assert window.changes == changes, "the same text again changes nothing"
        panel.refresh()
        assert panel.mains_tag_combo.currentText() == "inny tag: Security.Module.SEC1.LinkOk"
        assert panel.mains_tag_combo.currentData() == "Security.Module.SEC1.LinkOk"
        # cleared by hand = not supervised
        panel.mains_tag_combo.setEditText("")
        panel.mains_tag_combo.lineEdit().editingFinished.emit()
        assert project.power_supervision.mains_tag is None
        panel.mains_tag_combo.setCurrentIndex(0)
        assert project.power_supervision.mains_tag is None
    finally:
        panel.deleteLater()


# --- "Sprawdź projekt" -----------------------------------------------------------

def test_check_project_refuses_an_analog_source_and_warns_about_an_unknown_tag_in_polish(pl):
    project = _project()
    project.power_supervision = PowerSupervision(mains_tag="KARIS1.AI.2", battery_tag="PWR.BACKUP_AVAILABLE")
    issues = [(i.severity, i.message, i.target) for i in validate_project(project) if "Nadzór zasilania" in i.message]
    assert issues == [
        ("error", "Nadzór zasilania: Sieć (230V) wskazuje wejście analogowe KARIS1.AI.2. Nadzór czyta stan logiczny - "
                  "wskaż wejście cyfrowe, tag płyty CORE albo bit.", "zones"),
        ("warning", "Nadzór zasilania: Akumulator wskazuje tag PWR.BACKUP_AVAILABLE, którego projekt nie zna (nie jest "
                    "wejściem cyfrowym, tagiem płyty CORE ani bitem). Sterownik czyta go jako OK, dopóki taki tag się "
                    "nie pojawi.", "zones"),
    ]
    assert (power_source_kind(project, "KARIS1.AI.2"), power_source_kind(project, "PWR.BACKUP_AVAILABLE")) == ("analog", None)
    project.power_supervision = PowerSupervision(mains_tag="SEC1.DI.7", battery_tag="M.AKU_OK", battery_ok_state=True)
    assert [i for i in validate_project(project) if "Nadzór zasilania" in i.message] == []
    project.power_supervision = PowerSupervision(mains_tag="Cabinet.Core.PowerOk")
    assert [i for i in validate_project(project) if "Nadzór zasilania" in i.message] == []
    project.core.board = ""
    assert [i.severity for i in validate_project(project) if "Nadzór zasilania" in i.message] == ["warning"], \
        "no board in the project: the CORE tag is a tag the project does not know"
    i18n.set_language("en")
    project.power_supervision = PowerSupervision(mains_tag="KARIS1.AI.2")
    assert [i.message for i in validate_project(project) if "Power supervision" in i.message] == [
        "Power supervision: Mains (230V) points at the analog input KARIS1.AI.2. The supervision reads a logical state "
        "- pick a digital input, a CORE board tag or a bit."]


def test_the_hint_texts_exist_in_both_languages_and_name_the_sources():
    before = i18n.get_language()
    try:
        for code, words in (("pl", ("ADA-SEC", "CORE", "bit", "EPM", "ręcznie")), ("en", ("ADA-SEC", "CORE", "bit", "EPM", "by hand"))):
            i18n.set_language(code)
            hint = i18n.tr("zones.power_hint")
            assert all(word in hint for word in words), (code, hint)
            model_hint = i18n.tr("cards.model_hint")
            assert "EPM" in model_hint and "ADA-SEC" in model_hint and "EPM_REGISTER_MAP.md" in model_hint
            assert i18n.tr("zones.src_di") == "DI" and i18n.tr("zones.src_core") == "CORE"
    finally:
        i18n.set_language(before)
