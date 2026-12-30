"""Etap D - "Energia": the Energy Manager's settings edited against the
RUNTIME'S rules (names, ranges and normalize() come from
runtime/epw_os/energy/config.py, loaded by path) and the proof that a
setting saved here is the one the runtime's EnergyManager configures
itself with."""
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from shared import project_format as pf
from studio.shell import runtime_contracts
from studio.shell.tests import _stage_d as D
from studio.shell.tests import _virtual_controller as VC


def _panel(tmp_path, project=None, url="http://127.0.0.1:1"):
    win = D.window(tmp_path, project or D.module_project(), url=url)
    win._open_energy()
    QApplication.processEvents()
    return win, win._energy_panel


def test_the_limits_are_the_runtimes_table_not_a_copy(tmp_path):
    limits = runtime_contracts.energy_limits()
    module = runtime_contracts.energy_config_module()
    assert limits == module.LIMITS and len(limits) >= 10
    win, panel = _panel(tmp_path)
    try:
        assert set(panel.limit_spins) == set(limits)
        for name, (default, low, high) in limits.items():
            spin = panel.limit_spins[name]
            assert (spin.minimum(), spin.maximum()) == (float(low), float(high)), name
            assert spin.toolTip() == f"Range the runtime accepts: {low}–{high}"
        assert set(panel.limit_checks) == {name for name, (d, _l, _h) in limits.items() if d is None}
        assert set(panel.source_edits) == set(module.SOURCES)
        assert panel.check_text() == "The Energy section passes the runtime check."
    finally:
        D.close(win)


def test_a_setting_saved_in_studio_reaches_the_runtimes_energy_manager(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        panel.enabled_check.setChecked(True)
        panel.source_edits["grid_power"].setText("Ext.MET1.GRID_POWER")
        panel.source_edits["grid_power"].editingFinished.emit()
        panel.source_edits["soc"].setText("Ext.ESS1.SOC")
        panel.source_edits["soc"].editingFinished.emit()
        panel.limit_spins["soc_reserve_pct"].setValue(35)
        panel.limit_checks["import_max_w"].setChecked(True)
        panel.limit_spins["import_max_w"].setValue(8000)
        load = panel.add_load()
        panel.load_name.setText("Bojler")
        panel.load_name.editingFinished.emit()
        panel.load_power.setValue(2000)
        panel.load_priority.setValue(10)
        panel.output_target.setEditText("ADA1.DO.4")
        panel.output_target.lineEdit().editingFinished.emit()
        panel.load_surplus.setChecked(True)
        panel.schedule_edit.setPlainText("22:00-06:00 1,2,3,4,5")
        panel.require_edit.setPlainText("Zone.Dom.Armed=false")
        QApplication.processEvents()
        energy = win._project.energy
        assert energy.enabled and energy.sources == {"grid_power": "Ext.MET1.GRID_POWER", "soc": "Ext.ESS1.SOC"}
        assert energy.limits["soc_reserve_pct"] == 35 and energy.limits["import_max_w"] == 8000
        assert load.output == {"target": "ADA1.DO.4"} and load.surplus is True
        assert load.schedule == [{"from": "22:00", "to": "06:00", "days": [1, 2, 3, 4, 5]}]
        assert load.require == [{"tag": "Zone.Dom.Armed", "equals": False}]
        assert panel.check_text() == "The Energy section passes the runtime check."
        path = tmp_path / "energia.epw"
        pf.save_project(win._project, path)
    finally:
        D.close(win)
    # the runtime side: the section as the controller reads it, normalised by its own rules,
    # then configured into a real EnergyManager
    section = pf.energy_section(pf.load_project(path))
    module = runtime_contracts.energy_config_module()
    cfg = module.normalize(section)
    assert cfg["enabled"] is True
    assert cfg["limits"]["soc_reserve_pct"] == 35 and cfg["limits"]["import_max_w"] == 8000
    assert cfg["loads"][0]["name"] == "Bojler" and cfg["loads"][0]["output"] == {"target": "ADA1.DO.4"}
    from epw_os.energy.manager import EnergyManager
    tags = SimpleNamespace(get_tag=lambda name: None, add_tag=lambda *a, **k: None, set_value=lambda *a, **k: None,
                           get_all_tags=lambda: {}, update_tag=lambda *a, **k: None, remove_tag=lambda *a, **k: None)
    manager = EnergyManager(tags, switch=lambda target, on: (True, ""), connect_command=lambda *a, **k: (True, ""),
                            config_dir=tmp_path / "cfg")
    try:
        manager.configure(section)
        assert manager.issues == []
        assert manager.cfg["limits"]["soc_reserve_pct"] == 35
        assert manager.cfg["loads"][0]["id"] == load.id and manager.cfg["loads"][0]["priority"] == 10
    finally:
        manager.stop()


def test_what_the_runtime_would_refuse_is_shown_refused_in_its_own_words(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        panel.enabled_check.setChecked(True)             # enabled without a grid_power source
        QApplication.processEvents()
        text = panel.check_text()
        assert text.startswith("The runtime would refuse this section: ")
        module = runtime_contracts.energy_config_module()
        try:
            module.normalize(pf.energy_section(win._project))
        except ValueError as e:
            assert text == f"The runtime would refuse this section: {e}"
        else:
            raise AssertionError("the runtime accepted what Studio refused")
        issue = next(i for i in D.issues_of(win._project, "energy"))
        assert issue.severity == "error" and issue.message == f"The Energy section would be refused by the controller: {text.split(': ', 1)[1]}"
        # a load whose command output has ON == OFF is refused too, in the runtime's words
        panel.source_edits["grid_power"].setText("Ext.MET1.GRID_POWER")
        panel.source_edits["grid_power"].editingFinished.emit()
        panel.add_load()
        panel.output_kind.setCurrentIndex(panel.output_kind.findData("command"))
        panel.output_device.setText("HP1")
        panel.output_command.setText("SET")
        panel.output_on.setValue(0)
        panel.output_off.setValue(0)
        panel.output_command.editingFinished.emit()
        QApplication.processEvents()
        assert panel.check_text() == ("The runtime would refuse this section: "
                                      "loads[0]: output is {target} or {device, command, on, off}")
        # disabled: the runtime ignores the section, so does Check Project
        panel.enabled_check.setChecked(False)
        assert D.issues_of(win._project, "energy") == []
    finally:
        D.close(win)


def test_loads_are_edited_as_a_list_with_the_runtimes_defaults(tmp_path):
    defaults = runtime_contracts.energy_load_defaults()
    win, panel = _panel(tmp_path)
    try:
        first = panel.add_load()
        second = panel.add_load()
        assert [l.id for l in win._project.energy.loads] == [first.id, second.id] and first.id != second.id
        assert panel.load_list.count() == 2 and panel.selected_load() is second
        assert (second.priority, second.min_run_s, second.max_starts_per_hour) == (
            defaults["priority"], defaults["min_run_s"], defaults["max_starts_per_hour"])
        assert panel.load_priority.value() == defaults["priority"]
        panel.output_kind.setCurrentIndex(panel.output_kind.findData("command"))
        panel.output_device.setText("HP1")
        panel.output_command.setText("SET_MODE")
        panel.output_on.setValue(2)
        panel.output_off.setValue(0)
        panel.output_command.editingFinished.emit()
        panel.min_soc_check.setChecked(True)
        panel.min_soc.setValue(40)
        panel.comfort_tag.setText("Temp.Salon")
        panel.comfort_min.setValue(19.5)
        panel.comfort_max.setValue(22.0)
        panel.comfort_tag.editingFinished.emit()
        QApplication.processEvents()
        assert second.output == {"device": "HP1", "command": "SET_MODE", "on": 2.0, "off": 0.0}
        assert second.min_soc == 40.0
        assert second.comfort == {"tag": "Temp.Salon", "min": 19.5, "max": 22.0}
        panel.load_list.setCurrentRow(0)
        assert panel.selected_load() is first and panel.output_kind.currentData() == "target"
    finally:
        D.close(win)


def test_the_live_view_shows_the_engines_reasons_and_switches_nothing(tmp_path):
    controller = VC.VirtualController({})
    win, panel = _panel(tmp_path, url=controller.url)
    try:
        win._toggle_live(True)
        panel.poll()
        assert panel.live_status.text() == "Enabled yes, mode AUTOMATIC, grid GRID_OK, island GRID."
        values = {D.cell(panel.values_table, r, 0): D.cell(panel.values_table, r, 1) for r in range(panel.values_table.rowCount())}
        assert values["pv_power"] == "3450" and values["surplus (calculated)"] == "1000"
        loads = [[D.cell(panel.live_loads, r, c) for c in range(5)] for r in range(panel.live_loads.rowCount())]
        assert loads[0] == ["BOILER", "yes", "surplus 1000 W >= margin", "", ""]
        assert loads[1][:3] == ["EV", "no", "no surplus"]
        assert [m for m, p in controller.requests if m == "POST"] == [] or all(
            p == "/api/v1/forces/heartbeat" for m, p in controller.requests if m == "POST"), "Studio never commands"
        assert not hasattr(panel, "switch_load")
    finally:
        D.close(win)
        controller.close()
