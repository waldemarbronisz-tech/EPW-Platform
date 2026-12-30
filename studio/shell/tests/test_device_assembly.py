"""Etap D - "Konfiguracja zespołu urządzeń": the model tabs, the derived
values, the address rules, the buses, the fronts - and the proof that a
module added here is a module the RUNTIME polls at that address."""
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from shared import front_view as fv
from shared import module_catalog as MC
from shared import project_format as pf
from studio.shell import hardware_panels as hp
from studio.shell.tests import _stage_d as D
from studio.shell.tests import _virtual_controller as VC


def _assembly(tmp_path, project=None):
    win = D.window(tmp_path, project or D.module_project())
    win._open_io_cards()
    QApplication.processEvents()
    return win, win._assembly_panel


def test_the_ada16_tab_shows_the_values_derived_from_the_apparatuses_as_derived_not_editable(tmp_path):
    win, panel = _assembly(tmp_path)
    try:
        tab = panel.model_tabs[MC.MODEL_ADA16]
        tab.select_card("ADA1")
        assert tab.selected_card().id == "ADA1"
        table = tab.channels_table
        rows = {int(D.cell(table, r, 0)): r for r in range(table.rowCount())}
        assert len(rows) == 16                                     # DO 9-16 of the board = 16 outputs
        # DO.1 - maintained contactor KM1, CLOSE on link loss -> ON
        assert D.cell(table, rows[1], 3) == "KM1"
        assert D.cell(table, rows[1], 4) == "level (no pulse)"
        assert D.cell(table, rows[1], 5) == "switch on (ON)"
        # DO.2 - Q1's 300 ms pulse: pulse time from the apparatus, OFF after link loss
        assert D.cell(table, rows[2], 3) == "Q1"
        assert D.cell(table, rows[2], 4) == "300 ms"
        assert D.cell(table, rows[2], 5) == "switch off (OFF)"
        # DO.4 - no apparatus
        assert D.cell(table, rows[4], 3) == "(no apparatus)"
        for col in (3, 4, 5):
            assert not (table.item(rows[2], col).flags() & Qt.ItemFlag.ItemIsEditable), "derived cells must not be editable"
        # the settings image is the catalogue's own
        words = MC.settings_words(win._project, tab.selected_card())
        assert "400" not in tab.link_loss_register_label.text() and tab.link_loss_register_label.text().startswith("4 ")
        assert tab.crc_label.text() == f"Settings CRC: 0x{MC.settings_crc(words):04X} ({len(words)} words)"
        assert tab.registers_table.rowCount() == len(words)
    finally:
        D.close(win)


def test_a_karis_input_without_a_signal_type_is_a_visible_gap_and_a_project_error(tmp_path):
    win, panel = _assembly(tmp_path)
    try:
        tab = panel.model_tabs[MC.MODEL_KARIS8]
        tab.select_card("K1")
        table = tab.channels_table
        assert table.rowCount() == 8
        # AI.1 is configured, AI.2 is not
        assert D.cell(table, 0, 5) == "4–20 mA"
        assert D.cell(table, 1, 5) == "OFF"
        assert table.item(1, 5).background().color().name().upper() == hp._ERROR_BG.name().upper()
        assert table.item(0, 5).background().color().name().upper() != hp._ERROR_BG.name().upper()
        warning = tab.channels_warning.text()
        assert warning.startswith("Channels without a signal type (will not be read):")
        assert "K1.AI.2" in warning and "K1.AI.8" in warning and "K1.AI.1" not in warning
        # Check Project says the same, pointing at the card
        errors = [i for i in D.issues_of(win._project, "cards") if "signal type" in i.message]
        assert len(errors) == 7
        assert errors[0].severity == "error" and "K1.AI.2" in errors[0].message and errors[0].arg == "K1"
        # fixing it in the tab: the combo in the signal-type column
        combo = table.cellWidget(1, 3)
        combo.setCurrentIndex(combo.findData("0-10V"))
        QApplication.processEvents()
        point = next(p for p in win._project.points if p.address == "K1.AI.2")
        assert point.signal_type == "0-10V"
        assert D.cell(tab.channels_table, 1, 5) == "0–10 V"
        assert "K1.AI.2" not in tab.channels_warning.text()
        assert len([i for i in D.issues_of(win._project, "cards") if "signal type" in i.message]) == 6
    finally:
        D.close(win)


def test_the_address_range_is_the_models_own(tmp_path, monkeypatch):
    shown = D.quiet_boxes(monkeypatch)
    win, panel = _assembly(tmp_path)
    try:
        assert hp.unit_id_range(MC.MODEL_ADA16) == (1, 127)
        assert hp.unit_id_range(MC.MODEL_SEC) == (1, 7)
        assert hp.unit_id_range("ELA") == (1, 247)
        tabs = panel.model_tabs
        assert (tabs[MC.MODEL_ADA16].unit_spin.minimum(), tabs[MC.MODEL_ADA16].unit_spin.maximum()) == (1, 127)
        assert (tabs[MC.MODEL_SEC].unit_spin.minimum(), tabs[MC.MODEL_SEC].unit_spin.maximum()) == (1, 7)
        # the card registry refuses 128 for an ADA-16 with the model's range in the message
        cards = panel.cards_panel
        row = next(r for r in range(cards.cards_table.rowCount()) if cards.cards_table.item(r, 0).text() == "ADA1")
        cards.cards_table.item(row, 3).setText("128")
        QApplication.processEvents()
        assert shown["warn"][-1] == "The Modbus address must be a number from 1 to 127 (model ADA-16)."
        assert win._project.cards[0].modbus_unit_id == 1
        cards.cards_table.item(row, 3).setText("127")
        QApplication.processEvents()
        assert win._project.cards[0].modbus_unit_id == 127
        # Check Project: a KARIS at 200 is an error naming the bound
        win._project.cards[1].modbus_unit_id = 200
        messages = [i.message for i in D.issues_of(win._project, "cards")]
        assert "Module K1 has address 200; ADA-16 and KARIS-8 accept only 1–127." in messages
    finally:
        D.close(win)


def test_the_same_address_is_a_collision_on_one_bus_and_two_wires_on_two(tmp_path, monkeypatch):
    shown = D.quiet_boxes(monkeypatch)
    win, panel = _assembly(tmp_path)
    try:
        tab = panel.model_tabs[MC.MODEL_KARIS8]
        tab.select_card("K1")
        tab.unit_spin.setValue(1)                     # ADA1 already sits at 1 on bus A
        QApplication.processEvents()
        assert shown["warn"][-1] == "Address 1 on bus A is already used by: ADA1. On one bus an address must be unique."
        assert win._project.cards[1].modbus_unit_id == 3
        tab.bus_combo.setCurrentIndex(tab.bus_combo.findData(pf.BUS_B))
        QApplication.processEvents()
        tab.unit_spin.setValue(1)
        QApplication.processEvents()
        assert (win._project.cards[1].bus, win._project.cards[1].modbus_unit_id) == (pf.BUS_B, 1)
        assert pf.duplicate_unit_ids(win._project) == []
        # ...but bus B is not configured yet: Check Project points at the Buses tab
        issue = next(i for i in D.issues_of(win._project) if i.target == "buses")
        assert issue.message == "Card K1 is on bus B, but bus B is not configured – the controller will refuse to start the module."
        win._navigate_to_validation_issue(issue)
        assert panel.tabs.currentWidget() is panel.buses_tab
        # configuring B through the Buses tab clears it
        form = panel.buses_tab.form_b
        form.port_edit.setText("/dev/ttyAMA1")
        form.port_edit.editingFinished.emit()
        QApplication.processEvents()
        assert win._project.modbus_bus_b.configured and win._project.modbus_bus_b.port == "/dev/ttyAMA1"
        assert win._project.modbus_bus_b.baud_rate == 115200 and win._project.modbus_bus_b.parity == "E"
        assert [i for i in D.issues_of(win._project) if i.target == "buses"] == []
        assert form.summary_label.text() == "RTU /dev/ttyAMA1, 115200 bd, 8E1"
    finally:
        D.close(win)


def test_rgb_rules_edited_in_the_tab_land_on_the_card_and_in_the_settings_image(tmp_path):
    win, panel = _assembly(tmp_path)
    try:
        tab = panel.model_tabs[MC.MODEL_ADA16]
        tab.select_card("ADA1")
        rows = tab.rgb_editor._rows
        rows[0]["tag"].setText("ADA1.DI.1")
        mode, colour, brightness, period = rows[0]["true"]
        mode.setCurrentIndex(mode.findData("BLINK"))
        colour.set_colour(0, 0, 255)
        period.setValue(500)
        rows[0]["tag"].editingFinished.emit()
        QApplication.processEvents()
        card = win._project.cards[0]
        assert len(card.rgb) == 1
        rule = card.rgb[0]
        assert rule.tag == "ADA1.DI.1"
        assert (rule.on_true.mode, rule.on_true.blue, rule.on_true.period_ms) == ("BLINK", 255, 500)
        assert rule.on_false.mode == "OFF"
        # the derived registers image carries the same LED rule the runtime will send
        view = VC.project_view(win._project)
        assert view["module_rgb"]["ADA1"][0]["tag"] == "ADA1.DI.1"
        assert view["module_rgb"]["ADA1"][0]["on_true"]["mode"] == "BLINK"
    finally:
        D.close(win)


def test_the_sec_tab_declares_jumpers_and_shows_terminal_types_from_the_lines(tmp_path):
    project = D.module_project()
    project.zones = [pf.Zone(id="Z1", name="Parter")]
    project.lines = [pf.Line(id="L1", name="Hol", tag="SEC1.DI.1", zone_id="Z1",
                             normal_state=pf.NORMAL_STATE_NC)]
    win, panel = _assembly(tmp_path, project)
    try:
        tab = panel.model_tabs[MC.MODEL_SEC]
        tab.select_card("SEC1")
        table = tab.channels_table
        assert table.rowCount() == MC.SEC_LINE_COUNT
        assert D.cell(table, 0, 2) == "L1 — Hol" and D.cell(table, 0, 4) == "Z1 (#1)"
        assert D.cell(table, 1, 2) == "(no line)"
        assert tab.sec_detector_volts.currentData() is None
        tab.sec_detector_volts.setCurrentIndex(tab.sec_detector_volts.findData(24))
        tab.sec_supply_checks[0].setChecked(True)
        tab.sec_sounder_checks[1].setChecked(True)
        QApplication.processEvents()
        card = win._project.cards[2]
        assert card.sec_detector_volts == 24
        assert card.sec_detector_supply == [True, False, False, False]
        assert card.sec_sounders == [False, True, False]
    finally:
        D.close(win)


def test_a_module_added_in_studio_is_polled_by_the_runtime_at_that_address_on_a_virtual_bus(tmp_path):
    """The proof of etap D.1: Studio -> projekt.epw -> build_project_view ->
    ModbusDriver.configure -> the emulator at THAT unit id sees the
    driver's polls and takes its settings."""
    win, panel = _assembly(tmp_path, pf.new_project("Pusty", author="t"))
    try:
        tab = panel.model_tabs[MC.MODEL_ADA16]
        card = tab.add_module()
        assert (card.model, card.bus, card.modbus_unit_id) == (MC.MODEL_ADA16, pf.BUS_A, 1)
        assert card.channel_kinds == {"DI": 16, "DO": 16}
        assert [p.address for p in win._project.points][:2] == [f"{card.id}.DI.1", f"{card.id}.DI.2"]
        tab.unit_spin.setValue(21)
        QApplication.processEvents()
        assert card.modbus_unit_id == 21
        path = tmp_path / "saved.epw"
        pf.save_project(win._project, path)
    finally:
        D.close(win)
    reloaded = pf.load_project(path)
    assert [(c.id, c.model, c.modbus_unit_id) for c in reloaded.cards] == [(card.id, MC.MODEL_ADA16, 21)]
    bus = VC.sim.VirtualBus({21: {"di": 16, "do": 16}})
    dispatcher = VC.emu.EmulationDispatcher(bus)
    ada = VC.emu.Ada16Emulator(bus, 21)
    dispatcher.attach(ada)
    view = VC.project_view(reloaded)
    driver = VC.start_driver(bus, view)
    try:
        deadline = time.time() + 6
        while time.time() < deadline and not (ada.accepted and any(m["online"] for m in driver.module_status())):
            time.sleep(0.05)
        reports = {m["id"]: m for m in driver.module_status()}
        assert reports[card.id]["online"] is True, reports
        assert ada.accepted is True
        assert ada.applied == {int(a): v for a, v in view["module_settings"][card.id].items()}
        assert driver.led_image(card.id)["online"] is True
    finally:
        driver.stop()
        bus.close()


def test_the_fronts_show_what_is_read_from_the_module_and_unknown_without_a_reading(tmp_path):
    project = D.module_project()
    project.cards = project.cards[:2]
    project.points = [p for p in project.points if p.address.startswith(("ADA1.", "K1."))]
    win, panel = _assembly(tmp_path, project)
    try:
        strip = panel.fronts
        assert strip.module_ids_in_order() == ["CORE", "ADA1", "K1"]
        strip.apply_offline()
        assert strip.status_label.text().startswith("Live view is off")
        assert strip.front_for("ADA1").has_link() is False
        # a live body with ADA1 answering and K1 not
        leds = {"status": 0, "count": 4, "colours": {"1": [0, 0, 255, 200], "2": [0, 0, 0, 0]}}
        modules = {"buses": [], "modules": [
            {"id": "ADA1", "bus": "A", "online": True, "legacy": False,
             "front": {"id": "ADA1", "bus": "A", "online": True, "image": {str(MC.IMAGE_DI): 0b101},
                       "voltages": {}, "leds": leds, "traffic": {"tx": True, "rx": True}}},
            {"id": "K1", "bus": "A", "online": False, "legacy": False, "front": None},
        ]}
        strip.apply_live(modules, {"present": False})
        assert strip.status_label.text() == "Live: 1 of 2 modules answer. LED colours are READ from the modules, not computed from rules."
        ada = strip.front_for("ADA1")
        assert ada.has_link() is True
        states = ada.led_states()
        blue = [ref for ref, s in states.items() if s.state == fv.LED_ON and s.colour == (0, 0, 255)]
        assert len(blue) == 1, "the RGB LED shows the colour READ from the module's image"
        assert not any(s.inferred for ref, s in states.items() if ref in blue)
        # a module without a reading: every lamp unknown, none drawn lit or off
        k1 = strip.front_for("K1")
        assert {s.state for s in k1.led_states().values()} <= {fv.LED_UNKNOWN}
        assert strip.front_for("K1").has_link() is False
        assert strip.front_for("CORE").has_link() is False
    finally:
        D.close(win)
