"""Etap A: the topology tree is the project's, and no screen invents a number.

Three things are checked here, each of which was a real defect:

  * the tree was four nodes written into the page's constructor - EPW
    Controller, ELA-01, ADA-01, EPM-01 - identical on every
    installation, named after hardware the project need not contain,
    and unable to show a card it did;
  * a card whose model this build does not know used to get a
    plausible-looking name;
  * every value in the device popup was invented, two of them wrong
    about the hardware that exists (STM32G474 for modules carrying an
    STM32G431CBT6, eight outputs for a sixteen-output ADA-16).

The last test is a search over the repository rather than over one
screen, because "no fabricated telemetry" is only true if it is true
everywhere - one page putting 42 C on screen undoes the other two.
"""
import re
from pathlib import Path

import pytest

from epw_os.gui.pages.topology_model import CORE_NODE_NAME, build_topology

_REPO = Path(__file__).resolve().parents[3]


def _devices():
    """What ProjectManager.config["devices"] holds for three cards on two
    buses - one row per (card, channel kind), which is the shape
    TagManager wants and therefore the shape this has to fold back."""
    return [
        {"id": "ADA1", "kind": "DI", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "location": "", "bus": "A"},
        {"id": "ADA1", "kind": "DO", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "location": "", "bus": "A"},
        {"id": "KARIS1", "kind": "AI", "model": "KARIS-8", "channels": 8,
         "modbus_unit_id": 5, "location": "", "bus": "A"},
        {"id": "SEC1", "kind": "DI", "model": "ADA-SEC", "channels": 24,
         "modbus_unit_id": 2, "location": "", "bus": "B"},
    ]


# --- the tree is the project's ----------------------------------------------

def test_three_cards_on_two_buses_give_exactly_those_three():
    topology = build_topology(_devices())

    assert [bus.bus for bus in topology.buses] == ["A", "B"]
    assert [c.card_id for c in topology.buses[0].cards] == ["ADA1", "KARIS1"]
    assert [c.card_id for c in topology.buses[1].cards] == ["SEC1"]
    assert len(topology.all_cards()) == 3, "a card appeared twice, or one was invented"


def test_nothing_that_is_not_in_the_project_appears():
    """The old tree showed ELA-01, ADA-01 and EPM-01 whatever the
    project said."""
    ids = {card.card_id for card in build_topology(_devices()).all_cards()}

    assert ids == {"ADA1", "KARIS1", "SEC1"}
    for invented in ("ELA-01", "ADA-01", "EPM-01", "ELA01", "ADA01"):
        assert invented not in ids


def test_a_card_with_two_channel_kinds_is_one_module_not_two():
    """ADA1 has DI and DO, so it arrives twice in the devices list. One
    row of the tree is one physical module."""
    cards = build_topology(_devices()).all_cards()
    ada = [c for c in cards if c.card_id == "ADA1"]

    assert len(ada) == 1
    assert dict(ada[0].channel_kinds) == {"DI": 16, "DO": 16}


def test_an_empty_project_gives_a_controller_with_no_cards():
    """Not four default devices. An empty controller is a real state and
    showing it is the honest answer."""
    topology = build_topology([])

    assert topology.core_name == CORE_NODE_NAME
    assert topology.buses == []
    assert topology.all_cards() == []


def test_the_compute_node_is_not_named_after_the_board_inside_it():
    """Swapping the computer must not rename anybody's screens."""
    assert CORE_NODE_NAME == "EPW CORE"
    assert "Orange" not in CORE_NODE_NAME and "Raspberry" not in CORE_NODE_NAME


# --- an unknown model keeps its own name ------------------------------------

def test_a_card_of_an_unknown_model_shows_the_model_the_project_holds():
    topology = build_topology([
        {"id": "X9", "kind": "DI", "model": "COS-NOWEGO", "channels": 4,
         "modbus_unit_id": 11, "bus": "A"},
    ])
    card = topology.card("X9")

    assert card.model == "COS-NOWEGO", "the project's own string, verbatim"
    assert card.known_model is False
    assert "COS-NOWEGO" in card.label() and "X9" in card.label()


def test_an_unknown_model_is_never_given_a_familiar_looking_name():
    card = build_topology([
        {"id": "ADA9", "kind": "DI", "model": "", "channels": 4, "bus": "A"},
    ]).card("ADA9")

    # The id merely LOOKS like an ADA. Nothing may conclude a model from it.
    assert card.model == ""
    assert "ADA-16" not in card.label() and "ADA-01" not in card.label()
    assert card.known_model is False


def test_a_known_model_is_marked_known():
    card = build_topology(_devices()).card("ADA1")

    assert card.known_model is True
    assert card.model == "ADA-16"


def test_a_card_without_an_address_says_so_rather_than_hiding_it():
    card = build_topology([
        {"id": "NOWA", "kind": "DI", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": None, "bus": "A"},
    ]).card("NOWA")

    assert "bez adresu" in card.label(), card.label()


def test_the_label_carries_id_model_and_address_in_that_order():
    label = build_topology(_devices()).card("KARIS1").label()

    assert label.index("KARIS1") < label.index("KARIS-8") < label.index("adres 5"), label


# --- no screen puts a number on the glass that no tag holds ------------------

# Values this repository once displayed as live telemetry. Each is
# searched for AS A DISPLAYED LITERAL; a comment mentioning the history
# is fine, a QLabel holding it is not.
_FABRICATED = ("\"12%\"", "\"45%\"", "\"42°C\"", "\"14d 2h\"", "\"35°C\"", "\"38°C\"",
               "\"24.1 V\"", "\"24.08 V\"", "\"18 ms\"", "\"192.168.1.100\"")

_GUI = _REPO / "runtime" / "epw_os" / "gui"


def _code_lines(path: Path):
    """Source lines with whole-line comments dropped - the history may be
    written down, it just may not be rendered."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        yield number, line


def test_the_gui_tree_is_really_being_searched():
    """A passing empty walk would prove nothing."""
    assert len(list(_GUI.rglob("*.py"))) > 20


@pytest.mark.parametrize("literal", _FABRICATED)
def test_no_screen_displays_a_value_no_tag_holds(literal):
    offenders = []
    for path in sorted(_GUI.rglob("*.py")):
        for number, line in _code_lines(path):
            if literal in line:
                offenders.append(f"{path.relative_to(_REPO)}:{number}: {line.strip()}")

    assert not offenders, (
        f"{literal} is put on screen as if it were measured:\n" + "\n".join(offenders))


def test_the_modules_controller_is_never_claimed_to_be_an_stm32g474():
    """The modules carry an STM32G431CBT6. The old popup said G474 - not
    merely invented but wrong about hardware that exists."""
    offenders = []
    for path in sorted(_REPO.joinpath("runtime").rglob("*.py")):
        if "tests" in path.parts:
            continue        # a test naming the wrong part is how it is pinned
        for number, line in _code_lines(path):
            if "STM32G474" in line:
                offenders.append(f"{path.relative_to(_REPO)}:{number}")

    assert not offenders, offenders


def test_no_screen_decides_what_a_device_is_from_its_name():
    """`if "Orange Pi" in device_name` meant that renaming a card in the
    project silently moved a window onto a different branch."""
    pattern = re.compile(r'if\s+["\'](Orange Pi|ADA|ELA|EPM)["\']\s+in\s+\w*(device_)?name')
    offenders = []
    for path in sorted(_GUI.rglob("*.py")):
        for number, line in _code_lines(path):
            if pattern.search(line):
                offenders.append(f"{path.relative_to(_REPO)}:{number}: {line.strip()}")

    assert not offenders, offenders


def test_the_built_in_default_topology_is_gone_from_the_core():
    """`default_devices = ["OrangePi", "ELA01", "ADA01", "Modbus"]` sat in
    epw_core.py twice. It is the SIMULATOR's demo set and now lives
    there, under a name that says so."""
    core = (_REPO / "runtime" / "epw_os" / "core" / "epw_core.py").read_text(encoding="utf-8")
    simulator = (_REPO / "runtime" / "epw_os" / "drivers" / "simulator_driver.py").read_text(encoding="utf-8")

    # The ASSIGNMENT, not the word: the comment that records why the list
    # left is documentation, and a rule that forbade naming the thing it
    # removed would push the reason out of the file.
    assert "default_devices =" not in core and "default_devices:" not in core
    assert "\"OrangePi\", \"ELA01\", \"ADA01\", \"Modbus\"" not in core
    assert "SIMULATED_DEMO_DEVICES" in simulator
    assert core.count("SIMULATED_DEMO_DEVICES") >= 2, "both call sites must use the one name"


def test_a_node_never_reports_another_devices_status():
    """"EPM-01": "Device.Modbus.Status" - a protocol's health shown under
    a device's name, because that device had no tag of its own.

    Etap H retired page_system_topology.py, which is where that literal
    lived; the replacement page (page_device_network.py) must not grow
    it back. A tag address is read as the LINE it sits on, so a comment
    explaining the rule does not trip it.
    """
    page = (_REPO / "runtime" / "epw_os" / "gui" / "pages" /
            "page_device_network.py").read_text(encoding="utf-8")

    for number, line in enumerate(page.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        assert '"EPM-01": "Device.Modbus.Status"' not in line, f"line {number}"
        assert "Device.Modbus.Status" not in line, f"line {number}: {line.strip()}"
