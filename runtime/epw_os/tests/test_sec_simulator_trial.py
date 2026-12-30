"""Etap F, "pięć płytek": próba na symulatorze - od projektu zrobionego
narzędziami Studia, przez EPW OS i wirtualną magistralę, do przycisku na
panelu. Moduł ADA-SEC jest emulowany (tools/device_emulation.SecEmulator)
na wirtualnej magistrali (tools/modbus_sim.VirtualBus).

Dowody:
  1. nastawy linii wyprowadzone z projektu (typ, strefa) docierają do
     modułu, a jego obraz wraca jako tagi dobrej jakości - stan systemu,
     stan linii, styk jako `<karta>.DI.<n>`;
  2. żądanie z EPW OS to jeden FC16 rejestrów 400-402 z numerem
     sekwencji; moduł uzbraja, alarmuje, rozbraja - EPW OS to CZYTA;
  3. odmowa modułu (otwarta linia, klawiatura trzyma system) wraca jako
     `LastRequestResult` z wpisem w dzienniku, bez lokalnej zmiany;
  4. cisza modułu = zła jakość tagów i alarm, powrót = dobra jakość;
  5. restart sterownika nie wysyła żadnego żądania - uzbrojenie zostaje
     w module;
  6. kliknięcie przycisku alarmowego na synoptyce panelu, z prawdziwym
     rdzeniem, kończy się rozkazem w emulatorze.

Nic z tego nie jest sprawdzone na sprzęcie: płytki SEC01 ani firmware
nie ma. Sprawdzone jest, że oprogramowanie czyta i prosi, nie decyduje.
"""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

os.environ["EPW_TESTING"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from epw_os.core import project_format as pf  # noqa: E402
from epw_os.core.access_manager import AccessLevel  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.sec_module_authority import SecModuleAuthority, command_tag  # noqa: E402
from epw_os.core.tag_manager import TagManager, TagQuality, TagType  # noqa: E402
from epw_os.drivers.modbus_driver import MC, ModbusDriver  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.append(str(_TOOLS))      # modbus_sim imports device_emulation by name, as its main() does


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_sec_trial", _TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sim = _load_tool("modbus_sim")
emu = _load_tool("device_emulation")

UNIT = 3
ARM_BUTTON = {"id": "arm", "type": "scada.push_button", "category": "SCADA", "x": 60, "y": 60, "rotation": 0,
              "scaleX": 1, "scaleY": 1, "visible": True, "locked": False, "layer": 1, "tag": "", "description": "",
              "color": "", "fill": "", "border": "", "text": "UZBRÓJ", "font": "", "fontSize": 13, "tooltip": "",
              "width": 150, "height": 150, "customProperties": {}, "editor": {},
              "bindings": {"command": {"action": "ARM_FULL", "target": "PARTER"}}}
DISARM_BUTTON = dict(ARM_BUTTON, id="disarm", x=260, text="ROZBRÓJ",
                     bindings={"command": {"action": "DISARM", "target": "PARTER"}})


def _wait(predicate, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def _project():
    """What Studio would save: an ADA-SEC "SEC1" at unit 3 with three
    lines in two zones (L1 door, L2 window on PARTER; L3 on GARAZ), one
    NO line, and a screen with an arm and a disarm button."""
    project = pf.new_project("Próba SEC")
    project.modules = ["intrusion"]
    project.cards = [pf.Card("SEC1", "ADA-SEC", channel_kinds=dict(MC.module_spec("ADA-SEC").channel_kinds),
                             modbus_unit_id=UNIT, link_loss_ms=600)]
    project.points = [pf.Point(address=f"SEC1.DI.{n}") for n in range(1, 25)]
    project.zones = [pf.Zone(id="PARTER", name="Parter"), pf.Zone(id="GARAZ", name="Garaż")]
    project.lines = [
        pf.Line(id="L1", name="Drzwi", zone_id="PARTER", tag="SEC1.DI.1", normal_state=pf.NORMAL_STATE_NC),
        pf.Line(id="L2", name="Okno", zone_id="PARTER", tag="SEC1.DI.2", normal_state=pf.NORMAL_STATE_NC),
        pf.Line(id="L3", name="Brama", zone_id="GARAZ", tag="SEC1.DI.3", normal_state=pf.NORMAL_STATE_NO),
    ]
    project.screens = {"format": "EPW_SYNOPTIC", "schema_version": 2, "project": {"name": "Próba"},
                       "screens": [{"id": "s1", "name": "Główny"}], "activeScreenId": "s1",
                       "canvas": {"width": 800, "height": 600, "background": "#00CFCF"},
                       "objects": [ARM_BUTTON, DISARM_BUTTON], "devices": []}
    return project


def _view(project):
    from epw_os.core.project_epw import build_project_view
    return build_project_view(project)


@pytest.fixture
def sec_bus():
    bus = sim.VirtualBus({UNIT: {}})
    dispatcher = emu.EmulationDispatcher(bus)
    module = emu.SecEmulator(bus, UNIT)
    dispatcher.attach(module)
    yield bus, module
    bus.close()


def _tcp(bus):
    return {"transport": "TCP", "host": "127.0.0.1", "tcp_port": bus.port}


def _settings():
    return {"poll_interval_ms": 30, "timeout_s": 0.25, "retries": 0, "silent_retry_max_s": 1.0,
            "diag_interval_s": 0.5, "settings_retry_max_s": 4.0}


class _Audit:
    def __init__(self):
        self.entries = []

    def record(self, event_type, actor, detail="", success=True):
        self.entries.append((event_type, actor, detail, success))


def test_the_project_is_one_studio_accepts(tmp_path):
    """The same project passes Studio's own "Sprawdź projekt" with no
    error - the trial starts from a project Studio would let out."""
    from studio.shell import i18n as shell_i18n
    from studio.shell.project_panels import validate_project
    before = shell_i18n.get_language()
    shell_i18n.set_language("pl")
    try:
        project = _project()
        errors = [i.message for i in validate_project(project) if i.severity == "error"]
    finally:
        shell_i18n.set_language(before)     # Studio's language is process-wide: leave it as found
    assert errors == []
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    again = pf.load_project(path)
    assert [c.model for c in again.cards] == ["ADA-SEC"] and len(again.lines) == 3
    assert again.screens["objects"][0]["bindings"]["command"] == {"action": "ARM_FULL", "target": "PARTER"}


# --- DOWÓD 1 i 2: sterownik + autorytet, bez pełnego rdzenia ---------------------------------------

def test_settings_reach_the_module_and_its_image_comes_back_as_tags(sec_bus):
    bus, module = sec_bus
    project = _project()
    view = _view(project)
    events = EventBus()
    tags = TagManager(events)
    events.subscribe("driver_update", lambda name, value, quality: tags.update_tag(name, value, TagQuality(quality))
                     if tags.get_tag(name) else tags.add_tag(name, value, TagType.BOOL, quality=TagQuality(quality)))
    audit = _Audit()
    authority = SecModuleAuthority(tags, "SEC1", command_manager=None, audit_logger=audit,
                                   zone_numbers={"PARTER": 1, "GARAZ": 2}, line_numbers={"L1": 1, "L2": 2, "L3": 3})
    authority.register_tags()
    events.subscribe("sec_module_image", lambda card, words: authority.apply_module_image(words))
    events.subscribe("sec_module_link_lost", lambda card, reason: authority.mark_link_lost(reason))

    driver = ModbusDriver(events, bus_name="A", tag_reader=lambda name: tags.get_value(name),
                          sec_request_reader=lambda card: authority.outgoing_request())
    assert driver.configure(_tcp(bus), view["devices"], _settings(),
                            {"settings": view["module_settings"], "rgb": view["module_rgb"]}) == ["SEC1"]
    driver.start()
    try:
        expected = {int(a): v for a, v in view["module_settings"]["SEC1"].items()}
        assert _wait(lambda: module.accepted and module.applied == expected)
        assert module.line_type(1) == MC.SEC_LINE_NC and module.line_type(3) == MC.SEC_LINE_NO
        assert (module.line_zone(1), module.line_zone(2), module.line_zone(3), module.line_zone(4)) == (1, 1, 2, 0)
        assert expected[MC.SETTINGS_LINK_LOSS] == 6

        state = lambda: tags.get_tag("Security.Module.SEC1.SystemState")  # noqa: E731
        assert _wait(lambda: state().quality == TagQuality.GOOD and state().value == "DISARMED")
        assert tags.get_value("Security.Module.SEC1.LinkOk") is True
        # L3 is NO with its contact closed: the module says VIOLATED, and that is what the tags say.
        # the image after the commit: L3 runs as NO now, its closed contact is a violation
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.Line.3.State") == "VIOLATED")
        assert tags.get_value("Security.Module.SEC1.Line.1.State") == "SECURE"
        assert (tags.get_value("SEC1.DI.1"), tags.get_value("SEC1.DI.3")) == (True, True)
        assert tags.get_tag("SEC1.DI.1").quality == TagQuality.GOOD
        # the door opens
        module.set_contact(1, False)
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.Line.1.State") == "VIOLATED"
                     and tags.get_value("SEC1.DI.1") is False)
        # a tampered line is not a contact reading: the DI tag goes BAD, the state tag says TAMPER
        module.set_line_state(2, MC.SEC_STATE_TAMPER)
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.Line.2.State") == "TAMPER"
                     and tags.get_tag("SEC1.DI.2").quality == TagQuality.BAD)
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.Alarm") is True)   # tamper flag
        module.set_line_state(2, None)
        module.set_contact(1, True)
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.Alarm") is False)

        # DOWÓD 4: silence - every module tag BAD, not calm; back - GOOD again
        bus.silence(UNIT)
        assert _wait(lambda: state().quality == TagQuality.BAD, timeout=8.0)
        assert state().value == "DISARMED" and tags.get_value("Security.Module.SEC1.LinkOk") is False
        assert any(e[0] == "SEC_MODULE_LINK_LOST" for e in audit.entries)
        bus.silence(UNIT, False)
        assert _wait(lambda: state().quality == TagQuality.GOOD, timeout=8.0)
    finally:
        driver.stop()


# --- DOWÓD 2, 3, 5, 6: pełny rdzeń -------------------------------------------------------------------

def _controller(directory: Path, port: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    project = _project()
    project.modbus_bus = pf.ModbusBusConfig(transport="TCP", host="127.0.0.1", tcp_port=port)
    path = directory / "projekt.epw"
    pf.save_project(project, path)
    (directory / "controller.local.json").write_text(json.dumps({
        "format": "EPW_CONTROLLER_SETTINGS", "schema_version": 1,
        "io_driver": {"driver": "MODBUS", "poll_interval_ms": 40, "timeout_s": 0.3, "retries": 0,
                      "silent_retry_max_s": 1.0, "diag_interval_s": 0.5}}), encoding="utf-8")
    return path


def _start(project_path):
    from epw_os.core.epw_core import EPWCore
    core = EPWCore()
    core.project_manager.project_file = str(project_path)
    core.startup()
    return core


def test_the_controller_asks_the_module_and_reads_what_it_decided(tmp_path, sec_bus, db):
    bus, module = sec_bus
    project_path = _controller(tmp_path / "controller", bus.port)
    core = _start(project_path)
    try:
        tags = core.tag_manager
        manager = core.intrusion_manager
        assert manager.module_is_authority() is True
        assert "SEC1" in core.sec_authorities
        state = lambda: tags.get_tag("Security.Module.SEC1.SystemState")  # noqa: E731
        assert _wait(lambda: module.accepted and state().quality == TagQuality.GOOD, timeout=8.0)
        assert state().value == "DISARMED"
        writes_before = len(bus.writes)

        # ARM: one FC16 of 400-402 with the zone number and a sequence; the module arms; EPW OS reads it.
        result = manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR)
        assert result.accepted is True, result
        assert _wait(lambda: module.requests and module.requests[-1][3] == MC.SEC_CMD_RESULT_ACCEPTED)
        code, argument, sequence, _ = module.requests[-1]
        assert (code, argument) == (MC.SEC_CMD_ARM_FULL, 1) and sequence >= 1
        request_writes = [w for w in bus.writes[writes_before:] if w[1] == "register" and 401 <= w[2] <= 403]
        assert [w[2] for w in request_writes] == [401, 402, 403], "code, argument, sequence - one FC16, nothing else"
        assert module.armed_zones == {1}
        assert _wait(lambda: state().value == "ARMED")
        assert tags.get_value("Security.Module.SEC1.LastRequestResult") == "ACCEPTED"
        assert tags.get_value("Security.Module.SEC1.Discrepancy") is False
        # Locally nothing was stored: the software zone state is untouched, the module's state is the tag.
        assert tags.get_value("Security.Zone.PARTER.State") == "DISARMED"

        # The door opens on an armed zone: the MODULE alarms, EPW OS reads the alarm.
        module.set_contact(1, False)
        assert _wait(lambda: state().value == "ALARM" and tags.get_value("Security.Module.SEC1.Alarm") is True)
        assert module.sounder_on is True
        assert manager.request_action("SILENCE", None, actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: module.sounder_on is False)

        # DISARM: the module disarms; the alarm ends in the module, and the tags follow.
        assert manager.request_action("DISARM", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: state().value == "DISARMED" and tags.get_value("Security.Module.SEC1.Alarm") is False)

        # DOWÓD 3: the door is still open - the module REFUSES the arm (NOT_READY); EPW OS reports it, changes nothing.
        audit_before = len(core.audit_logger.get_entries()) if hasattr(core.audit_logger, "get_entries") else None
        result = manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR)
        assert result.accepted is True, "CommandManager let it through - the module is the one to say no"
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.LastRequestResult") == "REFUSED_NOT_READY")
        assert module.armed_zones == set() and state().value == "DISARMED"
        assert core.sec_authorities["SEC1"]._pending is None, "a refusal ends the request - it is not a discrepancy"
        # bypass the door, arm again: accepted; the bypass is the module's and shows in its tags
        assert manager.request_action("BYPASS_LINE", "L1", actor="Engineer", level=AccessLevel.ENGINEER).accepted
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.BypassedLines") == "1")
        assert manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: state().value == "ARMED")
        # a keypad takes the system: every request is REFUSED_LOCAL, audited as the module's answer
        module.local_hold = True
        assert manager.request_action("DISARM", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.LastRequestResult") == "REFUSED_LOCAL")
        assert state().value == "ARMED"
        module.local_hold = False
        time.sleep(0.3)

        # DOWÓD 6: the panel's synoptic button, on the real core, ends in a command in the module.
        from PySide6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance() or QApplication([])
        from epw_os.gui.synoptic.page_synoptic import PageSynoptic
        refusals = []
        QMessageBox.warning = staticmethod(lambda parent, title, text, *a, **k: refusals.append(text))
        access = type("Access", (), {"level": AccessLevel.OPERATOR, "has_access": lambda self, lvl: True,
                                     "current_actor": lambda self: "Jan Kowalski",
                                     "current_user_id": lambda self: None})()
        page = PageSynoptic(tags, project_manager=core.project_manager, apparatus_registry=core.apparatus_registry,
                            access_manager=access, command_manager=core.command_manager,
                            internal_bits=core.internal_bits, intrusion_manager=manager)
        page.confirm_alarm_action = lambda action, target_name: True
        disarm = page.screen.document.project.objects[1]
        shown = page.screen.presentation_for(disarm)
        assert (shown.action, shown.target) == ("DISARM", "PARTER")
        requests_before = len(module.requests)
        page._on_object_clicked(disarm, shown, None)
        app.processEvents()
        assert _wait(lambda: len(module.requests) > requests_before)
        assert module.requests[-1][0] == MC.SEC_CMD_DISARM and module.requests[-1][3] == MC.SEC_CMD_RESULT_ACCEPTED
        assert _wait(lambda: state().value == "DISARMED")
        assert module.bypassed == set(), "a bypass holds for one arming cycle - it dropped with the disarm"
        assert refusals == []
        # the bypass dropped with the disarm and the door is STILL open: the module refuses again,
        # and nothing on the screen pretends otherwise
        assert manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: module.requests[-1][0] == MC.SEC_CMD_ARM_FULL
                     and module.requests[-1][3] == MC.SEC_CMD_RESULT_REFUSED_NOT_READY)
        assert _wait(lambda: tags.get_value("Security.Module.SEC1.LastRequestResult") == "REFUSED_NOT_READY")
        assert state().value == "DISARMED" and module.armed_zones == set()
        # close the door, arm again, so the restart below has something to keep
        module.set_contact(1, True)
        assert _wait(lambda: tags.get_value("SEC1.DI.1") is True)
        assert manager.request_action("ARM_FULL", "PARTER", actor="Operator", level=AccessLevel.OPERATOR).accepted
        assert _wait(lambda: state().value == "ARMED")
    finally:
        core.shutdown()

    # DOWÓD 5: a restart of the controller asks the module for nothing - the arming is the module's.
    requests_before = len(module.requests)
    assert module.armed_zones == {1}
    core = _start(project_path)
    try:
        state = lambda: core.tag_manager.get_tag("Security.Module.SEC1.SystemState")  # noqa: E731
        assert _wait(lambda: state().quality == TagQuality.GOOD, timeout=8.0)
        time.sleep(0.5)
        assert state().value == "ARMED"
        assert len(module.requests) == requests_before, "a restart sent a request to the alarm module"
        assert module.commits == 1, "the settings were already right - no second commit"
    finally:
        core.shutdown()


def test_the_simulator_cli_knows_the_module_and_its_prompt_commands(capsys):
    assert sim.parse_emulate_arg("3:ADA-SEC") == (3, "ADA-SEC")
    bus = sim.VirtualBus({3: {}})
    try:
        _dispatcher, emulators = sim.attach_module_emulators(bus, {3: "ADA-SEC", 5: "ADA-16"})
        assert type(emulators[3]).__name__ == "SecEmulator" and type(emulators[5]).__name__ == "Ada16Emulator"
        module = emulators[3]
        described = module.describe()
        assert described["model"] == "ADA-SEC" and described["system_state"] == "DISARMED"
        # the prompt's own commands, as run_prompt dispatches them
        module.set_contact(1, False)
        assert module.line_state(1) == MC.SEC_STATE_VIOLATED
        module.local_hold = True
        holding = bus.units[3].holding
        holding[MC.COMMAND_SEC_CODE], holding[MC.COMMAND_SEC_ARGUMENT] = MC.SEC_CMD_DISARM, 0
        module.on_write("register", MC.COMMAND_SEC_SEQUENCE, 7)
        assert holding[MC.COMMAND_SEC_RESULT] == MC.SEC_CMD_RESULT_REFUSED_LOCAL
        # the same sequence again is not a new request
        module.on_write("register", MC.COMMAND_SEC_SEQUENCE, 7)
        assert len(module.requests) == 1
        module.local_hold = False
        holding[MC.COMMAND_SEC_CODE], holding[MC.COMMAND_SEC_ARGUMENT] = MC.SEC_CMD_BYPASS_LINE, 30
        module.on_write("register", MC.COMMAND_SEC_SEQUENCE, 8)
        assert holding[MC.COMMAND_SEC_RESULT] == MC.SEC_CMD_RESULT_REFUSED_UNKNOWN
    finally:
        bus.close()
    source = (_TOOLS / "modbus_sim.py").read_text(encoding="utf-8")
    assert "contact <unit> <line> open|close" in source and "local <unit> on|off" in source
    assert command_tag("SEC1") == "Security.Module.SEC1.CommandRequest"
