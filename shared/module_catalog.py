"""The EPW I/O modules of the CORE01 generation - ADA-16 and KARIS-8 -
as ONE description shared by Studio, the controller and the simulator:
what a model is, which channels it has, where its registers are, how
its settings are laid out, how their checksum is computed and how every
setting is DERIVED from the project (never typed in a second time).

The register map is a PROPOSAL and the contract the firmware will be
written against (shared/docs/MODULE_REGISTER_MAP.md is the prose form of
this file; the two must agree). No board and no firmware exist yet -
nothing here has been checked against hardware, only against the
simulator (runtime/tools/).

Naming: the model string in Card.model is the key. "ADA" (no suffix) is
the OLD 16 DO + 8 AO card found in existing projects and is NOT in this
catalogue - the new 16 DI + 16 DO module is "ADA-16", so an old project
keeps meaning what it always meant. ADA Secure and EPM have no register
schema yet and are deliberately absent.

Addresses are Modbus register addresses as in the PDU (0-based). The
existing maps (0-131 PROT, 200-202, 500-504, 600 - device_blocks.py) are
not touched; everything new lives at 300+, 700+, 800+, 900+ and 1000+.

Standard library only; importable from Studio, runtime and the tools
alike (shared/addressing.py's own reasoning).
"""
from dataclasses import dataclass, field
from typing import Dict, Optional

# --- module identity -----------------------------------------------------------------------
MODEL_ADA16 = "ADA-16"
MODEL_KARIS8 = "KARIS-8"

TYPE_ADA16 = 1
TYPE_KARIS8 = 2

IDENT_MARKER_VALUE = 0x4550   # "EP"
MAP_VERSION = 1

# IDENT block, FC4, 900-911
IDENT_BASE = 900
IDENT_MARKER = 900
IDENT_MAP_VERSION = 901
IDENT_TYPE = 902
IDENT_BOARD_REVISION = 903    # 1 = A ... 7 = G
IDENT_FIRMWARE = 904          # major << 8 | minor
IDENT_DI_COUNT = 905
IDENT_DO_COUNT = 906
IDENT_AI_COUNT = 907
IDENT_AO_COUNT = 908
IDENT_SERIAL = 909            # 909-911: 48-bit serial number, most significant word first
IDENT_BLOCK = (IDENT_BASE, 12)

# IMAGE block, FC4, 1000+ - the one read per poll cycle
IMAGE_BASE = 1000
IMAGE_STATUS = 1000
IMAGE_SETTINGS_CRC = 1001
IMAGE_UPTIME = 1002           # seconds since power-up, wraps at 65535
IMAGE_DI = 1003               # DI 1-16, bit 0 = DI 1
IMAGE_DO_MEASURED = 1004      # the output stage as measured
IMAGE_DO_COMMANDED = 1005     # the output stage as commanded
IMAGE_DO_FAULTS = 1006        # bit n: output n+1 in fault (short/open/over-temperature)
IMAGE_RESERVED = 1007
IMAGE_AI_BASE = 1008          # AI 1-8 in mV (0-10 V mode) or uA (4-20 mA mode)
IMAGE_AI_STATUS_BASE = 1016   # AI 1-8 status (AI_STATUS_* below)
IMAGE_BLOCK_ADA16 = (IMAGE_BASE, 8)      # 1000-1007
IMAGE_BLOCK_KARIS8 = (IMAGE_BASE, 24)    # 1000-1023

# bits of the IMAGE_STATUS word
STATUS_READY = 1 << 0
STATUS_SETTINGS_ACCEPTED = 1 << 1
STATUS_WATCHDOG_OK = 1 << 2
STATUS_LINK_LOSS_STATE = 1 << 3    # the module is holding its link-loss output state
STATUS_COM_A_REVERSED = 1 << 4     # output group A: COM polarity reversed
STATUS_COM_B_REVERSED = 1 << 5
STATUS_SUPPLY_OUT_OF_RANGE = 1 << 6
STATUS_IO_FAULT = 1 << 7

# VOLTAGES block, FC4, 700-704
VOLTAGES_BASE = 700
VOLTAGE_24V = 700             # mV
VOLTAGE_5V = 701              # mV
VOLTAGE_3V3 = 702             # mV
VOLTAGE_FAULTS = 703          # bits: 0 = 24 V, 1 = 5 V, 2 = 3.3 V, 3 = COM A, 4 = COM B
VOLTAGE_24V_SENSORS = 704     # mV, the sensor supply (KARIS-8)
VOLTAGES_BLOCK = (VOLTAGES_BASE, 5)
VOLTAGE_FAULT_24V, VOLTAGE_FAULT_5V, VOLTAGE_FAULT_3V3 = 1 << 0, 1 << 1, 1 << 2
VOLTAGE_FAULT_COM_A, VOLTAGE_FAULT_COM_B = 1 << 3, 1 << 4

# RGB LEDs 1-4, FC3/FC16 (state word FC4 only), 710 + 5 * (n - 1)
RGB_BASE = 710
RGB_STRIDE = 5
RGB_COUNT = 4
RGB_MODE_OFFSET = 0           # RGB_MODE_* below
RGB_RG_OFFSET = 1             # R << 8 | G
RGB_BB_OFFSET = 2             # B << 8 | brightness
RGB_PERIOD_OFFSET = 3         # ms
RGB_STATE_OFFSET = 4          # read-only
RGB_MODES = ("OFF", "ON", "BLINK", "PULSE", "PATTERN", "HEARTBEAT")   # index = register value
RGB_MODE_CODES = {name: code for code, name in enumerate(RGB_MODES)}

# SETTINGS, FC3/FC16, 300+
SETTINGS_BASE = 300
SETTINGS_VERSION = 300        # = SETTINGS_LAYOUT_VERSION
SETTINGS_LINK_LOSS = 301      # x 100 ms, 0 = link-loss handling off
SETTINGS_DI_STRETCH = 302     # ms, short DI pulses stretched to at least this (ADA-16)
SETTINGS_RESERVED_303 = 303
SETTINGS_DO_PULSE_BASE = 304  # 304-319: pulse time per output in ms, 0 = a level
SETTINGS_DO_LINK_LOSS_BASE = 320   # 320-335: LINK_LOSS_* below
SETTINGS_BLOCK_ADA16 = (SETTINGS_BASE, 36)       # 300-335
SETTINGS_AI_MODE_BASE = 820   # 820-827: AI_MODE_* below (KARIS-8)
SETTINGS_AI_FILTER_BASE = 830  # 830-837: filter time constant in ms (KARIS-8)
SETTINGS_BLOCKS_KARIS8 = ((SETTINGS_BASE, 4), (SETTINGS_AI_MODE_BASE, 8), (SETTINGS_AI_FILTER_BASE, 8))
SETTINGS_LAYOUT_VERSION = 1

COMMIT_REGISTER = 399         # FC6: write COMMIT_MAGIC -> module validates, stores, reports CRC in 1001
COMMIT_MAGIC = 0xA55A

LINK_LOSS_OFF, LINK_LOSS_HOLD, LINK_LOSS_ON = 0, 1, 2
LINK_LOSS_NAMES = {"OFF": LINK_LOSS_OFF, "HOLD": LINK_LOSS_HOLD, "ON": LINK_LOSS_ON}

AI_MODE_OFF, AI_MODE_0_10V, AI_MODE_4_20MA = 0, 1, 2
# The point's signal type (runtime/epw_os/core/analog_scaling.py's own
# strings) -> the module's AI mode. Anything else, or no type, is OFF.
AI_MODE_BY_SIGNAL_TYPE = {"0-10V": AI_MODE_0_10V, "4-20mA": AI_MODE_4_20MA}
# What the module reports in IMAGE_AI_BASE / AI_VALUE_BASE, per mode, and
# what the project's scaling expects (analog_scaling.DEFAULT_RAW_RANGE is
# in V and mA): divide by this to get the scaling's raw unit.
AI_RAW_DIVISOR = {AI_MODE_0_10V: 1000.0, AI_MODE_4_20MA: 1000.0}   # mV -> V, uA -> mA

# KARIS-8 single reads, FC4 - the same values as in the image
AI_VALUE_BASE = 800           # 800-807
AI_STATUS_BASE = 810          # 810-817

AI_STATUS_OK = 0
AI_STATUS_OPEN_LOOP = 1       # below 3.6 mA (4-20 mA mode only - 0 V is indistinguishable from a cut wire)
AI_STATUS_OVER_RANGE = 2
AI_STATUS_OVERLOAD = 3
AI_STATUS_UNCALIBRATED = 4    # a value, with a warning
AI_STATUS_CONVERTER_FAULT = 5
AI_STATUS_NAMES = {0: "OK", 1: "OPEN_LOOP", 2: "OVER_RANGE", 3: "OVERLOAD", 4: "UNCALIBRATED", 5: "CONVERTER_FAULT"}
# Statuses under which the value is usable at all (4 = usable, flagged).
AI_STATUS_VALUE_USABLE = (AI_STATUS_OK, AI_STATUS_UNCALIBRATED)

# What the firmware applies before the controller ever sends settings
# (the factory state) - chosen so a module under an OLD controller that
# knows nothing of this map still fails safe: link-loss handling ON,
# every output a level that drops on link loss.
FACTORY_LINK_LOSS_MS = 5000
FACTORY_DO_LINK_LOSS = LINK_LOSS_OFF


@dataclass(frozen=True)
class ModuleSpec:
    """One catalogue entry. `channel_kinds` is exactly what Card.channel_kinds
    gets when the model is picked; `image_block`/`settings_blocks` are
    (start, count) register ranges."""

    model: str
    type_code: int
    channel_kinds: Dict[str, int]
    image_block: tuple
    settings_blocks: tuple
    board_revision: Optional[int] = None    # None = not decided yet
    ai_count: int = 0
    do_count: int = 0
    di_count: int = 0
    rgb_count: int = RGB_COUNT
    has_sensor_supply: bool = False


CATALOG = {
    MODEL_ADA16: ModuleSpec(
        model=MODEL_ADA16, type_code=TYPE_ADA16, channel_kinds={"DI": 16, "DO": 16},
        image_block=IMAGE_BLOCK_ADA16, settings_blocks=(SETTINGS_BLOCK_ADA16,),
        board_revision=7, di_count=16, do_count=16,
    ),
    MODEL_KARIS8: ModuleSpec(
        model=MODEL_KARIS8, type_code=TYPE_KARIS8, channel_kinds={"AI": 8},
        image_block=IMAGE_BLOCK_KARIS8, settings_blocks=SETTINGS_BLOCKS_KARIS8,
        board_revision=1, ai_count=8, has_sensor_supply=True,          # rev. A (owner, 2026-12)
    ),
}
MODELS = tuple(CATALOG)
SPEC_BY_TYPE = {spec.type_code: spec for spec in CATALOG.values()}

# The modules of this generation answer unit ids 1..127 only (owner,
# 2026-12) - also the range a discovery sweeps. First-generation cards
# keep the full Modbus range.
MIN_UNIT_ID, MAX_UNIT_ID = 1, 127


def valid_unit_id(unit) -> bool:
    return isinstance(unit, int) and not isinstance(unit, bool) and MIN_UNIT_ID <= unit <= MAX_UNIT_ID


def normalize_model(model) -> str:
    return str(model or "").strip().upper()


def module_spec(model) -> Optional[ModuleSpec]:
    """The catalogue entry for a Card.model, or None for anything else
    (an ELA01/ADA01/EPM card, an unknown string, "ADA")."""
    return CATALOG.get(normalize_model(model))


def is_catalog_model(model) -> bool:
    return module_spec(model) is not None


def board_revision_letter(code) -> str:
    """1 -> "A" ... 26 -> "Z"; anything else -> "?"."""
    return chr(ord("A") + code - 1) if isinstance(code, int) and 1 <= code <= 26 else "?"


def _attr(obj, name, default=None):
    """getattr for a dataclass, [] for its asdict() form - the driver gets
    the project's rules as plain dicts through the flat project view."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


# --- IDENT ------------------------------------------------------------------------------------

def encode_ident(spec: ModuleSpec, firmware=(1, 0), serial: int = 1, board_revision=None) -> list:
    """The twelve IDENT registers a module of `spec` answers with - what
    the emulators publish and what decode_ident() reads back."""
    revision = spec.board_revision if board_revision is None else board_revision
    serial = int(serial) & 0xFFFFFFFFFFFF
    return [IDENT_MARKER_VALUE, MAP_VERSION, spec.type_code, int(revision or 0),
            ((int(firmware[0]) & 0xFF) << 8) | (int(firmware[1]) & 0xFF),
            spec.di_count, spec.do_count, spec.ai_count, 0,
            (serial >> 32) & 0xFFFF, (serial >> 16) & 0xFFFF, serial & 0xFFFF]


def decode_ident(words) -> Optional[dict]:
    """The IDENT block as a dict, or None when `words` do not start with
    the 0x4550 marker (something answered at that address, but not one
    of these modules). `model` is None for a type code the catalogue
    does not know."""
    words = list(words or [])
    if len(words) < IDENT_BLOCK[1] or words[0] != IDENT_MARKER_VALUE:
        return None
    spec = SPEC_BY_TYPE.get(words[2])
    return {
        "map_version": words[1],
        "type": words[2],
        "model": spec.model if spec is not None else None,
        "board_revision": words[3],
        "board_revision_letter": board_revision_letter(words[3]),
        "firmware": f"{words[4] >> 8}.{words[4] & 0xFF}",
        "channels": {"DI": words[5], "DO": words[6], "AI": words[7], "AO": words[8]},
        "serial": (words[9] << 32) | (words[10] << 16) | words[11],
    }


# --- checksum -------------------------------------------------------------------------------

def crc16_modbus(data: bytes) -> int:
    """CRC-16 as in the Modbus RTU frame (polynomial 0xA001 reflected, init
    0xFFFF, no final XOR). The same algorithm shared/logic/protection_
    stages.py uses for the PROT settings - repeated here rather than
    imported so this module stays free of the protection catalogue."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def settings_crc(words) -> int:
    """CRC-16 of the settings as the module computes it: every settings
    register in map order (ascending address), each as two bytes, high
    byte first. `words` is {address: value} - the order of the dict is
    irrelevant, the ADDRESS order is what counts."""
    data = bytearray()
    for address in sorted(words):
        value = int(words[address]) & 0xFFFF
        data.append(value >> 8)
        data.append(value & 0xFF)
    return crc16_modbus(bytes(data))


# --- settings derived from the project -------------------------------------------------------
#
# The project already says everything the module needs: an apparatus has a
# command style and a pulse time, a safe state on link loss; an analog point
# has a signal type. The functions below read those - a module setting is
# never typed in a second time. Where the project genuinely has nothing to
# derive from (an output no apparatus drives), the Point carries the one
# extra field (on_link_loss), and the Card the two per-module times
# (link_loss_ms, di_stretch_ms) - see shared/project_format.py.

PULSED_STYLES = ("PULSE", "PULSE_TOGGLE")
_ON_LINK_LOSS_DEFAULT = "NO_CHANGE"


def _device_owning(project, address):
    """(device, index in its command list) for the apparatus whose
    `command` names `address`, else (None, None)."""
    for device in getattr(project, "devices", ()):
        commands = list(getattr(device, "command", ()) or ())
        if address in commands:
            return device, commands.index(address)
    return None, None


def do_output_settings(project, point) -> tuple:
    """(pulse_ms, link_loss_code) for a DO point.

    An output under a PULSE / PULSE_TOGGLE apparatus is a pulse of the
    apparatus's pulse_ms, and is ALWAYS off after link loss - a pulse
    output left energized is a stuck coil, there is no "hold" for it.
    An output under a MAINTAINED apparatus is a level; its link-loss
    state follows the apparatus's safeState.onLinkLoss, read for the
    direction this output drives: command[0] is the CLOSE output,
    command[1] the OPEN one (SPEC_PROJEKT_EPW.md "Aparaty"):
        NO_CHANGE -> both HOLD
        CLOSE     -> close output ON,  open output OFF
        OPEN      -> close output OFF, open output ON
    An output no apparatus drives is a level with the point's own
    on_link_loss (OFF when unset)."""
    device, index = _device_owning(project, point.address)
    if device is None:
        name = str(getattr(point, "on_link_loss", None) or "OFF").upper()
        return 0, LINK_LOSS_NAMES.get(name, LINK_LOSS_OFF)
    style = str(getattr(device, "command_style", "MAINTAINED") or "MAINTAINED").upper()
    if style in PULSED_STYLES:
        return max(0, int(getattr(device, "pulse_ms", 0) or 0)), LINK_LOSS_OFF
    safe = getattr(device, "safe_state", None) or {}
    on_loss = str(safe.get("onLinkLoss", _ON_LINK_LOSS_DEFAULT) or _ON_LINK_LOSS_DEFAULT).upper()
    is_close_output = index == 0
    if on_loss == "CLOSE":
        return 0, LINK_LOSS_ON if is_close_output else LINK_LOSS_OFF
    if on_loss == "OPEN":
        return 0, LINK_LOSS_OFF if is_close_output else LINK_LOSS_ON
    return 0, LINK_LOSS_HOLD


def ai_mode(point) -> int:
    """The module's AI mode for a point: from its signal type; OFF when
    the point has none or one the module cannot measure."""
    return AI_MODE_BY_SIGNAL_TYPE.get(getattr(point, "signal_type", None) or "", AI_MODE_OFF)


def ai_filter_ms(point) -> int:
    value = getattr(point, "filter_ms", None)
    return max(0, int(value)) if isinstance(value, int) and not isinstance(value, bool) else 0


def link_loss_register(card) -> int:
    """Card.link_loss_ms -> register 301 (x 100 ms, 0 = off). A time above
    0 is never rounded down to 0 - that would switch the protection off
    (review 912dcba, point 11): anything up to 100 ms is one step."""
    ms = getattr(card, "link_loss_ms", 0) or 0
    if ms <= 0:
        return 0
    return min(0xFFFF, max(1, int(round(ms / 100.0))))


def _points_by_channel(project, card, kind) -> dict:
    """{channel: Point} for the card's points of one kind."""
    prefix = f"{card.id}.{kind}."
    out = {}
    for point in getattr(project, "points", ()):
        address = getattr(point, "address", "")
        if address.startswith(prefix):
            try:
                out[int(address[len(prefix):])] = point
            except ValueError:
                continue
    return out


def settings_words(project, card) -> dict:
    """{register address: value} - the complete settings block(s) of
    `card`'s module as derived from `project`, every register of every
    block present (reserved ones 0), so settings_crc() of the result is
    the number the module reports in IMAGE_SETTINGS_CRC. {} for a model
    that is not in the catalogue."""
    spec = module_spec(getattr(card, "model", ""))
    if spec is None:
        return {}
    words = {}
    for start, count in spec.settings_blocks:
        for address in range(start, start + count):
            words[address] = 0
    words[SETTINGS_VERSION] = SETTINGS_LAYOUT_VERSION
    words[SETTINGS_LINK_LOSS] = link_loss_register(card)
    if spec.model == MODEL_ADA16:
        words[SETTINGS_DI_STRETCH] = min(0xFFFF, max(0, int(getattr(card, "di_stretch_ms", 0) or 0)))
        outputs = _points_by_channel(project, card, "DO")
        for channel in range(1, spec.do_count + 1):
            point = outputs.get(channel)
            pulse, on_loss = (0, FACTORY_DO_LINK_LOSS) if point is None else do_output_settings(project, point)
            words[SETTINGS_DO_PULSE_BASE + channel - 1] = min(0xFFFF, pulse)
            words[SETTINGS_DO_LINK_LOSS_BASE + channel - 1] = on_loss
    elif spec.model == MODEL_KARIS8:
        inputs = _points_by_channel(project, card, "AI")
        for channel in range(1, spec.ai_count + 1):
            point = inputs.get(channel)
            words[SETTINGS_AI_MODE_BASE + channel - 1] = AI_MODE_OFF if point is None else ai_mode(point)
            words[SETTINGS_AI_FILTER_BASE + channel - 1] = 0 if point is None else min(0xFFFF, ai_filter_ms(point))
    return words


def settings_blocks_to_write(words: dict, spec: ModuleSpec) -> list:
    """[(start, [values...])] - the settings as FC16 writes, one per
    block, values in address order."""
    return [(start, [words.get(a, 0) for a in range(start, start + count)]) for start, count in spec.settings_blocks]


# --- RGB ------------------------------------------------------------------------------------

def rgb_registers(n: int) -> int:
    """Base address of LED n (1-4)."""
    if not 1 <= n <= RGB_COUNT:
        raise ValueError(f"RGB LED number must be 1..{RGB_COUNT}, got {n!r}")
    return RGB_BASE + RGB_STRIDE * (n - 1)


def _byte(value) -> int:
    try:
        return min(255, max(0, int(value)))
    except (TypeError, ValueError):
        return 0


def rgb_words(effect) -> list:
    """The four writable registers of one LED for an RgbEffect (shared/
    project_format.py): [mode, R<<8|G, B<<8|brightness, period_ms]. An
    unknown mode name is OFF."""
    mode = RGB_MODE_CODES.get(str(_attr(effect, "mode", "OFF") or "OFF").upper(), 0)
    red, green, blue = (_byte(_attr(effect, c, 0)) for c in ("red", "green", "blue"))
    brightness = _byte(_attr(effect, "brightness", 255))
    period = _attr(effect, "period_ms", 1000)
    try:
        period = min(0xFFFF, max(0, int(period)))
    except (TypeError, ValueError):
        period = 1000
    return [mode, (red << 8) | green, (blue << 8) | brightness, period]


# What a tag-driven LED shows while the tag's value is NOT known (no such
# tag, never read, bad quality): nothing. "No alarm = green" must not show
# green when nobody knows whether there is an alarm (review 912dcba, p. 10).
RGB_EFFECT_OFF = {"mode": "OFF", "red": 0, "green": 0, "blue": 0, "brightness": 0, "period_ms": 0}


def rgb_effect_for(rule, tag_value) -> object:
    """Which effect applies: with no tag, always `on_true` (a constant
    effect); with a tag, `on_true` while the tag is TRUE, `on_false`
    while it is FALSE, and RGB_EFFECT_OFF for anything else - the caller
    passes None for a tag that is unknown or of bad quality."""
    if not _attr(rule, "tag", ""):
        return _attr(rule, "on_true")
    if tag_value is True:
        return _attr(rule, "on_true")
    if tag_value is False:
        return _attr(rule, "on_false")
    return RGB_EFFECT_OFF


# --- units -----------------------------------------------------------------------------------

def ai_engineering_raw(value_register: int, mode: int):
    """The module's AI register (mV or uA) -> the raw value the project's
    scaling expects (V or mA), so analog_scaling's 4-20 mA / 0-10 V
    default ranges work unchanged. None for a mode without a unit."""
    divisor = AI_RAW_DIVISOR.get(mode)
    return None if divisor is None else int(value_register) / divisor


__all__ = [name for name in dir() if not name.startswith("_")]
