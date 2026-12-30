"""Etap E, "pięć płytek": the synoptic's ALARM buttons - arm, disarm,
bypass, lift bypass, walk test, silence - as REQUESTS to the intrusion
system, which with an ADA-SEC module leave through CommandManager to
the module. A refused request shows its reason.

Dowody, których żąda etap:
  1. kliknięcie idzie przez `IntrusionManager.request_action()` →
     `SecModuleAuthority.request()` → `CommandManager.request_command_ex()`,
     nic nie pisze wyjścia,
  2. żądanie odrzucone przez CommandManager pokazuje POWÓD z rekordu,
  3. poziom za niski = odmowa bez żądania; blokada linii wymaga Engineera,
  4. bez modułu: ścieżka programowa z „uzbroić mimo to?" i powodami,
  5. nasadka świeci z tagu stanu; bez tagu - ciemna i nie „na żywo".

Nic z tego nie jest sprawdzone na sprzęcie: płytki SEC01 ani firmware nie ma.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from epw_os.core.access_manager import AccessLevel  # noqa: E402
from epw_os.core.apparatus import ApparatusRegistry  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.intrusion_manager import ActionResult, IntrusionManager, ZoneState  # noqa: E402
from epw_os.core.sec_module_authority import SecModuleAuthority  # noqa: E402
from epw_os.core.tag_manager import TagManager, TagQuality, TagType  # noqa: E402
from epw_os.gui.synoptic import screen_state  # noqa: E402
from epw_os.gui.synoptic.geometry import load_geometry  # noqa: E402
from epw_os.tests.test_sec_module_authority import (  # noqa: E402
    ADA_DEVICES, LINES, SEC_DEVICES, ZONES, FakeAuditLogger, FakeCommandManager, FakeProjectManager,
)
from shared import alarm_buttons as AB  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# --- harness ------------------------------------------------------------------------------------

def _button(id_="arm", action="ARM_FULL", target="PARTER", bit="", x=100, y=100, text="UZBRÓJ"):
    command = {}
    if bit:
        command["tag"] = bit
    if action:
        command["action"] = action
        command["target"] = target
    return {"id": id_, "type": "scada.push_button", "category": "SCADA", "x": x, "y": y, "rotation": 0,
            "scaleX": 1, "scaleY": 1, "visible": True, "locked": False, "layer": 1, "tag": "", "description": "",
            "color": "", "fill": "", "border": "", "text": text, "font": "", "fontSize": 13, "tooltip": "",
            "width": 150, "height": 150, "customProperties": {}, "editor": {}, "bindings": {"command": command}}


def _screen(objects):
    return {"format": "EPW_SYNOPTIC", "schema_version": 2, "project": {"name": "S"},
            "canvas": {"width": 800, "height": 600, "background": "#00CFCF"}, "objects": objects, "devices": []}


class _Screens:
    def __init__(self, objects):
        self._screens = _screen(objects)

    def get_embedded_screens(self):
        return dict(self._screens)

    def get_analog_points(self):
        return []


class _Access:
    def __init__(self, level=AccessLevel.OPERATOR, user_id=None, actor=None):
        self.level = level
        self._user_id = user_id
        self._actor = actor or level

    def has_access(self, level):
        rank = {AccessLevel.USER: 0, AccessLevel.OPERATOR: 1, AccessLevel.ENGINEER: 2}
        return rank[self.level] >= rank[level]

    def current_user_id(self):
        return self._user_id

    def current_actor(self):
        return self._actor


def _intrusion(devices, command_manager=None):
    bus = EventBus()
    tags = TagManager(bus)
    project = FakeProjectManager(devices, ZONES, LINES)
    audit = FakeAuditLogger()
    tags.add_tag("SEC1.DI.1", True, TagType.BOOL)   # the door contact, NC: TRUE = closed = secure
    manager = IntrusionManager(bus, tags, project, audit)
    if command_manager is not None:
        authority = SecModuleAuthority(tags, "SEC1", command_manager=command_manager, audit_logger=audit,
                                       zone_numbers={"PARTER": 1}, line_numbers={"L1": 1})
        authority.register_tags()
        manager.sec_authority = authority
    return manager, tags, audit


def _page(manager, tags, access, objects=None, confirm=True):
    from epw_os.gui.synoptic.page_synoptic import PageSynoptic
    page = PageSynoptic(tags, project_manager=_Screens(objects or [_button()]),
                        apparatus_registry=ApparatusRegistry(), access_manager=access,
                        command_manager=None, internal_bits=None, intrusion_manager=manager)
    page.confirm_alarm_action = lambda action, target_name: confirm
    return page


@pytest.fixture
def refusals(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text, *a, **k: shown.append((title, text)))
    return shown


# --- DOWÓD 5: nasadka ---------------------------------------------------------------------------

def test_present_object_reads_the_action_and_lights_the_cap_from_the_zone_state_tag(app):
    bus = EventBus()
    tags = TagManager(bus)
    geometry = load_geometry().geometry
    reader = screen_state.TagReader(tags)
    arm = _button()
    shown = screen_state.present_object(arm, geometry, ApparatusRegistry(), reader)
    assert (shown.action, shown.target, shown.commandable, shown.bit) == ("ARM_FULL", "PARTER", True, "")
    # no Security.Zone.PARTER.State yet: dark cap, not live, click still offered
    assert shown.live is False and shown.state == "RELEASED"
    tags.add_tag("Security.Zone.PARTER.State", ZoneState.ARMED, TagType.STRING)
    shown = screen_state.present_object(arm, geometry, ApparatusRegistry(), reader)
    assert (shown.state, shown.live) == ("PRESSED", True)
    disarm = _button(id_="d", action="DISARM")
    assert screen_state.present_object(disarm, geometry, ApparatusRegistry(), reader).state == "RELEASED"
    tags.update_tag("Security.Zone.PARTER.State", ZoneState.DISARMED)
    assert screen_state.present_object(disarm, geometry, ApparatusRegistry(), reader).state == "PRESSED"
    # a bypass has no state tag in the software intrusion manager: dark, never live
    bypass = _button(id_="b", action="BYPASS_LINE", target="L1")
    shown = screen_state.present_object(bypass, geometry, ApparatusRegistry(), reader)
    assert (shown.state, shown.live, shown.action) == ("RELEASED", False, "BYPASS_LINE")
    # a BAD-quality state tag is no source either
    tags.update_tag("Security.Zone.PARTER.State", ZoneState.ARMED, quality=TagQuality.BAD)
    assert screen_state.present_object(arm, geometry, ApparatusRegistry(), reader).live is False
    # the action wins over a bit when a button carries both
    both = _button(id_="x", bit="M.START")
    assert screen_state.present_object(both, geometry, ApparatusRegistry(), reader).action == "ARM_FULL"


def test_the_widget_hands_the_click_to_the_page_with_the_action(app):
    from epw_os.gui.synoptic.screen_widget import SynopticScreenWidget
    tags = TagManager(EventBus())
    widget = SynopticScreenWidget()
    widget.resize(800, 600)
    widget.set_sources(tags, ApparatusRegistry(), {})
    widget.set_screen(_screen([_button(x=100, y=100)]))
    widget.show()
    app.processEvents()
    clicks = []
    widget.object_clicked.connect(lambda obj, p, pos: clicks.append((obj["id"], p.action, p.target, p.commandable)))
    centre = widget._transform.map(QPoint(175, 175))
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=centre)
    assert clicks == [("arm", "ARM_FULL", "PARTER", True)]
    widget.shutdown()


# --- DOWÓD 1: przez CommandManager do modułu ---------------------------------------------------

def test_a_click_with_an_ada_sec_module_is_a_request_through_the_command_manager_and_writes_nothing(app, refusals):
    commands = FakeCommandManager()
    manager, tags, audit = _intrusion(SEC_DEVICES, commands)
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR, user_id=None, actor="Jan Kowalski"))
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert commands.requests == [{"target": "SEC1.SEC", "action": "ARM_FULL", "user": "Jan Kowalski", "source": "GUI"}]
    assert refusals == []
    # nothing changed locally: the module owns the state, the request is pending its answer
    assert manager.get_zone_state("PARTER") == ZoneState.DISARMED
    assert tags.get_value("Security.Zone.PARTER.State") == ZoneState.DISARMED
    assert any(e[0] == "SEC_MODULE_REQUEST" and e[3] for e in audit.entries), audit.entries
    # a line bypass from an Engineer goes the same road with its own name
    page_eng = _page(manager, tags, _Access(AccessLevel.ENGINEER, actor="Engineer"),
                     objects=[_button(id_="byp", action="BYPASS_LINE", target="L1")])
    obj = page_eng.screen.document.project.objects[0]
    page_eng._on_object_clicked(obj, page_eng.screen.presentation_for(obj), None)
    assert commands.requests[-1] == {"target": "SEC1.SEC", "action": "BYPASS_LINE", "user": "Engineer", "source": "GUI"}


# --- DOWÓD 2: odmowa z powodem --------------------------------------------------------------------

def test_a_request_the_command_manager_blocks_is_shown_with_the_managers_reason(app, refusals):
    commands = FakeCommandManager(state="BLOCKED", reason="Platform Safety: training mode")
    manager, tags, _ = _intrusion(SEC_DEVICES, commands)
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR))
    obj = page.screen.document.project.objects[0]
    assert page._on_object_clicked(obj, page.screen.presentation_for(obj), None) is None
    assert len(commands.requests) == 1, "the request was made - and refused by CommandManager, not before it"
    assert len(refusals) == 1
    title, text = refusals[0]
    assert title == "Alarm request refused"
    assert "Platform Safety: training mode" in text and "Arm" in text and "Parter" in text, text


def test_a_declined_confirmation_sends_nothing(app, refusals):
    commands = FakeCommandManager()
    manager, tags, _ = _intrusion(SEC_DEVICES, commands)
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR), confirm=False)
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert commands.requests == [] and refusals == []


# --- DOWÓD 3: poziomy --------------------------------------------------------------------------

def test_a_user_level_session_is_denied_before_any_request_and_a_bypass_needs_an_engineer(app, refusals):
    commands = FakeCommandManager()
    manager, tags, _ = _intrusion(SEC_DEVICES, commands)
    denied = []
    page = _page(manager, tags, _Access(AccessLevel.USER))
    page.window().deny_access = lambda level, purpose: denied.append((level, purpose))
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert commands.requests == []
    assert denied == [(AccessLevel.OPERATOR, "Alarm system: Arm from the Synoptic screen")]
    # an Operator may arm but may not bypass a line
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR),
                 objects=[_button(id_="byp", action="BYPASS_LINE", target="L1")])
    page.window().deny_access = lambda level, purpose: denied.append((level, purpose))
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert commands.requests == []
    assert denied[-1] == (AccessLevel.ENGINEER, "Alarm system: Bypass line from the Synoptic screen")
    # and request_action itself refuses a level too low with a reason, whatever the page did
    result = manager.request_action("BYPASS_LINE", "L1", actor="x", level=AccessLevel.OPERATOR)
    assert (result.accepted, result.reason) == (False, "Access denied - Engineer level or higher required.")
    assert commands.requests == []


# --- DOWÓD 4: bez modułu - ścieżka programowa -----------------------------------------------------

def test_without_a_module_the_software_path_arms_asks_about_an_open_line_and_names_its_refusals(app, refusals):
    manager, tags, audit = _intrusion(ADA_DEVICES)
    assert manager.module_is_authority() is False
    # the door is open (NC contact reads FALSE): arm_zone asks "arm anyway?" naming the line
    tags.update_tag("SEC1.DI.1", False)
    first = manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR)
    assert (first.accepted, first.needs_confirmation, first.violated_line_ids) == (False, True, ["L1"])
    assert manager.get_zone_state("PARTER") == ZoneState.DISARMED, "nothing armed before the person answered"
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR))
    asked = []
    page.confirm_arm_anyway = lambda m, zid, zname, result: asked.append((zid, zname, result.violated_line_ids)) or True
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert asked == [("PARTER", "Parter", ["L1"])]
    assert manager.get_zone_state("PARTER") in (ZoneState.ARMED, ZoneState.EXIT_DELAY)
    assert refusals == []
    # arming again: refused by the software path with the manager's own words
    again = manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR)
    assert again.accepted is False and again.reason, again
    # disarm, then a second disarm is "already disarmed"
    assert manager.request_action("DISARM", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted is True
    assert manager.get_zone_state("PARTER") == ZoneState.DISARMED
    twice = manager.request_action("DISARM", "PARTER", actor="Operator", level=AccessLevel.OPERATOR)
    assert (twice.accepted, twice.reason) == (False, "Zone 'Parter' is already disarmed")
    # the page shows that reason
    page = _page(manager, tags, _Access(AccessLevel.OPERATOR), objects=[_button(id_="d", action="DISARM")])
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert refusals[-1][1] == "Disarm (Parter) was refused.\nReason: Zone 'Parter' is already disarmed"
    # bypass twice, walk test, silence with nothing in alarm, unknown names - every refusal has words
    assert manager.request_action("BYPASS_LINE", "L1", actor="E", level=AccessLevel.ENGINEER).accepted is True
    assert manager.request_action("BYPASS_LINE", "L1", actor="E", level=AccessLevel.ENGINEER).reason == \
        "Line 'Drzwi' is already bypassed"
    assert manager.request_action("UNBYPASS_LINE", "L1", actor="E", level=AccessLevel.ENGINEER).accepted is True
    assert manager.request_action("WALK_TEST_STOP", "PARTER", actor="E", level=AccessLevel.ENGINEER).reason == \
        "No walk test is running on zone 'Parter'"
    assert manager.request_action("WALK_TEST_START", "PARTER", actor="E", level=AccessLevel.ENGINEER).accepted is True
    assert manager.request_action("WALK_TEST_START", "PARTER", actor="E", level=AccessLevel.ENGINEER).reason == \
        "A walk test is already running on zone 'Parter'"
    assert manager.request_action("WALK_TEST_STOP", "PARTER", actor="E", level=AccessLevel.ENGINEER).accepted is True
    assert manager.request_action("SILENCE", None, actor="O", level=AccessLevel.OPERATOR).reason == \
        "No zone is in alarm - there is nothing to silence"
    assert manager.request_action("ARM_FULL", "PIWNICA", actor="O").reason == "Unknown zone: PIWNICA"
    assert manager.request_action("BYPASS_LINE", "L9", actor="E").reason == "Unknown line: L9"
    assert manager.request_action("CLEAR_ALARM_MEMORY", "PARTER", actor="E").reason == \
        "Unknown alarm action 'CLEAR_ALARM_MEMORY'"
    assert isinstance(twice, ActionResult)


def test_a_project_without_an_alarm_system_tells_the_button_so(app, refusals):
    tags = TagManager(EventBus())
    page = _page(None, tags, _Access(AccessLevel.OPERATOR))
    obj = page.screen.document.project.objects[0]
    page._on_object_clicked(obj, page.screen.presentation_for(obj), None)
    assert refusals and "no alarm system" in refusals[0][1]


# --- słownik ------------------------------------------------------------------------------------

def test_the_vocabulary_is_one_for_studio_and_the_panel_and_the_texts_exist_in_both_languages():
    from shared import module_catalog as MC
    assert set(AB.ALARM_ACTIONS) <= set(MC.SEC_CMD_NAMES.values()), "every button action is a SEC command name"
    assert AB.alarm_button_action(_button()) == ("ARM_FULL", "PARTER")
    assert AB.alarm_button_action({"type": "scada.push_button", "bindings": {"command": {"tag": "M.X"}}}) == ("", "")
    assert AB.alarm_button_action({"type": "electrical.circuit_breaker"}) == ("", "")
    assert AB.required_level("BYPASS_LINE") == "Engineer" and AB.required_level("DISARM") == "Operator"
    from epw_os.i18n import set_language, tr
    try:
        set_language("pl")
        assert tr("pages.synoptic.alarm_refused_title") == "Żądanie alarmowe odrzucone"
        assert tr("pages.synoptic.alarm_action_bypass_line") == "Zablokuj linię"
        assert "Parter" in tr("pages.synoptic.alarm_confirm_text", action="Uzbrój", target="Parter")
        set_language("en")
        assert tr("pages.synoptic.alarm_action_walk_test_start") == "Start walk test"
        for action in AB.ALARM_ACTIONS:
            key = f"pages.synoptic.alarm_action_{action.lower()}"
            assert tr(key) != key, key
    finally:
        set_language("en")
    for language in ("pl", "en"):
        text = (_REPO_ROOT / "runtime" / "epw_os" / "help" / language / "mv_synoptic.md").read_text(encoding="utf-8")
        assert "ADA-SEC" in text and ("Przyciski alarmowe" in text or "Alarm buttons" in text)
