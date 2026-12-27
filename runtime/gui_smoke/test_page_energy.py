"""The Energy page against real managers and the simulated house."""
import pytest

from epw_os.connect.manager import ConnectManager
from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager
from epw_os.energy.manager import EnergyManager
from tools.connect_sim import ESS, METER, PV, SimulatedHouse

pytestmark = [pytest.mark.slow, pytest.mark.gui]


class Access:
    def __init__(self, level):
        self.level = level

    def has_access(self, required):
        order = ["User", "Operator", "Engineer"]
        return order.index(self.level) >= order.index(required)


@pytest.fixture
def managers(tmp_path):
    house, tags = SimulatedHouse(), TagManager(EventBus())
    may = lambda have, need: Access(have or "User").has_access(need)
    c = ConnectManager(tags, None, may, config_dir=tmp_path)
    con = lambda u: {"host": "127.0.0.1", "tcp_port": house.port, "unit": u, "timeout_s": 0.3}
    c.configure({"enabled": True, "devices": [{"id": "PV1", "name": "Falownik PV", "profile": "epw_sim_pv_inverter", "connection": con(PV)}, {"id": "MET", "name": "Licznik", "profile": "epw_sim_meter", "connection": con(METER)},
                                             {"id": "ESS1", "name": "Magazyn", "profile": "epw_sim_ess", "connection": con(ESS)}]})
    e = EnergyManager(tags, lambda t, on: (True, ""), None, None, may, config_dir=tmp_path)
    e.configure({"enabled": True, "sources": {"grid_power": "Ext.MET.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER", "ess_power": "Ext.ESS1.ESS.ACTIVE_POWER", "soc": "Ext.ESS1.ESS.SOC",
                 "voltages": ["Ext.MET.GRID.VOLTAGE_L1"]}, "loads": [{"id": "CWU", "name": "Grzałka CWU", "power_w": 2000, "surplus": True, "output": {"target": "ADA01.DO.5"}},
                                                                     {"id": "SPR", "name": "Sprężarka", "power_w": 2200, "output": {"target": "ADA01.DO.6"}}]})
    house.pv_w = 7400
    house.step(0)
    c.poll_all()
    e.tick()
    yield c, e
    e.stop()
    c.stop()
    house.close()


def test_page_shows_values_and_guards_the_mode(qapp, managers):
    from epw_os.gui.pages.page_energy import PageEnergy
    c, e = managers
    page = PageEnergy(c, e, Access("Operator"))
    try:
        assert page.devices.rowCount() == 3 and page.loads.rowCount() == 2 and page.values.rowCount() == 6
        assert page.flow.values["load_w"] == 500 and page.values.item(0, 1).text() == "7400 W"
        page._set_mode("AUTOMATIC")
        assert e.mode == "MONITOR_ONLY"                 # an operator may not
        page._set_mode("MANUAL")
        page._set_load("CWU", True)
        assert e.mode == "MANUAL" and e.loads["CWU"].manual[0] is True
        page.resize(1000, 900)
        assert not page.grab().isNull()
        import os
        if os.environ.get("EPW_SHOT"):
            page.grab().save(os.environ["EPW_SHOT"])
    finally:
        page.shutdown()
        page.deleteLater()


def test_page_without_configuration_and_without_managers(qapp, tmp_path):
    from epw_os.gui.pages.page_energy import PageEnergy
    tags = TagManager(EventBus())
    c, e = ConnectManager(tags, config_dir=tmp_path), EnergyManager(tags, None, None, config_dir=tmp_path)
    for managers in ((c, e), (None, None)):
        page = PageEnergy(*managers, Access("User"))
        assert page.lbl_state.text() and page.loads.rowCount() == 0 and not page.mode_buttons["SAFE"].isEnabled()
        page.grab()
        page.shutdown()
        page.deleteLater()
