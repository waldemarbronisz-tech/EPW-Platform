"""The in-memory board: what the tests and the bench drive the service
with. Every reading is a value a test sets; every output is recorded so
a test can look at it. Nothing here touches the machine it runs on."""
import time

from epw_os.hardware.backend import HardwareBackend, RGB_COUNT, STATUS_LEDS, SensorError


class FakeBackend(HardwareBackend):
    name = "fake"

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.opened = False
        self.inputs = {"power_ok": True, "on_battery": False, "button": False}
        self.sht41 = (25.0, 40.0)          # or an Exception instance -> raised by read_sht41()
        self.ina237 = (24.0, 0.5, 35.0)    # idem
        self.ads1015 = {0: 5.0, 1: 3.3}    # idem (one value may be an Exception)
        self.fan_speed = None
        self.fan_rpm = 3000                # None = unknown; a callable(speed) -> rpm also works
        self.leds = {name: False for name in STATUS_LEDS}
        self.led_writes = []
        self.rgb = {n: None for n in range(1, RGB_COUNT + 1)}
        self.rgb_writes = []
        self.kicks = []                    # clock() of every level change on WD_KICK
        self.rgb_lost = False              # a test sets it: "the watchdog reset the LED driver"
        self.rgb_inits = 0
        self._power_callback = None
        # Read-back (etap H): by default the pins and the chip report what
        # was written. A test sets `readback_leds` / `readback_rgb` to
        # something ELSE to prove the screen follows the reading, not the
        # intent - or to an Exception to make the read fail.
        self.readback_leds = None
        self.readback_rgb = None

    def open(self):
        self.opened = True

    def trigger_power(self, power_ok: bool):
        """The PWR_OK_N edge event: the input changes and the service's
        callback fires at once, as the real backend's gpiod thread does."""
        self.inputs["power_ok"] = bool(power_ok)
        if self._power_callback is not None:
            self._power_callback(bool(power_ok))

    def close(self):
        self.opened = False

    def kick_watchdog(self):
        self.kicks.append(self.clock())

    def kicks_since(self, t0) -> int:
        return len([k for k in self.kicks if k >= t0])

    def read_inputs(self) -> dict:
        return dict(self.inputs)

    def set_led(self, name: str, on: bool):
        self.leds[name] = bool(on)
        self.led_writes.append((name, bool(on)))

    def read_leds(self) -> dict:
        if isinstance(self.readback_leds, Exception):
            raise self.readback_leds
        return dict(self.readback_leds if self.readback_leds is not None else self.leds)

    def set_rgb(self, index: int, red: int, green: int, blue: int, brightness: int):
        self.rgb[index] = (red, green, blue, brightness)
        self.rgb_writes.append((index, red, green, blue, brightness))

    def read_rgb(self) -> dict:
        if isinstance(self.readback_rgb, Exception):
            raise self.readback_rgb
        source = self.readback_rgb if self.readback_rgb is not None else self.rgb
        return {n: (tuple(v) if v is not None else (0, 0, 0, 0)) for n, v in source.items()}

    def rgb_needs_init(self) -> bool:
        return self.rgb_lost

    def rgb_init(self) -> bool:
        self.rgb_lost = False
        self.rgb_inits += 1
        self.rgb = {n: None for n in self.rgb}
        return True

    def set_fan(self, speed: float):
        self.fan_speed = max(0.0, min(1.0, float(speed)))

    def read_fan_rpm(self):
        return self.fan_rpm(self.fan_speed or 0.0) if callable(self.fan_rpm) else self.fan_rpm

    @staticmethod
    def _value(value):
        if isinstance(value, Exception):
            raise value
        return value

    def read_sht41(self) -> tuple:
        return self._value(self.sht41)

    def read_ina237(self) -> tuple:
        return self._value(self.ina237)

    def read_ads1015(self, channel: int) -> float:
        if channel not in self.ads1015:
            raise SensorError(f"no ADS1015 channel {channel}")
        return self._value(self.ads1015[channel])
