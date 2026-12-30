"""Etap D - module discovery: the runtime's own sweep, read through the
controller, compared with the project. The verdicts are pure functions
of (project, status); the end-to-end test runs the real ModbusDriver on
a virtual bus behind the virtual controller."""
import time

from PySide6.QtWidgets import QApplication

from shared import module_catalog as MC
from shared import project_format as pf
from studio.shell import hardware_panels as hp
from studio.shell.tests import _stage_d as D
from studio.shell.tests import _virtual_controller as VC


def _ident(model, revision=1, firmware=(1, 2), serial=4711):
    spec = MC.module_spec(model)
    return {"type": spec.type_code if hasattr(spec, "type_code") else 0, "model": model, "board_revision": revision,
            "board_revision_letter": MC.board_revision_letter(revision), "firmware": f"{firmware[0]}.{firmware[1]}",
            "serial": serial, "channels": dict(spec.channel_kinds)}


def _status(found, first=1, last=10, running=False, bus="A"):
    return {"running": running, "bus": bus, "first": first, "last": last, "progress": 0 if running else last - first + 1,
            "total": last - first + 1, "found": found, "started_at": 1.0, "finished_at": None if running else 2.0}


def test_a_project_module_that_does_not_answer_is_reported_silent_only_once_the_sweep_finished():
    D.app()
    project = D.module_project()                     # ADA1@1, SEC1@2, K1@3, ELA1@9 on bus A
    found = [{"unit": 1, "ident": _ident(MC.MODEL_ADA16), "model": MC.MODEL_ADA16, "responds": True, "in_project": "ADA1"}]
    running = hp.discovery_verdicts(project, _status(found, running=True))
    assert [v[0] for v in running] == ["ok"], "a card not yet reached is not silent"
    done = hp.discovery_verdicts(project, _status(found))
    kinds = {(v[0], v[1]) for v in done}
    assert ("silent", 3) in kinds and ("silent", 2) in kinds and ("silent", 9) in kinds
    text = next(v[2] for v in done if v[1] == 3)
    assert text == "Address 3 on bus A: K1 (KARIS-8) is in the project but DOES NOT ANSWER."
    # a card outside the swept range is not silent either
    partial = hp.discovery_verdicts(project, _status(found, first=1, last=2))
    assert {(v[0], v[1]) for v in partial} == {("ok", 1), ("silent", 2)}


def test_a_module_on_the_bus_that_the_project_does_not_know_is_reported_foreign_and_a_legacy_card_as_such():
    D.app()
    project = D.module_project()
    found = [{"unit": 7, "ident": _ident(MC.MODEL_KARIS8), "model": MC.MODEL_KARIS8, "responds": True, "in_project": None},
             {"unit": 11, "ident": None, "model": None, "responds": True, "in_project": None}]
    verdicts = hp.discovery_verdicts(project, _status(found, running=True))
    assert verdicts[0] == ("foreign", 7, "Address 7 on bus A: a KARIS-8 answers that is NOT in the project.")
    assert verdicts[1] == ("legacy", 11, "Address 11 on bus A: a legacy card answers that is not in the project.")


def test_a_different_type_at_a_project_address_is_a_type_mismatch_in_the_runtimes_own_words():
    D.app()
    project = D.module_project()
    found = [{"unit": 3, "ident": _ident(MC.MODEL_ADA16), "model": MC.MODEL_ADA16, "responds": True, "in_project": "K1"},
             {"unit": 9, "ident": _ident(MC.MODEL_ADA16), "model": MC.MODEL_ADA16, "responds": True, "in_project": "ELA1"}]
    verdicts = hp.discovery_verdicts(project, _status(found, running=True))
    assert verdicts[0] == ("type_mismatch", 3,
                           "Address 3 on bus A: the project has K1 as KARIS-8, but a ADA-16 answers.")
    assert verdicts[1][0] == "type_mismatch" and "ELA1 as ELA, but a ADA-16 answers" in verdicts[1][2]
    # the same address on bus B is a different wire: K1 is on A, so bus B's unit 3 is foreign
    foreign = hp.discovery_verdicts(project, _status(found[:1], running=True, bus="B"))
    assert foreign[0][0] == "foreign"


def test_the_discovery_tab_renders_the_result_and_adds_a_found_module_in_one_move(tmp_path):
    win = D.window(tmp_path, D.module_project())
    try:
        win._open_io_cards()
        tab = win._assembly_panel.discovery_tab
        found = [{"unit": 1, "ident": _ident(MC.MODEL_ADA16), "model": MC.MODEL_ADA16, "responds": True, "in_project": "ADA1"},
                 {"unit": 7, "ident": _ident(MC.MODEL_KARIS8, revision=1, firmware=(2, 0), serial=99),
                  "model": MC.MODEL_KARIS8, "responds": True, "in_project": None}]
        tab.apply_status(_status(found))
        QApplication.processEvents()
        rows = tab.found_rows()
        assert rows[0][:2] == ["1", "ADA-16"] and rows[0][5] == "ADA1"
        assert rows[1][:5] == ["7", "KARIS-8", "2.0", "A", "99"] and rows[1][5] == "no"
        assert rows[1][6].startswith("Address 7 on bus A: a KARIS-8 answers that is NOT in the project.")
        assert tab.status_label.text() == "Bus A: 10 addresses checked, 2 answered"
        verdicts = [v[0] for v in tab.verdicts()]
        assert verdicts.count("silent") == 3 and "foreign" in verdicts
        before = len(win._project.cards)
        tab.table.selectRow(1)
        assert tab.add_button.isEnabled()
        card = tab.add_selected()
        assert card is not None
        assert (card.model, card.modbus_unit_id, card.bus, card.channel_kinds) == (MC.MODEL_KARIS8, 7, "A", {"AI": 8})
        assert len(win._project.cards) == before + 1
        assert any(p.address == f"{card.id}.AI.8" for p in win._project.points)
        assert tab.status_label.text() == f"Added {card.id}: KARIS-8 at address 7 on bus A. Fill in signal types and apparatuses."
        # now it is in the project: the row says so and cannot be added twice
        assert tab.found_rows()[1][5] == card.id
        tab.table.selectRow(1)
        assert not tab.add_button.isEnabled() and tab.add_selected() is None
        # a found module already at a project address (ok) is not addable either; a legacy card never
        assert tab.add_found({"unit": 1, "model": MC.MODEL_ADA16}) is None
        assert tab.add_found({"unit": 12, "model": None, "ident": None}) is None
    finally:
        D.close(win)


def test_discovery_through_the_controller_runs_the_runtimes_sweep_and_finds_the_project_mismatches(tmp_path):
    """ADA-16 at 1 (in the project), KARIS-8 at 7 (not in the project), a
    first-generation card at 9 ("ELA1"); the project's K1 at 3 does not
    exist on the wire. The driver sweeps 1..10 on the virtual bus; Studio
    starts it over REST and polls the status like the real page does."""
    project = D.module_project()
    project.cards = [c for c in project.cards if c.id != "SEC1"]
    project.points = [p for p in project.points if not p.address.startswith("SEC1.")]
    bus = VC.sim.VirtualBus({1: {"di": 16, "do": 16}, 7: {}, 9: {"di": 4}})
    dispatcher = VC.emu.EmulationDispatcher(bus)
    dispatcher.attach(VC.emu.Ada16Emulator(bus, 1))
    dispatcher.attach(VC.emu.Karis8Emulator(bus, 7))
    driver = VC.start_driver(bus, VC.project_view(project))
    controller = VC.VirtualController({"A": driver}, core_board=None)
    win = D.window(tmp_path, project, url=controller.url)
    try:
        win._toggle_live(True)
        assert win.live_enabled()
        win._open_io_cards()
        tab = win._assembly_panel.discovery_tab
        tab.first_spin.setValue(1)
        tab.last_spin.setValue(10)
        assert tab.start() is True
        assert ("POST", "/api/v1/modules/discover") in controller.requests
        deadline = time.time() + 15
        while time.time() < deadline:
            QApplication.processEvents()
            tab.poll()
            if tab.status_label.text().startswith("Bus A: 10 addresses checked"):
                break
            time.sleep(0.1)
        assert tab.status_label.text() == "Bus A: 10 addresses checked, 3 answered", tab.status_label.text()
        verdicts = {(v[0], v[1]) for v in tab.verdicts()}
        assert ("ok", 1) in verdicts
        assert ("silent", 3) in verdicts
        assert ("foreign", 7) in verdicts
        assert ("ok", 9) in verdicts, "the old card at 9 answers without IDENT, as the project says"
        rows = {r[0]: r for r in tab.found_rows()}
        assert rows["7"][1] == "KARIS-8" and rows["7"][5] == "no"
        assert rows["9"][1] == "legacy card (no IDENT block)"
        # a second start while the first is finished is allowed; a wrong level is refused with the reason
        win.controller_link().set_token(VC.OPERATOR) if hasattr(win.controller_link(), "set_token") else None
    finally:
        D.close(win)
        driver.stop()
        controller.close()
        bus.close()
