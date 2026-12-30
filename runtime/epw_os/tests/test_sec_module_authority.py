"""Etap C, "pięć płytek": z kartą ADA-SEC autorytetem jest moduł.

Cztery dowody, których żąda zadanie:
  1. przy obecnym `ADA-SEC` runtime nie zapisuje uzbrojenia ani blokad
     do `runtime_state.json`,
  2. żądanie rozbrojenia idzie przez `CommandManager` i nie dotyka
     wyjść bezpośrednio,
  3. utrata łączności daje złą jakość tagów, a nie „spokój",
  4. blokada ustawiona z runtime jest widoczna jako stan modułu, a nie
     jako lokalny zapis.

Nic z tego nie jest sprawdzone na sprzęcie: płytki SEC01 rev. A ani
firmware nie ma. Sprawdzone jest zachowanie oprogramowania.
"""
import pytest

from epw_os.core.access_manager import AccessLevel
from epw_os.core.events import EventBus
from epw_os.core.intrusion_manager import IntrusionManager, ZoneState
from epw_os.core.sec_module_authority import (
    SecModuleAuthority, command_tag, module_is_authority, sec_card_ids, sec_command_definitions,
)
from epw_os.core.tag_manager import TagManager, TagQuality

from shared import module_catalog as MC


# --- harness ---------------------------------------------------------------

class FakeProjectManager:
    """Only what these two modules actually read. `config["devices"]` is
    the real runtime shape (one entry per card+kind)."""

    def __init__(self, devices=None, zones=None, lines=None):
        self.config = {"devices": list(devices or [])}
        self._zones = list(zones or [])
        self._lines = list(lines or [])
        self._line_supervision = {}
        self._power_supervision = {}
        self._alarm_memory = {}
        self._history_retention = {}
        # What _persist_operation_state() would write - the whole point
        # of proof 1 is that this stays untouched.
        self.operation_state_writes = []
        self.armed_zones_asked = 0

    def get_intrusion_zones(self):
        return self._zones

    def get_intrusion_lines(self):
        return self._lines

    def get_intrusion_line_supervision(self):
        return self._line_supervision

    def set_intrusion_line_supervision(self, data):
        self._line_supervision = dict(data)

    def get_intrusion_power_supervision(self):
        return self._power_supervision

    def set_intrusion_power_supervision(self, data):
        self._power_supervision = dict(data)

    def get_analog_points(self):
        return []

    def get_intrusion_alarm_memory(self):
        return self._alarm_memory

    def set_intrusion_alarm_memory(self, data):
        self._alarm_memory = dict(data)

    def get_intrusion_history_retention(self):
        return self._history_retention

    def set_intrusion_history_retention(self, data):
        self._history_retention = dict(data)

    def set_intrusion_operation_state(self, armed, bypassed, modes=None):
        self.operation_state_writes.append({"armed": list(armed), "bypassed": list(bypassed),
                                            "modes": dict(modes or {})})
        return True

    def get_intrusion_armed_zones(self):
        self.armed_zones_asked += 1
        return []

    def get_intrusion_arm_modes(self):
        return {}

    def save_project(self):
        pass


class FakeCommandManager:
    """Records what was requested. Writes nothing anywhere - which is the
    point of proof 2: the request path must not reach an output."""

    class _Record:
        def __init__(self, state, reason=""):
            self.state = state
            self.reason = reason

    def __init__(self, state="SUCCESS", reason=""):
        self.requests = []
        self._state = state
        self._reason = reason
        self.definitions = {}

    def request_command_ex(self, target, action, user="Operator", source="GUI"):
        self.requests.append({"target": target, "action": action, "user": user, "source": source})
        return self._Record(self._state, self._reason)

    def load_definitions(self, definitions):
        self.definitions.update(definitions)


class FakeAuditLogger:
    def __init__(self):
        self.entries = []

    def record(self, event_type, actor, detail="", success=True):
        self.entries.append((event_type, actor, detail, success))


class FakeAlarmManager:
    def __init__(self):
        self.triggered = {}
        self.cleared = []

    def trigger_alarm(self, id, message, source_tag="", priority=2):
        self.triggered[id] = {"message": message, "source_tag": source_tag, "priority": priority}

    def clear_alarm(self, id):
        self.cleared.append(id)
        self.triggered.pop(id, None)


SEC_DEVICES = [{"id": "SEC1", "kind": "DI", "model": "ADA-SEC", "channels": 24,
                "modbus_unit_id": 3, "location": "", "bus": "A"}]
ADA_DEVICES = [{"id": "ADA1", "kind": "DI", "model": "ADA-16", "channels": 16,
                "modbus_unit_id": 10, "location": "", "bus": "A"}]

ZONES = [{"id": "PARTER", "name": "Parter", "exit_delay_seconds": 30.0, "entry_delay_seconds": 30.0}]
LINES = [{"id": "L1", "name": "Drzwi", "zone_id": "PARTER", "tag": "SEC1.DI.1",
          "normal_state": "NC", "line_type": "INSTANT"}]


@pytest.fixture
def bus():
    return EventBus()


@pytest.fixture
def tags(bus):
    return TagManager(bus)


def _authority(tags, command_manager=None, alarm_manager=None, audit=None):
    authority = SecModuleAuthority(
        tags, "SEC1", command_manager=command_manager, audit_logger=audit,
        alarm_manager=alarm_manager, zone_numbers={"PARTER": 1}, line_numbers={"L1": 1, "L7": 7},
    )
    authority.register_tags()
    return authority


def _image(state=MC.SEC_SYSTEM_DISARMED, flags=0, bypass_low=0, bypass_high=0, warmup=0, lines=None):
    words = {
        MC.IMAGE_SEC_SYSTEM_STATE: state,
        MC.IMAGE_SEC_ALARM_FLAGS: flags,
        MC.IMAGE_SEC_BYPASS_LOW: bypass_low,
        MC.IMAGE_SEC_BYPASS_HIGH: bypass_high,
        MC.IMAGE_SEC_WARMUP_REMAINING: warmup,
    }
    for line in range(1, MC.SEC_LINE_COUNT + 1):
        words[MC.IMAGE_SEC_LINE_STATE_BASE + line - 1] = (lines or {}).get(line, MC.SEC_STATE_SECURE)
    return words


# --- kiedy moduł rządzi -----------------------------------------------------

def test_an_ada_sec_card_makes_the_module_the_authority_and_nothing_else_does():
    assert sec_card_ids(FakeProjectManager(SEC_DEVICES)) == ["SEC1"]
    assert module_is_authority(FakeProjectManager(SEC_DEVICES)) is True
    # Bez tej karty obecny system w oprogramowaniu działa jak dotąd.
    assert module_is_authority(FakeProjectManager(ADA_DEVICES)) is False
    assert module_is_authority(FakeProjectManager([])) is False
    # Stara karta "ADA" to nie ADA Secure.
    assert module_is_authority(FakeProjectManager(
        [{"id": "ADA1", "kind": "DO", "model": "ADA"}])) is False


def test_one_card_with_several_channel_kinds_is_still_one_module():
    devices = SEC_DEVICES + [{"id": "SEC1", "kind": "AI", "model": "ADA-SEC", "channels": 0}]
    assert sec_card_ids(FakeProjectManager(devices)) == ["SEC1"]


# --- DOWÓD 1: nic nie idzie do runtime_state.json ---------------------------

def test_with_ada_sec_the_runtime_writes_neither_arming_nor_bypass_to_disk(bus, tags):
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    manager.sec_authority = _authority(tags, FakeCommandManager())
    assert manager.module_is_authority() is True

    manager.arm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR)
    manager.disarm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR)
    manager.bypass_line("L1", True, "Engineer", level=AccessLevel.ENGINEER)
    manager.bypass_line("L1", False, "Engineer", level=AccessLevel.ENGINEER)

    assert project.operation_state_writes == [], (
        "uzbrojenie i blokady mieszkają we Flashu modułu - zapis po stronie runtime byłby "
        f"nie do zdjęcia przy padniętym sterowniku; zapisano: {project.operation_state_writes}")
    manager.teardown()


def test_without_ada_sec_the_arming_is_still_written_exactly_as_before(bus, tags):
    """Granica: istniejącego systemu nie osłabiamy."""
    project = FakeProjectManager(ADA_DEVICES, ZONES, LINES)
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    assert manager.module_is_authority() is False

    manager.arm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR, force=True)
    assert project.operation_state_writes, "bez ADA-SEC uzbrojenie nadal ma trafiać na dysk"
    assert project.operation_state_writes[-1]["armed"] == ["PARTER"]
    manager.teardown()


def test_with_ada_sec_nothing_is_restored_from_disk_after_a_restart(bus, tags):
    """Moduł trzymał uzbrojenie przez zanik zasilania - przywracanie
    starszej opinii sterownika to właśnie awaria „dwóch właścicieli"."""
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    assert project.armed_zones_asked == 0, (
        "runtime nie ma nawet pytać dysku o uzbrojenie, gdy rządzi moduł")
    manager.teardown()


# --- DOWÓD 2: rozbrojenie idzie przez CommandManager ------------------------

def test_a_disarm_request_goes_through_the_command_manager_and_touches_no_output(bus, tags):
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    commands = FakeCommandManager()
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    manager.sec_authority = _authority(tags, commands)

    # Każda zmiana JAKIEGOKOLWIEK taga w trakcie żądania - nie tylko
    # wyjścia - żeby test łapał też drogę na skróty przez inny tag.
    touched = []
    bus.subscribe("tag_changed", lambda name, value, quality: touched.append(name))

    assert manager.disarm_zone("PARTER", "Kowalski", level=AccessLevel.OPERATOR) is True

    outputs = [n for n in touched if ".DO." in n or ".AO." in n]
    assert outputs == [], f"żądanie dotknęło wyjść: {outputs}"
    assert touched == [], (
        "żądanie rozbrojenia ma tylko wyjść przez CommandManager - nie zmienia tu żadnego stanu; "
        f"zmienione tagi: {touched}")

    assert len(commands.requests) == 1, f"spodziewane jedno żądanie, są: {commands.requests}"
    assert commands.requests[0]["target"] == "SEC1.SEC"
    assert commands.requests[0]["action"] == "DISARM"
    assert commands.requests[0]["user"] == "Kowalski"
    # Stan strefy po stronie runtime się NIE zmienił - zmieni go dopiero
    # to, co zgłosi moduł.
    assert manager.get_zone_state("PARTER") == ZoneState.DISARMED
    manager.teardown()


def test_an_arm_request_names_the_mode_and_a_night_arm_is_a_different_command(bus, tags):
    from epw_os.core.intrusion_manager import ArmMode
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    commands = FakeCommandManager()
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    manager.sec_authority = _authority(tags, commands)

    manager.arm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR)
    manager.arm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR, mode=ArmMode.NIGHT)
    assert [r["action"] for r in commands.requests] == ["ARM_FULL", "ARM_NIGHT"]
    manager.teardown()


def test_with_the_module_in_charge_but_no_request_path_the_action_is_refused(bus, tags):
    """Cicha zmiana stanu po stronie runtime pokazałaby operatorowi
    rozbrojenie, które nigdy nie dotarło do centrali."""
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    audit = FakeAuditLogger()
    manager = IntrusionManager(bus, tags, project, audit)
    manager.sec_authority = None

    assert manager.disarm_zone("PARTER", "Operator", level=AccessLevel.OPERATOR) is False
    assert project.operation_state_writes == []
    refusals = [e for e in audit.entries if e[0] == "SEC_MODULE_REQUEST" and e[3] is False]
    assert refusals, "odmowa ma być słyszalna w dzienniku audytu"
    manager.teardown()


def test_a_blocked_command_is_reported_as_refused_with_the_reason(bus, tags):
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    commands = FakeCommandManager(state="BLOCKED", reason="Platform Safety: training mode")
    authority = _authority(tags, commands, audit=FakeAuditLogger())
    accepted, reason = authority.request("DISARM", "PARTER", user="Operator")
    assert accepted is False
    assert "training mode" in reason


def test_every_alarm_action_is_an_ordinary_command_definition():
    definitions = sec_command_definitions(["SEC1"])
    for action in ("ARM_FULL", "ARM_NIGHT", "DISARM", "BYPASS_LINE", "UNBYPASS_LINE",
                   "WALK_TEST_START", "WALK_TEST_STOP", "SILENCE", "CLEAR_ALARM_MEMORY"):
        key = f"SEC1.SEC.{action}"
        assert key in definitions, f"brak definicji komendy {key}"
        assert definitions[key]["output_tag"] == command_tag("SEC1")
        assert definitions[key]["output_value"] == MC.SEC_CMD_CODES[action]
    assert sec_command_definitions([]) == {}


def test_a_bypass_request_for_a_line_outside_this_module_is_refused_not_guessed(tags):
    authority = _authority(tags, FakeCommandManager())
    accepted, reason = authority.request("BYPASS_LINE", "L99", user="Engineer")
    assert accepted is False
    assert "L99" in reason
    accepted, reason = authority.request("WHATEVER", "PARTER")
    assert accepted is False and "unknown action" in reason


# --- DOWÓD 3: utrata łączności to zła jakość, nie spokój --------------------

def test_a_lost_link_gives_bad_quality_and_never_reads_secure(tags):
    alarms = FakeAlarmManager()
    authority = _authority(tags, FakeCommandManager(), alarm_manager=alarms, audit=FakeAuditLogger())
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_ARMED, lines={5: MC.SEC_STATE_VIOLATED}))
    assert tags.get_tag("Security.Module.SEC1.SystemState").value == "ARMED"
    assert tags.get_tag("Security.Module.SEC1.SystemState").quality == TagQuality.GOOD

    authority.mark_link_lost("timeout")

    for suffix in ("SystemState", "Alarm", "BypassedCount", "DetectorWarmupRemaining", "LinkOk"):
        tag = tags.get_tag(f"Security.Module.SEC1.{suffix}")
        assert tag.quality == TagQuality.BAD, f"{suffix} ma mieć złą jakość po utracie łączności"
    # Wartości zostają, nie są zerowane: ostatnie, co wiemy, to ARMED.
    assert tags.get_tag("Security.Module.SEC1.SystemState").value == "ARMED"
    assert tags.get_tag("Security.Module.SEC1.Line.5.State").value == "VIOLATED"
    assert tags.get_tag("Security.Module.SEC1.Line.5.State").quality == TagQuality.BAD
    # Żadna linia nie przechodzi w SECURE przy braku danych.
    for line in range(1, MC.SEC_LINE_COUNT + 1):
        tag = tags.get_tag(f"Security.Module.SEC1.Line.{line}.State")
        assert tag.quality == TagQuality.BAD
    assert authority.link_ok() is False
    assert authority.module_state()["link_ok"] is False
    assert "SEC_MODULE_LINK_LOST_SEC1" in alarms.triggered


def test_tags_start_bad_before_the_first_read(tags):
    """Przed pierwszym odczytem sterownik naprawdę nie wie, co robi moduł."""
    _authority(tags)
    assert tags.get_tag("Security.Module.SEC1.SystemState").value == "UNKNOWN"
    assert tags.get_tag("Security.Module.SEC1.SystemState").quality == TagQuality.BAD
    assert tags.get_tag("Security.Module.SEC1.LinkOk").value is False


def test_a_line_state_code_the_firmware_invented_is_not_silently_secure(tags):
    authority = _authority(tags)
    authority.apply_module_image(_image(lines={3: 99}))
    tag = tags.get_tag("Security.Module.SEC1.Line.3.State")
    assert tag.value == "UNDETERMINED"
    assert tag.quality == TagQuality.BAD
    assert tags.get_tag("Security.Module.SEC1.Line.1.State").quality == TagQuality.GOOD


def test_a_tamper_while_disarmed_still_reads_as_an_alarm(tags):
    """Sabotaż przy rozbrojonym systemie jest alarmem i nie ma prawa
    czytać się jako spokój tylko dlatego, że słowo stanu mówi DISARMED."""
    authority = _authority(tags)
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_DISARMED, flags=MC.SEC_ALARM_TAMPER))
    assert tags.get_tag("Security.Module.SEC1.Alarm").value is True
    assert tags.get_tag("Security.Module.SEC1.AlarmFlags").value == MC.SEC_ALARM_TAMPER


def test_the_detector_warmup_is_a_visible_state_not_silence(tags):
    authority = _authority(tags)
    authority.apply_module_image(_image(warmup=42))
    tag = tags.get_tag("Security.Module.SEC1.DetectorWarmupRemaining")
    assert tag.value == 42 and tag.quality == TagQuality.GOOD
    assert authority.module_state()["warmup_remaining"] == 42


# --- DOWÓD 4: blokada to stan modułu, nie lokalny zapis ---------------------

def test_a_bypass_set_from_the_runtime_shows_up_as_module_state(bus, tags):
    project = FakeProjectManager(SEC_DEVICES, ZONES, LINES)
    commands = FakeCommandManager()
    manager = IntrusionManager(bus, tags, project, FakeAuditLogger())
    authority = _authority(tags, commands)
    manager.sec_authority = authority

    assert manager.bypass_line("L1", True, "Engineer", level=AccessLevel.ENGINEER) is True
    assert commands.requests[-1]["action"] == "BYPASS_LINE"
    # Zanim moduł to potwierdzi, runtime nie twierdzi, że linia jest
    # zablokowana - nie ma lokalnego zapisu, z którego miałby to wziąć.
    assert authority.bypassed_lines() == set()
    assert project.operation_state_writes == []

    # Moduł zgłasza linię 1 jako zablokowaną - DOPIERO to jest stan.
    authority.apply_module_image(_image(bypass_low=0b1))
    assert authority.bypassed_lines() == {1}
    assert tags.get_tag("Security.Module.SEC1.Line.1.Bypassed").value is True
    assert tags.get_tag("Security.Module.SEC1.BypassedLines").value == "1"
    assert tags.get_tag("Security.Module.SEC1.BypassedCount").value == 1
    manager.teardown()


def test_the_bypass_list_covers_all_24_lines_across_both_words(tags):
    authority = _authority(tags)
    authority.apply_module_image(_image(bypass_low=0b1000000000000001, bypass_high=0b10000000))
    assert authority.bypassed_lines() == {1, 16, 24}
    assert tags.get_tag("Security.Module.SEC1.BypassedLines").value == "1,16,24"
    assert tags.get_tag("Security.Module.SEC1.BypassedCount").value == 3


def test_the_bypass_list_is_available_at_any_time_without_a_subpage(tags):
    authority = _authority(tags)
    authority.apply_module_image(_image(bypass_low=0b110))
    state = authority.module_state()
    assert state["bypassed_lines"] == [2, 3]
    assert state["link_ok"] is True


# --- rozbieżność jest alarmem, nie cichą korektą ----------------------------

def test_a_module_that_does_not_do_what_was_asked_raises_an_alarm(tags, monkeypatch):
    import epw_os.core.sec_module_authority as sma
    alarms = FakeAlarmManager()
    audit = FakeAuditLogger()
    authority = _authority(tags, FakeCommandManager(), alarm_manager=alarms, audit=audit)

    clock = {"now": 1000.0}
    monkeypatch.setattr(sma.time, "monotonic", lambda: clock["now"])
    authority.request("DISARM", "PARTER", user="Operator")

    # Zaraz po żądaniu moduł jeszcze nie zdążył - to nie jest rozbieżność.
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_ARMED))
    assert alarms.triggered.get("SEC_MODULE_DISCREPANCY_SEC1") is None
    assert tags.get_tag("Security.Module.SEC1.Discrepancy").value is False

    clock["now"] += sma.DISCREPANCY_GRACE_SECONDS + 1
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_ARMED))
    alarm = alarms.triggered.get("SEC_MODULE_DISCREPANCY_SEC1")
    assert alarm is not None, "rozbieżność ma być alarmem, nie cichą korektą"
    assert "DISARM" in alarm["message"] and "ARMED" in alarm["message"]
    assert tags.get_tag("Security.Module.SEC1.Discrepancy").value is True
    assert any(e[0] == "SEC_MODULE_DISCREPANCY" and e[3] is False for e in audit.entries)


def test_a_module_that_did_what_was_asked_clears_the_discrepancy(tags, monkeypatch):
    import epw_os.core.sec_module_authority as sma
    alarms = FakeAlarmManager()
    authority = _authority(tags, FakeCommandManager(), alarm_manager=alarms)
    clock = {"now": 500.0}
    monkeypatch.setattr(sma.time, "monotonic", lambda: clock["now"])

    authority.request("DISARM", "PARTER", user="Operator")
    clock["now"] += sma.DISCREPANCY_GRACE_SECONDS + 1
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_DISARMED))
    assert alarms.triggered.get("SEC_MODULE_DISCREPANCY_SEC1") is None
    assert tags.get_tag("Security.Module.SEC1.Discrepancy").value is False


def test_an_arm_passing_through_its_exit_delay_is_not_a_discrepancy(tags, monkeypatch):
    import epw_os.core.sec_module_authority as sma
    alarms = FakeAlarmManager()
    authority = _authority(tags, FakeCommandManager(), alarm_manager=alarms)
    clock = {"now": 10.0}
    monkeypatch.setattr(sma.time, "monotonic", lambda: clock["now"])

    authority.request("ARM_FULL", "PARTER", user="Operator")
    clock["now"] += sma.DISCREPANCY_GRACE_SECONDS + 1
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_EXIT_DELAY))
    assert alarms.triggered.get("SEC_MODULE_DISCREPANCY_SEC1") is None


def test_a_bypass_request_is_never_judged_as_a_system_state_discrepancy(tags, monkeypatch):
    """Blokada nie zmienia stanu systemu - ocenianie jej po słowie 1003
    produkowałoby alarm przy każdej blokadzie."""
    import epw_os.core.sec_module_authority as sma
    alarms = FakeAlarmManager()
    authority = _authority(tags, FakeCommandManager(), alarm_manager=alarms)
    clock = {"now": 10.0}
    monkeypatch.setattr(sma.time, "monotonic", lambda: clock["now"])

    authority.request("BYPASS_LINE", "L1", user="Engineer")
    clock["now"] += sma.DISCREPANCY_GRACE_SECONDS + 1
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_DISARMED, bypass_low=0b1))
    assert alarms.triggered.get("SEC_MODULE_DISCREPANCY_SEC1") is None
