"""shared/module_catalog.py - the ONE description of the ADA-16 and
KARIS-8 modules: catalogue entries, the register map's checksum, and the
settings DERIVED from a project (never typed in a second time).

The register map is a proposal for firmware that does not exist yet;
these tests pin the contract so Studio, the controller and the simulator
cannot drift from each other, not because a board confirmed anything.
"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import module_catalog as mc  # noqa: E402
from shared import project_format as pf  # noqa: E402


# --- catalogue -----------------------------------------------------------------

def test_the_catalogue_knows_exactly_the_new_modules_and_not_the_old_ada():
    """Etap B, "pięć płytek": the expected set grew from two to three -
    ADA Secure (SEC01 rev. A) joined as type 3, a decision taken with the
    schematics and the routed board in hand. The half of this test that
    matters most is unchanged: "ADA" and EPM are still NOT in the
    catalogue, so an old project keeps meaning what it meant."""
    assert set(mc.MODELS) == {"ADA-16", "KARIS-8", "ADA-SEC"}
    assert mc.module_spec("ADA-16").channel_kinds == {"DI": 16, "DO": 16}
    assert mc.module_spec("KARIS-8").channel_kinds == {"AI": 8}
    assert mc.module_spec("ADA-SEC").channel_kinds == {"DI": 24}
    assert mc.module_spec(" karis-8 ").type_code == mc.TYPE_KARIS8      # case/space tolerant
    # "ADA" is the OLD 16 DO + 8 AO card of existing projects - a different thing.
    for legacy in ("ADA", "ADA01", "ELA01", "EPM", "", None):
        assert mc.module_spec(legacy) is None and not mc.is_catalog_model(legacy)
    assert mc.SPEC_BY_TYPE[1].model == "ADA-16" and mc.SPEC_BY_TYPE[2].model == "KARIS-8"
    assert mc.SPEC_BY_TYPE[3].model == "ADA-SEC"
    assert mc.board_revision_letter(7) == "G" and mc.board_revision_letter(None) == "?"


def test_the_new_blocks_stay_clear_of_the_existing_register_maps():
    """The old maps (PROT 100-131, commands 200-202, DIAG 500-504, 600)
    are not touched - every new block lives elsewhere."""
    taken = set(range(0, 132)) | {200, 201, 202} | set(range(500, 505)) | {600}
    new_blocks = [mc.IDENT_BLOCK, mc.IMAGE_BLOCK_KARIS8, mc.VOLTAGES_BLOCK, mc.SETTINGS_BLOCK_ADA16,
                  *mc.SETTINGS_BLOCKS_KARIS8, (mc.AI_VALUE_BASE, 8), (mc.AI_STATUS_BASE, 8),
                  (mc.RGB_BASE, mc.RGB_STRIDE * mc.RGB_COUNT), (mc.COMMIT_REGISTER, 1),
                  mc.IMAGE_BLOCK_SEC, *mc.SETTINGS_BLOCKS_SEC,
                  (mc.RGB_SEC_LINE_BASE, mc.RGB_STRIDE * mc.SEC_LINE_COUNT)]
    for start, count in new_blocks:
        assert not (set(range(start, start + count)) & taken), (start, count)
    assert mc.IMAGE_BLOCK_ADA16 == (1000, 8) and mc.IMAGE_BLOCK_KARIS8 == (1000, 24)
    assert mc.rgb_registers(1) == 710 and mc.rgb_registers(4) == 725
    with pytest.raises(ValueError):
        mc.rgb_registers(5)


# --- checksum ------------------------------------------------------------------

def test_crc16_is_the_modbus_crc_high_byte_first():
    assert mc.crc16_modbus(b"123456789") == 0x4B37          # the standard CRC-16/MODBUS check value
    # Register order (by ADDRESS), each word high byte first - the dict's
    # insertion order must not matter.
    a = {300: 1, 301: 50, 302: 0x1234}
    b = {302: 0x1234, 300: 1, 301: 50}
    assert mc.settings_crc(a) == mc.settings_crc(b) == mc.crc16_modbus(bytes([0, 1, 0, 50, 0x12, 0x34]))
    assert mc.settings_crc({300: 1, 301: 51}) != mc.settings_crc({300: 1, 301: 50})


# --- settings derived from the project -------------------------------------------

def _ada_project():
    project = pf.new_project("Derived")
    card = pf.Card("ADA1", "ADA-16", channel_kinds=dict(mc.module_spec("ADA-16").channel_kinds),
                   modbus_unit_id=3, link_loss_ms=2500, di_stretch_ms=30)
    project.cards.append(card)
    project.points = [pf.Point(address=f"ADA1.DO.{n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"ADA1.DI.{n}") for n in range(1, 17)]
    project.devices = [
        # MAINTAINED, one coil, closes on link loss -> DO.1 ON
        pf.Device(id="K1", behavior="SWITCHED", command=["ADA1.DO.1"], safe_state={"onLinkLoss": "CLOSE"}),
        # MAINTAINED, two coils (close = DO.2, open = DO.3), opens on link loss -> DO.2 OFF, DO.3 ON
        pf.Device(id="Q1", behavior="SWITCHED", command=["ADA1.DO.2", "ADA1.DO.3"],
                  safe_state={"onLinkLoss": "OPEN"}),
        # MAINTAINED, NO_CHANGE -> HOLD
        pf.Device(id="K2", behavior="SWITCHED", command=["ADA1.DO.4"], safe_state={"onLinkLoss": "NO_CHANGE"}),
        # PULSE 300 ms, two coils -> pulses, and ALWAYS OFF on link loss whatever safeState says
        pf.Device(id="Q2", behavior="SWITCHED", command=["ADA1.DO.5", "ADA1.DO.6"], command_style="PULSE",
                  pulse_ms=300, safe_state={"onLinkLoss": "CLOSE"}),
        # PULSE_TOGGLE 150 ms, one coil
        pf.Device(id="L1", behavior="SWITCHED", command=["ADA1.DO.7"], command_style="PULSE_TOGGLE",
                  pulse_ms=150, feedback=["ADA1.DI.7"]),
        # no safeState at all -> NO_CHANGE -> HOLD
        pf.Device(id="K3", behavior="SWITCHED", command=["ADA1.DO.8"]),
    ]
    # outputs without an apparatus: the point's own field
    project.points[8].on_link_loss = "ON"        # DO.9
    project.points[9].on_link_loss = "HOLD"      # DO.10
    project.points[10].on_link_loss = "off"      # DO.11 - case-insensitive
    # DO.12-16: nothing set -> OFF
    return project, card


def test_ada16_settings_come_from_the_apparatuses_and_the_points():
    project, card = _ada_project()
    words = mc.settings_words(project, card)
    assert sorted(words) == list(range(300, 336))                     # the whole block, nothing missing
    assert words[300] == mc.SETTINGS_LAYOUT_VERSION
    assert words[301] == 25                                          # 2500 ms -> x 100 ms
    assert words[302] == 30
    assert words[303] == 0
    pulse = {n: words[mc.SETTINGS_DO_PULSE_BASE + n - 1] for n in range(1, 17)}
    loss = {n: words[mc.SETTINGS_DO_LINK_LOSS_BASE + n - 1] for n in range(1, 17)}
    OFF, HOLD, ON = mc.LINK_LOSS_OFF, mc.LINK_LOSS_HOLD, mc.LINK_LOSS_ON
    assert (pulse[1], loss[1]) == (0, ON)
    assert (pulse[2], loss[2]) == (0, OFF) and (pulse[3], loss[3]) == (0, ON)
    assert (pulse[4], loss[4]) == (0, HOLD)
    assert (pulse[5], loss[5]) == (300, OFF) and (pulse[6], loss[6]) == (300, OFF)
    assert (pulse[7], loss[7]) == (150, OFF)
    assert (pulse[8], loss[8]) == (0, HOLD)
    assert loss[9] == ON and loss[10] == HOLD and loss[11] == OFF
    assert all(loss[n] == OFF and pulse[n] == 0 for n in range(12, 17))
    crc = mc.settings_crc(words)
    assert 0 <= crc <= 0xFFFF
    # Deterministic: the same project gives the same number every time.
    assert mc.settings_crc(mc.settings_words(*_ada_project())) == crc
    # And a changed pulse time changes it - what the module's register 1001 is compared against.
    project.devices[3].pulse_ms = 400
    assert mc.settings_crc(mc.settings_words(project, card)) != crc


def test_a_pulsed_output_is_never_held_after_link_loss():
    project = pf.new_project("Pulse")
    point = pf.Point(address="A.DO.1", on_link_loss="ON")
    project.points = [point]
    project.devices = [pf.Device(id="Q", behavior="SWITCHED", command=["A.DO.1"], command_style="PULSE",
                                 pulse_ms=200, safe_state={"onLinkLoss": "CLOSE"})]
    assert mc.do_output_settings(project, point) == (200, mc.LINK_LOSS_OFF)


def test_karis8_settings_come_from_the_points_signal_types():
    project = pf.new_project("Karis")
    card = pf.Card("K1", "KARIS-8", channel_kinds={"AI": 8}, modbus_unit_id=5, link_loss_ms=0)
    project.cards.append(card)
    project.points = [pf.Point(address=f"K1.AI.{n}") for n in range(1, 9)]
    project.points[0].signal_type = "4-20mA"
    project.points[1].signal_type = "0-10V"
    project.points[1].filter_ms = 250
    project.points[2].signal_type = "Wartość gotowa (bez przeliczania)"   # not measurable by the module
    project.points[3].signal_type = "0-3.3V ADC (raw)"
    # AI.5-8: no signal type at all
    words = mc.settings_words(project, card)
    assert sorted(words) == [300, 301, 302, 303, *range(820, 828), *range(830, 838)]
    assert words[300] == 1 and words[301] == 0 and words[302] == 0
    assert [words[820 + i] for i in range(8)] == [2, 1, 0, 0, 0, 0, 0, 0]
    assert [words[830 + i] for i in range(8)] == [0, 250, 0, 0, 0, 0, 0, 0]
    blocks = mc.settings_blocks_to_write(words, mc.module_spec("KARIS-8"))
    assert [(start, len(values)) for start, values in blocks] == [(300, 4), (820, 8), (830, 8)]
    assert blocks[1][1] == [2, 1, 0, 0, 0, 0, 0, 0]


def test_link_loss_register_rounds_to_100_ms_and_an_unknown_model_has_no_settings():
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=0)) == 0
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=5000)) == 50
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=149)) == 1
    assert mc.link_loss_register(pf.Card("x", "ADA-16", link_loss_ms=10 ** 9)) == 0xFFFF
    project = pf.new_project("Old")
    assert mc.settings_words(project, pf.Card("ELA1", "ELA01", channel_kinds={"DI": 32})) == {}
    assert mc.settings_words(project, pf.Card("ADA1", "ADA", channel_kinds={"DO": 16, "AO": 8})) == {}


# --- RGB and units -------------------------------------------------------------------

def test_rgb_words_pack_the_modules_registers_and_follow_the_tag():
    effect = pf.RgbEffect(mode="BLINK", red=255, green=16, blue=1, brightness=128, period_ms=500)
    assert mc.rgb_words(effect) == [2, (255 << 8) | 16, (1 << 8) | 128, 500]
    assert mc.rgb_words(pf.RgbEffect(mode="nonsense", red=999, brightness=-5, period_ms=10 ** 9)) == [0, 255 << 8, 0, 0xFFFF]
    constant = pf.RgbRule(on_true=pf.RgbEffect(mode="ON", green=255), on_false=pf.RgbEffect(mode="ON", red=255))
    assert mc.rgb_effect_for(constant, None) is constant.on_true          # no tag: always on_true
    rule = pf.RgbRule(tag="COMM.ALL_OK", on_true=constant.on_true, on_false=constant.on_false)
    assert mc.rgb_effect_for(rule, True) is rule.on_true
    assert mc.rgb_effect_for(rule, False) is rule.on_false
    # An unread/unknown tag lights NOTHING (review of 912dcba, point 10) -
    # "no alarm = green" must not show green when nobody knows the state.
    assert mc.rgb_words(mc.rgb_effect_for(rule, None)) == [0, 0, 0, 0]


def test_ai_values_convert_to_the_units_the_projects_scaling_expects():
    assert mc.ai_engineering_raw(12000, mc.AI_MODE_4_20MA) == pytest.approx(12.0)   # 12000 uA -> 12 mA
    assert mc.ai_engineering_raw(7500, mc.AI_MODE_0_10V) == pytest.approx(7.5)      # 7500 mV -> 7.5 V
    assert mc.ai_engineering_raw(123, mc.AI_MODE_OFF) is None
    assert mc.AI_STATUS_VALUE_USABLE == (0, 4)
    assert mc.AI_STATUS_NAMES[1] == "OPEN_LOOP" and mc.AI_STATUS_NAMES[5] == "CONVERTER_FAULT"
