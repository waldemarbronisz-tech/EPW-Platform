"""ENERGY MANAGER against the simulated house (tools/connect_sim.py) and
against bare tags. Simulated commands only."""
import json
from datetime import datetime

import pytest

from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager, TagQuality, TagType
from epw_os.energy import engine as en
from epw_os.energy.config import normalize
from epw_os.energy.manager import AUTOMATIC, MANUAL, MONITOR_ONLY, SAFE, EnergyManager

RANK = ["User", "Operator", "Engineer"]
NOON = datetime(2026, 6, 15, 12, 0).timestamp()          # a Monday


def load(i, w=2000, prio=10, **k):
    return {"id": i, "power_w": w, "priority": prio, "output": {"target": f"OUT.{i}"}, "min_run_s": 60, "min_off_s": 60, "max_starts_per_hour": 60, **k}


class House:
    """Tags as sources, a dict as outputs; what is switched on is drawn
    from the grid."""

    def __init__(self, tmp_path, loads, limits=None, t=NOON, **config):
        self.t, self.dir, self.out, self.log, self.audit, self.refuse = t, tmp_path, {}, [], [], ""
        self.pv, self.base, self.ess, self.remote, self.ghost = 0.0, 0.0, 0.0, True, 0.0
        self.tags = TagManager(EventBus())
        for n, v, k in (("grid", 0.0, TagType.REAL), ("pv", 0.0, TagType.REAL), ("ess", 0.0, TagType.REAL), ("soc", 80.0, TagType.REAL), ("volt", 230.0, TagType.REAL), ("temp", 45.0, TagType.REAL),
                        ("armed", False, TagType.BOOL), ("estop", False, TagType.BOOL), ("fb", False, TagType.BOOL), ("island", False, TagType.BOOL)):
            self.tags.add_tag(n, v, k, timeout=0)
        self.quality = {}
        self.power = {l["id"]: l["power_w"] for l in loads}
        self.cfg = {"enabled": True, "sources": {"grid_power": "grid", "pv_power": "pv", "voltages": ["volt"], "emergency_stop": "estop", **config.pop("sources", {})},
                    "limits": {"on_delay_s": 10, "off_delay_s": 10, "settle_s": 4, "stale_off_s": 20, "grid_restore_delay_s": 60, **(limits or {})}, "loads": loads, **config}
        self.connect = []
        self.start()

    def start(self):
        self.m = EnergyManager(self.tags, self.switch, self.command, lambda *a, success=True: self.audit.append((*a, success)), lambda have, need: have in RANK and RANK.index(have) >= RANK.index(need),
                               lambda: self.remote, self.dir, lambda: self.t)
        self.m.configure(self.cfg)

    def switch(self, target, on):
        self.log.append((self.t, target[4:], on))
        if self.refuse:
            return False, self.refuse
        self.out[target[4:]] = on
        return True, ""

    def command(self, device, command, value, actor, level):
        self.connect.append((device, command, value, level))
        return {"result": "OK", "reason": ""}

    def set(self, name, value, quality=TagQuality.GOOD):
        self.quality[name] = quality
        self.tags.update_tag(name, value, quality)

    def run(self, seconds, step=2):
        end = self.t + seconds
        while self.t < end:
            self.t += step
            used = sum(self.power[i] for i, on in self.out.items() if on)
            if self.quality.get("grid", TagQuality.GOOD) == TagQuality.GOOD:
                self.tags.update_tag("grid", self.base + used - self.pv - self.ess)
            if self.quality.get("pv", TagQuality.GOOD) == TagQuality.GOOD:
                self.tags.update_tag("pv", self.pv)
            self.tags.update_tag("ess", self.ess, self.quality.get("ess", TagQuality.GOOD))
            self.m.tick()

    def auto(self):
        assert self.m.set_mode(AUTOMATIC, "me", "Engineer") == (True, "")
        return self

    def reason(self, i):
        return self.m.loads[i].reason


@pytest.fixture
def house(tmp_path):
    made = []

    def make(*loads, **k):
        made.append(House(tmp_path, list(loads), **k))
        return made[-1]
    yield make
    for h in made:
        h.m.stop()


# --- balance ----------------------------------------------------------------------------------

def test_balance_and_signs():
    s = en.Snapshot(0, grid_w=-1000, pv_w=6000, ess_w=-2000, has_pv=True, has_ess=True)
    assert en.balance(s) == {"load_w": 3000, "import_w": 0, "export_w": 1000}
    s.ess_w = None
    assert en.balance(s)["load_w"] is None                 # one missing input = no sum


def test_what_counts_as_surplus():
    lim = normalize({})["limits"]
    s = lambda **k: en.Snapshot(0, has_pv=True, has_ess=True, has_soc=True, **k)
    assert en.surplus(s(grid_w=-1000, pv_w=5000, ess_w=-2000, soc=50), lim) == 1000       # the battery goes first
    assert en.surplus(s(grid_w=-1000, pv_w=5000, ess_w=-2000, soc=95), lim) == 3000
    assert en.surplus(s(grid_w=0, pv_w=5000, ess_w=2000, soc=95), lim) == -2000           # living on the battery
    assert en.surplus(s(grid_w=-3000, pv_w=0, ess_w=0, soc=95), lim) == 0                 # export without sun is not a surplus
    assert en.surplus(s(grid_w=-3000, pv_w=None, ess_w=0, soc=95), lim) is None


# --- modes, rights ------------------------------------------------------------------------------

def test_starts_in_monitor_only_and_switches_nothing(house):
    h = house(load("A", surplus=True))
    h.pv = 9000
    h.run(300)
    assert h.m.mode == MONITOR_ONLY and h.log == [] and h.tags.get_value("Energy.EXPORT_POWER") == 9000


def test_rights_and_control_place(house):
    h = house(load("A"))
    assert h.m.set_mode(AUTOMATIC, "op", "Operator")[0] is False
    assert h.m.set_mode(MANUAL, "u", "User")[0] is False
    h.remote = False
    assert "LOCAL" in h.m.set_mode(MANUAL, "api", "Engineer", remote=True)[1]
    assert h.m.set_mode(MANUAL, "panel", "Operator")[0] is True
    assert h.m.set_load("A", True, "u", "User")[0] is False and h.m.set_load("A", 1.5, "op", "Operator")[0] is False
    assert [a[0] for a in h.audit].count("ENERGY_MODE_REFUSED") == 3


def test_manual_mode_obeys_timers_and_gives_back_on_leaving(house):
    h = house(load("A"))
    h.m.set_mode(MANUAL, "op", "Operator")
    h.m.set_load("A", True, "op", "Operator")
    h.run(30)
    assert h.out == {} and h.reason("A") == "MIN_OFF_TIME"        # a fresh start counts as just switched off
    h.run(40)
    assert h.out == {"A": True}
    h.m.set_mode(MONITOR_ONLY, "op", "Operator")
    h.run(120)
    assert h.out == {"A": False}


# --- scenario A: surplus -----------------------------------------------------------------------------

def test_surplus_starts_by_priority_and_sheds_in_reverse(house):
    h = house(load("LOW", 1500, 20, surplus=True), load("HIGH", 2000, 10, surplus=True)).auto()
    h.pv, h.base = 5000, 500
    h.run(120)
    assert h.out == {"HIGH": True, "LOW": True} and h.log[0][1] == "HIGH"
    h.pv = 3000
    h.run(100)
    assert h.out == {"HIGH": True, "LOW": False}
    h.pv = 0
    h.run(100)
    assert h.out == {"HIGH": False, "LOW": False} and h.reason("HIGH") == "NO_DEMAND"


def test_clouds_do_not_make_it_chatter(house):
    h = house(load("A", 2000, surplus=True, min_run_s=300, min_off_s=300)).auto()
    h.base = 300
    for k in range(360):
        h.pv = 4000 if k % 2 else 500                   # one hour of 10 s clouds
        h.run(10)
    times = [t for t, *_ in h.log]
    assert all(b - a >= 300 for a, b in zip(times, times[1:]))


def test_starts_per_hour_limit(house):
    h = house(load("A", surplus=True, min_run_s=0, min_off_s=10, max_starts_per_hour=2)).auto()
    for _ in range(12):
        h.pv = 5000
        h.run(60)
        h.pv = 0
        h.run(60)
    assert sum(on for *_, on in h.log) == 2


def test_stale_meter_starts_nothing_and_releases(house):
    h = house(load("A", surplus=True), load("B", 1000, 20, surplus=True)).auto()
    h.pv = 3000
    h.run(100)
    assert h.out == {"A": True}
    h.set("grid", -9000.0, TagQuality.STALE)            # a tempting, but old number
    h.run(120)
    assert h.out == {"A": False} and h.tags.get_tag("Energy.LOAD_POWER").quality == TagQuality.STALE


def test_pv_inverter_unavailable(house):
    h = house(load("A", surplus=True)).auto()
    h.set("pv", 5000.0, TagQuality.STALE)
    h.pv = 5000
    h.run(300)
    assert h.log == []


# --- scenario B: battery reserve -------------------------------------------------------------------------

ESS = {"ess_power": "ess", "soc": "soc"}


def test_soc_reserve_with_hysteresis_and_unknown_soc(house):
    h = house(load("A", surplus=True), sources=ESS, limits={"soc_reserve_pct": 30, "soc_hysteresis_pct": 5}).auto()
    h.pv = 5000
    h.set("soc", 29.0)
    h.run(100)
    assert h.out == {} and h.reason("A") == "SOC_RESERVE"
    h.set("soc", 33.0)
    h.run(100)
    assert h.out == {}
    h.set("soc", 36.0)
    h.run(100)
    assert h.out == {"A": True}
    h.set("soc", 90.0, TagQuality.STALE)
    h.run(100)
    assert h.out == {"A": False} and h.reason("A") == "SOC_UNKNOWN"


# --- scenario C: heating -----------------------------------------------------------------------------------

def test_heat_pump_command_comfort_limits_and_lost_temperature(house):
    h = house({**load("PC", 2500, surplus=True, comfort={"tag": "temp", "min": 40, "max": 55}), "output": {"device": "PC1", "command": "sg_ready", "on": 3, "off": 2}}).auto()
    h.pv = 6000
    h.run(100)
    assert h.connect == [("PC1", "sg_ready", 3, "ENERGY_MANAGER")]
    h.set("temp", 55.0)
    h.run(80)
    assert h.connect[-1][2] == 2 and h.reason("PC") == "COMFORT_MAX"
    h.pv = 0
    h.set("temp", 39.0)
    h.run(100)
    assert h.connect[-1][2] == 3 and h.reason("PC") == "COMFORT_MIN"       # comfort does not wait for the sun
    h.set("temp", 39.0, TagQuality.BAD)
    h.run(100)
    assert h.connect[-1][2] == 2 and h.reason("PC") == "TEMPERATURE_UNKNOWN"


def test_a_compressor_keeps_its_minimum_run_even_when_urgent(house):
    h = house(load("PC", surplus=True, min_run_s=600, protect_min_run=True), load("HEATER", 1000, 5, surplus=True, min_run_s=600)).auto()
    h.pv = 6000
    h.run(120)
    assert h.out == {"PC": True, "HEATER": True}
    h.m.set_mode(SAFE, "op", "Operator")
    h.run(4)
    assert h.out == {"PC": True, "HEATER": False} and h.reason("PC") == "MIN_RUN_TIME"
    h.run(600)
    assert h.out["PC"] is False


# --- scenario D: grid outage ----------------------------------------------------------------------------------

def test_outage_sheds_waits_after_return_and_never_claims_an_island(house):
    h = house(load("A", surplus=True), load("PUMP", 100, 1, surplus=True, allowed_on_backup=True), sources={**ESS, "island": "island"}).auto()
    h.pv = 5000
    h.run(120)
    assert h.out == {"A": True, "PUMP": True}
    h.set("volt", 0.0)
    h.run(10)
    assert h.m.grid_state == "LOST" and h.out == {"A": False, "PUMP": True}
    assert h.m.island == "ON_GRID"                       # only the inverter can say otherwise
    h.set("island", True)
    h.run(2)
    assert h.m.island == "ISLAND"
    h.set("volt", 230.0)
    h.run(50)
    assert h.m.grid_state == "PRESENT" and h.out["A"] is False
    h.run(120)
    assert h.out["A"] is True


def test_a_dead_meter_is_not_an_outage(house):
    h = house(load("A", surplus=True)).auto()
    h.run(10)
    h.set("volt", 0.0, TagQuality.STALE)
    h.run(30)
    assert h.m.grid_state == "UNKNOWN"
    assert not hasattr(h.m, "island_on")


# --- scenario E: schedule and conditions -------------------------------------------------------------------------

def test_schedule_and_condition(house):
    h = house(load("COMP", schedule=[{"from": "12:05", "to": "12:20", "days": [1]}], require=[{"tag": "armed", "equals": False}])).auto()
    h.run(240)
    assert h.out == {}
    h.run(120)
    assert h.out == {"COMP": True} and h.reason("COMP") == "SCHEDULE"
    h.set("armed", True)
    h.run(10)
    assert h.out == {"COMP": False} and h.reason("COMP") == "CONDITION_NOT_MET"
    h.set("armed", False, TagQuality.BAD)                # unknown is not "disarmed"
    h.run(120)
    assert h.out == {"COMP": False}
    h.set("armed", False)
    h.run(1200)
    assert h.out == {"COMP": False} and h.reason("COMP") == "NO_DEMAND"


def test_a_window_over_midnight_belongs_to_the_day_it_started():
    e = [{"from": "22:00", "to": "06:00", "days": [1]}]
    at = lambda d, h: en.in_schedule(e, datetime(2026, 6, d, h, 30).timestamp())
    assert at(15, 22) and at(16, 5) and not at(15, 5) and not at(16, 22) and not at(16, 6)


# --- demand limit ----------------------------------------------------------------------------------------------------

def test_demand_limit_sheds_the_least_important_and_restores(house):
    s = [{"from": "00:00", "to": "24:00"}]
    h = house(load("A", 3000, 1, schedule=s), load("B", 3000, 9, schedule=s), load("ESSENTIAL", 500, 99, schedule=s, sheddable=False), limits={"import_max_w": 7000}).auto()
    h.run(120)
    assert h.out == {"A": True, "B": True, "ESSENTIAL": True}
    h.base = 2000
    h.run(40)
    assert h.out == {"A": True, "B": False, "ESSENTIAL": True} and h.reason("B") == "DEMAND_LIMIT"
    h.base = 0
    h.run(200)
    assert h.out["B"] is True


def test_with_a_limit_and_no_meter_nothing_starts(house):
    h = house(load("A", schedule=[{"from": "00:00", "to": "24:00"}]), limits={"import_max_w": 7000}).auto()
    h.set("grid", 0.0, TagQuality.BAD)
    h.run(200)
    assert h.log == [] and h.reason("A") == "IMPORT_UNKNOWN"


# --- people against automatics -------------------------------------------------------------------------------------------

def test_override_expires_and_safety_still_wins(house):
    h = house(load("A", surplus=True, comfort={"tag": "temp", "max": 60})).auto()
    h.m.set_load("A", True, "op", "Operator", duration_s=300)
    h.run(100)
    assert h.out == {"A": True} and h.reason("A") == "MANUAL"
    h.set("temp", 61.0)
    h.run(10)
    assert h.out == {"A": False}
    h.set("temp", 50.0)
    h.run(100)
    assert h.out == {"A": True}
    h.run(200)
    assert h.out == {"A": False} and h.m.loads["A"].manual is None


def test_somebody_else_moved_the_output(house):
    h = house(load("A", surplus=True, feedback="fb")).auto()
    h.run(70)
    h.set("fb", True)                                    # switched on from the panel
    h.run(20)
    n = len(h.log)
    h.run(300)
    assert len(h.log) == n and h.m.loads["A"].on is True and h.reason("A") == "MANUAL"
    assert any(a[0] == "ENERGY_LOAD_EXTERNAL" for a in h.audit)


def test_refused_output_is_retried_slowly_and_reported_once(house):
    h = house(load("A", surplus=True)).auto()
    h.pv, h.refuse = 5000, "Platform Safety: no permission"
    h.run(600)
    assert h.m.loads["A"].on is False and 5 <= len(h.log) <= 10 and h.reason("A") == "OUTPUT_REFUSED"
    assert sum("no permission" in a[2] for a in h.audit) == 1
    h.refuse = ""
    h.run(120)
    assert h.out == {"A": True}


def test_emergency_stop_latches_safe_mode(house):
    h = house(load("A", surplus=True)).auto()
    h.pv = 5000
    h.run(100)
    h.set("estop", True)
    h.run(4)
    assert h.m.mode == SAFE and h.out == {"A": False}
    h.set("estop", False)
    h.run(300)
    assert h.m.mode == SAFE and h.out == {"A": False}


# --- restart -----------------------------------------------------------------------------------------------------------------

def test_restart_falls_back_to_monitor_and_returns_what_was_left_on(house):
    h = house(load("A", surplus=True)).auto()
    h.pv = 5000
    h.run(100)
    assert h.out == {"A": True}
    h.m._save()                                          # power cut: no orderly stop
    h.t += 30
    h.tags = h.tags
    h.start()
    assert h.m.mode == MONITOR_ONLY
    h.run(100)
    assert h.out == {"A": False}


def test_restart_can_resume_automatic_but_keeps_the_rest_time(house):
    h = house(load("A", surplus=True, min_off_s=600, min_run_s=0), resume_automatic=True).auto()
    h.pv = 5000
    h.run(700)
    assert h.out == {"A": True}
    h.pv = 0
    h.run(60)
    off = h.t
    assert h.out == {"A": False}
    h.start()
    h.pv = 5000
    h.run(900)
    assert h.m.mode == AUTOMATIC and h.out == {"A": True}
    assert next(t for t, _, on in h.log if on and t > off) - off >= 550


def test_damaged_files_keep_it_off(house, tmp_path):
    h = house(load("A"))
    (tmp_path / "energy.local.json").write_text("{", encoding="utf-8")
    h.start()
    assert h.m.engine is None and "damaged" in h.m.issues[0]
    h.m.tick()


# --- configuration -----------------------------------------------------------------------------------------------------------------

def test_configuration_faults_are_all_reported():
    bad = {"enabled": True, "sources": {"moon": "x"}, "limits": {"soc_reserve_pct": 400, "nonsense": 1},
           "loads": [{"id": "A", "power_w": 0, "output": {}}, {**load("B"), "output": {"target": "X"}}, {**load("C"), "output": {"target": "X"}, "comfort": {"tag": "t", "min": 60, "max": 50}}]}
    with pytest.raises(ValueError) as e:
        normalize(bad)
    for part in ("grid_power is required", "moon", "soc_reserve_pct", "nonsense", "power_w", "output is", "already belongs", "min < max"):
        assert part in str(e.value)


def test_daily_energy_counts_only_what_was_measured(house):
    h = house()
    h.pv, h.base = 3600, 0
    h.run(1000)
    h.set("grid", 0.0, TagQuality.STALE)
    h.run(1000)
    d = h.m.day
    assert d["pv"] == pytest.approx(1.0, abs=0.01) and d["covered_s"] == pytest.approx(1000, abs=5)
    json.dumps(h.m.status())


# --- the whole chain: simulated devices -> Connect -> tags -> Energy Manager -> command -> device ------------------------------------------

def test_end_to_end_with_the_simulated_house(tmp_path):
    from epw_os.connect.manager import ConnectManager
    from tools.connect_sim import ESS as U_ESS, HP, METER, PV, SimulatedHouse
    sim, t = SimulatedHouse(), [NOON]
    clock, tags = lambda: t[0], TagManager(EventBus())
    may = lambda have, need: have in RANK and RANK.index(have) >= RANK.index(need)
    c = ConnectManager(tags, None, may, config_dir=tmp_path, clock=clock)
    con = lambda u: {"host": "127.0.0.1", "tcp_port": sim.port, "unit": u, "timeout_s": 0.15, "retries": 0}
    c.configure({"enabled": True, "devices": [{"id": "PV1", "profile": "epw_sim_pv_inverter", "connection": con(PV)}, {"id": "MET", "profile": "epw_sim_meter", "connection": con(METER)},
                                             {"id": "ESS1", "profile": "epw_sim_ess", "connection": con(U_ESS)}, {"id": "PC1", "profile": "epw_sim_heat_pump", "connection": con(HP), "allow_control": True}]})
    e = EnergyManager(tags, lambda *a: (False, "none"), c.commands.execute, None, may, config_dir=tmp_path, clock=clock)
    e.configure({"enabled": True, "sources": {"grid_power": "Ext.MET.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER", "ess_power": "Ext.ESS1.ESS.ACTIVE_POWER", "soc": "Ext.ESS1.ESS.SOC"},
                 "limits": {"on_delay_s": 30, "off_delay_s": 30, "settle_s": 10},
                 "loads": [{"id": "PC", "power_w": 2500, "surplus": True, "output": {"device": "PC1", "command": "sg_ready", "on": 3, "off": 2}, "min_run_s": 600, "min_off_s": 600, "protect_min_run": True}]})

    def run(seconds):
        for _ in range(int(seconds / 2)):
            t[0] += 2
            sim.step(2)
            c.poll_all()
            e.tick()
    try:
        e.set_mode(AUTOMATIC, "me", "Engineer")
        sim.pv_w, sim.soc = 9500, 95.0
        run(900)
        assert sim.bus.units[HP].holding[11] == 3 and tags.get_value("Energy.Load.PC.REASON") == "PV_SURPLUS"
        assert tags.get_value("Energy.LOAD_POWER") == pytest.approx(3000, abs=20)
        sim.silence(HP)                                     # the heat pump goes silent while running
        sim.pv_w = 0
        run(900)
        assert e.loads["PC"].on is True and e.loads["PC"].reason == "OUTPUT_REFUSED"     # not confirmed = not off
        sim.silence(HP, False)
        run(900)
        assert sim.bus.units[HP].holding[11] == 2 and e.loads["PC"].on is False
    finally:
        e.stop()
        c.stop()
        sim.close()


def test_power_is_not_given_away_twice_while_a_load_waits(house):
    h = house(load("A", 2000, 1, surplus=True, min_off_s=300), load("B", 2000, 2, surplus=True, min_off_s=10)).auto()
    h.pv = 2500
    h.run(250)
    assert h.out == {}                                   # B must not take what A was promised
    h.run(100)
    assert h.out == {"A": True}


def test_night_ends_surplus_even_when_the_load_draws_nothing(house):
    h = house(load("A", surplus=True)).auto()
    h.pv = 5000
    h.run(100)
    h.power["A"], h.pv = 0, 0                            # its own thermostat opened, then the sun set
    h.run(100)
    assert h.out == {"A": False}
