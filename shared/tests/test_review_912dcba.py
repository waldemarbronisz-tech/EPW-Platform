"""Review of 912dcba (owner, 2026-12), the shared/ points - each test was
written before its fix and failed then:

  10  an RGB rule whose tag is unknown or of bad quality lights NOTHING;
  11  Card.link_loss_ms > 0 never becomes register 0 (= protection off);
  12  a file written as schema 2 carries none of the new fields - the
      reader of commit 0315230 (kept verbatim as a fixture) gives 0
      warnings on it;
  13  strip_secrets() scrubs logins and tokens out of URLs too;
  15  ADA-16 / KARIS-8 unit ids are 1..127;
  17  KARIS-8 reports board revision A (1).
"""
import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import module_catalog as mc  # noqa: E402
from shared import project_format as pf  # noqa: E402

_FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _old_reader():
    """shared/project_format.py exactly as commit 0315230 had it - the
    program a customer may still be running."""
    spec = importlib.util.spec_from_file_location("project_format_0315230", _FIXTURES / "project_format_0315230.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_p10_an_rgb_rule_with_an_unknown_tag_value_is_off_not_on_false():
    rule = pf.RgbRule(tag="ALARM.NONE", on_true=pf.RgbEffect(mode="ON", green=255),
                      on_false=pf.RgbEffect(mode="ON", red=255))
    assert mc.rgb_effect_for(rule, True) is rule.on_true
    assert mc.rgb_effect_for(rule, False) is rule.on_false
    unknown = mc.rgb_effect_for(rule, None)
    assert unknown is not rule.on_false and mc.rgb_words(unknown)[0] == mc.RGB_MODE_CODES["OFF"]
    assert mc.rgb_words(unknown) == [0, 0, 0, 0]
    # A constant rule (no tag) is unaffected.
    constant = pf.RgbRule(on_true=pf.RgbEffect(mode="ON", blue=255))
    assert mc.rgb_effect_for(constant, None) is constant.on_true


def test_p11_a_short_link_loss_time_rounds_up_to_one_register_step_never_to_off():
    for ms in (1, 20, 40, 49, 50, 99):
        assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=ms)) == 1, ms
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=0)) == 0
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=150)) == 2
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=5000)) == 50


def test_p12_a_schema_2_file_carries_no_new_fields_and_the_old_reader_gives_no_warnings(tmp_path):
    project = pf.new_project("Stary sterownik", author="t")
    project.cards = [pf.Card("ELA1", "ELA01", channel_kinds={"DI": 8, "AI": 2}, modbus_unit_id=1, location="KOT"),
                     pf.Card("ADA1", "ADA", channel_kinds={"DO": 16, "AO": 8}, modbus_unit_id=2)]
    project.points = [pf.Point(address="ELA1.DI.1", description="Pompa", warning_threshold=10),
                      pf.Point(address="ELA1.AI.1", signal_type="4-20mA", raw_min=4.0, raw_max=20.0, eng_min=0.0,
                               eng_max=100.0, unit="C", decimals=1),
                      pf.Point(address="ADA1.DO.1", permission_bit="M.X")]
    project.devices = [pf.Device(id="K1", behavior="SWITCHED", feedback=["ELA1.DI.1"], command=["ADA1.DO.1"],
                                 safe_state={"onLinkLoss": "OPEN"})]
    project.modbus_bus = pf.ModbusBusConfig(port="COM3")
    assert pf.required_schema_version(project) == 2
    path = tmp_path / "projekt.epw"
    pf.save_project(project, path)
    with gzip.open(path, "rb") as f:
        raw = json.loads(f.read().decode("utf-8"))
    assert raw["schema_version"] == 2
    for card in raw["cards"]:
        assert not {"bus", "link_loss_ms", "di_stretch_ms", "rgb"} & set(card), card
    for point in raw["points"]:
        assert not {"on_link_loss", "filter_ms"} & set(point), point

    old = _old_reader()
    assert old.SCHEMA_VERSION == 2
    result = old.read_project(path)
    assert result.ok, result.error
    assert result.warnings == [], [str(w) for w in result.warnings]
    assert [c.id for c in result.project.cards] == ["ELA1", "ADA1"]
    assert result.project.points[1].signal_type == "4-20mA"

    # The same project read back by the NEW reader is the same project.
    again = pf.load_project(path)
    assert [c.bus for c in again.cards] == ["A", "A"] and again.cards[0].link_loss_ms == 5000

    # And a project that DOES use the new fields is written as 3, fields included.
    project.cards[0].link_loss_ms = 2000
    pf.save_project(project, path)
    with gzip.open(path, "rb") as f:
        raw = json.loads(f.read().decode("utf-8"))
    assert raw["schema_version"] == 3 and raw["cards"][0]["link_loss_ms"] == 2000 and raw["cards"][0]["bus"] == "A"
    assert old.read_project(path).ok is False                       # the old program stops, as it must


def test_p13_strip_secrets_scrubs_logins_and_tokens_out_of_urls():
    value = {
        "url": "https://user:s3cret@inverter.local:8443/api?token=abc123&page=2",
        "mqtt": "mqtt://admin:pass@broker/",
        "plain": "http://inverter.local/api?page=2",
        "nested": [{"endpoint": "https://a:b@h/x?api_key=K&q=1"}],
        "note": "not a url: user:pass@host",
    }
    clean = pf.strip_secrets(value)
    assert clean["url"] == "https://inverter.local:8443/api?page=2"
    assert clean["mqtt"] == "mqtt://broker/"
    assert clean["plain"] == value["plain"]
    assert clean["nested"][0]["endpoint"] == "https://h/x?q=1"
    assert clean["note"] == value["note"]
    text = json.dumps(clean)
    for secret in ("s3cret", "abc123", "admin:pass@", "a:b@", "api_key=K"):
        assert secret not in text

    project = pf.new_project("c")
    project.connect = pf.ConnectConfig(enabled=True, devices=[
        pf.ConnectDevice(id="HP", profile="rest", connection={"url": "https://u:p@hp.local/api?token=T"})])
    assert "u:p@" not in json.dumps(pf.connect_section(project)) and "token=T" not in json.dumps(pf.connect_section(project))


def test_p15_module_unit_ids_are_limited_to_1_to_127():
    assert mc.MAX_UNIT_ID == 127
    assert mc.valid_unit_id(1) and mc.valid_unit_id(127)
    assert not mc.valid_unit_id(0) and not mc.valid_unit_id(128) and not mc.valid_unit_id(247)
    project = pf.new_project("ids")
    project.cards = [pf.Card("A1", "ADA-16", modbus_unit_id=127), pf.Card("K1", "KARIS-8", modbus_unit_id=128, bus="B"),
                     pf.Card("E1", "ELA01", modbus_unit_id=200)]          # an old card may use the full range
    assert pf.module_unit_id_issues(project) == [("K1", 128)]


def test_p17_karis8_reports_board_revision_a():
    spec = mc.module_spec("KARIS-8")
    assert spec.board_revision == 1
    assert mc.decode_ident(mc.encode_ident(spec))["board_revision_letter"] == "A"
