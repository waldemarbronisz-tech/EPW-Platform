"""Etap E, "pięć płytek" - Studio's side of the synoptic ALARM buttons:
the same vocabulary as the panel (shared/alarm_buttons.py), and
"Sprawdź projekt" reporting an action the panel does not know, a zone or
line this project does not have, and a bit that an alarm button would
never write."""
import json
from pathlib import Path

from studio.shell import i18n as shell_i18n
from studio.shell.project_format import Line, Zone, new_project
from studio.shell.project_panels import push_button_action, screen_push_buttons, validate_project

from shared import alarm_buttons as AB

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _button(id_, action=None, target=None, bit=None, text=""):
    command = {}
    if bit is not None:
        command["tag"] = bit
    if action is not None:
        command["action"] = action
    if target is not None:
        command["target"] = target
    return {"id": id_, "type": "scada.push_button", "text": text or id_, "editor": {}, "bindings": {"command": command}}


def _project():
    project = new_project("Alarm")
    project.zones = [Zone(id="PARTER", name="Parter"), Zone(id="PIETRO", name="Piętro")]
    project.lines = [Line(id="L1", name="Drzwi", zone_id="PARTER"), Line(id="L2", name="Okno", zone_id="PIETRO")]
    project.logic = {"settings": {"internal_bits": [
        {"name": "START", "type": "BOOL", "direction": "IN", "panel_level": "Operator", "remote_write": False}]}}
    project.screens = {
        "format": "EPW_SYNOPTIC", "schema_version": 2, "project": {"name": "Obiekt"},
        "screens": [{"id": "s1", "name": "Główny"}, {"id": "s2", "name": "Alarm"}],
        "activeScreenId": "s1",
        "objects": [_button("UZBRÓJ", "ARM_FULL", "PARTER"), _button("START", bit="M.START")],
        "screenContents": {"s2": {"objects": [
            _button("ROZBRÓJ", "DISARM", "PIETRO"),
            _button("BLOKUJ", "BYPASS_LINE", "L2"),
            _button("WYCISZ", "SILENCE"),
            _button("ZLE", "CLEAR_ALARM_MEMORY", "PARTER"),
            _button("PIWNICA", "ARM_NIGHT", "PIWNICA"),
            _button("LINIA", "UNBYPASS_LINE", "PARTER"),
            _button("OBA", "WALK_TEST_START", "PARTER", bit="M.START"),
        ]}},
    }
    return project


def _alarm_issues(project, language):
    shell_i18n.set_language(language)
    word = "przycisk alarmowy" if language == "pl" else "alarm button"
    return [(i.severity, i.message, i.target) for i in validate_project(project) if word in i.message.lower()]


def test_push_button_action_reads_the_action_and_target_and_is_the_shared_vocabulary():
    assert push_button_action(_button("a", "disarm", " PARTER ")) == ("DISARM", "PARTER")
    assert push_button_action(_button("b", bit="M.START")) == ("", "")
    assert push_button_action({"type": "scada.meter"}) == ("", "")
    assert push_button_action is not None and AB.ALARM_ACTIONS[0] == "ARM_FULL"
    names = [obj["id"] for _, obj in screen_push_buttons(_project())]
    assert names == ["UZBRÓJ", "START", "ROZBRÓJ", "BLOKUJ", "WYCISZ", "ZLE", "PIWNICA", "LINIA", "OBA"]


def test_check_project_reports_an_unknown_action_zone_and_line_and_a_bit_on_an_alarm_button_in_polish():
    issues = _alarm_issues(_project(), "pl")
    assert issues == [
        ("error", "Ekran Alarm: przycisk alarmowy 'ZLE' ma działanie 'CLEAR_ALARM_MEMORY', którego panel nie zna "
                  "(dozwolone: ARM_FULL, ARM_NIGHT, DISARM, BYPASS_LINE, UNBYPASS_LINE, WALK_TEST_START, "
                  "WALK_TEST_STOP, SILENCE).", "screens"),
        ("error", "Ekran Alarm: przycisk alarmowy 'PIWNICA' (ARM_NIGHT) wskazuje strefę 'PIWNICA', której nie ma "
                  "w dziale Alarm tego projektu.", "screens"),
        ("error", "Ekran Alarm: przycisk alarmowy 'LINIA' (UNBYPASS_LINE) wskazuje linię 'PARTER', której nie ma "
                  "w dziale Alarm tego projektu.", "screens"),
        ("warning", "Ekran Alarm: przycisk alarmowy 'OBA' ma też bit 'M.START' — przycisk wykona tylko działanie "
                    "alarmowe, bit nie zostanie zapisany.", "screens"),
    ]


def test_the_correct_alarm_buttons_are_silent_and_the_bit_button_keeps_its_own_checks():
    project = _project()
    shell_i18n.set_language("pl")
    messages = [i.message for i in validate_project(project)]
    for quiet in ("UZBRÓJ", "ROZBRÓJ", "BLOKUJ", "WYCISZ"):
        assert not [m for m in messages if f"'{quiet}'" in m], quiet
    # an alarm button is never "a button without a bit"
    assert not [m for m in messages if "nie ma bitu" in m and "alarmowy" not in m and "START" not in m]
    # the bit checks still run for the bit button
    project.logic = {"settings": {"internal_bits": []}}
    messages = [i.message for i in validate_project(project)]
    assert any("przycisk 'START' pisze bit 'M.START', którego nie ma" in m for m in messages)


def test_the_same_checks_speak_english():
    issues = _alarm_issues(_project(), "en")
    assert [i[0] for i in issues] == ["error", "error", "error", "warning"]
    assert issues[0][1].startswith("Screen Alarm: alarm button 'ZLE' has action 'CLEAR_ALARM_MEMORY', which the panel does not know")
    assert issues[1][1] == ("Screen Alarm: alarm button 'PIWNICA' (ARM_NIGHT) names zone 'PIWNICA', which this project's "
                            "Alarm department does not have.")
    assert issues[3][1].endswith("the button performs only the alarm action, the bit is never written.")
    shell_i18n.set_language("pl")


def test_a_project_without_zones_reports_every_zone_button_and_a_silence_button_needs_no_target():
    project = _project()
    project.zones = []
    project.lines = []
    issues = _alarm_issues(project, "pl")
    named = [m for _, m, _ in issues]
    assert any("'UZBRÓJ' (ARM_FULL) wskazuje strefę 'PARTER'" in m for m in named)
    assert any("'BLOKUJ' (BYPASS_LINE) wskazuje linię 'L2'" in m for m in named)
    assert not any("'WYCISZ'" in m for m in named)
    # a zone action with no target at all names "—", not an empty quote
    project.screens["objects"] = [_button("PUSTY", "DISARM")]
    assert any("wskazuje strefę '—'" in m for _, m, _ in _alarm_issues(project, "pl"))


def test_the_synoptic_editor_offers_the_same_eight_actions_in_both_languages():
    for language in ("pl", "en"):
        dictionary = json.loads((_REPO_ROOT / "studio" / "synoptic" / "src" / "i18n" / "locales" / f"{language}.json")
                                .read_text(encoding="utf-8"))["push_button"]
        for action in AB.ALARM_ACTIONS:
            assert dictionary[f"action_{action.lower()}"].startswith("Alarm: "), (language, action)
        assert dictionary["action"] and dictionary["target_zone"] and dictionary["target_line"] and dictionary["action_note"]
    source = (_REPO_ROOT / "studio" / "synoptic" / "src" / "store" / "previewSlice.ts").read_text(encoding="utf-8")
    for action in AB.ALARM_ACTIONS:
        assert f"'{action}'" in source, action
