"""Emulated ADA01 / EPM / card diagnostics on the virtual Modbus bus
(tools/modbus_sim.py), implementing the SAME register maps the driver
reads (drivers/device_blocks.py, shared/docs/*_REGISTER_MAP.md).

The bits live from today, with no boards: an emulated ADA01 declares a
stage tripped, the driver reads the stage word, the controller exposes
PROT.UV_STAGE1.TRIP, the logic acts. A real card later is a swap at the
end of the bus - map, driver, bits and logic unchanged.

Each emulator owns one unit of a VirtualBus: it writes the input
registers the master reads, and acts on the holding-register commands
the master writes (the bus reports every write through on_write; the
dispatcher below routes it to the unit's emulator). The state - trips,
latches, blocks - is the emulator's, not the controller's: it survives a
controller restart exactly like a card's own memory would.

Everything here is a test/bench tool, never imported by the controller.
"""
import threading
import time

from epw_os.drivers import device_blocks as B
from shared.logic.protection_stages import STAGE_IDS, STAGE_INDEX, settings_checksum


class EmulationDispatcher:
    """Routes the bus's on_write (and on_request, for the module
    emulators that refresh their image per request) to the emulator
    owning the unit; close() stops every emulator's own ticker."""

    def __init__(self, bus):
        self.bus = bus
        self.emulators = {}
        bus.on_write = self._on_write
        if hasattr(bus, "on_request"):
            bus.on_request = self._on_request
        if hasattr(bus, "on_close"):
            bus.on_close = self.close

    def attach(self, emulator):
        self.emulators.setdefault(emulator.unit, []).append(emulator)

    def _on_write(self, unit, kind, address_1based, value):
        for emulator in self.emulators.get(int(unit), []):
            emulator.on_write(kind, address_1based - 1, value)

    def _on_request(self, unit, pdu):
        for emulator in self.emulators.get(int(unit), []):
            on_request = getattr(emulator, "on_request", None)
            if on_request is not None:
                on_request(pdu)

    def close(self):
        for emulators in self.emulators.values():
            for emulator in emulators:
                close = getattr(emulator, "close", None)
                if close is not None:
                    close()


class _UnitEmulator:
    def __init__(self, bus, unit: int):
        self.bus = bus
        self.unit = int(unit)
        self._lock = threading.RLock()
        registers = bus.units[self.unit].input_registers
        if len(registers) < B.EMULATED_INPUT_REGISTERS:
            registers.extend([0] * (B.EMULATED_INPUT_REGISTERS - len(registers)))
        holding = bus.units[self.unit].holding
        if len(holding) < B.EMULATED_HOLDING_REGISTERS:
            holding.extend([0] * (B.EMULATED_HOLDING_REGISTERS - len(holding)))

    def _set(self, address: int, value: int):
        with self.bus._lock:
            self.bus.units[self.unit].input_registers[address] = int(value) & 0xFFFF

    def _get(self, address: int) -> int:
        return self.bus.units[self.unit].input_registers[address]

    def on_write(self, kind, address, value):
        pass


class CardDiagEmulator(_UnitEmulator):
    """Every card's DIAG block: healthy by default, SIMULATION set (it
    is an emulation and says so), firmware 1.0, 35.0 C, 24.00 V."""

    def __init__(self, bus, unit, firmware=(1, 0), temperature_c=35.0, supply_v=24.0):
        super().__init__(bus, unit)
        self.status = (B.DIAG_BIT_READY | B.DIAG_BIT_RUNNING | B.DIAG_BIT_WATCHDOG_OK | B.DIAG_BIT_POWER_OK
                       | B.DIAG_BIT_CONFIG_OK | B.DIAG_BIT_SIMULATION)
        self.errors = 0
        self.resets = 0
        self.resyncs = 0
        self._set(B.DIAG_FIRMWARE, (firmware[0] << 8) | firmware[1])
        self.set_temperature(temperature_c)
        self.set_supply(supply_v)
        self._publish()

    def _publish(self):
        self._set(B.DIAG_STATUS, self.status)
        self._set(B.DIAG_ERRORS, self.errors)

    def set_flag(self, bit: int, on: bool):
        with self._lock:
            self.status = (self.status | bit) if on else (self.status & ~bit)
            self._publish()

    def set_temperature(self, celsius: float):
        self._set(B.DIAG_TEMPERATURE, int(round(celsius * 10)))

    def set_supply(self, volts: float):
        self._set(B.DIAG_SUPPLY, int(round(volts * 100)))

    def fault(self, on: bool = True):
        self.set_flag(B.DIAG_BIT_FAULT, on)
        if on:
            self.errors += 1
            self._publish()

    def on_write(self, kind, address, value):
        if kind != "register" or address != B.DIAG_CMD:
            return
        if value == B.DIAG_CMD_RESET:
            self.resets += 1
            with self._lock:
                self.status &= ~(B.DIAG_BIT_FAULT | B.DIAG_BIT_IO_FAULT)
                self.status |= B.DIAG_BIT_READY | B.DIAG_BIT_RUNNING | B.DIAG_BIT_WATCHDOG_OK
                self.errors = 0
                self._publish()
        elif value == B.DIAG_CMD_RESYNC:
            self.resyncs += 1
            self.set_flag(B.DIAG_BIT_CONFIG_OK, True)


class Ada01Emulator(_UnitEmulator):
    """ADA01's PROT block: 22 stages, each with ENABLED/START/TRIP/
    BLOCKED/LATCHED; the summary word; firmware and settings checksum;
    RESET / RESET_LATCH / SELFTEST / BLOCK / UNBLOCK commands.

    A trip is LATCHED (a tripped stage keeps TRIP and LATCHED until
    RESET_LATCH) - the way a protection relay remembers what it did,
    which is why the information lives in the device and not in the
    controller. `settings` (Studio's stage records) decide ENABLED and
    the checksum the card reports."""

    def __init__(self, bus, unit, settings=None, firmware=(1, 0)):
        super().__init__(bus, unit)
        self.words = {sid: B.STAGE_BIT_ENABLED for sid in STAGE_IDS}
        self.failed = False
        self.test_active = False
        self.test_ok = False
        self.commands = []
        self._set(B.PROT_FIRMWARE, (firmware[0] << 8) | firmware[1])
        self._set(B.PROT_FIRMWARE_BUILD, 1)
        self.apply_settings(settings or [])
        self._publish()

    # -- state -------------------------------------------------------------------------

    def apply_settings(self, settings: list):
        """The card's own settings - ENABLED per stage and the checksum
        it reports (shared/logic/protection_stages.settings_checksum)."""
        from shared.logic.protection_stages import stage_of_setting
        with self._lock:
            enabled = {sid: True for sid in STAGE_IDS}
            for record in settings:
                sid = stage_of_setting(record.get("function_id", ""), record.get("stage_name", ""))
                if sid is not None:
                    enabled[sid] = bool(record.get("enabled", True))
            for sid, on in enabled.items():
                self._flag(sid, B.STAGE_BIT_ENABLED, on)
            checksum = settings_checksum(settings)
            self._set(B.PROT_CHECKSUM_LO, checksum & 0xFFFF)
            self._set(B.PROT_CHECKSUM_HI, 0)
            self._publish()

    def set_checksum(self, value: int):
        """A card whose settings differ from the project's (the mismatch alarm)."""
        self._set(B.PROT_CHECKSUM_LO, value & 0xFFFF)

    def _flag(self, sid, bit, on):
        self.words[sid] = (self.words[sid] | bit) if on else (self.words[sid] & ~bit)

    def _publish(self):
        any_start = any(w & B.STAGE_BIT_START for w in self.words.values())
        any_trip = any(w & B.STAGE_BIT_TRIP for w in self.words.values())
        any_latched = any(w & B.STAGE_BIT_LATCHED for w in self.words.values())
        any_blocked = any(w & B.STAGE_BIT_BLOCKED for w in self.words.values())
        status = 0
        if not self.failed:
            status |= B.PROT_BIT_READY | B.PROT_BIT_ACTIVE
        else:
            status |= B.PROT_BIT_FAIL
        status |= (B.PROT_BIT_ANY_START if any_start else 0) | (B.PROT_BIT_ANY_TRIP if any_trip else 0)
        status |= (B.PROT_BIT_ANY_LATCHED if any_latched else 0) | (B.PROT_BIT_BLOCKED if any_blocked else 0)
        status |= (B.PROT_BIT_TEST_ACTIVE if self.test_active else 0) | (B.PROT_BIT_TEST_OK if self.test_ok else 0)
        self._set(B.PROT_STATUS, status)
        for sid in STAGE_IDS:
            self._set(B.PROT_STAGE_BASE + STAGE_INDEX[sid], self.words[sid])

    def pickup(self, stage_id: str, on: bool = True):
        with self._lock:
            self._flag(stage_id, B.STAGE_BIT_START, on)
            self._publish()

    def trip(self, stage_id: str):
        """The stage operated: TRIP and LATCHED, START cleared."""
        with self._lock:
            if not (self.words[stage_id] & B.STAGE_BIT_ENABLED) or self.words[stage_id] & B.STAGE_BIT_BLOCKED:
                return False
            self._flag(stage_id, B.STAGE_BIT_START, False)
            self._flag(stage_id, B.STAGE_BIT_TRIP, True)
            self._flag(stage_id, B.STAGE_BIT_LATCHED, True)
            self._publish()
            return True

    def set_failed(self, failed: bool = True):
        with self._lock:
            self.failed = failed
            self._publish()

    def stage_word(self, stage_id: str) -> int:
        return self.words[stage_id]

    # -- commands from the master ------------------------------------------------------

    def on_write(self, kind, address, value):
        if kind != "register":
            return
        with self._lock:
            if address == B.PROT_CMD:
                self.commands.append(("CMD", value))
                if value == B.PROT_CMD_RESET:
                    for sid in STAGE_IDS:
                        self._flag(sid, B.STAGE_BIT_START, False)
                        self._flag(sid, B.STAGE_BIT_TRIP, False)
                elif value == B.PROT_CMD_RESET_LATCH:
                    for sid in STAGE_IDS:
                        self._flag(sid, B.STAGE_BIT_TRIP, False)
                        self._flag(sid, B.STAGE_BIT_LATCHED, False)
                elif value == B.PROT_CMD_SELFTEST:
                    self.test_active, self.test_ok = True, False
                    threading.Timer(0.3, self._finish_selftest).start()
            elif address == B.PROT_BLOCK_STAGE and 1 <= value <= len(STAGE_IDS):
                self.commands.append(("BLOCK", STAGE_IDS[value - 1]))
                self._flag(STAGE_IDS[value - 1], B.STAGE_BIT_BLOCKED, True)
            elif address == B.PROT_UNBLOCK_STAGE and 1 <= value <= len(STAGE_IDS):
                self.commands.append(("UNBLOCK", STAGE_IDS[value - 1]))
                self._flag(STAGE_IDS[value - 1], B.STAGE_BIT_BLOCKED, False)
            self._publish()

    def _finish_selftest(self):
        with self._lock:
            self.test_active, self.test_ok = False, not self.failed
            self._publish()


class EpmEmulator(_UnitEmulator):
    """EPM's POWER block: three phases, neutral, frequency, and the
    supply status word; MAINS_OK is every phase present."""

    def __init__(self, bus, unit, voltage=230.0, frequency=50.0):
        super().__init__(bus, unit)
        self.phases = {1: True, 2: True, 3: True}
        self.neutral_ok = True
        self.sequence_ok = True
        self.backup_available = True
        self.backup_active = False
        self.dc_bus_ok = True
        self.aux_ok = True
        self.v24_ok = True
        self.voltage = voltage
        self.frequency = frequency
        self._publish()

    def _publish(self):
        for phase, address in ((1, B.POWER_UL1), (2, B.POWER_UL2), (3, B.POWER_UL3)):
            self._set(address, int(round(self.voltage * 10)) if self.phases[phase] else 0)
        self._set(B.POWER_FREQ, int(round(self.frequency * 100)))
        self._set(B.POWER_UN, 0 if self.neutral_ok else 500)
        status = 0
        if all(self.phases.values()):
            status |= B.POWER_BIT_MAINS_OK
        status |= (B.POWER_BIT_L1_OK if self.phases[1] else 0) | (B.POWER_BIT_L2_OK if self.phases[2] else 0)
        status |= (B.POWER_BIT_L3_OK if self.phases[3] else 0)
        status |= (B.POWER_BIT_NEUTRAL_OK if self.neutral_ok else 0) | (B.POWER_BIT_PHASE_SEQUENCE_OK if self.sequence_ok else 0)
        status |= (B.POWER_BIT_BACKUP_AVAILABLE if self.backup_available else 0) | (B.POWER_BIT_BACKUP_ACTIVE if self.backup_active else 0)
        status |= (B.POWER_BIT_DC_BUS_OK if self.dc_bus_ok else 0) | (B.POWER_BIT_AUX_POWER_OK if self.aux_ok else 0)
        status |= (B.POWER_BIT_POWER_24V_OK if self.v24_ok else 0)
        self._set(B.POWER_STATUS, status)

    def set_phase(self, phase: int, ok: bool):
        with self._lock:
            self.phases[int(phase)] = bool(ok)
            self._publish()

    def mains_lost(self, backup_active: bool = True):
        with self._lock:
            self.phases = {1: False, 2: False, 3: False}
            self.backup_active = backup_active
            self._publish()

    def mains_back(self):
        with self._lock:
            self.phases = {1: True, 2: True, 3: True}
            self.backup_active = False
            self._publish()

    def set_flags(self, **flags):
        with self._lock:
            for name, value in flags.items():
                setattr(self, name, bool(value))
            self._publish()


# --- the CORE01-generation modules: ADA-16 and KARIS-8 ------------------------------------------
#
# shared/module_catalog.py, in software: IDENT, the IMAGE block refreshed
# on every request, voltages, four RGB LEDs, the settings blocks with the
# COMMIT register and the checksum, link-loss handling of the outputs,
# output pulses, a broken 4-20 mA loop. State the module itself would keep
# (committed settings, link-loss state) lives here, not in the controller.

from epw_os.drivers.modbus_driver import MC  # noqa: E402 - shared.module_catalog via the driver's path shim

# The LED image (1300+) is the highest input block: the status word, the
# count and two words per colour LED, up to the SEC's 28.
_MODULE_INPUT_REGISTERS = MC.LEDS_COLOUR_BASE + MC.LEDS_WORDS_PER_LED * (MC.LEDS_GENERAL_SLOTS + MC.SEC_LINE_COUNT)
_MODULE_HOLDING_REGISTERS = max(MC.SETTINGS_AI_FILTER_BASE + 8,
                                MC.RGB_SEC_LINE_BASE + MC.RGB_STRIDE * MC.SEC_LINE_COUNT,
                                MC.COMMAND_SEC_RESULT + 1)
_TICK_S = 0.02


def effect_level(mode: int, period_ms: int, brightness: int, now: float) -> int:
    """The brightness an RGB rule drives its LED with at time `now` - the
    MODULE's own computation of its blink phase (the register map's six
    modes). The controller never computes this for the screen: it reads
    the result back from the LED image. The same curves as the CORE LEDs
    use in hardware/core_board.rgb_effect_output, kept separate on
    purpose - a bench tool must not import the controller."""
    period = max(0.1, float(period_ms or 1000) / 1000.0)
    phase = (now % period) / period
    if mode == MC.RGB_MODE_CODES["ON"]:
        level = 1.0
    elif mode == MC.RGB_MODE_CODES["BLINK"]:
        level = 1.0 if phase < 0.5 else 0.0
    elif mode == MC.RGB_MODE_CODES["PULSE"]:
        level = 1.0 - abs(2.0 * phase - 1.0)
    elif mode == MC.RGB_MODE_CODES["PATTERN"]:
        level = 1.0 if phase < 0.15 else 0.0
    elif mode == MC.RGB_MODE_CODES["HEARTBEAT"]:
        level = 1.0 if (phase < 0.1 or 0.2 <= phase < 0.3) else 0.0
    else:
        level = 0.0
    return int(round(max(0, min(255, int(brightness))) * level))


class _ModuleEmulator(_UnitEmulator):
    """Common part of Ada16Emulator / Karis8Emulator.

    LED image (etap H): every tick the emulator publishes what its LEDs
    show - the general RGB LEDs from the rules the controller wrote
    (mode, colour, period) at the emulator's OWN blink phase, the
    channel LEDs by the channel's state. These colours are the
    emulator's assumption about a firmware that does not exist yet; what
    matters for the controller is that it READS them rather than
    guessing."""

    MODEL = None
    LED_FAULT_COLOUR = (255, 0, 0)        # a channel in fault: red (emulator's choice)
    LED_WARNING_COLOUR = (255, 180, 0)    # a channel with a warning (uncalibrated): amber
    LED_OK_COLOUR = (0, 255, 0)           # a working channel: green

    def __init__(self, bus, unit: int, firmware=(1, 0), serial: int = 1001, board_revision=None):
        super().__init__(bus, unit)
        # One lock, the bus's own: the ticker thread, the bus handler and a
        # test all touch the unit's tables, and two locks taken in two
        # orders would be a deadlock waiting for a slow test machine.
        self._lock = bus._lock
        self.spec = MC.module_spec(self.MODEL)
        registers = bus.units[self.unit].input_registers
        if len(registers) < _MODULE_INPUT_REGISTERS:
            registers.extend([0] * (_MODULE_INPUT_REGISTERS - len(registers)))
        holding = bus.units[self.unit].holding
        if len(holding) < _MODULE_HOLDING_REGISTERS:
            holding.extend([0] * (_MODULE_HOLDING_REGISTERS - len(holding)))
        self.started = time.monotonic()
        self.last_frame = time.monotonic()
        self.frames = 0
        self.commits = 0
        self.applied = self.factory_settings()     # what the module RUNS (committed, non-volatile)
        self.accepted = False                      # bit 1 of the status word: a commit was checked and stored
        self.link_lost = False
        self.watchdog_ok = True
        self.io_fault = False
        self.com_reversed = {"A": False, "B": False}
        self.supply_mv = {"v24": 24000, "v5": 5000, "v3v3": 3300, "v24_sensors": 24000}
        self.supply_faults = 0
        self.rgb = {n: [0, 0, 0, 0] for n in range(1, MC.RGB_COUNT + 1)}
        self._running = True
        for address, value in zip(range(MC.IDENT_BASE, MC.IDENT_BASE + MC.IDENT_BLOCK[1]),
                                  MC.encode_ident(self.spec, firmware, serial, board_revision)):
            self._set(address, value)
        self._load_holding_from(self.applied)
        self._publish()
        self._ticker = threading.Thread(target=self._tick_loop, daemon=True, name=f"{self.MODEL}-{self.unit}")
        self._ticker.start()

    # -- settings ---------------------------------------------------------------------------

    def settings_addresses(self) -> list:
        return [a for start, count in self.spec.settings_blocks for a in range(start, start + count)]

    def factory_settings(self) -> dict:
        """What the firmware runs before any controller sent settings (the
        register map's "Ustawienia fabryczne"): link loss 5 s, every
        output a level that drops, DI not stretched, AI off."""
        words = {a: 0 for a in self.settings_addresses()}
        words[MC.SETTINGS_VERSION] = MC.SETTINGS_LAYOUT_VERSION
        words[MC.SETTINGS_LINK_LOSS] = MC.FACTORY_LINK_LOSS_MS // 100
        return words

    def _load_holding_from(self, words: dict):
        holding = self.bus.units[self.unit].holding
        with self.bus._lock:
            for address, value in words.items():
                holding[address] = int(value) & 0xFFFF

    def _pending_settings(self) -> dict:
        holding = self.bus.units[self.unit].holding
        return {a: holding[a] for a in self.settings_addresses()}

    def commit(self) -> bool:
        """The COMMIT register: validate the pending words, store them,
        report their checksum. A layout version the firmware does not
        know is refused (ACCEPTED stays clear, the old settings run on)."""
        with self._lock:
            pending = self._pending_settings()
            self.commits += 1
            if pending.get(MC.SETTINGS_VERSION) != MC.SETTINGS_LAYOUT_VERSION:
                self.accepted = False
                self._publish()
                return False
            self.applied = dict(pending)
            self.accepted = True
            self._on_settings_applied()
            self._publish()
            return True

    def _on_settings_applied(self):
        pass

    def forget_settings(self):
        """A module that lost its settings (replaced board, factory reset):
        back to the factory words, ACCEPTED clear, another checksum - the
        controller notices on the next image and sends them again."""
        with self._lock:
            self.applied = self.factory_settings()
            self.accepted = False
            self._load_holding_from(self.applied)
            self._on_settings_applied()
            self._publish()

    @property
    def crc(self) -> int:
        return MC.settings_crc(self.applied)

    @property
    def link_loss_s(self) -> float:
        return self.applied.get(MC.SETTINGS_LINK_LOSS, 0) * 0.1

    # -- the bus talking to us ------------------------------------------------------------------

    def on_request(self, pdu):
        with self._lock:
            self.frames += 1
            self.last_frame = time.monotonic()
            if self.link_lost:
                self.link_lost = False
            self._publish()

    def on_write(self, kind, address, value):
        if kind != "register":
            return
        if address == MC.COMMIT_REGISTER and value == MC.COMMIT_MAGIC:
            self.commit()
        elif MC.RGB_BASE <= address < MC.RGB_BASE + MC.RGB_STRIDE * MC.RGB_COUNT:
            n, offset = divmod(address - MC.RGB_BASE, MC.RGB_STRIDE)
            if offset < 4:
                with self._lock:
                    self.rgb[n + 1][offset] = int(value) & 0xFFFF
                    self._publish()

    # -- behaviour --------------------------------------------------------------------------------

    def _tick_loop(self):
        while self._running:
            time.sleep(_TICK_S)
            try:
                self._tick()
            except Exception:  # noqa: BLE001 - a bench tool must not die silently mid-test
                pass

    def _tick(self):
        with self._lock:
            lost = self.link_loss_s > 0 and (time.monotonic() - self.last_frame) > self.link_loss_s
            if lost and not self.link_lost:
                self.link_lost = True
                self._on_link_lost()
                self._publish()
            self._publish_leds()

    # -- the LED image -----------------------------------------------------------------------------

    def led_status_word(self) -> int:
        word = MC.LED_BIT_RUN
        if self.io_fault or self.supply_faults or not self.watchdog_ok:
            word |= MC.LED_BIT_ERR
        return word

    def general_led_colour(self, n: int, now: float = None) -> tuple:
        """(r, g, b, level) of general RGB LED n from its rule registers,
        at this instant of the module's own blink phase."""
        now = time.monotonic() if now is None else now
        mode, rg, bb, period = self.rgb[n]
        red, green, blue, brightness = rg >> 8, rg & 0xFF, bb >> 8, bb & 0xFF
        return (red, green, blue, effect_level(mode, period, brightness, now))

    def channel_led_colours(self) -> list:
        """(r, g, b, level) per channel LED slot, in slot order; empty
        for a model whose channel lamps are not colour LEDs."""
        return []

    def led_colours(self, now: float = None) -> dict:
        colours = {n: self.general_led_colour(n, now) for n in range(1, MC.RGB_COUNT + 1)}
        for i, colour in enumerate(self.channel_led_colours(), MC.LEDS_GENERAL_SLOTS + 1):
            colours[i] = colour
        return colours

    def _publish_leds(self):
        colours = self.led_colours()
        self._set(MC.LEDS_STATUS, self.led_status_word())
        self._set(MC.LEDS_COUNT_REGISTER, len(colours))
        for slot, (red, green, blue, level) in colours.items():
            words = MC.encode_led_colour(red, green, blue, level)
            base = MC.LEDS_COLOUR_BASE + MC.LEDS_WORDS_PER_LED * (slot - 1)
            self._set(base, words[0])
            self._set(base + 1, words[1])

    def _on_link_lost(self):
        pass

    def close(self):
        self._running = False

    def set_supply(self, **millivolts):
        with self._lock:
            self.supply_mv.update({k: int(v) for k, v in millivolts.items()})
            faults = 0
            if not 20400 <= self.supply_mv["v24"] <= 28000:
                faults |= MC.VOLTAGE_FAULT_24V
            if not 4500 <= self.supply_mv["v5"] <= 5500:
                faults |= MC.VOLTAGE_FAULT_5V
            if not 3000 <= self.supply_mv["v3v3"] <= 3600:
                faults |= MC.VOLTAGE_FAULT_3V3
            self.supply_faults = faults
            self._publish()

    def set_com_reversed(self, group: str, reversed_: bool = True):
        with self._lock:
            self.com_reversed[group.upper()] = bool(reversed_)
            self._publish()

    def status_word(self) -> int:
        status = MC.STATUS_READY
        status |= MC.STATUS_SETTINGS_ACCEPTED if self.accepted else 0
        status |= MC.STATUS_WATCHDOG_OK if self.watchdog_ok else 0
        status |= MC.STATUS_LINK_LOSS_STATE if self.link_lost else 0
        status |= MC.STATUS_COM_A_REVERSED if self.com_reversed["A"] else 0
        status |= MC.STATUS_COM_B_REVERSED if self.com_reversed["B"] else 0
        status |= MC.STATUS_SUPPLY_OUT_OF_RANGE if self.supply_faults else 0
        status |= MC.STATUS_IO_FAULT if self.io_fault else 0
        return status

    def _publish(self):
        self._set(MC.IMAGE_STATUS, self.status_word())
        self._set(MC.IMAGE_SETTINGS_CRC, self.crc)
        self._set(MC.IMAGE_UPTIME, int(time.monotonic() - self.started) & 0xFFFF)
        self._set(MC.VOLTAGE_24V, self.supply_mv["v24"])
        self._set(MC.VOLTAGE_5V, self.supply_mv["v5"])
        self._set(MC.VOLTAGE_3V3, self.supply_mv["v3v3"])
        faults = self.supply_faults
        faults |= MC.VOLTAGE_FAULT_COM_A if self.com_reversed["A"] else 0
        faults |= MC.VOLTAGE_FAULT_COM_B if self.com_reversed["B"] else 0
        self._set(MC.VOLTAGE_FAULTS, faults)
        self._set(MC.VOLTAGE_24V_SENSORS, self.supply_mv["v24_sensors"] if self.spec.has_sensor_supply else 0)
        for n, words in self.rgb.items():
            self._set(MC.rgb_registers(n) + MC.RGB_STATE_OFFSET, words[0])
        self._publish_image()
        self._publish_leds()

    def _publish_image(self):
        pass

    def describe(self) -> dict:
        return {"model": self.MODEL, "unit": self.unit, "accepted": self.accepted, "crc": f"0x{self.crc:04X}",
                "link_loss_s": self.link_loss_s, "link_lost": self.link_lost, "frames": self.frames,
                "commits": self.commits, "rgb": {n: list(w) for n, w in self.rgb.items()}}


class Ada16Emulator(_ModuleEmulator):
    """ADA-16: 16 DI + 16 DO. DI 1-16 are the unit's discrete inputs
    (set_input / the `di` prompt command), DO 1-16 its coils (FC5 from
    the controller). A coil whose pulse setting is > 0 drops by itself
    after that many ms; on link loss every output takes the state its
    setting says (OFF / HOLD / ON)."""

    MODEL = MC.MODEL_ADA16

    def __init__(self, bus, unit: int, **kwargs):
        unit_tables = bus.units[int(unit)]
        if len(unit_tables.inputs) < 16:
            unit_tables.inputs.extend([False] * (16 - len(unit_tables.inputs)))
        if len(unit_tables.coils) < 16:
            unit_tables.coils.extend([False] * (16 - len(unit_tables.coils)))
        self.do_faults = 0
        self._pulse_timers = {}
        self.link_loss_applied = []          # [(channel, state code)] of the last link loss, for tests
        super().__init__(bus, unit, **kwargs)

    def set_input(self, channel: int, value: bool):
        self.bus.set_input(self.unit, channel, value)
        with self._lock:
            self._publish()

    def set_do_fault(self, channel: int, faulty: bool = True):
        with self._lock:
            bit = 1 << (channel - 1)
            self.do_faults = (self.do_faults | bit) if faulty else (self.do_faults & ~bit)
            self.io_fault = bool(self.do_faults)
            self._publish()

    def coil(self, channel: int) -> bool:
        return self.bus.units[self.unit].coils[channel - 1]

    def on_write(self, kind, address, value):
        if kind == "coil":
            channel = address + 1
            pulse_ms = self.applied.get(MC.SETTINGS_DO_PULSE_BASE + channel - 1, 0)
            if value and pulse_ms > 0:
                old = self._pulse_timers.pop(channel, None)
                if old is not None:
                    old.cancel()
                timer = threading.Timer(pulse_ms / 1000.0, self._end_pulse, args=(channel,))
                timer.daemon = True
                self._pulse_timers[channel] = timer
                timer.start()
            with self._lock:
                self._publish()
            return
        super().on_write(kind, address, value)

    def _end_pulse(self, channel: int):
        with self.bus._lock:
            self.bus.units[self.unit].coils[channel - 1] = False
        with self._lock:
            self._pulse_timers.pop(channel, None)
            self._publish()

    def _on_link_lost(self):
        applied = []
        coils = self.bus.units[self.unit].coils
        with self.bus._lock:
            for channel in range(1, 17):
                state = self.applied.get(MC.SETTINGS_DO_LINK_LOSS_BASE + channel - 1, MC.LINK_LOSS_OFF)
                if state == MC.LINK_LOSS_ON:
                    coils[channel - 1] = True
                elif state == MC.LINK_LOSS_OFF:
                    coils[channel - 1] = False
                applied.append((channel, state))
        self.link_loss_applied = applied

    def _publish_image(self):
        unit = self.bus.units[self.unit]
        di = sum(1 << i for i, v in enumerate(unit.inputs[:16]) if v)
        do = sum(1 << i for i, v in enumerate(unit.coils[:16]) if v)
        self._set(MC.IMAGE_DI, di)
        self._set(MC.IMAGE_DO_MEASURED, do & ~self.do_faults)
        self._set(MC.IMAGE_DO_COMMANDED, do)
        self._set(MC.IMAGE_DO_FAULTS, self.do_faults)
        self._set(MC.IMAGE_RESERVED, 0)

    def describe(self) -> dict:
        out = super().describe()
        out.update(di=[1 if v else 0 for v in self.bus.units[self.unit].inputs[:16]],
                   do=[1 if v else 0 for v in self.bus.units[self.unit].coils[:16]],
                   pulse_ms=[self.applied.get(MC.SETTINGS_DO_PULSE_BASE + i, 0) for i in range(16)],
                   on_link_loss=[self.applied.get(MC.SETTINGS_DO_LINK_LOSS_BASE + i, 0) for i in range(16)])
        return out


class Karis8Emulator(_ModuleEmulator):
    """KARIS-8: eight analog inputs. set_ai(channel, value) sets the raw
    value the module would measure - uA in 4-20 mA mode, mV in 0-10 V
    mode (the mode comes from the committed settings). The status is
    derived: below 3.6 mA in 4-20 mA mode is an open loop, above the
    range is over range; set_ai_status() forces one (overload, not
    calibrated, converter fault) for a test."""

    MODEL = MC.MODEL_KARIS8
    OPEN_LOOP_UA = 3600
    OVER_RANGE_UA = 20500
    OVER_RANGE_MV = 10500

    def __init__(self, bus, unit: int, **kwargs):
        self.values = {n: 0 for n in range(1, 9)}
        self.forced_status = {}
        super().__init__(bus, unit, **kwargs)

    def mode(self, channel: int) -> int:
        return self.applied.get(MC.SETTINGS_AI_MODE_BASE + channel - 1, MC.AI_MODE_OFF)

    def set_ai(self, channel: int, value: int):
        with self._lock:
            self.values[channel] = max(0, int(value))
            self._publish()

    def set_ai_ma(self, channel: int, milliamps: float):
        self.set_ai(channel, int(round(milliamps * 1000)))

    def set_ai_v(self, channel: int, volts: float):
        self.set_ai(channel, int(round(volts * 1000)))

    def open_loop(self, channel: int, broken: bool = True):
        """A cut 4-20 mA loop: no current at all (and 12 mA when mended)."""
        self.set_ai(channel, 0 if broken else 12000)

    def set_ai_status(self, channel: int, status):
        """Force a status code (None = back to the derived one)."""
        with self._lock:
            if status is None:
                self.forced_status.pop(channel, None)
            else:
                self.forced_status[channel] = int(status)
            self._publish()

    def ai_status(self, channel: int) -> int:
        if channel in self.forced_status:
            return self.forced_status[channel]
        mode, value = self.mode(channel), self.values[channel]
        if mode == MC.AI_MODE_4_20MA:
            if value < self.OPEN_LOOP_UA:
                return MC.AI_STATUS_OPEN_LOOP
            if value > self.OVER_RANGE_UA:
                return MC.AI_STATUS_OVER_RANGE
        elif mode == MC.AI_MODE_0_10V and value > self.OVER_RANGE_MV:
            return MC.AI_STATUS_OVER_RANGE
        return MC.AI_STATUS_OK

    def _on_settings_applied(self):
        self._publish_image()

    def channel_led_colours(self) -> list:
        """AI1-AI8 are RGB parts on FRONT03: dark while the input is OFF
        in the settings, green while it works, amber for "uncalibrated",
        red for an open loop / over range / overload / converter fault."""
        out = []
        for n in range(1, 9):
            if self.mode(n) == MC.AI_MODE_OFF:
                out.append((0, 0, 0, 0))
                continue
            status = self.ai_status(n)
            if status == MC.AI_STATUS_OK:
                out.append(self.LED_OK_COLOUR + (255,))
            elif status == MC.AI_STATUS_UNCALIBRATED:
                out.append(self.LED_WARNING_COLOUR + (255,))
            else:
                out.append(self.LED_FAULT_COLOUR + (255,))
        return out

    def _publish_image(self):
        self._set(MC.IMAGE_DI, 0)
        self._set(MC.IMAGE_DO_MEASURED, 0)
        self._set(MC.IMAGE_DO_COMMANDED, 0)
        self._set(MC.IMAGE_DO_FAULTS, 0)
        self._set(MC.IMAGE_RESERVED, 0)
        for n in range(1, 9):
            value = self.values[n] if self.mode(n) != MC.AI_MODE_OFF else 0
            status = self.ai_status(n)
            self._set(MC.IMAGE_AI_BASE + n - 1, value)
            self._set(MC.IMAGE_AI_STATUS_BASE + n - 1, status)
            self._set(MC.AI_VALUE_BASE + n - 1, value)
            self._set(MC.AI_STATUS_BASE + n - 1, status)

    def describe(self) -> dict:
        out = super().describe()
        out.update(ai=[self.values[n] for n in range(1, 9)], ai_status=[self.ai_status(n) for n in range(1, 9)],
                   mode=[self.mode(n) for n in range(1, 9)],
                   filter_ms=[self.applied.get(MC.SETTINGS_AI_FILTER_BASE + i, 0) for i in range(8)])
        return out


class SecEmulator(_ModuleEmulator):
    """ADA Secure (SEC01 rev. A) on the bench - etap F, "pięć płytek".

    24 supervised lines: the unit's discrete inputs are the CONTACTS
    (set_contact(n, closed)); the line TYPE the controller committed
    (340-363) turns a contact into a line state - NC closed = SECURE,
    NO closed = VIOLATED; EOL/2EOL are read like NC here (the emulator
    has no resistances to measure). set_line_state(n, code) forces
    TAMPER / SHORT / FAULT_OPEN / UNDETERMINED for a test.

    The module is the AUTHORITY: arming, bypasses, the walk test and
    the alarm live here and survive a controller restart. Requests come
    as one FC16 of 400-402 and are acted on when the SEQUENCE word
    changes; the answer goes to 403 (SEC_CMD_RESULT_*). Refusals:
    NOT_READY for an arm with an open or faulted non-bypassed line (and
    for a silence with nothing sounding), UNKNOWN for a zone or line the
    module does not have or a code it does not know, LOCAL while
    `local_hold` is set (a keypad holds the system).

    Alarm flags: only bits 0 (intrusion) and 1 (tamper) are raised - the
    bits above them mean different things in MODULE_REGISTER_MAP.md and
    in module_catalog.py (recorded in POSTEP_GOAL.md as an open
    question), so the emulator does not pick a side. The alarm memory,
    the walk test and the sounder are kept as plain attributes and shown
    in describe().

    A bypass drops when its zone is disarmed (the owner's rule in the
    register map). Everything here is the emulator's assumption about a
    firmware that does not exist; what matters is that the controller
    READS it and ASKS it, never decides for it.
    """

    MODEL = MC.MODEL_SEC
    LED_BYPASS_COLOUR = (255, 180, 0)
    LED_ALARM_COLOUR = (255, 0, 0)

    def __init__(self, bus, unit: int, **kwargs):
        unit_tables = bus.units[int(unit)]
        if len(unit_tables.inputs) < MC.SEC_LINE_COUNT:
            unit_tables.inputs.extend([False] * (MC.SEC_LINE_COUNT - len(unit_tables.inputs)))
        for line in range(MC.SEC_LINE_COUNT):
            unit_tables.inputs[line] = True          # every contact closed: every NC line secure
        self.armed_zones = set()                     # zone numbers (364-387's numbering) currently armed
        self.alarm = False                           # the system is in ALARM
        self.alarm_memory = False
        self.bypassed = set()                        # line numbers
        self.walk_test_zones = set()
        self.sounder_on = False
        self.forced_state = {}                       # line -> SEC_STATE_* (None = from the contact)
        self.local_hold = False                      # a keypad holds the system: every request REFUSED_LOCAL
        self.warmup_remaining = 0
        self.requests = []                           # [(code, argument, sequence, result)] in order
        self._last_sequence = None
        super().__init__(bus, unit, **kwargs)

    # -- the lines ---------------------------------------------------------------------------------

    def line_type(self, line: int) -> int:
        return self.applied.get(MC.SETTINGS_SEC_LINE_TYPE_BASE + line - 1, MC.SEC_LINE_NC)

    def line_zone(self, line: int) -> int:
        return self.applied.get(MC.SETTINGS_SEC_LINE_ZONE_BASE + line - 1, 0)

    def contact_closed(self, line: int) -> bool:
        return bool(self.bus.units[self.unit].inputs[line - 1])

    def line_state(self, line: int) -> int:
        forced = self.forced_state.get(line)
        if forced is not None:
            return forced
        closed = self.contact_closed(line)
        if self.line_type(line) == MC.SEC_LINE_NO:
            return MC.SEC_STATE_VIOLATED if closed else MC.SEC_STATE_SECURE
        return MC.SEC_STATE_SECURE if closed else MC.SEC_STATE_VIOLATED

    def set_contact(self, line: int, closed: bool):
        self.bus.set_input(self.unit, line, bool(closed))
        with self._lock:
            self._watch_lines()
            self._publish()

    def set_line_state(self, line: int, code):
        with self._lock:
            if code is None:
                self.forced_state.pop(line, None)
            else:
                self.forced_state[line] = int(code)
            self._watch_lines()
            self._publish()

    def zones(self) -> set:
        return {self.line_zone(n) for n in range(1, MC.SEC_LINE_COUNT + 1)} - {0}

    def _lines_of(self, zone: int) -> list:
        """The lines of `zone`; 0 = every line that belongs to any zone."""
        return [n for n in range(1, MC.SEC_LINE_COUNT + 1)
                if self.line_zone(n) and (zone == 0 or self.line_zone(n) == zone)]

    def _not_ready(self, zone: int) -> list:
        return [n for n in self._lines_of(zone)
                if n not in self.bypassed and self.line_state(n) != MC.SEC_STATE_SECURE]

    def _watch_lines(self):
        """An armed zone with a non-bypassed line that is not SECURE
        alarms - unless that zone is in a walk test. Called under the
        lock whenever a line or the arming changed."""
        if self.alarm:
            return
        for zone in self.armed_zones:
            if zone in self.walk_test_zones:
                continue
            if self._not_ready(zone):
                self.alarm = True
                self.alarm_memory = True
                self.sounder_on = True
                return

    # -- the requests (400-403) ------------------------------------------------------------------

    def on_write(self, kind, address, value):
        if kind == "register" and address == MC.COMMAND_SEC_SEQUENCE:
            holding = self.bus.units[self.unit].holding
            with self._lock:
                if value == self._last_sequence:
                    return                            # the same sequence again is not a new request
                self._last_sequence = value
                code, argument = holding[MC.COMMAND_SEC_CODE], holding[MC.COMMAND_SEC_ARGUMENT]
                result = self._act(code, argument)
                holding[MC.COMMAND_SEC_RESULT] = result
                self.requests.append((code, argument, value, result))
                self._watch_lines()
                self._publish()
            return
        if kind == "register" and address in (MC.COMMAND_SEC_CODE, MC.COMMAND_SEC_ARGUMENT):
            return
        super().on_write(kind, address, value)

    def _act(self, code: int, argument: int) -> int:
        if self.local_hold:
            return MC.SEC_CMD_RESULT_REFUSED_LOCAL
        if code not in MC.SEC_CMD_NAMES or code == MC.SEC_CMD_NONE:
            return MC.SEC_CMD_RESULT_REFUSED_UNKNOWN
        if code in MC.SEC_CMD_ZONE_SCOPED and argument != 0 and argument not in self.zones():
            return MC.SEC_CMD_RESULT_REFUSED_UNKNOWN
        if code in MC.SEC_CMD_LINE_SCOPED and not 1 <= argument <= MC.SEC_LINE_COUNT:
            return MC.SEC_CMD_RESULT_REFUSED_UNKNOWN
        targets = {argument} if argument else self.zones()
        if code in (MC.SEC_CMD_ARM_FULL, MC.SEC_CMD_ARM_NIGHT):
            if self.warmup_remaining > 0 or self._not_ready(argument):
                return MC.SEC_CMD_RESULT_REFUSED_NOT_READY
            self.armed_zones |= targets
        elif code == MC.SEC_CMD_DISARM:
            self.armed_zones -= targets
            # A bypass holds for one arming cycle: it drops with the disarm.
            self.bypassed -= set(self._lines_of(argument))
            self.walk_test_zones -= targets
            if not self.armed_zones:
                self.alarm = False
                self.sounder_on = False
        elif code == MC.SEC_CMD_BYPASS_LINE:
            self.bypassed.add(argument)
        elif code == MC.SEC_CMD_UNBYPASS_LINE:
            self.bypassed.discard(argument)
        elif code == MC.SEC_CMD_WALK_TEST_START:
            self.walk_test_zones |= targets
        elif code == MC.SEC_CMD_WALK_TEST_STOP:
            self.walk_test_zones -= targets
        elif code == MC.SEC_CMD_SILENCE:
            if not self.sounder_on:
                return MC.SEC_CMD_RESULT_REFUSED_NOT_READY
            self.sounder_on = False
        elif code == MC.SEC_CMD_CLEAR_ALARM_MEMORY:
            self.alarm_memory = False
        return MC.SEC_CMD_RESULT_ACCEPTED

    # -- the image -----------------------------------------------------------------------------------

    def system_state(self) -> int:
        if self.alarm:
            return MC.SEC_SYSTEM_ALARM
        return MC.SEC_SYSTEM_ARMED if self.armed_zones else MC.SEC_SYSTEM_DISARMED

    def alarm_flags(self) -> int:
        flags = MC.SEC_ALARM_INTRUSION if self.alarm else 0
        if any(self.line_state(n) == MC.SEC_STATE_TAMPER for n in range(1, MC.SEC_LINE_COUNT + 1)):
            flags |= MC.SEC_ALARM_TAMPER
        return flags

    def _publish_image(self):
        self._set(MC.IMAGE_SEC_SYSTEM_STATE, self.system_state())
        self._set(MC.IMAGE_SEC_ALARM_FLAGS, self.alarm_flags())
        low = sum(1 << (n - 1) for n in self.bypassed if n <= 16)
        high = sum(1 << (n - 17) for n in self.bypassed if n > 16)
        self._set(MC.IMAGE_SEC_BYPASS_LOW, low)
        self._set(MC.IMAGE_SEC_BYPASS_HIGH, high)
        self._set(MC.IMAGE_SEC_WARMUP_REMAINING, self.warmup_remaining)
        for n in range(1, MC.SEC_LINE_COUNT + 1):
            self._set(MC.IMAGE_SEC_LINE_STATE_BASE + n - 1, self.line_state(n))
        for i in range(MC.SEC_SOUNDER_COUNT):
            self._set(MC.IMAGE_SEC_SOUNDER_STATUS_BASE + i, MC.SEC_OUTPUT_OK)
        for i in range(MC.SEC_DETECTOR_SUPPLY_COUNT):
            self._set(MC.IMAGE_SEC_DETECTOR_SUPPLY_BASE + i, MC.SEC_OUTPUT_OK)
        self._set(MC.IMAGE_SEC_RELAY_BASE, 1 if self.alarm else 0)
        self._set(MC.IMAGE_SEC_RELAY_BASE + 1, 1 if self.armed_zones else 0)

    def _on_settings_applied(self):
        with self._lock:
            self.warmup_remaining = 0
            self._watch_lines()
        self._publish_image()

    def _tick(self):
        super()._tick()
        with self._lock:
            self._watch_lines()
            self._publish_image()

    def channel_led_colours(self) -> list:
        """One RGB part per line (FRONT04): dark for a line of no zone,
        amber while bypassed, green while secure, red otherwise."""
        out = []
        for n in range(1, MC.SEC_LINE_COUNT + 1):
            if self.line_zone(n) == 0:
                out.append((0, 0, 0, 0))
            elif n in self.bypassed:
                out.append(self.LED_BYPASS_COLOUR + (255,))
            elif self.line_state(n) == MC.SEC_STATE_SECURE:
                out.append(self.LED_OK_COLOUR + (255,))
            else:
                out.append(self.LED_ALARM_COLOUR + (255,))
        return out

    def describe(self) -> dict:
        out = super().describe()
        out.update(system_state=MC.SEC_SYSTEM_STATE_NAMES.get(self.system_state()),
                   armed_zones=sorted(self.armed_zones), alarm=self.alarm, alarm_memory=self.alarm_memory,
                   sounder_on=self.sounder_on, bypassed=sorted(self.bypassed),
                   walk_test_zones=sorted(self.walk_test_zones), local_hold=self.local_hold,
                   lines={n: MC.SEC_STATE_NAMES[self.line_state(n)] for n in range(1, MC.SEC_LINE_COUNT + 1)
                          if self.line_zone(n)},
                   requests=len(self.requests))
        return out
