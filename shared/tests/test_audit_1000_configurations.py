"""EPW independent audit: 1000 deterministic, diverse project configurations.

Generated, executed on the exact GitHub Actions commit; no main changes.
100 scenarios each across 10 configuration families. These are software
configuration tests, NOT physical I/O, EMC or hardware safety certification.
"""
import gzip
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = str(ROOT / "runtime")
if RUNTIME not in sys.path:
    sys.path.insert(0, RUNTIME)

from shared import project_format as pf
from shared.addressing import format_address, is_address, parse_address
from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager
from epw_os.core.project_epw import build_project_view


def write_raw(path, obj):
    with gzip.open(path, "wb") as stream:
        stream.write(json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    return path


def make_project(i):
    family = i // 100
    n = i % 100
    rng = random.Random(20261228 + i)
    project = pf.new_project(f"EPW-FAT-{i:04d}-Żółw-{rng.randrange(100000)}", author="independent-audit")
    project.locations = [pf.Location("LAB", f"Test bench {i}")]
    if family == 0:
        cards = [
            pf.Card(f"ELA_{i}", "ELA01", {"DI": 1 + n % 32}, modbus_unit_id=1 + n, location="LAB"),
            pf.Card(f"ADA_{i}", "ADA01", {"DO": 1 + (n * 7) % 32}, modbus_unit_id=101 + n, location="LAB"),
        ]
        project.cards.extend(cards)
    elif family == 1:
        project.cards.append(pf.Card(
            f"MIX_{i}", "USER_MIXED",
            {"DI": 1 + n % 16, "DO": 1 + n % 12, "AI": 1 + n % 8, "AO": 1 + n % 4},
            modbus_unit_id=1 + n, location="LAB"))
    elif family == 2:
        unit = 1 + n
        project.cards = [
            pf.Card(f"ABUS_{i}", "ADA-16", {"DI": 16, "DO": 16}, modbus_unit_id=unit, bus="A"),
            pf.Card(f"BBUS_{i}", "KARIS-8", {"AI": 8}, modbus_unit_id=unit, bus="B"),
        ]
        project.modbus_bus_b = pf.ModbusBusConfig(port=f"/dev/ttyAUDIT{i}")
    elif family == 3:
        project.cards = [
            pf.Card(f"DUP_A_{i}", "ELA01", {"DI": 2}, modbus_unit_id=1+n),
            pf.Card(f"DUP_B_{i}", "ADA01", {"DO": 2}, modbus_unit_id=1+n),
        ]
    elif family == 4:
        unit = [0, -1, 128, 200, 247][n % 5]
        project.cards = [pf.Card(f"BAD_UNIT_{i}", "ADA-16", {"DO": 16}, modbus_unit_id=unit)]
    elif family == 5:
        project.cards = [
            pf.Card(f"I_{i}", "ELA01", {"DI": 2+n%4}),
            pf.Card(f"O_{i}", "ADA01", {"DO": 2+n%4}),
        ]
        command_style = ["MAINTAINED", "PULSE", "PULSE_TOGGLE"][n%3]
        project.devices = [pf.Device(
            id=f"DEVICE_{i}", behavior="SWITCHED", kind=f"User-defined-{n}",
            feedback=[format_address(f"I_{i}", "DI", 1)],
            command=[format_address(f"O_{i}", "DO", 1)],
            command_style=command_style, pulse_ms=200+n,
            permission_bit=f"M.ALLOW_{i}",
            safe_state={"onStartup":"OFF", "onLinkLoss":"OPEN"})]
    elif family == 6:
        project.cards = [pf.Card(f"SEC_{i}", "ELA01", {"DI": 4, "AI": 2})]
        project.modules = ["intrusion", "analog_inputs"]
        project.zones = [pf.Zone(f"Z_{i}", f"Zone-{n}", exit_delay_seconds=float(n), entry_delay_seconds=float(n+1))]
        analog = (n%2 == 0)
        project.lines = [pf.Line(
            id=f"L_{i}", name=f"Door-{n}", zone_id=f"Z_{i}",
            tag=format_address(f"SEC_{i}", "AI" if analog else "DI", 1),
            line_type=["INSTANT", "DELAYED", "24H", "SUPERVISORY", "PANIC"][n%5],
            input_mode="PARAMETRIZED" if analog else "CONTACT",
            parametrization="DEOL" if analog else None,
            value_windows=pf.default_value_windows("DEOL") if analog else {},
            active_at_night=bool(n%2))]
    elif family == 7:
        effect = pf.RgbEffect(mode="BLINK" if n%2 else "ON", red=n, green=(n*2)%256, blue=255-n,
                              brightness=100+n, period_ms=200+n*10)
        project.cards = [pf.Card(
            f"RGB_{i}", "ADA-16", {"DI": 16, "DO": 16}, modbus_unit_id=1+n,
            link_loss_ms=1000+n*10, di_stretch_ms=n,
            rgb=[pf.RgbRule(on_true=effect)])]
        project.core = pf.CoreBoardConfig(board="CORE01-D", fan_on_c=30.0+n/5,
                                           battery_shutdown_s=120+n, rgb=[pf.RgbRule(on_true=effect)])
    elif family in (8, 9):
        # Raw-data cases constructed separately in the main parametrized test.
        return project
    if family in (0, 1, 5, 6, 7):
        for card in project.cards:
            for kind, count in card.channel_kinds.items():
                for channel in range(1, count+1):
                    project.points.append(pf.Point(
                        address=format_address(card.id, kind, channel),
                        description=f"punkt-{i}-{kind}-{channel}"))
    return project


def raw_invalid(n):
    base = {"format": pf.FORMAT_MARKER, "schema_version": 2, "project": {"name":f"broken-{n}"}}
    choice = n % 10
    if choice == 0:
        return "not-gzip"
    if choice == 1:
        return "not-json"
    if choice == 2:
        return ["this is not a project", n]
    if choice == 3:
        base["format"] = "FOREIGN_FORMAT"
    elif choice == 4:
        base.pop("schema_version")
    elif choice == 5:
        base["schema_version"] = pf.SCHEMA_VERSION+1
    elif choice == 6:
        base.pop("project")
    elif choice == 7:
        base["project"] = "incorrect"
    elif choice == 8:
        base["cards"] = [{"id":f"C_{n}"}]
    else:
        base["intrusion"] = {"lines":[{"id":f"L_{n}","name":"Faulty line"}]}
    return base


def raw_warning(n):
    base = {"format": pf.FORMAT_MARKER, "schema_version": 2, "project":{"name":f"warning-{n}"}}
    choice = n % 10
    card = {"id":"CARD", "model":"ELA01", "channel_kinds":{"DI":2}}
    point = {"address":"CARD.DI.1", "description":"first"}
    device = {"id":"APP", "behavior":"SIGNAL"}
    if choice == 0:
        base["cards"] = [card, card]
    elif choice == 1:
        base["points"] = [point, point]
    elif choice == 2:
        base["devices"] = [device, device]
    elif choice == 3:
        base["points"] = [{**point, "description":n}]
    elif choice == 4:
        base[f"extra_unknown_{n}"] = True
    elif choice == 5:
        base["locations"] = "not-a-list"
    elif choice == 6:
        base["intrusion"] = {"zones":[{"id":"Z","name":"One"}, {"id":"Z","name":"Two"}]}
    elif choice == 7:
        base["revision"] = "not-an-int"
    elif choice == 8:
        base["cards"] = [{**card, "channel_kinds":"not-a-dict"}]
    else:
        base["points"] = "not-a-list"
    return base


@pytest.mark.parametrize("case", range(1000), ids=lambda i:f"CFG-{i:04d}")
def test_1000_diverse_epw_platform_configurations(case, tmp_path):
    family, n = divmod(case, 100)
    path = tmp_path / "projekt.epw"
    if family == 8:
        bad = raw_invalid(n)
        if bad == "not-gzip":
            path.write_bytes(b"THIS IS NOT A GZIP EPW PROJECT " + bytes([n]))
        elif bad == "not-json":
            with gzip.open(path, "wb") as fh:
                fh.write(b"{ malformed JSON ")
        else:
            write_raw(path, bad)
        result = pf.read_project(path)
        assert not result.ok, f"CFG-{case}: malformed project unexpectedly accepted"
        assert result.project is None and result.error is not None
        return
    if family == 9:
        result = pf.read_project(write_raw(path, raw_warning(n)))
        assert result.ok, f"CFG-{case}: warning-only project unexpectedly refused: {result.error}"
        assert result.warnings, f"CFG-{case}: data loss not flagged by a warning"
        return

    project = make_project(case)
    if family == 2:
        assert pf.duplicate_unit_ids(project) == [], "same unit on different buses must be valid"
        assert pf.required_schema_version(project) == 3
    if family == 3:
        issues = pf.duplicate_unit_ids(project)
        assert len(issues) == 1 and issues[0][0] == "A", f"same-bus duplicate invisible: {issues}"
    if family == 4:
        bad_units = pf.module_unit_id_issues(project)
        assert len(bad_units) == 1, f"out-of-range hardware address invisible: {bad_units}"

    pf.save_project(project, path)
    result = pf.read_project(path)
    assert result.ok, f"CFG-{case}: cannot reload project saved by Studio: {result.error}"
    assert not result.warnings, f"CFG-{case}: saved file has warnings: {result.warnings}"
    restored = result.project
    assert restored.metadata.name == project.metadata.name
    assert restored.cards == project.cards
    assert restored.points == project.points
    assert restored.devices == project.devices
    assert restored.zones == project.zones
    assert restored.lines == project.lines
    assert restored.core == project.core
    assert restored.revision == project.revision == 1

    view = build_project_view(restored)
    assert len(view["point_registry"]) == len(project.points)
    assert len(view["apparatuses"]) == len(project.devices)
    assert len(view["intrusion_zones"]) == len(project.zones)
    if family in (0, 1, 2, 5, 6, 7):
        manager = TagManager(EventBus())
        manager.configure(view["devices"])
        actual = {t.name for t in manager.list_tags() if is_address(t.name)}
        expected = set()
        for card in project.cards:
            for kind, count in card.channel_kinds.items():
                if kind in ("DI","DO","AO"):
                    expected.update(format_address(card.id, kind, k) for k in range(1, count+1))
        assert actual == expected, f"CFG-{case}: real Runtime tags disagree with Studio project: missing={expected-actual}, extra={actual-expected}"
        for address in expected:
            assert parse_address(address)[0] in {c.id for c in project.cards}
    if family == 5:
        app = view["apparatuses"][0]
        assert app["permission_bit"] == f"M.ALLOW_{case}"
        assert app["command"] == [f"O_{case}.DO.1"]
    if family == 6:
        assert view["intrusion_lines"][0]["zone_id"] == f"Z_{case}"
    if family == 7:
        assert pf.required_schema_version(project) == 3
