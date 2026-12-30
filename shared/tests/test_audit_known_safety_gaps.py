"""Known safety gaps discovered during the independent 1000-configuration audit.

These are deliberately xfail(strict=True): a future fix must turn each
into a normal passing regression. They are NOT waived as production-safe.
"""
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = str(ROOT / "runtime")
if RUNTIME not in sys.path:
    sys.path.insert(0, RUNTIME)

from shared import project_format as pf
from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager, TagType, TagQuality
from epw_os.core.logic_runtime import TagIOProvider
from epw_os.core.project_manager import ProjectManager
from epw_os.simulation.simulated_plant import SimulatedPlant


@pytest.mark.xfail(strict=True, reason="BUG: simulated feedback is generated from a real driver_update, without a training/simulation gate")
def test_real_driver_event_must_not_generate_fake_physical_feedback():
    bus = EventBus()
    seen = []
    bus.subscribe("driver_update", lambda tag, val, quality: seen.append((tag, val)))
    SimulatedPlant(bus, {
        "ADA_A.DO.1": {
            "trigger_value": True,
            "delay_ms": 0,
            "feedback_tag": "ELA_B.DI.1",
            "feedback_value": True,
        }
    })
    # Real ModbusDriver.write_tag emits this exact event after writing a coil.
    bus.emit("driver_update", "ADA_A.DO.1", True, "GOOD")
    assert not any(tag == "ELA_B.DI.1" for tag, _ in seen), "Real feedback must come from the ELA contact, not SimulatedPlant"


@pytest.mark.xfail(strict=True, reason="BUG: logic reads stale/failed digital inputs as valid TRUE")
def test_stale_digital_input_must_not_authorize_logic():
    manager = TagManager(EventBus())
    manager.add_tag("ELA_B.DI.1", True, TagType.BOOL, quality=TagQuality.STALE, source="HARDWARE")
    provider = TagIOProvider(manager)
    assert provider.read_digital_input("ELA_B.DI.1") is False, "Bad-quality input must fail safe or expose quality explicitly"


@pytest.mark.xfail(strict=True, reason="BUG: project installer accepts two modules at the same Modbus unit ID on one bus")
def test_project_install_must_refuse_duplicate_same_bus_modbus_addresses(tmp_path):
    project = pf.new_project("Duplicate Modbus unit")
    project.cards = [
        pf.Card("CARD_A", "ADA-16", {"DO":16}, modbus_unit_id=11, bus="A"),
        pf.Card("CARD_B", "ADA-16", {"DO":16}, modbus_unit_id=11, bus="A"),
    ]
    incoming = tmp_path / "incoming.epw"
    pf.save_project(project, incoming)
    controller = ProjectManager(project_file=str(tmp_path / "active.epw"))
    accepted, details = controller.install_project_file(incoming, actor="audit")
    assert accepted is False, "An ambiguous hardware address must block deployment"
