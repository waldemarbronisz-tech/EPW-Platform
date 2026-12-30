"""Etap D - "EPW Connect": devices from the RUNTIME'S profiles, their
addresses by protocol, their live state; missing profiles named BLOCKED,
secrets never in the file."""
from PySide6.QtWidgets import QApplication

from shared import project_format as pf
from studio.shell import runtime_contracts
from studio.shell.tests import _stage_d as D
from studio.shell.tests import _virtual_controller as VC


def _panel(tmp_path, project=None, url="http://127.0.0.1:1"):
    win = D.window(tmp_path, project or D.module_project(), url=url)
    win._open_connect()
    QApplication.processEvents()
    return win, win._connect_panel


def test_the_profiles_are_the_runtimes_own_and_the_missing_ones_are_named_blocked(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        ids = panel.profile_ids()
        runtime_ids = sorted(k for k in runtime_contracts.connect_profiles() if k != "_errors")
        assert ids == runtime_ids
        assert "sunspec_inverter" in ids and "epw_sim_meter" in ids
        assert not any("fronius" in i or "huawei" in i or "sma" in i for i in ids), "no invented real-device profile"
        text = panel.blocked_label.text()
        assert text.startswith("BLOCKED — MISSING SOURCE")
        assert "simulator" in text and "SunSpec" in text and "No register is invented" in text
    finally:
        D.close(win)


def test_a_device_added_here_is_a_connect_device_of_the_project_with_its_protocols_address(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        device = panel.add_device()
        assert [d.id for d in win._project.connect.devices] == [device.id]
        panel.profile_combo.setCurrentIndex(panel.profile_combo.findData("sunspec_inverter"))
        panel.host_edit.setText("10.0.0.5")
        panel.host_edit.editingFinished.emit()
        panel.unit_spin.setValue(3)
        panel.name_edit.setText("Falownik")
        panel.name_edit.editingFinished.emit()
        QApplication.processEvents()
        device = win._project.connect.devices[0]
        assert device.profile == "sunspec_inverter" and device.name == "Falownik"
        assert device.connection == {"transport": "TCP", "host": "10.0.0.5", "tcp_port": 502, "unit": 3}
        row = [D.cell(panel.table, 0, c) for c in range(panel.table.columnCount())]
        assert row[:5] == [device.id, "Falownik", "sunspec_inverter", "sunspec", "10.0.0.5:502 #3"]
        assert panel.profile_info.text().startswith("Category ")
        assert "NOT verified on hardware" in panel.profile_info.text()
        assert panel.host_edit.isVisible() or not panel.isVisible()
        # RTU: the serial port replaces the host
        panel.transport_combo.setCurrentIndex(panel.transport_combo.findData("RTU"))
        panel.port_edit.setText("/dev/ttyUSB0")
        panel.port_edit.editingFinished.emit()
        QApplication.processEvents()
        assert win._project.connect.devices[0].connection == {"transport": "RTU", "unit": 3, "port": "/dev/ttyUSB0"}
        assert D.cell(panel.table, 0, 4) == "RTU /dev/ttyUSB0 #3"
        # enabling the whole thing
        panel.enabled_check.setChecked(True)
        assert win._project.connect.enabled is True
        section = pf.connect_section(win._project)
        assert section["enabled"] is True and section["devices"][0]["profile"] == "sunspec_inverter"
    finally:
        D.close(win)


def test_an_unknown_profile_and_a_shared_serial_port_are_project_check_findings(tmp_path):
    project = D.module_project()
    project.modbus_bus = pf.ModbusBusConfig(transport="RTU", port="/dev/ttyAMA0")
    project.connect.devices = [
        pf.ConnectDevice(id="X1", profile="acme_inverter_9000", connection={"transport": "TCP", "host": "h"}),
        pf.ConnectDevice(id="MET1", profile="epw_sim_meter", connection={"transport": "RTU", "port": "/dev/ttyAMA0", "unit": 5}),
    ]
    win, panel = _panel(tmp_path, project)
    try:
        issues = D.issues_of(win._project, "connect")
        by_arg = {i.arg: i for i in issues}
        assert by_arg["X1"].severity == "warning"
        assert by_arg["X1"].message == "EPW Connect device X1 has profile acme_inverter_9000, which is not among the runtime's profiles."
        assert by_arg["MET1"].severity == "error"
        assert by_arg["MET1"].message == "EPW Connect device MET1 uses port /dev/ttyAMA0, which is the port of card bus A. Two masters on one wire."
        win._navigate_to_validation_issue(by_arg["MET1"])
        assert panel.selected_device().id == "MET1"
        # the unknown profile is red in the table and named in the detail
        row = next(r for r in range(panel.table.rowCount()) if D.cell(panel.table, r, 0) == "X1")
        assert panel.table.item(row, 2).toolTip() == "Unknown profile"
        panel.select_device("X1")
        assert panel.profile_info.text() == "Profile acme_inverter_9000 is unknown – the project check will report it."
    finally:
        D.close(win)


def test_passwords_and_tokens_in_a_connection_never_reach_the_project_file(tmp_path):
    project = D.module_project()
    project.connect.devices = [pf.ConnectDevice(id="PV1", profile="sunspec_inverter",
                                                connection={"transport": "TCP", "host": "h", "password": "tajne",
                                                            "url": "https://user:secret@inv.local/api"})]
    path = tmp_path / "secret.epw"
    pf.save_project(project, path)
    import gzip
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        text = fh.read()
    assert "tajne" not in text and "password" not in text and "secret@" not in text
    assert "inv.local" in text
    win, panel = _panel(tmp_path, pf.load_project(path))
    try:
        assert win._project.connect.devices[0].connection.get("password") is None
        assert "secret" not in (win._project.connect.devices[0].connection.get("url") or "")
    finally:
        D.close(win)


def test_the_live_state_and_the_readings_come_from_the_controller(tmp_path):
    project = D.module_project()
    project.connect.enabled = True
    project.connect.devices = [
        pf.ConnectDevice(id="PV1", profile="epw_sim_pv_inverter", connection={"transport": "TCP", "host": "h"}),
        pf.ConnectDevice(id="MET1", profile="epw_sim_meter", connection={"transport": "TCP", "host": "h"}),
    ]
    status = dict(VC.CONNECT_STATUS, issues=["connect.local.json on this controller overrides the project's connect section"])
    controller = VC.VirtualController({}, connect=status)
    win, panel = _panel(tmp_path, project, url=controller.url)
    try:
        panel.poll()
        assert panel.live_status.text() == "Enable live view in the Controller branch."
        win._toggle_live(True)
        panel.select_device("PV1")
        panel.poll()
        text = panel.live_status.text()
        assert text.startswith("EPW Connect on the controller: enabled yes, 1 of 2 devices online.")
        assert "Controller note: connect.local.json on this controller overrides the project's connect section" in text
        states = {D.cell(panel.table, r, 0): D.cell(panel.table, r, 7) for r in range(panel.table.rowCount())}
        assert states == {"PV1": "ONLINE", "MET1": "OFFLINE"}
        values = [[D.cell(panel.values_table, r, c) for c in range(5)] for r in range(panel.values_table.rowCount())]
        assert values[0] == ["ACTIVE_POWER", "3450", "W", "GOOD", "1 s"]
        assert values[1][0] == "DAILY_ENERGY" and values[1][3] == "GOOD (CALCULATED)"
        # the controller's own profile list is merged, never replacing the runtime's
        assert "ctl_only_profile" in panel.profile_ids() and "sunspec_inverter" in panel.profile_ids()
        panel.select_device("MET1")
        panel.poll()
        values = [[D.cell(panel.values_table, r, c) for c in range(5)] for r in range(panel.values_table.rowCount())]
        assert values == [["GRID_POWER", "—", "W", "BAD", "48 s"]]
    finally:
        D.close(win)
        controller.close()
