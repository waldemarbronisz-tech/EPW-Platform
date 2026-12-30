"""User report 2026-12-30 (power supervision sources): the controller's
supervision reads ANY tag by name - a digital input of any card, a CORE
board tag, an internal bit of the logic - with the configured OK state.
This is what lets Studio offer those sources; here it is proved on the
runtime, with the project file as the source of the configuration."""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.intrusion_manager import IntrusionManager  # noqa: E402
from epw_os.core.tag_manager import TagManager, TagType  # noqa: E402
from epw_os.tests.test_intrusion_manager import FakeAuditLogger, FakeProjectManager  # noqa: E402


def _controller(mains_tag, mains_ok_state, battery_tag, battery_ok_state):
    bus = EventBus()
    tags = TagManager(bus)
    tags.add_tag("SEC1.DI.7", True, TagType.BOOL, source="HARDWARE")        # an ADA-SEC line: mains relay, NC
    tags.add_tag("Cabinet.Core.OnBattery", False, TagType.BOOL, source="HARDWARE")
    tags.add_tag("M.ZASILANIE_OK", True, TagType.BOOL)                       # a bit the logic writes from PWR.MAINS_OK
    pm = FakeProjectManager()
    pm.set_intrusion_power_supervision({"mains_tag": mains_tag, "mains_ok_state": mains_ok_state,
                                        "battery_tag": battery_tag, "battery_ok_state": battery_ok_state})
    audit = FakeAuditLogger()
    im = IntrusionManager(bus, tags, pm, audit)
    return im, tags, audit


def test_an_ada_sec_line_and_the_core_boards_battery_tag_drive_the_technical_alarm():
    im, tags, audit = _controller("SEC1.DI.7", True, "Cabinet.Core.OnBattery", False)
    assert tags.get_value("Security.Power.MainsOk") is True and tags.get_value("Security.Power.BatteryOk") is True
    assert tags.get_value("Security.System.TechnicalAlarm") is False
    tags.update_tag("SEC1.DI.7", False)                                      # the mains relay drops
    assert tags.get_value("Security.Power.MainsOk") is False and tags.get_value("Security.System.TechnicalAlarm") is True
    assert any(e[0] == "INTRUSION_MAINS_FAILED" for e in audit.entries)
    tags.update_tag("SEC1.DI.7", True)
    assert tags.get_value("Security.Power.MainsOk") is True and tags.get_value("Security.System.TechnicalAlarm") is False
    tags.update_tag("Cabinet.Core.OnBattery", True)                          # the controller runs from its battery
    assert tags.get_value("Security.Power.BatteryOk") is False and tags.get_value("Security.System.TechnicalAlarm") is True
    assert any(e[0] == "INTRUSION_BATTERY_FAULT" for e in audit.entries)


def test_an_internal_bit_is_a_source_too_and_an_unknown_tag_reads_as_ok():
    im, tags, audit = _controller("M.ZASILANIE_OK", True, "PWR.BACKUP_AVAILABLE", True)
    assert tags.get_value("Security.Power.MainsOk") is True
    assert tags.get_value("Security.Power.BatteryOk") is True, "PWR.* is a logic signal, not a tag: unknown = OK, no false alarm"
    tags.update_tag("M.ZASILANIE_OK", False)
    assert tags.get_value("Security.Power.MainsOk") is False and tags.get_value("Security.System.TechnicalAlarm") is True
    assert tags.get_value("Security.System.Alarm") is False, "a technical alarm, never an intrusion alarm"
