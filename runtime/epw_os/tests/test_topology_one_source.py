"""Etap A (A1, A2): the canvas, the tree and the device list agree, and
no status is a literal.

61fdf67 built the TREE from the project and left two paths behind:

  * gui/widgets/topology_canvas.py still drew its own fixed four nodes,
    so the diagram beside the corrected tree carried on showing ELA-01
    and EPM-01 - the same "model fixed, one path did not hear" defect
    this codebase has caught before;
  * the device list still held ELA-01, ADA-01 and EPM-01 with
    `"Status": "ONLINE"` written in while every other field was already
    NO_DATA. The numbers were gone and the fictional devices stayed,
    reporting themselves healthy. An invented STATUS is worse than an
    invented temperature: a person reads ONLINE and concludes the
    module is answering. Nobody acts on 42 C.

What is pinned here is agreement between the three, and the absence of
any status literal - not that each one looks right on its own, which is
exactly how they drifted apart.
"""
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from epw_os.gui.pages.topology_model import CORE_NODE_NAME, build_topology
from epw_os.gui.widgets.topology_canvas import TopologyCanvas

_REPO = Path(__file__).resolve().parents[3]
_PAGE = _REPO / "runtime" / "epw_os" / "gui" / "pages" / "page_system_topology.py"
_CANVAS = _REPO / "runtime" / "epw_os" / "gui" / "widgets" / "topology_canvas.py"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _devices():
    return [
        {"id": "ADA1", "kind": "DI", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "bus": "A"},
        {"id": "ADA1", "kind": "DO", "model": "ADA-16", "channels": 16,
         "modbus_unit_id": 3, "bus": "A"},
        {"id": "KARIS1", "kind": "AI", "model": "KARIS-8", "channels": 8,
         "modbus_unit_id": 5, "bus": "A"},
        {"id": "SEC1", "kind": "DI", "model": "ADA-SEC", "channels": 24,
         "modbus_unit_id": 2, "bus": "B"},
    ]


def _no_data():
    """Whatever "nothing measured this" reads as in the active language -
    compared through tr(), not pinned to one locale, so these tests say
    something about the VALUE rather than about the translation."""
    from epw_os.i18n import tr
    return tr("pages.system_topology.no_data")


def _canvas_labels(canvas):
    return [node.key for node in canvas.nodes if not node.is_master]


# --- A1: one source, two drawings -------------------------------------------

def test_the_canvas_shows_the_projects_cards_and_nothing_else(app):
    topology = build_topology(_devices())
    canvas = TopologyCanvas(topology=topology)

    assert sorted(_canvas_labels(canvas)) == sorted(c.label() for c in topology.all_cards())


def test_the_canvas_no_longer_invents_ela_and_epm(app):
    """The exact nodes it drew before: lines 70-72 of topology_canvas.py."""
    canvas = TopologyCanvas(topology=build_topology(_devices()))
    drawn = " ".join(node.key + " " + node.description for node in canvas.nodes)

    for invented in ("ELA-01", "EPM-01", "ADA-01", "Power Measurement"):
        assert invented not in drawn, drawn


def test_the_canvas_and_the_tree_are_built_from_the_same_object(app):
    """Not "produce the same list" - the SAME Topology. A canvas that
    could be handed a different one is this bug waiting to happen
    again."""
    topology = build_topology(_devices())
    canvas = TopologyCanvas(topology=topology)

    assert canvas.topology is topology


def test_an_empty_project_draws_the_controller_alone(app):
    canvas = TopologyCanvas(topology=build_topology([]))

    assert [n.key for n in canvas.nodes] == [CORE_NODE_NAME]
    assert _canvas_labels(canvas) == []


def test_a_canvas_with_no_project_at_all_does_not_invent_one(app):
    """Isolated widget tests construct it bare. An empty controller is
    the honest answer; four default devices were not."""
    canvas = TopologyCanvas()

    assert _canvas_labels(canvas) == []


def test_a_card_of_an_unknown_model_keeps_its_own_description(app):
    canvas = TopologyCanvas(topology=build_topology([
        {"id": "X9", "kind": "DI", "model": "COS-NOWEGO", "channels": 4,
         "modbus_unit_id": 11, "bus": "A"},
    ]))
    node = _canvas_labels(canvas)[0]
    described = [n.description for n in canvas.nodes if n.key == node][0]

    assert described == "COS-NOWEGO"
    assert "Digital Inputs" not in described, "a role guessed from the id"


def test_a_new_project_reaches_the_canvas_through_one_call(app):
    canvas = TopologyCanvas(topology=build_topology([]))
    assert _canvas_labels(canvas) == []

    canvas.set_topology(build_topology(_devices()))

    assert len(_canvas_labels(canvas)) == 3


def test_the_canvas_does_not_raise_when_there_is_nothing_to_draw(app):
    """paintEvent used to assume a master node with `next(...)`."""
    canvas = TopologyCanvas(topology=build_topology([]))
    canvas.nodes = []

    canvas.resize(400, 300)
    canvas.repaint()        # must not raise


# --- A2: no status is a literal ---------------------------------------------

def test_the_page_holds_no_status_literal():
    """"ONLINE" / "OFFLINE" / "RUNNING" assigned to a Status field. The
    live value comes from the node's tag; a card without one keeps
    NO_DATA."""
    offenders = []
    pattern = re.compile(r'"Status"\s*:\s*"(ONLINE|OFFLINE|RUNNING|OK)"')
    for number, line in enumerate(_PAGE.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if pattern.search(line):
            offenders.append(f"{number}: {line.strip()}")

    assert not offenders, offenders


def test_the_page_no_longer_names_devices_that_need_not_exist():
    """ELA-01 / ADA-01 / EPM-01 as dict KEYS - the device list itself."""
    offenders = []
    for number, line in enumerate(_PAGE.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r'"(ELA-01|ADA-01|EPM-01)"\s*:', line):
            offenders.append(f"{number}: {line.strip()}")

    assert not offenders, offenders


def test_the_canvas_file_holds_no_hardcoded_node_list():
    offenders = []
    for number, line in enumerate(_CANVAS.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r'TopologyNode\(\s*"(ELA|ADA|EPM)', line):
            offenders.append(f"{number}: {line.strip()}")

    assert not offenders, offenders


def test_the_device_rows_are_built_from_the_project(app):
    """The list keys are the cards' labels - the same strings the tree
    and the canvas use, so a selection in one finds the row in the
    other."""
    from epw_os.gui.pages.page_system_topology import PageSystemTopology

    class _Project:
        config = {"devices": _devices()}

    page = PageSystemTopology(_FakeTags(), project_manager=_Project())
    try:
        rows = page.sim_data
        topology = page.topology

        assert set(rows) == {topology.core_name} | {c.label() for c in topology.all_cards()}
        for card in topology.all_cards():
            assert rows[card.label()]["Status"] == _no_data(), "a status arrived from somewhere"
    finally:
        page.deleteLater()


def test_what_the_project_really_says_is_shown_rather_than_blanked(app):
    """NO_DATA is for what nothing measures. A card's model, address and
    channel counts ARE known - blanking them too would be the opposite
    error."""
    from epw_os.gui.pages.page_system_topology import PageSystemTopology

    class _Project:
        config = {"devices": _devices()}

    page = PageSystemTopology(_FakeTags(), project_manager=_Project())
    try:
        row = page.sim_data[page.topology.card("ADA1").label()]

        assert row["Model"] == "ADA-16"
        assert row["Address"] == "3"
        assert row["Bus"] == "A"
        assert row["DI"] == "16" and row["DO"] == "16"
        assert row["Firmware"] == _no_data()
    finally:
        page.deleteLater()


class _FakeTags:
    """Only what PageSystemTopology touches on construction."""

    class _Signal:
        def connect(self, *_a, **_k):
            pass

    tag_changed = _Signal()

    def get_value(self, _name):
        return None

    def list_tags(self):
        return {}
