"""Etap D - "Płyta CORE": CoreBoardConfig edited, the board's live
picture rendered from GET /api/v1/core-board - read-back states, never
invented ones."""
from PySide6.QtWidgets import QApplication

from shared import front_view as fv
from shared import module_catalog as MC
from studio.shell import hardware_panels as hp
from studio.shell.tests import _stage_d as D
from studio.shell.tests import _virtual_controller as VC


def _panel(tmp_path, url="http://127.0.0.1:1"):
    win = D.window(tmp_path, D.module_project(), url=url)
    win._open_core_board()
    QApplication.processEvents()
    return win, win._core_board_panel


def test_the_thresholds_and_the_fan_curve_are_written_to_the_projects_core_section(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        core = win._project.core
        assert panel.board_combo.currentData() == (core.board or "")
        assert panel.fan_on.value() == float(core.fan_on_c)
        panel.board_combo.setCurrentIndex(panel.board_combo.findData("CORE01-D"))
        panel.temperature_alarm.setValue(55.0)
        panel.fan_on.setValue(35.0)
        panel.fan_full.setValue(50.0)
        panel.rail_spins["v24"][0].setValue(21.5)
        panel.battery_shutdown.setValue(90)
        QApplication.processEvents()
        core = win._project.core
        assert core.board == "CORE01-D"
        assert (core.temperature_alarm_c, core.fan_on_c, core.fan_full_c) == (55.0, 35.0, 50.0)
        assert core.v24_min == 21.5 and core.battery_shutdown_s == 90
        assert win._project.is_dirty
    finally:
        D.close(win)


def test_the_core_rgb_rules_are_configured_here_not_hard_wired(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        rows = panel.rgb_editor._rows
        rows[1]["tag"].setText("Alarm.Any")
        mode, colour, brightness, period = rows[1]["true"]
        mode.setCurrentIndex(mode.findData("BLINK"))
        colour.set_colour(255, 0, 0)
        fmode, fcolour, _b, _p = rows[1]["false"]
        fmode.setCurrentIndex(fmode.findData("ON"))
        fcolour.set_colour(0, 255, 0)
        rows[1]["tag"].editingFinished.emit()
        QApplication.processEvents()
        rules = win._project.core.rgb
        assert len(rules) == 2 and rules[0].on_true.mode == "OFF"
        assert rules[1].tag == "Alarm.Any"
        assert (rules[1].on_true.mode, rules[1].on_true.red) == ("BLINK", 255)
        assert (rules[1].on_false.mode, rules[1].on_false.green) == ("ON", 255)
    finally:
        D.close(win)


def test_without_a_reading_every_lamp_is_unknown_and_every_cell_empty(tmp_path):
    win, panel = _panel(tmp_path)
    try:
        panel.apply_core(None)
        assert panel.front.has_link() is False
        assert {s.state for s in panel.front.led_states().values()} <= {fv.LED_UNKNOWN}
        assert panel.measurement_text("temperature") == "" and panel.measurement_text("kicking") == ""
        panel.apply_core({"present": False, "board": "", "status": None, "leds": None})
        assert panel.live_status.text() == "The controller runs without a CORE01 board (project: —). Nothing is measured."
        assert panel.front.has_link() is False
    finally:
        D.close(win)


def test_the_live_picture_is_what_the_board_reads_back(tmp_path):
    body = VC.core_board_body()
    win, panel = _panel(tmp_path)
    try:
        panel.apply_core(body)
        assert panel.live_status.text().startswith("Board CORE01-D, controller via ")
        assert panel.live_status.text().endswith("LEDs show the state READ BACK from the pins and the LP5012.")
        assert panel.measurement_text("kicking") == "yes"
        assert panel.measurement_text("writes_allowed") == "yes"
        assert panel.measurement_text("power_ok") == "yes"
        temperature = panel.measurement_text("temperature")
        assert temperature.endswith("°C") and temperature != "no reading °C"
        assert temperature == f"{hp._fmt_num(body['status']['temperature'])} °C"
        assert panel.measurement_text("v24").endswith(" V")
        assert panel.front.has_link() is True
        states = panel.front.led_states()
        known = {ref: s for ref, s in states.items() if s.state != fv.LED_UNKNOWN}
        assert known, "a board that answers has lamps read back"
        run = states["D203"]                                   # RUN - the front's own designator
        assert run.state == fv.LED_ON
        assert panel.alarms_list.count() >= 1
        liveness = panel.liveness_label.text()
        assert "alive" in liveness
        # a board whose LED driver did not answer: the RGB lamps are unknown, the rest stay read
        body_no_rgb = dict(body)
        body_no_rgb["leds"] = dict(body["leds"], rgb=None)
        panel.apply_core(body_no_rgb)
        rgb_refs = [led.ref for led in MC.front_panel(MC.FRONT_CORE).leds if MC.led_source_kind(led) == "RGB"]
        rgb = [panel.front.led_states()[ref] for ref in rgb_refs]
        assert rgb and all(s.state == fv.LED_UNKNOWN for s in rgb)
    finally:
        D.close(win)


def test_a_sensor_fault_is_an_alarm_row_and_a_missing_value_is_no_reading(tmp_path):
    body = VC.core_board_body()
    body["status"] = dict(body["status"], humidity=None, sensor_faults=["SHT41"], alarms=["CORE temperature"])
    win, panel = _panel(tmp_path)
    try:
        panel.apply_core(body)
        assert panel.measurement_text("humidity") == "no reading"
        items = [panel.alarms_list.item(i).text() for i in range(panel.alarms_list.count())]
        assert items == ["CORE temperature", "Sensor fault: SHT41"]
    finally:
        D.close(win)


def test_the_panel_polls_the_controller_when_live_and_says_so_when_not(tmp_path):
    controller = VC.VirtualController({}, core_board=VC.core_board_body())
    win, panel = _panel(tmp_path, url=controller.url)
    try:
        panel.poll()
        assert panel.live_status.text() == "Enable live view in the Controller branch."
        assert ("GET", "/api/v1/core-board") not in controller.requests
        win._toggle_live(True)
        panel.poll()
        assert ("GET", "/api/v1/core-board") in controller.requests
        assert panel.measurement_text("kicking") == "yes"
        assert panel.front.has_link() is True
    finally:
        D.close(win)
        controller.close()
