"""EPW CONNECT and ENERGY MANAGER inside the real EPWCore, through the
real CommandManager and the REST API. Devices are simulated."""
import os
os.environ["EPW_TESTING"] = "1"

import time

import pytest
from fastapi.testclient import TestClient

from epw_os.backend.api import app
from epw_os.core.local_json import atomic_write_json
from tools.connect_sim import HP, METER, PV, SimulatedHouse


@pytest.fixture
def core(db, tmp_path, monkeypatch):
    import epw_os.connect.manager as cm
    import epw_os.energy.manager as emod
    from epw_os.core import project_format as pf
    from epw_os.core.epw_core import EPWCore
    monkeypatch.setattr(cm, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(emod, "CONFIG_DIR", tmp_path)
    house = SimulatedHouse()
    con = lambda u: {"host": "127.0.0.1", "tcp_port": house.port, "unit": u, "timeout_s": 0.3, "retries": 0}
    atomic_write_json(tmp_path / "connect.local.json", {"enabled": True, "devices": [
        {"id": "PV1", "profile": "epw_sim_pv_inverter", "connection": con(PV)}, {"id": "MET", "profile": "epw_sim_meter", "connection": con(METER)},
        {"id": "PC1", "profile": "epw_sim_heat_pump", "connection": con(HP), "allow_control": True}]})
    atomic_write_json(tmp_path / "energy.local.json", {"enabled": True, "sources": {"grid_power": "Ext.MET.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER"},
                      "loads": [{"id": "HEATER", "power_w": 2000, "min_off_s": 10, "min_run_s": 0, "output": {"target": "ADA01.DO.5"}}]})
    project = pf.new_project("Connect")
    project.cards = [pf.Card(id="ADA01", model="ADA", channel_kinds={"DO": 16}, modbus_unit_id=2)]
    project.points = [pf.Point(address=f"ADA01.DO.{n}") for n in range(1, 17)]
    pf.save_project(project, tmp_path / "projekt.epw")
    c = EPWCore()
    c.project_manager.project_file = str(tmp_path / "projekt.epw")
    c.api_auth.resolve_level = {"token-e": "Engineer", "token-o": "Operator"}.get
    c.startup()
    c.tests_house = house
    app.state.core = c
    yield c
    c.shutdown()
    house.close()
    del app.state.core


def wait(check, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.05)
    return False


def test_core_reads_devices_guards_writes_and_reloads(core):
    tags = core.tag_manager
    assert wait(lambda: tags.get_value("Ext.MET.ONLINE") and tags.get_value("Ext.PC1.ONLINE"))
    client = TestClient(app)
    eng = {"Authorization": "Bearer token-e"}
    op = {"Authorization": "Bearer token-o"}
    writes = core.tests_house.bus.writes

    body = {"command": "dhw_setpoint", "value": 50}
    assert client.post("/api/v1/connect/devices/PC1/command", json=body).status_code == 401
    r = client.post("/api/v1/connect/devices/PC1/command", json=body, headers=op)
    assert r.status_code == 403 and "Engineer" in r.json()["detail"]["reason"]
    tags.set_mode("SIMULATION MODE")
    r = client.post("/api/v1/connect/devices/PC1/command", json=body, headers=eng)
    assert r.status_code == 403 and "SIMULATION" in r.json()["detail"]["reason"] and writes == []
    tags.set_mode("LIVE MODE")
    assert client.post("/api/v1/connect/devices/PC1/command", json=body, headers=eng).json()["result"] == "OK"
    assert writes == [(HP, "register", 11, 500)]

    status = client.get("/api/v1/connect", headers=op).json()
    assert {d["id"]: d["state"] for d in status["devices"]} == {"PV1": "ONLINE", "MET": "ONLINE", "PC1": "ONLINE"}
    assert client.get("/api/v1/connect/config").status_code == 401
    assert client.get("/api/v1/connect/config", headers=eng).json()["devices"][0]["id"] == "PV1"
    assert client.get("/api/v1/connect/devices/none/values", headers=op).status_code == 404
    assert len(client.get("/api/v1/connect/profiles", headers=op).json()) >= 6
    assert client.post("/api/v1/connect/profiles", json={"schema": 1}, headers=eng).status_code == 400

    core.operating_mode.set_control_place("LOCAL", "panel", "Operator")
    assert client.post("/api/v1/energy/mode", json={"mode": "MANUAL"}, headers=op).status_code == 423
    core.operating_mode.set_control_place("REMOTE", "panel", "Operator")
    assert client.post("/api/v1/energy/mode", json={"mode": "AUTOMATIC"}, headers=op).status_code == 403
    assert client.post("/api/v1/energy/mode", json={"mode": "MANUAL"}, headers=op).status_code == 200

    # the load goes through CommandManager: refused there = refused here
    core.energy_manager.loads["HEATER"].changed = 0
    assert client.post("/api/v1/energy/loads/HEATER", json={"value": True}, headers=op).status_code == 200
    assert wait(lambda: tags.get_value("ADA01.DO.5") is True or core.energy_manager.loads["HEATER"].error)
    heater = client.get("/api/v1/energy", headers=op).json()["loads"][0]
    assert heater["on"] is True and heater["error"] == "", heater
    assert any(e.event_type == "ENERGY_LOAD_MANUAL" and e.actor == "API:Operator" for e in core.audit_logger.query(50))

    result = core.reload_project(actor="test", level=None)
    assert result["success"] and wait(lambda: tags.get_value("Ext.MET.ONLINE"))
    import threading
    assert sum(t.name == "energy-manager" for t in threading.enumerate()) == 1


def test_device_loss_raises_and_clears_an_alarm(core):
    assert wait(lambda: core.tag_manager.get_value("Ext.PV1.ONLINE"))
    core.tests_house.silence(PV)
    active = lambda: any(a.id == "CONNECT_PV1" for a in core.alarm_manager.get_active_alarms())
    assert wait(active, 25)
    core.tests_house.silence(PV, False)
    core.connect_manager.devices["PV1"].next_poll = 0
    assert wait(lambda: not active())


def test_nothing_configured_creates_nothing(db, tmp_path, monkeypatch):
    import epw_os.connect.manager as cm
    import epw_os.energy.manager as emod
    from epw_os.core.epw_core import EPWCore
    monkeypatch.setattr(cm, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(emod, "CONFIG_DIR", tmp_path)
    c = EPWCore()
    c._configure_connect()
    c.connect_manager.start()
    c.energy_manager.start()
    assert not [t for t in c.tag_manager.list_tags() if str(getattr(t, "name", t)).startswith(("Ext.", "Energy."))]
    assert list(tmp_path.iterdir()) == []
