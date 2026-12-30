"""Shared helpers of the etap D tests (device assembly, discovery, CORE
board, EPW Connect, Energy panels)."""
import os

os.environ.setdefault("EPW_TESTING", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from shared import module_catalog as MC  # noqa: E402
from shared import project_format as pf  # noqa: E402
from studio.shell.main_window import StudioMainWindow  # noqa: E402
from studio.shell.project_panels import sync_points_for_card  # noqa: E402
from studio.shell.tests._virtual_controller import ENGINEER  # noqa: E402


def app():
    return QApplication.instance() or QApplication([])


def module_project(name="Etap D"):
    """ADA-16 "ADA1" at 1/A with a maintained contactor (CLOSE on link
    loss) on DO.1 and a 300 ms pulse pair on DO.2/DO.3; KARIS-8 "K1" at
    3/A with 4-20 mA on AI.1 and nothing on AI.2..8; ADA-SEC "SEC1" at
    2/A; the old "ELA1" at 9/A."""
    project = pf.new_project(name, author="t")
    project.cards = [
        pf.Card("ADA1", MC.MODEL_ADA16, channel_kinds=dict(MC.module_spec(MC.MODEL_ADA16).channel_kinds),
                modbus_unit_id=1, link_loss_ms=400, di_stretch_ms=20),
        pf.Card("K1", MC.MODEL_KARIS8, channel_kinds={"AI": 8}, modbus_unit_id=3),
        pf.Card("SEC1", MC.MODEL_SEC, channel_kinds=dict(MC.module_spec(MC.MODEL_SEC).channel_kinds),
                modbus_unit_id=2),
        pf.Card("ELA1", "ELA", channel_kinds={"DI": 4}, modbus_unit_id=9),
    ]
    for card in project.cards:
        sync_points_for_card(project, card)
    points = {p.address: p for p in project.points}
    points["K1.AI.1"].signal_type, points["K1.AI.1"].filter_ms = "4-20mA", 100
    project.devices = [
        pf.Device(id="KM1", behavior="SWITCHED", feedback=["ADA1.DI.1"], command=["ADA1.DO.1"],
                  safe_state={"onLinkLoss": "CLOSE"}),
        pf.Device(id="Q1", behavior="SWITCHED", feedback=["ADA1.DI.2"], command=["ADA1.DO.2", "ADA1.DO.3"],
                  command_style="PULSE", pulse_ms=300),
    ]
    return project


def window(tmp_path, project, url="http://127.0.0.1:1", token=ENGINEER):
    app()
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    settings.setValue("controller/host", url)
    settings.setValue("controller/token", token)
    win = StudioMainWindow(settings=settings)
    win._load_project_from_path(str(path))
    return win


def quiet_boxes(monkeypatch, answer=QMessageBox.StandardButton.Yes):
    shown = {"info": [], "warn": [], "question": []}
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **k: shown["info"].append(a[2]) or QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda *a, **k: shown["warn"].append(a[2]) or QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: shown["question"].append(a[2]) or answer)
    return shown


def close(win):
    """Stop the window's timers and the live monitor - never win.close():
    a dirty project would raise the "discard?" box and block the suite
    (the same stance as test_controller_project_sync._close)."""
    from PySide6.QtCore import QTimer
    for timer in win.findChildren(QTimer):
        timer.stop()
    try:
        win._live_monitor.set_enabled(False)
    except Exception:  # noqa: BLE001
        pass


def cell(table, row, col):
    item = table.item(row, col)
    return item.text() if item is not None else None


def issues_of(project, target=None):
    from studio.shell.project_panels import validate_project
    return [i for i in validate_project(project) if target is None or i.target == target]
