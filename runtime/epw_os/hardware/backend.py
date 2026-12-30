"""The hardware interface CoreBoardService drives, and the CORE01 rev. D
pin and chip map it is written against (shared/docs/CORE01_BOARD.md).

A backend knows HOW to reach a pin or a chip; what to do with the values
(thresholds, fan curve, alarms, LED rules) is the service's business,
so the same service runs unchanged on the real board and on the fake.
Every method here may raise HardwareUnavailable (the backend cannot be
used on this machine at all) from open(), and SensorError from a read
that failed (a chip that did not answer, a CRC that did not match).
"""


class HardwareUnavailable(Exception):
    """This machine cannot drive the board: not a Raspberry Pi, or the
    optional libraries (gpiod, smbus2) are not installed. A startup
    issue, never a crash."""


class SensorError(Exception):
    """One reading failed. The service keeps the last value, marks the
    tag BAD and - for the temperature sensor - runs the fan at full
    speed."""


# --- CORE01 rev. D, Raspberry Pi 5 header (BCM numbering) ---------------------------------
# PROPOSAL from the board design (2026-12); nothing here is confirmed on
# hardware yet. The serial port names of the two RS-485 buses are NOT
# here - they are in the project (modbus_bus.port / modbus_bus_b.port).
PINS = {
    "WD_KICK": 17,          # output: >= 20 (nominal 50) level changes per second keep the board's watchdog quiet
    "PWR_OK_N": 27,         # input: 0 = 24 V fine, 1 = 24 V below ~19.3 V, a few ms left
    "BATTERY": 4,           # input: 0 = running from the battery
    "BUTTON": 26,           # input: 0 = pressed
    "LED_NET": 22,          # outputs: 1 = lit
    "LED_ALARM": 23,
    "LED_STUDIO": 5,
    "LED_TEMP": 6,
    "LED_BUS_A": 13,
    "LED_BUS_B": 19,
    "FAN_PWM": 12,          # hardware PWM, INVERTED: 0 % duty = full speed
    "FAN_TACH": 16,         # input: 2 pulses per revolution
    "SC16IS752_IRQ": 25,    # the dual UART's interrupt (the kernel overlay's business, not ours)
    "SC16IS752_RESET": 24,  # the dual UART's reset (idem)
}
STATUS_LEDS = ("NET", "ALARM", "STUDIO", "TEMP", "BUS_A", "BUS_B")
RGB_COUNT = 4

I2C_BUS_SENSORS = 1         # SHT41, INA237, ADS1015
I2C_BUS_RGB = 3             # LP5012 (dtoverlay=i2c3-pi5,pins_14_15)
ADDR_SHT41 = 0x44
ADDR_INA237 = 0x40
ADDR_ADS1015 = 0x48
ADDR_LP5012 = 0x14

INA237_SHUNT_OHMS = 0.010   # the 10 mOhm shunt in the 24 V branch
ADS1015_DIVIDER = 2.0       # 1:2 dividers on both measured rails
FAN_PULSES_PER_REV = 2
FAN_PWM_PERIOD_NS = 40_000  # 25 kHz


class HardwareBackend:
    """What CoreBoardService needs. Subclasses implement every method;
    the defaults below are the "nothing connected" behaviour so a
    partial backend still runs."""

    name = "none"

    def open(self):
        """Claims the pins and opens the buses. Raises HardwareUnavailable."""

    def close(self):
        pass

    # -- digital ----------------------------------------------------------------------------

    def kick_watchdog(self):
        """One level change on WD_KICK."""

    def read_inputs(self) -> dict:
        """{"power_ok": bool, "on_battery": bool, "button": bool} - already
        in their logical sense (True = 24 V fine / on battery / pressed)."""
        return {"power_ok": True, "on_battery": False, "button": False}

    def set_power_callback(self, callback):
        """callback(power_ok: bool), called from the backend's own thread
        the moment PWR_OK_N changes level - an edge event, not a poll: a
        few milliseconds are all there is (review 912dcba, point 5). The
        default keeps it for subclasses that deliver edges."""
        self._power_callback = callback

    def set_led(self, name: str, on: bool):
        """One of STATUS_LEDS."""

    def read_leds(self) -> dict:
        """{name: bool} for STATUS_LEDS, READ BACK from the pins (the
        driven level of each output line), not remembered from set_led():
        the screen shows what the pin says, never what we meant to set
        (etap H, rozszerzenie). Raises OSError when the read fails."""
        raise OSError("this backend cannot read its LED pins back")

    # -- RGB (LP5012) ------------------------------------------------------------------------

    def set_rgb(self, index: int, red: int, green: int, blue: int, brightness: int):
        """LED 1-4, colour 0-255 each, brightness 0-255."""

    def read_rgb(self) -> dict:
        """{1..4: (red, green, blue, brightness)} READ BACK from the
        LP5012's OUTx_COLOR / LEDx_BRIGHTNESS registers - the colour the
        chip drives, not the one last written. Raises OSError when the
        chip does not answer (no CORE_OK yet, a bus fault)."""
        raise OSError("this backend cannot read the LED driver back")

    def rgb_needs_init(self) -> bool:
        """True when the LED driver lost its configuration (the board's
        watchdog resets it) and every LED has to be written again."""
        return False

    def rgb_init(self) -> bool:
        """Puts the LED driver into operation (after power-up or a reset).
        False when the chip did not answer - it is powered from the
        board's CORE_OK, i.e. from the watchdog's own output, so it is
        dead until the kicks have been running for a moment; the service
        simply tries again later. Never raises for that."""
        return True

    # -- fan --------------------------------------------------------------------------------

    def set_fan(self, speed: float):
        """0.0 (off) .. 1.0 (full). The backend handles the inverted PWM."""

    def read_fan_rpm(self):
        """Revolutions per minute from the tach, or None when unknown."""
        return None

    # -- sensors ------------------------------------------------------------------------------

    def read_sht41(self) -> tuple:
        """(temperature C, relative humidity %). Raises SensorError."""
        raise SensorError("no SHT41")

    def read_ina237(self) -> tuple:
        """(24 V bus voltage V, current A, die temperature C). Raises SensorError."""
        raise SensorError("no INA237")

    def read_ads1015(self, channel: int) -> float:
        """Rail voltage of channel 0 (5 V) or 1 (3.3 V), dividers undone. Raises SensorError."""
        raise SensorError("no ADS1015")
