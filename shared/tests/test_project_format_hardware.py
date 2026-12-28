"""projekt.epw, schema 3 (2026-12): the second Modbus bus, the module
settings, the CORE board and the connect/energy sections - and the
promise that nothing already saved changes.

  - an old (schema 2) project opens without a warning, saves without a
    loss and STILL says schema 2 - an older program opens the result;
  - a project that uses bus B (or any other schema-3 content) is written
    as schema 3 and an older reader refuses it instead of polling a
    bus-B card on bus A;
  - the same unit id on two buses is fine, on one bus it is a conflict;
  - the connect section never carries a secret, and both sections come
    out in exactly the shape the runtime's own validators accept.
"""
import gzip
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
for root in (REPO, REPO / "runtime"):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

from shared import project_format as pf  # noqa: E402


def _write_raw(path: Path, data) -> Path:
    with gzip.open(path, "wb") as f:
        f.write(json.dumps(data).encode("utf-8"))
    return path


def _read_raw(path: Path) -> dict:
    with gzip.open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


_HEADER = ("revision", "modified_by", "settings_hash")

# A schema-2 file as Studio wrote it before this change: one bus, cards
# with the five fields of that time, an apparatus with safeState, an AI
# point with scaling, MQTT, embedded documents.
OLD_FILE = {
    "format": "EPW_PROJECT_FILE", "schema_version": 2,
    "project": {"name": "Kotłownia", "description": "", "author": "W. B.",
                "created_at": "2026-09-20T10:00:00+00:00", "modified_at": "2026-09-21T10:00:00+00:00"},
    "revision": 7, "modified_by": "panel", "settings_hash": "x",
    "modules": ["intrusion"],
    "cards": [
        {"id": "ELA1", "model": "ELA01", "channel_kinds": {"DI": 8, "AI": 2}, "modbus_unit_id": 1, "location": "KOT"},
        {"id": "ADA1", "model": "ADA", "channel_kinds": {"DO": 16, "AO": 8}, "modbus_unit_id": 2, "location": "KOT"},
    ],
    "locations": [{"code": "KOT", "description": "Kotłownia"}],
    "points": [
        {"address": "ELA1.DI.1", "description": "Pompa", "location": None, "technical_note": "", "signal_type": None,
         "raw_min": None, "raw_max": None, "eng_min": None, "eng_max": None, "unit": None, "decimals": None,
         "warning_threshold": 1000, "role": None, "contact": "NO", "permission_bit": ""},
        {"address": "ELA1.AI.1", "description": "Temp", "location": "", "technical_note": "", "signal_type": "4-20mA",
         "raw_min": 4.0, "raw_max": 20.0, "eng_min": 0.0, "eng_max": 120.0, "unit": "°C", "decimals": 1,
         "warning_threshold": None, "role": None, "contact": "NO", "permission_bit": ""},
        {"address": "ADA1.DO.1", "description": "Stycznik", "location": None, "technical_note": "", "signal_type": None,
         "raw_min": None, "raw_max": None, "eng_min": None, "eng_max": None, "unit": None, "decimals": None,
         "warning_threshold": None, "role": None, "contact": "NO", "permission_bit": "M.ZEZW"},
    ],
    "devices": [{"id": "KOT_K1", "behavior": "SWITCHED", "kind": "contactor", "feedback": ["ELA1.DI.1"],
                 "command": ["ADA1.DO.1"], "supervision": {"confirmTimeoutMs": 2000},
                 "safeState": {"onStartup": "NO_CHANGE", "onLinkLoss": "OPEN"},
                 "commandStyle": "MAINTAINED", "pulseMs": 0, "permissionBit": ""}],
    "intrusion": {"zones": [{"id": "Z1", "name": "Parter", "exit_delay_seconds": 30.0, "entry_delay_seconds": 30.0}]},
    "modbus_bus": {"transport": "RTU", "port": "/dev/ttyUSB0", "baud_rate": 9600, "parity": "N", "data_bits": 8,
                   "stop_bits": 1, "host": "", "tcp_port": 502},
    "mqtt": {"enabled": True, "host": "broker", "port": 1883, "username": "u", "tls": False, "client_id": "",
             "topic_prefix": "epw", "publish_interval_s": 2.0, "default_deadband": 0.0, "deadband_per_tag": {},
             "queue_max": 1000, "link_in": []},
    "screens": {"format": "EPW_SYNOPTIC", "schema_version": 2, "project": {"name": "Kotłownia"}, "screens": []},
    "logic": {"format": "EPW_LOGIC", "schema_version": 3, "settings": {}, "blocks": [], "wires": []},
}


def test_an_old_project_opens_without_warnings_and_saves_without_losses_as_schema_2(tmp_path):
    path = _write_raw(tmp_path / "old.epw", json.loads(json.dumps(OLD_FILE)))
    result = pf.read_project(path)
    assert result.ok, result.error
    assert result.warnings == []
    project = result.project
    # Everything an old card never had is at its default - the card is on bus A.
    assert [c.bus for c in project.cards] == ["A", "A"]
    assert project.cards[0].link_loss_ms == 5000 and project.cards[0].di_stretch_ms == 0 and project.cards[0].rgb == []
    assert all(p.on_link_loss is None and p.filter_ms is None for p in project.points)
    assert project.modbus_bus.port == "/dev/ttyUSB0" and project.modbus_bus.baud_rate == 9600
    assert not project.modbus_bus_b.configured
    assert project.core == pf.CoreBoardConfig() and project.connect == pf.ConnectConfig()
    assert project.energy == pf.EnergyConfig()

    out = tmp_path / "saved.epw"
    pf.save_project(project, out)
    saved = _read_raw(out)
    assert saved["schema_version"] == 2, "a project that uses nothing new must stay readable by the old program"
    for key in ("modbus_bus_b", "core", "connect", "energy"):
        assert key not in saved
    # Field for field, nothing the old file carried is gone or changed (the
    # header moves on by design: revision +1, modified_by, the hash).
    for key, value in OLD_FILE.items():
        if key in _HEADER or key == "project":
            continue
        if key == "cards":
            # the only difference: the new fields, written at their defaults
            for before, after in zip(value, saved["cards"]):
                assert {k: after[k] for k in before} == before
                assert set(after) - set(before) == {"bus", "link_loss_ms", "di_stretch_ms", "rgb"}
        elif key == "points":
            for before, after in zip(value, saved["points"]):
                assert {k: after[k] for k in before} == before
                assert set(after) - set(before) == {"on_link_loss", "filter_ms"}
        else:
            assert saved[key] == value, key
    assert saved["project"]["created_at"] == OLD_FILE["project"]["created_at"]
    assert saved["revision"] == 8
    again = pf.read_project(out)
    assert again.ok and again.warnings == []
    assert [asdict(c) for c in again.project.cards] == [asdict(c) for c in project.cards]
    assert [asdict(p) for p in again.project.points] == [asdict(p) for p in project.points]


def test_required_schema_version_is_2_until_something_new_is_used():
    project = pf.new_project("v")
    project.cards.append(pf.Card("ELA1", "ELA01", channel_kinds={"DI": 8}, modbus_unit_id=1))
    project.points.append(pf.Point(address="ELA1.DI.1"))
    project.modbus_bus = pf.ModbusBusConfig(port="COM3")
    assert pf.required_schema_version(project) == 2
    variants = [
        lambda p: setattr(p.cards[0], "bus", "B"),
        lambda p: setattr(p, "modbus_bus_b", pf.ModbusBusConfig(port="COM4")),
        lambda p: setattr(p.cards[0], "link_loss_ms", 2000),
        lambda p: setattr(p.cards[0], "di_stretch_ms", 20),
        lambda p: p.cards[0].rgb.append(pf.RgbRule()),
        lambda p: setattr(p.points[0], "on_link_loss", "HOLD"),
        lambda p: setattr(p.points[0], "filter_ms", 100),
        lambda p: setattr(p.core, "board", "CORE01-D"),
        lambda p: setattr(p.connect, "enabled", True),
        lambda p: setattr(p.energy, "enabled", True),
    ]
    for change in variants:
        fresh = pf.new_project("v")
        fresh.cards.append(pf.Card("ELA1", "ELA01", channel_kinds={"DI": 8}, modbus_unit_id=1))
        fresh.points.append(pf.Point(address="ELA1.DI.1"))
        change(fresh)
        assert pf.required_schema_version(fresh) == 3


def test_a_project_on_bus_b_is_written_as_schema_3_and_an_old_reader_refuses_it(tmp_path, monkeypatch):
    project = pf.new_project("Two buses")
    project.modbus_bus = pf.ModbusBusConfig(port="/dev/ttySC0")
    project.modbus_bus_b = pf.ModbusBusConfig(port="/dev/ttySC1")
    project.cards = [pf.Card("ADA1", "ADA-16", channel_kinds={"DI": 16, "DO": 16}, modbus_unit_id=1),
                     pf.Card("K1", "KARIS-8", channel_kinds={"AI": 8}, modbus_unit_id=1, bus="B")]
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    raw = _read_raw(path)
    assert raw["schema_version"] == 3
    assert raw["modbus_bus_b"]["port"] == "/dev/ttySC1" and raw["modbus_bus"]["baud_rate"] == 115200
    assert [c["bus"] for c in raw["cards"]] == ["A", "B"]

    loaded = pf.load_project(path)
    assert loaded.cards[1].bus == "B" and loaded.modbus_bus_b == project.modbus_bus_b

    # The program of yesterday: SCHEMA_VERSION 2. It must stop, not guess.
    monkeypatch.setattr(pf, "SCHEMA_VERSION", 2)
    result = pf.read_project(path)
    assert result.ok is False
    assert result.error.key == "newer_schema"
    assert result.error.params == {"version": 3, "supported": 2}


def test_the_same_unit_id_is_allowed_on_two_buses_but_not_on_one():
    project = pf.new_project("ids")
    project.cards = [
        pf.Card("A1", "ADA-16", modbus_unit_id=1),
        pf.Card("B1", "KARIS-8", modbus_unit_id=1, bus="B"),      # same id, other wire: fine
        pf.Card("A2", "ELA01", modbus_unit_id=2),
        pf.Card("A3", "ELA01", modbus_unit_id=None),              # unaddressed cards never conflict
        pf.Card("A4", "ELA01", modbus_unit_id=None),
    ]
    assert pf.duplicate_unit_ids(project) == []
    project.cards.append(pf.Card("A5", "ADA-16", modbus_unit_id=2))
    project.cards.append(pf.Card("B2", "KARIS-8", modbus_unit_id=1, bus="b"))
    assert sorted(pf.duplicate_unit_ids(project)) == [("A", 2, ["A2", "A5"]), ("B", 1, ["B1", "B2"])]


def test_nested_sections_round_trip_and_tolerate_damage(tmp_path):
    project = pf.new_project("Nested")
    project.core = pf.CoreBoardConfig(board="CORE01-D", temperature_offset_c=-1.5, battery_shutdown_s=120,
                                      rgb=[pf.RgbRule(tag="COMM.ALL_OK",
                                                      on_true=pf.RgbEffect(mode="ON", green=255),
                                                      on_false=pf.RgbEffect(mode="BLINK", red=255, period_ms=400))])
    project.cards = [pf.Card("ADA1", "ADA-16", channel_kinds={"DI": 16, "DO": 16}, modbus_unit_id=1,
                             rgb=[pf.RgbRule(on_true=pf.RgbEffect(mode="HEARTBEAT", blue=200))])]
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    loaded = pf.load_project(path)
    assert loaded.core == project.core
    assert loaded.cards[0].rgb == project.cards[0].rgb
    assert isinstance(loaded.core.rgb[0].on_false, pf.RgbEffect)

    # Damage inside a nested record is a warning naming the field, never a crash.
    raw = _read_raw(path)
    raw["core"]["rgb"][0]["on_true"]["red"] = "much"            # wrong type in a nested effect
    raw["core"]["rgb"].append("not an object")                    # a nested record that is not an object
    raw["cards"][0]["rgb"] = {"oops": 1}                          # a list expected
    raw["core"]["fan_on_c"] = "warm"
    result = pf.read_project(_write_raw(tmp_path / "damaged.epw", raw))
    assert result.ok, result.error
    keys = [(w.key, w.params.get("field")) for w in result.warnings]
    assert ("wrong_type_default", "core.rgb[0].on_true.red") in keys
    assert ("record_not_object", "core.rgb[1]") in keys
    assert ("wrong_type_default", "cards[0].rgb") in keys
    assert ("wrong_type_default", "core.fan_on_c") in keys
    assert result.project.core.rgb[0].on_true.red == 0 and len(result.project.core.rgb) == 1
    assert result.project.cards[0].rgb == []
    assert result.project.core.fan_on_c == pf.CoreBoardConfig.fan_on_c


def test_the_connect_section_never_carries_a_secret_and_is_what_the_runtime_accepts(tmp_path):
    from epw_os.connect.manager import ConnectManager

    project = pf.new_project("Connect")
    project.connect = pf.ConnectConfig(enabled=True, devices=[
        pf.ConnectDevice(id="PV1", profile="epw_sim_pv_inverter",
                         connection={"host": "127.0.0.1", "tcp_port": 1503, "unit": 1}),
        pf.ConnectDevice(id="HP", profile="some_rest", name="Pompa", allow_control=True,
                         connection={"url": "https://hp.local", "token": "SECRET-1",
                                     "auth": {"Password": "SECRET-2", "user": "x"}, "api_key": "SECRET-3"}),
    ])
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    assert "SECRET" not in text and "token" not in text.lower() and "password" not in text.lower()
    loaded = pf.load_project(path)
    assert loaded.connect.devices[1].connection == {"url": "https://hp.local", "auth": {"user": "x"}}
    assert loaded.connect.devices[1].allow_control is True and loaded.connect.devices[0].allow_control is False

    section = pf.connect_section(project)          # from the UNSAVED project, secrets still in memory
    assert "SECRET" not in json.dumps(section)
    ConnectManager.check_config(None, section)     # the runtime's own validator: must not raise
    with pytest.raises(ValueError):
        ConnectManager.check_config(None, asdict(project.connect))   # the raw, unstripped shape is refused


def test_the_energy_section_is_what_the_runtimes_normalizer_accepts(tmp_path):
    from epw_os.energy.config import normalize

    project = pf.new_project("Energy")
    project.energy = pf.EnergyConfig(
        enabled=True,
        sources={"grid_power": "Ext.MET.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER"},
        limits={"import_max_w": 11000, "soc_reserve_pct": 30},
        loads=[
            pf.EnergyLoad(id="CWU", name="Grzałka CWU", power_w=2000, surplus=True, output={"target": "ADA1.DO.5"},
                          comfort={"tag": "Meas.CWU", "min": 40, "max": 55}),
            pf.EnergyLoad(id="PC", power_w=2500, output={"device": "PC1", "command": "sg_ready", "on": 3, "off": 2},
                          schedule=[{"from": "22:00", "to": "06:00", "days": [1, 2, 3, 4, 5]}], min_soc=20.0),
        ],
    )
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    loaded = pf.load_project(path)
    assert loaded.energy == project.energy

    section = pf.energy_section(loaded)
    assert section["loads"][1]["comfort"] is None          # {} in the file is the runtime's None
    cfg = normalize(section)                               # the runtime's own validator: must not raise
    assert cfg["enabled"] is True and [l["id"] for l in cfg["loads"]] == ["CWU", "PC"]
    assert cfg["limits"]["import_max_w"] == 11000 and cfg["limits"]["soc_reserve_pct"] == 30
    assert cfg["loads"][0]["comfort"] == {"tag": "Meas.CWU", "min": 40, "max": 55}
    assert normalize(pf.energy_section(pf.new_project("off")))["enabled"] is False
