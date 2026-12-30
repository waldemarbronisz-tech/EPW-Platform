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
keeps meaning what it always meant.

ADA Secure is here as "ADA-SEC" (owner's decision, type 3). EPM is NOT,
and that is a decision rather than an omission: it has schematics and no
PCB - components fill 87% of one side with no routing or isolation
clearances, ERC has not been run, T501's pinout is taken off a drawing
without confirmation, the shunt variant is undecided, the SPI timing
margin at 40 MHz is of the order of 5 / 0.6 ns, and the RJ45's place in
the enclosure is unchecked. A register map built on that would be a
contract for a board that will still change. See EPM_BLOCKED below.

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
# ADA Secure. The name goes into project files for good, exactly as "ADA"
# did for the old 16 DO + 8 AO card (owner's decision; do not rename).
MODEL_SEC = "ADA-SEC"
# Nie jest modelem KARTY - CORE to płyta sterownika, nie moduł na
# magistrali. Ma front, więc ma wpis we FRONTS, i nie ma wpisu w CATALOG.
FRONT_CORE = "CORE"

TYPE_ADA16 = 1
TYPE_KARIS8 = 2
TYPE_SEC = 3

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

# LED IMAGE, FC4, 1300+ (etap H, rozszerzenie): what every LED on the front
# is SHOWING RIGHT NOW, as the module drives it - PROPOSED, NOT IMPLEMENTED
# (no firmware exists). The controller sends a RULE (710+); the colour of
# the moment - rule, tag state, the module's own blink phase - is computed
# in the module. Recomputing it here would drift out of phase with the
# board within seconds and the screen would blink in its own rhythm: a
# convincing fake. So the module publishes the colour and the screen shows
# the reading, never the rule it sent (the same send / read back / compare
# pattern as the settings). A module without this block: every colour LED
# is "unknown", not the rule's colour.
LEDS_BASE = 1300
LEDS_STATUS = 1300                # bits: LED_BIT_* below - the firmware-driven single-colour LEDs
LEDS_COUNT_REGISTER = 1301        # how many colour LEDs follow (sanity check against the catalogue)
LEDS_COLOUR_BASE = 1302           # 2 words per colour LED: R << 8 | G, then B << 8 | level
LEDS_WORDS_PER_LED = 2
LED_BIT_RUN = 1 << 0
LED_BIT_ERR = 1 << 1
# Colour LED slots, in this order: the four general RGB LEDs (slots 1-4),
# then the channel LEDs of the model (KARIS-8: AI1-8 = slots 5-12; ADA
# Secure: lines 1-24 = slots 5-28). ADA-16 has only the four.
LEDS_GENERAL_SLOTS = RGB_COUNT
# `level` is the brightness the LED is driven with at this instant (0 =
# dark, whatever the colour words say) - so a blinking LED reads as dark
# in its off half, and the screen shows exactly that.
# NOT in this word, by design: 24V and the reverse-polarity lamps are
# wired to the supply itself and the firmware cannot see them; TX / RX
# flicker with every frame, far below the polling rate - the controller
# INFERS those from its own polling and says so on screen.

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

# --- ADA-SEC (SEC01 rev. A) -----------------------------------------------------------------
#
# A SELF-CONTAINED ALARM PANEL that happens to sit on the Modbus bus. The
# module decides; the controller reads and asks. Every address below is a
# CONTRACT FOR FIRMWARE THAT DOES NOT EXIST - the same standing caveat as
# the rest of this file, and worth repeating here because an alarm panel
# is the one module where guessing would be worst.
#
# SEC has only SEVEN addresses: S301 is read as a binary number 1-7, and 8
# means "factory settings" rather than an address. valid_sec_unit_id()
# below is what the project check uses - MAX_UNIT_ID (127) is the rest of
# the generation and does not apply.
SEC_LINE_COUNT = 24
SEC_DETECTOR_SUPPLY_COUNT = 4      # up to 0.5 A each (limiting at 0.6 A)
SEC_SOUNDER_COUNT = 3              # sound, light, internal; up to 1 A each (limiting at 1.3 A)
SEC_RELAY_COUNT = 2                # 1 A / 30 V DC dry contacts - SELV ONLY, never 230 V
SEC_MIN_UNIT_ID, SEC_MAX_UNIT_ID = 1, 7
SEC_FACTORY_ADDRESS = 8            # S301 = 8: factory settings, not an address

# How a line is wired. The resistors live in the DETECTOR, at the far end
# of the cable, all 1%:
#   NC, NO    no resistor
#   EOL       2.2 k in series with the NC contact
#   2EOL      1.1 k across the alarm contact, a second 1.1 k in series
#             with the whole thing and with the tamper contact
SEC_LINE_NC, SEC_LINE_NO, SEC_LINE_EOL, SEC_LINE_2EOL = 0, 1, 2, 3
SEC_LINE_TYPE_NAMES = {"NC": SEC_LINE_NC, "NO": SEC_LINE_NO,
                       "EOL": SEC_LINE_EOL, "2EOL": SEC_LINE_2EOL}
SEC_LINE_TYPE_CODES = {code: name for name, code in SEC_LINE_TYPE_NAMES.items()}

# THE MODULE CLASSIFIES THE LINE, the controller never does. It measures
# the line against V_LIN and places it in one of four bands - 0-17%,
# 17-42%, 42-75%, 75-100% - whose MEANING depends on the line type (for
# 2EOL, in order: short/tamper, secure, violated, tamper/open). Those
# bands are firmware's business and are written down in
# shared/docs/MODULE_REGISTER_MAP.md for the firmware author; nothing in
# this repository computes them. What the controller reads is the result:
SEC_STATE_SECURE = 0
SEC_STATE_VIOLATED = 1
SEC_STATE_TAMPER = 2
SEC_STATE_SHORT = 3
SEC_STATE_FAULT_OPEN = 4
SEC_STATE_UNDETERMINED = 5         # inside no configured band at all
# The names are intrusion_manager.LineState's, verbatim, so a state read
# from the module needs no translation table on the way in.
SEC_STATE_NAMES = {SEC_STATE_SECURE: "SECURE", SEC_STATE_VIOLATED: "VIOLATED",
                   SEC_STATE_TAMPER: "TAMPER", SEC_STATE_SHORT: "SHORT",
                   SEC_STATE_FAULT_OPEN: "FAULT_OPEN",
                   SEC_STATE_UNDETERMINED: "UNDETERMINED"}

# Supervision of a sounder output: a 2.2 k 0.5 W resistor sits across the
# siren at the far end of the cable, which is how the module tells an
# open circuit from a short from a healthy one.
SEC_OUTPUT_OK, SEC_OUTPUT_OPEN, SEC_OUTPUT_SHORT, SEC_OUTPUT_OVERLOAD = 0, 1, 2, 3
SEC_OUTPUT_STATUS_NAMES = {0: "OK", 1: "OPEN", 2: "SHORT", 3: "OVERLOAD"}

# SETTINGS - the common head (300-303) plus SEC's own blocks. 304-335 is
# ADA-16's output table and is not reused.
SETTINGS_SEC_LINE_TYPE_BASE = 340          # 340-363: SEC_LINE_* per line 1-24
SETTINGS_SEC_LINE_ZONE_BASE = 364          # 364-387: zone number per line, 0 = unassigned
SETTINGS_SEC_DETECTOR_SUPPLY_BASE = 388    # 388-391: 1 = that supply output on
SETTINGS_SEC_SOUNDER_BASE = 392            # 392-394: 1 = that sounder output enabled
SETTINGS_SEC_DETECTOR_WARMUP = 395         # seconds; see below
SETTINGS_SEC_RESERVED_396 = 396
SETTINGS_BLOCKS_SEC = ((SETTINGS_BASE, 4), (SETTINGS_SEC_LINE_TYPE_BASE, 48),
                       (SETTINGS_SEC_DETECTOR_SUPPLY_BASE, 9))

# After the detector supply is switched on the module waits for the
# detectors to start before a violation counts. The order of magnitude is
# 60 s (SEC01's README); the EXACT factory value is DO POTWIERDZENIA -
# this is a settable register precisely so the number does not have to be
# guessed here. 0 = no wait.
SEC_DETECTOR_WARMUP_DEFAULT_S = 60         # do potwierdzenia (rzad wielkosci, nie wartosc fabryczna)

# IMAGE, FC4 - what the module reports. 1000-1002 are the common head.
IMAGE_SEC_SYSTEM_STATE = 1003              # SEC_SYSTEM_* below
IMAGE_SEC_ALARM_FLAGS = 1004               # SEC_ALARM_* bits below
IMAGE_SEC_BYPASS_LOW = 1005                # lines 1-16, bit 0 = line 1
IMAGE_SEC_BYPASS_HIGH = 1006               # lines 17-24
IMAGE_SEC_WARMUP_REMAINING = 1007          # seconds left of the detector warm-up, 0 = done
IMAGE_SEC_LINE_STATE_BASE = 1008           # 1008-1031: SEC_STATE_* per line 1-24
IMAGE_SEC_SOUNDER_STATUS_BASE = 1032       # 1032-1034: SEC_OUTPUT_* per sounder
IMAGE_SEC_DETECTOR_SUPPLY_BASE = 1035      # 1035-1038: SEC_OUTPUT_* per supply output
IMAGE_SEC_RELAY_BASE = 1039                # 1039-1040: 0/1 per relay
IMAGE_BLOCK_SEC = (IMAGE_BASE, 41)         # 1000-1040

SEC_SYSTEM_DISARMED, SEC_SYSTEM_ARMED, SEC_SYSTEM_ENTRY_DELAY, SEC_SYSTEM_EXIT_DELAY, \
    SEC_SYSTEM_ALARM = 0, 1, 2, 3, 4
SEC_SYSTEM_STATE_NAMES = {0: "DISARMED", 1: "ARMED", 2: "ENTRY_DELAY",
                          3: "EXIT_DELAY", 4: "ALARM"}

SEC_ALARM_INTRUSION = 1 << 0
SEC_ALARM_TAMPER = 1 << 1
SEC_ALARM_TECHNICAL = 1 << 2
SEC_ALARM_MEMORY = 1 << 3          # an alarm happened and has not been cleared
SEC_ALARM_LINE_FAULT = 1 << 4
SEC_ALARM_SUPPLY_OVERLOAD = 1 << 5  # over 2.5 A from 12 V - see below
SEC_ALARM_WALK_TEST = 1 << 6

# Over 2.5 A drawn from the 12 V rail, the module sheds load ITSELF, in
# this order, and never the detectors. Written down because an operator
# seeing the internal sounder go quiet must be able to find out why, and
# because nothing in this repository may try to do the shedding instead.
SEC_LOAD_SHED_ORDER = ("sounder_internal", "sounder_light")

# The 24 line LEDs. The four general LEDs keep the shared 710+ block; the
# line LEDs cannot (710 + 5*27 would run into KARIS-8's AI filters), so
# they have their own base above the image.
RGB_SEC_LINE_BASE = 1100                   # 1100-1219, same 5-register stride
RGB_SEC_LINE_COUNT = SEC_LINE_COUNT


# --- SEC commands, FC16, 400-403 ------------------------------------------------------------
# The module is the AUTHORITY over the alarm (etap C): arming, bypass and
# the walk test live in its Flash and survive a restart of the controller
# or its loss entirely. EPW OS is ONE of the askers, never the only road -
# the same line can be armed, bypassed and UNBYPASSED from a keypad on the
# alarm bus with EPW OS dead. So these are REQUESTS, written to the module,
# not state held here.
#
# Four registers, written as one FC16 so a command can never be half-sent:
COMMAND_SEC_CODE = 400                     # what to do (SEC_CMD_* below)
COMMAND_SEC_ARGUMENT = 401                 # zone number (364-387's numbering) or line 1-24; 0 = whole system
COMMAND_SEC_SEQUENCE = 402                 # incrementing; the module acts on a CHANGE of this word
COMMAND_SEC_RESULT = 403                   # read back: SEC_CMD_RESULT_* for the sequence in 402
COMMAND_BLOCK_SEC = (COMMAND_SEC_CODE, 4)

# The sequence number is what makes a repeated identical request a NEW
# request: "disarm zone 2" sent twice in a row is two asks, and a module
# that only compared 400/401 would silently drop the second one. The
# module answers in 403 for the sequence it last acted on - a controller
# that reads a result without a matching sequence has not been answered
# yet, which is NOT the same as a refusal.
SEC_CMD_NONE = 0
SEC_CMD_ARM_FULL = 1
SEC_CMD_ARM_NIGHT = 2
SEC_CMD_DISARM = 3
SEC_CMD_BYPASS_LINE = 4
SEC_CMD_UNBYPASS_LINE = 5
SEC_CMD_WALK_TEST_START = 6
SEC_CMD_WALK_TEST_STOP = 7
SEC_CMD_SILENCE = 8                        # stops the noise, does NOT clear the alarm
SEC_CMD_CLEAR_ALARM_MEMORY = 9
SEC_CMD_NAMES = {
    SEC_CMD_ARM_FULL: "ARM_FULL", SEC_CMD_ARM_NIGHT: "ARM_NIGHT", SEC_CMD_DISARM: "DISARM",
    SEC_CMD_BYPASS_LINE: "BYPASS_LINE", SEC_CMD_UNBYPASS_LINE: "UNBYPASS_LINE",
    SEC_CMD_WALK_TEST_START: "WALK_TEST_START", SEC_CMD_WALK_TEST_STOP: "WALK_TEST_STOP",
    SEC_CMD_SILENCE: "SILENCE", SEC_CMD_CLEAR_ALARM_MEMORY: "CLEAR_ALARM_MEMORY",
}
SEC_CMD_CODES = {name: code for code, name in SEC_CMD_NAMES.items()}

# Commands that name a LINE in 401 rather than a zone - a bypass is per
# line, an arm is per zone, and sending one with the other's argument is
# the kind of mistake that silently bypasses the wrong circuit.
SEC_CMD_LINE_SCOPED = frozenset({SEC_CMD_BYPASS_LINE, SEC_CMD_UNBYPASS_LINE})
SEC_CMD_ZONE_SCOPED = frozenset({SEC_CMD_ARM_FULL, SEC_CMD_ARM_NIGHT, SEC_CMD_DISARM,
                                 SEC_CMD_WALK_TEST_START, SEC_CMD_WALK_TEST_STOP})

SEC_CMD_RESULT_PENDING = 0
SEC_CMD_RESULT_ACCEPTED = 1
SEC_CMD_RESULT_REFUSED_NOT_READY = 2       # an open line on arming, a warm-up still running
SEC_CMD_RESULT_REFUSED_UNKNOWN = 3         # no such zone/line, or a code the firmware does not know
SEC_CMD_RESULT_REFUSED_LOCAL = 4           # the keypad holds the system; the module decided, not EPW OS
SEC_CMD_RESULT_NAMES = {
    SEC_CMD_RESULT_PENDING: "PENDING", SEC_CMD_RESULT_ACCEPTED: "ACCEPTED",
    SEC_CMD_RESULT_REFUSED_NOT_READY: "REFUSED_NOT_READY",
    SEC_CMD_RESULT_REFUSED_UNKNOWN: "REFUSED_UNKNOWN",
    SEC_CMD_RESULT_REFUSED_LOCAL: "REFUSED_LOCAL",
}
SEC_CMD_REFUSALS = frozenset({SEC_CMD_RESULT_REFUSED_NOT_READY, SEC_CMD_RESULT_REFUSED_UNKNOWN,
                              SEC_CMD_RESULT_REFUSED_LOCAL})


def sec_command_words(code: int, argument: int = 0, sequence: int = 1) -> list:
    """The three writable registers of one request, in address order, for
    a single FC16 to COMMAND_SEC_CODE. 403 is read-only and not included.

    Raises for a code the catalogue does not know, and for an argument
    outside the scope that code uses - a bypass needs a line 1-24, an arm
    needs a zone (0 = the whole system). Refusing here, loudly, beats
    sending a word that bypasses a circuit nobody meant."""
    if code not in SEC_CMD_NAMES:
        raise ValueError(f"unknown ADA Secure command code {code!r}")
    argument = int(argument)
    if code in SEC_CMD_LINE_SCOPED and not 1 <= argument <= SEC_LINE_COUNT:
        raise ValueError(f"{SEC_CMD_NAMES[code]} names a line 1..{SEC_LINE_COUNT}, got {argument}")
    if code in SEC_CMD_ZONE_SCOPED and not 0 <= argument <= SEC_LINE_COUNT:
        raise ValueError(f"{SEC_CMD_NAMES[code]} names a zone 0..{SEC_LINE_COUNT}, got {argument}")
    return [code, argument, int(sequence) & 0xFFFF]


def sec_bypassed_lines(low_word: int, high_word: int) -> set:
    """{line numbers} from the module's two bypass words (1005/1006).
    Line 1 is bit 0 of the low word, line 17 bit 0 of the high word."""
    bypassed = set()
    for index in range(16):
        if int(low_word or 0) & (1 << index):
            bypassed.add(index + 1)
    for index in range(SEC_LINE_COUNT - 16):
        if int(high_word or 0) & (1 << index):
            bypassed.add(17 + index)
    return bypassed


def valid_sec_unit_id(unit) -> bool:
    """SEC answers 1-7 only - S301 is a 3-bit binary address and 8 means
    factory settings. A project check that used valid_unit_id() would
    accept 8-127 for a module that cannot have them."""
    return isinstance(unit, int) and not isinstance(unit, bool) and SEC_MIN_UNIT_ID <= unit <= SEC_MAX_UNIT_ID


# --- Fronty (etap H) ------------------------------------------------------------------------
# Jak moduł WYGLĄDA w szafie: pozycje diod, ich oznaczenia z płytki i to,
# co każdą z nich napędza. Opis, nie obrazek.
#
# Obrazek frontu to migawka, która NIE POTRAFI POWIEDZIEĆ, ŻE JEST
# NIEAKTUALNA: po rewizji z inną liczbą diod PNG dalej pokazuje starą
# płytkę i nikt tego nie zauważa. Opis da się sprawdzić testem przeciwko
# liczbie kanałów modułu - 16 diod DI dla 16 DI, 24 dla 24 linii SEC -
# i to robi test_module_fronts.py.
#
# SKĄD TE LICZBY: wprost z plików `.kicad_pcb` płytek frontowych
# (gałąź `feature/sprzet-i-mapa-rejestrow`, katalog `hardware/`):
# pozycje i oznaczenia z footprintów diod, nazwy z napisów sitodruku
# warstwy F.SilkS. Nie z czyjegoś wyobrażenia o płytce i nie z PNG.
# Współrzędne są w MILIMETRACH, w układzie płytki, lewy górny róg (0,0).
#
# TRZY STANY, NIE DWA. Zgaszona dioda na ekranie to twierdzenie, że
# prawdziwa dioda jest zgaszona. Kiedy nie wiemy - a nie wiemy zawsze,
# gdy nie ma źródła albo moduł nie odpowiada - dioda musi wyglądać
# INACZEJ NIŻ ZAPALONA I INACZEJ NIŻ ZGASZONA. Zgaszona dioda ERR to
# komunikat "wszystko w porządku"; nie wolno go wypowiedzieć bez danych.
#
# `source` mówi, co napędza diodę, i jest JEDYNYM miejscem, gdzie napis
# z płytki spotyka się z rejestrem modułu. Dwie rodziny:
#
# ODCZYTANE z modułu (dioda na ekranie = odczyt z obrazu modułu):
#   "DI:<n>" / "DO:<n>"   kanał dwustanowy z obrazu modułu (1003 / 1004)
#   "LEDBIT:<bit>"        bit słowa diod (rejestr 1300): RUN, ERR
#   "RGB:<n>"             dioda RGB n - KOLOR z obrazu diod (1302+),
#                         nigdy z reguły wysłanej do modułu
#   "AI:<n>"              dioda kanału analogowego KARIS - kolor z obrazu diod
#   "LINE:<n>"            dioda linii SEC - kolor z obrazu diod
#   "CORELED:<i>"         dioda CORE sterowana z EPW OS, ODCZYTANA z powrotem
#                         z pinu (GPIO) albo z układu LP5012, nie z zamiaru
#
# WNIOSKOWANE (dioda świeci sprzętowo albo w rytmie, którego odpytywanie
# nie widzi; stan jest wyliczony z czegoś innego i ekran mówi to wprost
# przerywaną obwódką - nigdy nie wygląda jak odczyt):
#   "TRAFFIC:<i>"         TX / RX: ruch na magistrali według odpytywania
#                         (0 = TX, 1 = RX; na CORE 0-3 = TX A, RX A, TX B, RX B).
#                         Prawdziwe mruganie jest w milisekundach - nie da
#                         się go odwzorować i nie udajemy, że się da.
#   "WIRED:<i>"           dioda zasilana wprost z szyny, firmware jej nie
#                         widzi: 0 = 24V (z bloku NAPIĘCIA), 1 = zła
#                         polaryzacja 24 V (moduł odpowiada = polaryzacja
#                         dobra), 2 = zła polaryzacja COM (bity 4-5 słowa
#                         stanu)
#   "COREWIRED:<i>"       to samo na CORE: 0 = RUN (wyjście watchdoga,
#                         z faktu kopania), 1 = 24V, 2 = 5V (z pomiarów
#                         płyty), 3 = zła polaryzacja 24 V (z PWR_OK)
#
# Dioda bez źródła byłaby zawsze "nie wiadomo". Od rozszerzenia etapu H
# każda dioda na każdym froncie ma źródło - odczytane albo wnioskowane -
# i test_module_fronts.py pilnuje, żeby żadna nie została bez.
#
# EPM nie ma tu wpisu i mieć nie będzie, dopóki nie ma płytki - patrz
# rozdział EPM wyżej.

LED_SOURCES_READ = ("DI", "DO", "LEDBIT", "RGB", "AI", "LINE", "CORELED")
LED_SOURCES_INFERRED = ("TRAFFIC", "WIRED", "COREWIRED")
LED_SOURCES = LED_SOURCES_READ + LED_SOURCES_INFERRED
# CORELED index -> the name the board service knows (hardware/backend.py STATUS_LEDS)
CORE_LED_NAMES = ("NET", "ALARM", "STUDIO", "TEMP", "BUS_A", "BUS_B")


@dataclass(frozen=True)
class FrontLed:
    """Jedna dioda na froncie.

    `ref` to oznaczenie Z PŁYTKI (D213) - jedyne, co nie zmieni znaczenia
    przy zmianie nazwy, i to, czym posługuje się ktoś z płytką w ręku.
    `channel` jest numerem kanału dla diod kanałowych, None dla reszty.
    `color` to kolor obudowy diody z BOM-u: GREEN / YELLOW / RED / RGB,
    a UNKNOWN znaczy "w BOM-ie nie podano", nie "szara". Dioda RGB nie
    ma koloru własnego - świeci tym, co moduł zgłosi w obrazie diod."""

    ref: str
    label: str
    kind: str              # "STATUS" | "CHANNEL" | "RGB"
    channel: Optional[int]
    source: str
    color: str
    x_mm: float
    y_mm: float

    @property
    def has_source(self) -> bool:
        return bool(self.source)

    @property
    def is_inferred(self) -> bool:
        """Stan tej diody jest WYLICZONY, nie odczytany - ekran ma to
        pokazać inaczej niż odczyt."""
        return self.source.split(":", 1)[0] in LED_SOURCES_INFERRED

    @property
    def is_rgb(self) -> bool:
        return self.color == "RGB"


@dataclass(frozen=True)
class FrontPanel:
    """Front jednego modułu."""

    model: str
    board: str
    revision: str
    width_mm: float
    height_mm: float
    leds: tuple

    def leds_of_kind(self, kind: str) -> tuple:
        return tuple(led for led in self.leds if led.kind == kind)

    def channel_leds(self, prefix: str) -> tuple:
        """Diody kanałowe jednego rodzaju, w kolejności numerów kanału -
        `prefix` jest tym, co stoi przed dwukropkiem w `source` ("DI",
        "DO", "AI", "LINE")."""
        wanted = f"{prefix}:"
        return tuple(sorted((led for led in self.leds if led.source.startswith(wanted)),
                            key=lambda led: led.channel or 0))


FRONTS = {
    # --- FRONT01 rev. A (CORE) ---
    # Rewizje płytek frontowych: hardware/README.md (B.2, C.2, A.2, A.2).
    "CORE": FrontPanel(
        model="CORE", board="FRONT01", revision="B.2",
        width_mm=154.8, height_mm=46.0,
        leds=(
            FrontLed("D201", "24V", "STATUS", None, "COREWIRED:1", "GREEN", 32.7, 12.0),
            FrontLed("D210", "NET", "STATUS", None, "CORELED:0", "GREEN", 47.7, 12.0),
            FrontLed("D204", "BUS A", "STATUS", None, "CORELED:4", "GREEN", 97.7, 12.0),
            FrontLed("D207", "BUS B", "STATUS", None, "CORELED:5", "GREEN", 112.7, 12.0),
            FrontLed("D231", "RGB1", "RGB", 1, "RGB:1", "RGB", 136.7, 18.2),
            FrontLed("D232", "RGB2", "RGB", 2, "RGB:2", "RGB", 144.7, 18.2),
            FrontLed("D202", "5V", "STATUS", None, "COREWIRED:2", "GREEN", 32.7, 19.0),
            FrontLed("D211", "STUDIO", "STATUS", None, "CORELED:2", "GREEN", 47.7, 19.0),
            FrontLed("D205", "TX A", "STATUS", None, "TRAFFIC:0", "YELLOW", 97.7, 19.0),
            FrontLed("D208", "TX B", "STATUS", None, "TRAFFIC:2", "YELLOW", 112.7, 19.0),
            FrontLed("D203", "RUN", "STATUS", None, "COREWIRED:0", "GREEN", 32.7, 26.0),
            FrontLed("D212", "TEMP", "STATUS", None, "CORELED:3", "YELLOW", 47.7, 26.0),
            FrontLed("D206", "RX A", "STATUS", None, "TRAFFIC:1", "GREEN", 97.7, 26.0),
            FrontLed("D209", "RX B", "STATUS", None, "TRAFFIC:3", "GREEN", 112.7, 26.0),
            FrontLed("D233", "RGB3", "RGB", 3, "RGB:3", "RGB", 136.7, 26.2),
            FrontLed("D234", "RGB4", "RGB", 4, "RGB:4", "RGB", 144.7, 26.2),
            FrontLed("D213", "ALARM", "STATUS", None, "CORELED:1", "RED", 32.7, 33.0),
            FrontLed("D235", "ZŁA POLARYZACJA 24 V", "STATUS", None, "COREWIRED:3", "RED", 14.7, 36.0),
        ),
    ),
    # --- FRONT02 rev. C (ADA-16) ---
    "ADA-16": FrontPanel(
        model="ADA-16", board="FRONT02", revision="C.2",
        width_mm=154.8, height_mm=46.0,
        leds=(
            FrontLed("D233", "24V", "STATUS", None, "WIRED:0", "GREEN", 71.7, 11.0),
            FrontLed("D201", "DI1", "CHANNEL", 1, "DI:1", "GREEN", 31.6, 12.0),
            FrontLed("D202", "DI2", "CHANNEL", 2, "DI:2", "GREEN", 35.4, 12.0),
            FrontLed("D203", "DI3", "CHANNEL", 3, "DI:3", "GREEN", 39.2, 12.0),
            FrontLed("D204", "DI4", "CHANNEL", 4, "DI:4", "GREEN", 43.0, 12.0),
            FrontLed("D205", "DI5", "CHANNEL", 5, "DI:5", "GREEN", 46.8, 12.0),
            FrontLed("D206", "DI6", "CHANNEL", 6, "DI:6", "GREEN", 50.6, 12.0),
            FrontLed("D207", "DI7", "CHANNEL", 7, "DI:7", "GREEN", 54.4, 12.0),
            FrontLed("D208", "DI8", "CHANNEL", 8, "DI:8", "GREEN", 58.2, 12.0),
            FrontLed("D217", "DO1", "CHANNEL", 1, "DO:1", "YELLOW", 97.1, 12.0),
            FrontLed("D218", "DO2", "CHANNEL", 2, "DO:2", "YELLOW", 100.9, 12.0),
            FrontLed("D219", "DO3", "CHANNEL", 3, "DO:3", "YELLOW", 104.7, 12.0),
            FrontLed("D220", "DO4", "CHANNEL", 4, "DO:4", "YELLOW", 108.5, 12.0),
            FrontLed("D221", "DO5", "CHANNEL", 5, "DO:5", "YELLOW", 112.3, 12.0),
            FrontLed("D222", "DO6", "CHANNEL", 6, "DO:6", "YELLOW", 116.1, 12.0),
            FrontLed("D223", "DO7", "CHANNEL", 7, "DO:7", "YELLOW", 119.9, 12.0),
            FrontLed("D224", "DO8", "CHANNEL", 8, "DO:8", "YELLOW", 123.7, 12.0),
            FrontLed("D234", "RUN", "STATUS", None, "LEDBIT:0", "GREEN", 71.7, 16.2),
            FrontLed("D238", "RGB1", "RGB", 1, "RGB:1", "RGB", 136.7, 18.2),
            FrontLed("D239", "RGB2", "RGB", 2, "RGB:2", "RGB", 144.7, 18.2),
            FrontLed("D235", "TX", "STATUS", None, "TRAFFIC:0", "YELLOW", 71.7, 21.4),
            FrontLed("D240", "RGB3", "RGB", 3, "RGB:3", "RGB", 136.7, 26.2),
            FrontLed("D241", "RGB4", "RGB", 4, "RGB:4", "RGB", 144.7, 26.2),
            FrontLed("D236", "RX", "STATUS", None, "TRAFFIC:1", "GREEN", 71.7, 26.6),
            FrontLed("D237", "ERR", "STATUS", None, "LEDBIT:1", "RED", 71.7, 31.8),
            FrontLed("D209", "DI9", "CHANNEL", 9, "DI:9", "GREEN", 31.6, 34.0),
            FrontLed("D210", "DI10", "CHANNEL", 10, "DI:10", "GREEN", 35.4, 34.0),
            FrontLed("D211", "DI11", "CHANNEL", 11, "DI:11", "GREEN", 39.2, 34.0),
            FrontLed("D212", "DI12", "CHANNEL", 12, "DI:12", "GREEN", 43.0, 34.0),
            FrontLed("D213", "DI13", "CHANNEL", 13, "DI:13", "GREEN", 46.8, 34.0),
            FrontLed("D214", "DI14", "CHANNEL", 14, "DI:14", "GREEN", 50.6, 34.0),
            FrontLed("D215", "DI15", "CHANNEL", 15, "DI:15", "GREEN", 54.4, 34.0),
            FrontLed("D216", "DI16", "CHANNEL", 16, "DI:16", "GREEN", 58.2, 34.0),
            FrontLed("D225", "DO9", "CHANNEL", 9, "DO:9", "YELLOW", 97.1, 34.0),
            FrontLed("D226", "DO10", "CHANNEL", 10, "DO:10", "YELLOW", 100.9, 34.0),
            FrontLed("D227", "DO11", "CHANNEL", 11, "DO:11", "YELLOW", 104.7, 34.0),
            FrontLed("D228", "DO12", "CHANNEL", 12, "DO:12", "YELLOW", 108.5, 34.0),
            FrontLed("D229", "DO13", "CHANNEL", 13, "DO:13", "YELLOW", 112.3, 34.0),
            FrontLed("D230", "DO14", "CHANNEL", 14, "DO:14", "YELLOW", 116.1, 34.0),
            FrontLed("D231", "DO15", "CHANNEL", 15, "DO:15", "YELLOW", 119.9, 34.0),
            FrontLed("D232", "DO16", "CHANNEL", 16, "DO:16", "YELLOW", 123.7, 34.0),
            FrontLed("D242", "ZŁA POLARYZACJA 24 V", "STATUS", None, "WIRED:1", "RED", 8.7, 36.0),
            FrontLed("D243", "ZŁA POLARYZACJA COM", "STATUS", None, "WIRED:2", "RED", 16.7, 36.0),
        ),
    ),
    # --- FRONT03 rev. A (KARIS-8) ---
    "KARIS-8": FrontPanel(
        model="KARIS-8", board="FRONT03", revision="A.2",
        width_mm=101.4, height_mm=46.0,
        leds=(
            FrontLed("D233", "24V", "STATUS", None, "WIRED:0", "GREEN", 44.5, 9.5),
            # AI1-AI8 are RGB parts (hardware/PODGLAD/FRONTY/diody.json,
            # rodzaj "RGB"): the module colours them by channel state and
            # reports the colour in the LED image - the screen reads it.
            FrontLed("D201", "AI1", "CHANNEL", 1, "AI:1", "RGB", 8.3, 11.5),
            FrontLed("D202", "AI2", "CHANNEL", 2, "AI:2", "RGB", 16.0, 11.5),
            FrontLed("D203", "AI3", "CHANNEL", 3, "AI:3", "RGB", 23.7, 11.5),
            FrontLed("D204", "AI4", "CHANNEL", 4, "AI:4", "RGB", 31.4, 11.5),
            FrontLed("D234", "RUN", "STATUS", None, "LEDBIT:0", "GREEN", 44.5, 14.7),
            FrontLed("D209", "RGB1", "RGB", 1, "RGB:1", "RGB", 77.3, 18.2),
            FrontLed("D210", "RGB2", "RGB", 2, "RGB:2", "RGB", 85.3, 18.2),
            FrontLed("D235", "TX", "STATUS", None, "TRAFFIC:0", "YELLOW", 44.5, 19.9),
            FrontLed("D236", "RX", "STATUS", None, "TRAFFIC:1", "GREEN", 44.5, 25.1),
            FrontLed("D211", "RGB3", "RGB", 3, "RGB:3", "RGB", 77.3, 26.2),
            FrontLed("D212", "RGB4", "RGB", 4, "RGB:4", "RGB", 85.3, 26.2),
            FrontLed("D237", "ERR", "STATUS", None, "LEDBIT:1", "RED", 44.5, 30.3),
            FrontLed("D205", "AI5", "CHANNEL", 5, "AI:5", "RGB", 8.3, 35.5),
            FrontLed("D206", "AI6", "CHANNEL", 6, "AI:6", "RGB", 16.0, 35.5),
            FrontLed("D207", "AI7", "CHANNEL", 7, "AI:7", "RGB", 23.7, 35.5),
            FrontLed("D208", "AI8", "CHANNEL", 8, "AI:8", "RGB", 31.4, 35.5),
            FrontLed("D221", "ZŁA POLARYZACJA 24 V", "STATUS", None, "WIRED:1", "RED", 68.8, 36.0),
        ),
    ),
    # --- FRONT04 rev. A (ADA-SEC) ---
    "ADA-SEC": FrontPanel(
        model="ADA-SEC", board="FRONT04", revision="A.2",
        width_mm=154.8, height_mm=46.0,
        # The 24 line lamps are RGB parts (diody.json, rodzaj "RGB"):
        # colour from the LED image, like KARIS-8's inputs.
        leds=(
            FrontLed("D201", "LINIA 1", "CHANNEL", 1, "LINE:1", "RGB", 33.35, 8.4),
            FrontLed("D202", "LINIA 2", "CHANNEL", 2, "LINE:2", "RGB", 41.05, 8.4),
            FrontLed("D203", "LINIA 3", "CHANNEL", 3, "LINE:3", "RGB", 48.75, 8.4),
            FrontLed("D204", "LINIA 4", "CHANNEL", 4, "LINE:4", "RGB", 56.45, 8.4),
            FrontLed("D213", "LINIA 13", "CHANNEL", 13, "LINE:13", "RGB", 98.85, 8.4),
            FrontLed("D214", "LINIA 14", "CHANNEL", 14, "LINE:14", "RGB", 106.55, 8.4),
            FrontLed("D215", "LINIA 15", "CHANNEL", 15, "LINE:15", "RGB", 114.25, 8.4),
            FrontLed("D216", "LINIA 16", "CHANNEL", 16, "LINE:16", "RGB", 121.95, 8.4),
            FrontLed("D233", "24V", "STATUS", None, "WIRED:0", "GREEN", 71.7, 11.0),
            FrontLed("D234", "RUN", "STATUS", None, "LEDBIT:0", "GREEN", 71.7, 16.2),
            FrontLed("D205", "LINIA 5", "CHANNEL", 5, "LINE:5", "RGB", 33.35, 17.6),
            FrontLed("D206", "LINIA 6", "CHANNEL", 6, "LINE:6", "RGB", 41.05, 17.6),
            FrontLed("D207", "LINIA 7", "CHANNEL", 7, "LINE:7", "RGB", 48.75, 17.6),
            FrontLed("D208", "LINIA 8", "CHANNEL", 8, "LINE:8", "RGB", 56.45, 17.6),
            FrontLed("D217", "LINIA 17", "CHANNEL", 17, "LINE:17", "RGB", 98.85, 17.6),
            FrontLed("D218", "LINIA 18", "CHANNEL", 18, "LINE:18", "RGB", 106.55, 17.6),
            FrontLed("D219", "LINIA 19", "CHANNEL", 19, "LINE:19", "RGB", 114.25, 17.6),
            FrontLed("D220", "LINIA 20", "CHANNEL", 20, "LINE:20", "RGB", 121.95, 17.6),
            FrontLed("D225", "RGB1", "RGB", 1, "RGB:1", "RGB", 136.7, 18.2),
            FrontLed("D226", "RGB2", "RGB", 2, "RGB:2", "RGB", 144.7, 18.2),
            FrontLed("D235", "TX", "STATUS", None, "TRAFFIC:0", "YELLOW", 71.7, 21.4),
            FrontLed("D227", "RGB3", "RGB", 3, "RGB:3", "RGB", 136.7, 26.2),
            FrontLed("D228", "RGB4", "RGB", 4, "RGB:4", "RGB", 144.7, 26.2),
            FrontLed("D236", "RX", "STATUS", None, "TRAFFIC:1", "GREEN", 71.7, 26.6),
            FrontLed("D209", "LINIA 9", "CHANNEL", 9, "LINE:9", "RGB", 33.35, 26.799999),
            FrontLed("D210", "LINIA 10", "CHANNEL", 10, "LINE:10", "RGB", 41.05, 26.799999),
            FrontLed("D211", "LINIA 11", "CHANNEL", 11, "LINE:11", "RGB", 48.75, 26.799999),
            FrontLed("D212", "LINIA 12", "CHANNEL", 12, "LINE:12", "RGB", 56.45, 26.799999),
            FrontLed("D221", "LINIA 21", "CHANNEL", 21, "LINE:21", "RGB", 98.85, 26.799999),
            FrontLed("D222", "LINIA 22", "CHANNEL", 22, "LINE:22", "RGB", 106.55, 26.799999),
            FrontLed("D223", "LINIA 23", "CHANNEL", 23, "LINE:23", "RGB", 114.25, 26.799999),
            FrontLed("D224", "LINIA 24", "CHANNEL", 24, "LINE:24", "RGB", 121.95, 26.799999),
            FrontLed("D237", "ERR", "STATUS", None, "LEDBIT:1", "RED", 71.7, 31.8),
            FrontLed("D241", "ZŁA POLARYZACJA 24 V", "STATUS", None, "WIRED:1", "RED", 14.7, 36.0),
        ),
    ),
}


def front_panel(model) -> Optional[FrontPanel]:
    """Opis frontu dla modelu z projektu, albo None.

    None znaczy "nie wiem, jak to wygląda" i ma być narysowane jako
    zastępczy prostokąt z id, modelem i adresem - nigdy jako front
    innego modułu. Dotyczy EPM, starych kart ELA/ADA i każdej literówki
    w nazwie modelu."""
    if model is None:
        return None
    name = str(model).strip().upper()
    if name == FRONT_CORE:
        return FRONTS[FRONT_CORE]
    return FRONTS.get(normalize_model(name))


def led_source_kind(led) -> str:
    """Co przed dwukropkiem: "STATUS", "VOLTAGE", "LINE"... Pusty napis
    dla diody bez źródła."""
    return getattr(led, "source", "").split(":", 1)[0]


def led_source_index(led):
    """Liczba po dwukropku (numer bitu, adres rejestru, numer kanału),
    albo None dla diody bez źródła."""
    source = getattr(led, "source", "")
    if ":" not in source:
        return None
    try:
        return int(source.split(":", 1)[1])
    except ValueError:
        return None


def led_image_slot(led) -> Optional[int]:
    """Which colour slot of the LED IMAGE block (1302 + 2*(slot-1)) this
    LED's colour is read from: RGB n -> n, AI n / LINE n -> 4 + n. None
    for a LED that has no colour in the block."""
    kind, index = led_source_kind(led), led_source_index(led)
    if index is None:
        return None
    if kind == "RGB":
        return index
    if kind in ("AI", "LINE"):
        return LEDS_GENERAL_SLOTS + index
    return None


def decode_led_colour(rg_word: int, bl_word: int) -> tuple:
    """(red, green, blue, level) out of the two LED IMAGE words."""
    rg, bl = int(rg_word) & 0xFFFF, int(bl_word) & 0xFFFF
    return (rg >> 8, rg & 0xFF, bl >> 8, bl & 0xFF)


def encode_led_colour(red: int, green: int, blue: int, level: int) -> list:
    """The two LED IMAGE words for one colour LED (what a module - or the
    emulator - publishes)."""
    return [(_byte(red) << 8) | _byte(green), (_byte(blue) << 8) | _byte(level)]


def decode_led_image(words, spec) -> Optional[dict]:
    """The LED IMAGE block as read (FC4, spec.leds_block) -> {"status":
    int, "count": int, "colours": {slot: (r, g, b, level)}}; None when the
    block is shorter than the catalogue says (half a block is not a
    reading). A count word that disagrees with the catalogue is kept as
    read - the caller decides what to do with the difference."""
    words = list(words or [])
    if len(words) < spec.leds_block[1]:
        return None
    colours = {}
    for slot in range(1, spec.colour_led_count + 1):
        at = 2 + LEDS_WORDS_PER_LED * (slot - 1)
        colours[slot] = decode_led_colour(words[at], words[at + 1])
    return {"status": int(words[0]) & 0xFFFF, "count": int(words[1]) & 0xFFFF, "colours": colours}


# --- EPM ------------------------------------------------------------------------------------
# BLOCKED - MISSING SOURCE. Known module, no register schema, deliberately
# not in CATALOG: module_spec("EPM") is None and is meant to be. See the
# module docstring for why, and shared/docs/MODULE_REGISTER_MAP.md for the
# same statement in prose. Transferring waveforms through registers is a
# separate protocol and a separate task; it is not designed here.
MODEL_EPM = "EPM"
EPM_BLOCKED = "BLOCKED - MISSING SOURCE: schematics only, no PCB, no register schema"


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

    @property
    def colour_led_count(self) -> int:
        """Slots in the LED IMAGE block (1300+): the general RGB LEDs,
        then one per channel LED that is an RGB part (KARIS-8 inputs,
        SEC lines; ADA-16's DI/DO lamps are single-colour, driven by the
        channel state and read from the image block)."""
        if self.model == MODEL_KARIS8:
            return self.rgb_count + self.ai_count
        if self.model == MODEL_SEC:
            return self.rgb_count + self.di_count
        return self.rgb_count

    @property
    def leds_block(self) -> tuple:
        """(start, count) of the LED IMAGE block: status word, count word,
        two words per colour LED."""
        return (LEDS_BASE, 2 + LEDS_WORDS_PER_LED * self.colour_led_count)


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
    # The 24 alarm lines are DI channels in the address grammar
    # (SEC1.DI.7) - shared/addressing.py offers DI/DO/AI/AO and a line is
    # an input. The module's richer six-valued state per line lives in the
    # image registers, not in that DI tag: a DI says violated or not,
    # which is what a DI means, and TAMPER/SHORT/OPEN are read separately.
    MODEL_SEC: ModuleSpec(
        model=MODEL_SEC, type_code=TYPE_SEC, channel_kinds={"DI": SEC_LINE_COUNT},
        image_block=IMAGE_BLOCK_SEC, settings_blocks=SETTINGS_BLOCKS_SEC,
        board_revision=1, di_count=SEC_LINE_COUNT, has_sensor_supply=True,   # rev. A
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


def sec_line_type(line) -> int:
    """A project Line (shared/project_format.py) -> the module's line
    type code. The two halves of the project's own description map onto
    the module's four supervision circuits one-to-one:

        CONTACT     + NC   -> NC    (dry contact, closed when secure)
        CONTACT     + NO   -> NO    (dry contact, open when secure)
        PARAMETRIZED + EOL  -> EOL   (one end-of-line resistor)
        PARAMETRIZED + DEOL -> 2EOL  (two - tamper told apart from alarm)

    A PARAMETRIZED line with no parametrization named cannot be
    supervised the way it asks for; NC is the conservative fallback
    (a cut cable still reads as a violation) and the project check is
    what tells the engineer to finish the line - this function never
    guesses a resistor network."""
    mode = str(_attr(line, "input_mode", "CONTACT") or "CONTACT").upper()
    if mode == "PARAMETRIZED":
        param = str(_attr(line, "parametrization", "") or "").upper()
        if param == "DEOL":
            return SEC_LINE_2EOL
        if param == "EOL":
            return SEC_LINE_EOL
        return SEC_LINE_NC
    return SEC_LINE_NO if str(_attr(line, "normal_state", "NC") or "NC").upper() == "NO" else SEC_LINE_NC


def sec_zone_number(project, zone_id) -> int:
    """The number the module uses for a zone: its 1-based position in
    `project.zones`. The module's registers hold numbers, the project
    holds names, and this is the ONE place the two are tied together -
    Studio, the controller and the simulator all read the mapping from
    here, so a zone renamed in the project keeps its number and a zone
    reordered changes it in all three at once. 0 = no such zone (an
    unassigned line)."""
    if not zone_id:
        return 0
    for index, zone in enumerate(getattr(project, "zones", ()) or (), start=1):
        if _attr(zone, "id", None) == zone_id:
            return index
    return 0


def _lines_by_channel(project, card) -> dict:
    """{channel: Line} for the lines bound to this card's DI terminals.
    A line whose `tag` names another card, or no point at all, is not
    this module's business."""
    prefix = f"{card.id}.DI."
    out = {}
    for line in getattr(project, "lines", ()) or ():
        tag = str(_attr(line, "tag", "") or "")
        if not tag.startswith(prefix):
            continue
        try:
            out[int(tag[len(prefix):])] = line
        except ValueError:
            continue
    return out


def _flags_to_words(words: dict, base: int, flags, count: int) -> None:
    """A list of booleans -> `count` registers from `base`, 1 = on. A
    shorter list leaves the rest at 0 (off), a longer one is cut: the
    module has the outputs it has."""
    values = list(flags or ())
    for index in range(count):
        words[base + index] = 1 if index < len(values) and values[index] else 0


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
    elif spec.model == MODEL_SEC:
        lines = _lines_by_channel(project, card)
        for channel in range(1, SEC_LINE_COUNT + 1):
            line = lines.get(channel)
            # A terminal no line is bound to is left at NC with zone 0.
            # It is NOT "off": the module supervises every one of its 24
            # circuits whatever the project says, and a terminal with
            # nothing wired to it reads FAULT_OPEN - which is the truth
            # about an unused terminal, not a fault to hide.
            words[SETTINGS_SEC_LINE_TYPE_BASE + channel - 1] = (
                SEC_LINE_NC if line is None else sec_line_type(line))
            words[SETTINGS_SEC_LINE_ZONE_BASE + channel - 1] = (
                0 if line is None else sec_zone_number(project, _attr(line, "zone_id", None)))
        _flags_to_words(words, SETTINGS_SEC_DETECTOR_SUPPLY_BASE,
                        getattr(card, "sec_detector_supply", None), SEC_DETECTOR_SUPPLY_COUNT)
        _flags_to_words(words, SETTINGS_SEC_SOUNDER_BASE,
                        getattr(card, "sec_sounders", None), SEC_SOUNDER_COUNT)
        warmup = getattr(card, "sec_detector_warmup_s", 0) or 0
        words[SETTINGS_SEC_DETECTOR_WARMUP] = min(0xFFFF, max(0, int(warmup)))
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
