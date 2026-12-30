"""CORE01 rev. D on a Raspberry Pi 5 - the real backend.

NOT CHECKED ON HARDWARE (2026-12: neither the board nor its firmware
exist yet). Written from the board description and the chips' data
sheets; every register below is to be confirmed on the first board.
Register references:
  SHT41   Sensirion SHT4x data sheet: command 0xFD (high precision), 6
          bytes back (T, CRC, RH, CRC), CRC-8 poly 0x31 init 0xFF,
          T = -45 + 175 * raw / 65535, RH = -6 + 125 * raw / 65535.
  INA237  TI INA237 data sheet: CONFIG 0x00 (bit 4 ADCRANGE = 1: +-40.96
          mV, 1.25 uV/LSB), ADC_CONFIG 0x01 (MODE 0xF continuous, AVG 64),
          VSHUNT 0x04 (signed), VBUS 0x05 (3.125 mV/LSB), DIETEMP 0x06
          (bits 15:4, 125 mC/LSB), DEVICE_ID 0x3F.
  ADS1015 TI ADS1015 data sheet: conversion 0x00 (12 bits in 15:4), config
          0x01: OS | MUX AINx/GND | PGA +-4.096 V (2 mV/LSB) | single shot |
          1600 SPS | comparator off.
  LP5012  TI LP5012 data sheet: DEVICE_CONFIG0 0x00 (bit 6 Chip_EN),
          DEVICE_CONFIG1 0x01, LED0..3_BRIGHTNESS 0x07..0x0A,
          OUT0..OUT11_COLOR 0x0B..0x16 (LED n = OUT 3n, 3n+1, 3n+2 = R, G,
          B), RESET 0x17 (write 0xFF). Its EN pin hangs on CORE_OK - the
          board watchdog's own output - so the chip is dead until EPW OS
          has been kicking WD_KICK for a while (first I2C access 500 us
          after EN rises): open() never touches it, rgb_init() reports
          False instead of raising, and the service retries later
          (review 912dcba, point 2).

System libraries, both OPTIONAL and imported only in open() (runtime/
requirements-rpi5.txt): `gpiod` (libgpiod 2.x Python bindings - pins),
`smbus2` (I2C). The fan PWM goes through the kernel's sysfs PWM interface
(dtoverlay=pwm,pin=12,func=4). Without them open() raises
HardwareUnavailable and EPW OS runs without the board, saying so in a
startup issue.
"""
import os
import threading
import time
from pathlib import Path

from epw_os.hardware.backend import (ADDR_ADS1015, ADDR_INA237, ADDR_LP5012, ADDR_SHT41, ADS1015_DIVIDER,
                                     FAN_PULSES_PER_REV, FAN_PWM_PERIOD_NS, I2C_BUS_RGB, I2C_BUS_SENSORS,
                                     INA237_SHUNT_OHMS, PINS, RGB_COUNT, STATUS_LEDS, HardwareBackend,
                                     HardwareUnavailable, SensorError)

GPIO_CHIP_LABEL = "pinctrl-rp1"          # the Pi 5's GPIO controller, whatever /dev/gpiochipN it is today (to confirm)

# SHT41
SHT41_MEASURE_HIGH_PRECISION = 0xFD
SHT41_SOFT_RESET = 0x94
SHT41_MEASURE_TIME_S = 0.010

# INA237
INA237_REG_CONFIG, INA237_REG_ADC_CONFIG = 0x00, 0x01
INA237_REG_VSHUNT, INA237_REG_VBUS, INA237_REG_DIETEMP = 0x04, 0x05, 0x06
INA237_REG_DEVICE_ID = 0x3F
INA237_CONFIG_ADCRANGE_40MV = 0x0010
INA237_ADC_CONFIG_CONTINUOUS_AVG64 = 0xFB6B     # MODE 0xF, VBUSCT/VSHCT/VTCT 1052 us, AVG 64
INA237_VSHUNT_LSB_V = 1.25e-6                   # ADCRANGE = 1
INA237_VBUS_LSB_V = 3.125e-3
INA237_DIETEMP_LSB_C = 0.125
INA237_EXPECTED_DEVICE_ID = 0x2370              # upper 12 bits: device id; a mismatch is a WARNING, never a stop

# ADS1015
ADS1015_REG_CONVERSION, ADS1015_REG_CONFIG = 0x00, 0x01
ADS1015_CONFIG_SINGLE = 0x8000 | 0x0200 | 0x0100 | 0x0080 | 0x0003   # OS | PGA +-4.096 V | single | 1600 SPS | comp off
ADS1015_MUX = {0: 0x4000, 1: 0x5000, 2: 0x6000, 3: 0x7000}           # AINx / GND
ADS1015_LSB_V = 0.002
ADS1015_CONVERSION_TIME_S = 0.002

# LP5012
LP5012_REG_DEVICE_CONFIG0, LP5012_REG_DEVICE_CONFIG1 = 0x00, 0x01
LP5012_REG_LED0_BRIGHTNESS = 0x07
LP5012_REG_OUT0_COLOR = 0x0B
LP5012_REG_RESET = 0x17
LP5012_CHIP_EN = 0x40
LP5012_CONFIG1_DEFAULT = 0x3C                   # log scale, power save, auto increment, PWM dithering

# The RP1's PWM block that `dtoverlay=pwm,pin=12,func=4` drives GPIO12 from
# - the Pi 5 has a SECOND PWM block for its own cooling fan, so the chip is
# picked by this device name, never by /sys/class/pwm order (review
# 912dcba, point 7). To confirm on the first board: `readlink -f
# /sys/class/pwm/pwmchip*/device`.
RP1_PWM0_DEVICE = "1f00098000.pwm"
SYS_CLASS_PWM = Path("/sys/class/pwm")


def sht4x_crc(data: bytes) -> int:
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def decode_sht4x(frame: bytes) -> tuple:
    """(temperature C, humidity %) from the six bytes, CRCs checked."""
    if len(frame) < 6:
        raise SensorError(f"SHT41: {len(frame)} of 6 bytes")
    if sht4x_crc(frame[0:2]) != frame[2] or sht4x_crc(frame[3:5]) != frame[5]:
        raise SensorError("SHT41: CRC mismatch")
    t_raw = (frame[0] << 8) | frame[1]
    rh_raw = (frame[3] << 8) | frame[4]
    temperature = -45.0 + 175.0 * t_raw / 65535.0
    humidity = max(0.0, min(100.0, -6.0 + 125.0 * rh_raw / 65535.0))
    return temperature, humidity


def ina237_values(vshunt_raw: int, vbus_raw: int, dietemp_raw: int) -> tuple:
    """(bus V, current A, die temperature C) from the three raw registers."""
    if vshunt_raw & 0x8000:
        vshunt_raw -= 0x10000
    current = vshunt_raw * INA237_VSHUNT_LSB_V / INA237_SHUNT_OHMS
    temperature = (dietemp_raw >> 4) * INA237_DIETEMP_LSB_C
    if dietemp_raw & 0x8000:
        temperature = ((dietemp_raw >> 4) - 0x1000) * INA237_DIETEMP_LSB_C
    return vbus_raw * INA237_VBUS_LSB_V, current, temperature


def ads1015_volts(raw: int) -> float:
    """The conversion register -> volts at the ADC input (12-bit signed, left-justified)."""
    value = raw >> 4
    if value & 0x800:
        value -= 0x1000
    return value * ADS1015_LSB_V


def fan_duty_ns(speed: float) -> int:
    """Inverted PWM: 0 % duty = full speed, 100 % = stopped."""
    speed = max(0.0, min(1.0, float(speed)))
    return int(round((1.0 - speed) * FAN_PWM_PERIOD_NS))


def select_pwm_chip(sys_class_pwm=SYS_CLASS_PWM, device_name: str = RP1_PWM0_DEVICE):
    """The pwmchip whose `device` is the RP1 PWM block behind GPIO12, or
    None. `device` is a symlink on a real system; a plain file holding the
    path is accepted too (tests on a filesystem without symlinks)."""
    root = Path(sys_class_pwm)
    try:
        chips = sorted(root.glob("pwmchip*"))
    except OSError:
        return None
    for chip in chips:
        link = chip / "device"
        try:
            target = os.path.realpath(str(link)) if link.is_symlink() else link.read_text().strip()
        except OSError:
            continue
        if Path(target).name == device_name or target.rstrip("/").endswith(device_name):
            return chip
    return None


class Core01Backend(HardwareBackend):
    name = "CORE01-D"

    def __init__(self, sensors_bus: int = I2C_BUS_SENSORS, rgb_bus: int = I2C_BUS_RGB, pwm_chip: str = None):
        self.sensors_bus, self.rgb_bus, self.pwm_chip = sensors_bus, rgb_bus, pwm_chip
        self._gpiod = None
        self._lines = None
        self._tach_request = None
        self._power_request = None
        self._power_callback = None
        self._i2c = None
        self._i2c_rgb = None
        self._pwm_dir = None
        self._wd_level = False
        self._tach_pulses = 0
        self._tach_window = (time.monotonic(), 0)
        self._threads = []
        self._running = False
        self._lock = threading.RLock()

    # -- lifecycle ----------------------------------------------------------------------------

    def open(self):
        """Claims the pins, opens the I2C buses, starts the INA237, takes
        the fan PWM. Deliberately NOT here: the RGB driver - it has no
        power until the watchdog runs (see the module docstring)."""
        if os.name != "posix":
            raise HardwareUnavailable("the CORE01 board can only be driven from Linux on the Raspberry Pi")
        try:
            import gpiod  # noqa: F401 - optional, libgpiod 2.x bindings
            from gpiod.line import Bias, Direction, Edge, Value  # noqa: F401
        except ImportError as e:
            raise HardwareUnavailable("the CORE01 board needs the 'gpiod' package (libgpiod 2 Python bindings) - "
                                      "pip install -r requirements-rpi5.txt") from e
        try:
            import smbus2  # noqa: F401 - optional
        except ImportError as e:
            raise HardwareUnavailable("the CORE01 board needs the 'smbus2' package - "
                                      "pip install -r requirements-rpi5.txt") from e
        self._gpiod = gpiod
        chip_path = self._find_gpio_chip()
        outputs = ["WD_KICK"] + [f"LED_{name}" for name in STATUS_LEDS]
        config = {PINS[name]: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
                  for name in outputs}
        config[PINS["BATTERY"]] = gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP)
        config[PINS["BUTTON"]] = gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP)
        self._lines = gpiod.request_lines(chip_path, consumer="epw-os", config=config)
        # PWR_OK_N on its own request with edge detection: a few ms are all
        # there is when the 24 V goes, so its thread fires the callback the
        # moment the level changes (review 912dcba, point 5).
        self._power_request = gpiod.request_lines(
            chip_path, consumer="epw-os-power",
            config={PINS["PWR_OK_N"]: gpiod.LineSettings(direction=Direction.INPUT, edge_detection=Edge.BOTH)})
        self._tach_request = gpiod.request_lines(
            chip_path, consumer="epw-os-fan",
            config={PINS["FAN_TACH"]: gpiod.LineSettings(direction=Direction.INPUT, edge_detection=Edge.RISING)})
        self._i2c = smbus2.SMBus(self.sensors_bus)
        self._i2c_rgb = smbus2.SMBus(self.rgb_bus)
        self._init_ina237()
        self._open_pwm()
        self._running = True
        for target, name in ((self._tach_loop, "CORE01-tach"), (self._power_loop, "CORE01-power")):
            thread = threading.Thread(target=target, daemon=True, name=name)
            thread.start()
            self._threads.append(thread)

    def close(self):
        """Releases everything - with the fan at FULL speed first: a stopped
        program must never leave the cabinet without cooling (review
        912dcba, point 6; the service unit's ExecStopPost does the same
        after a crash)."""
        self._running = False
        try:
            self._write_pwm(fan_duty_ns(1.0))
        except OSError:
            pass
        for request in (self._tach_request, self._power_request, self._lines):
            try:
                if request is not None:
                    request.release()
            except Exception:  # noqa: BLE001 - closing, nothing to do about it
                pass
        for bus in (self._i2c, self._i2c_rgb):
            try:
                if bus is not None:
                    bus.close()
            except Exception:  # noqa: BLE001
                pass
        self._lines = self._tach_request = self._power_request = self._i2c = self._i2c_rgb = None

    @staticmethod
    def _find_gpio_chip() -> str:
        """The chip labelled pinctrl-rp1 (the Pi 5's GPIO header). None
        found: a WARNING and the chip with the most lines - the label is
        "to confirm", never a reason not to start."""
        import gpiod
        from epw_os.core.logging import log
        best, best_lines = None, -1
        for path in sorted(Path("/dev").glob("gpiochip*")):
            try:
                with gpiod.Chip(str(path)) as chip:
                    info = chip.get_info()
                    if info.label == GPIO_CHIP_LABEL:
                        return str(path)
                    if info.num_lines > best_lines:
                        best, best_lines = str(path), info.num_lines
            except OSError:
                continue
        if best is None:
            raise HardwareUnavailable("no GPIO chip at all (/dev/gpiochip*) - is this a Raspberry Pi?")
        log.warning(f"CORE01: no GPIO chip labelled {GPIO_CHIP_LABEL!r} - using {best} ({best_lines} lines); "
                    f"confirm the pin mapping on this system")
        return best

    # -- digital ------------------------------------------------------------------------------

    def _set(self, name: str, on: bool):
        from gpiod.line import Value
        self._lines.set_value(PINS[name], Value.ACTIVE if on else Value.INACTIVE)

    def _get(self, name: str) -> bool:
        from gpiod.line import Value
        return self._lines.get_value(PINS[name]) == Value.ACTIVE

    def _power_ok(self) -> bool:
        from gpiod.line import Value
        return self._power_request.get_value(PINS["PWR_OK_N"]) != Value.ACTIVE     # 1 = 24 V below threshold

    def kick_watchdog(self):
        with self._lock:
            self._wd_level = not self._wd_level
            self._set("WD_KICK", self._wd_level)

    def read_inputs(self) -> dict:
        return {"power_ok": self._power_ok(),
                "on_battery": not self._get("BATTERY"),    # 0 = on battery
                "button": not self._get("BUTTON")}         # 0 = pressed

    def set_power_callback(self, callback):
        self._power_callback = callback

    def _power_loop(self):
        while self._running:
            try:
                if self._power_request.wait_edge_events(0.5):
                    self._power_request.read_edge_events()
                    callback = self._power_callback
                    if callback is not None:
                        callback(self._power_ok())
            except Exception:  # noqa: BLE001 - a released request while closing
                if self._running:
                    time.sleep(0.5)

    def set_led(self, name: str, on: bool):
        self._set(f"LED_{name}", on)

    def read_leds(self) -> dict:
        """The driven level of each LED output line (gpiod returns the
        value an output is driven to) - what the pin says, not what
        set_led() was last told."""
        with self._lock:
            return {name: self._get(f"LED_{name}") for name in STATUS_LEDS}

    # -- RGB ----------------------------------------------------------------------------------

    def rgb_init(self) -> bool:
        try:
            with self._lock:
                self._i2c_rgb.write_byte_data(ADDR_LP5012, LP5012_REG_RESET, 0xFF)
                time.sleep(0.002)
                self._i2c_rgb.write_byte_data(ADDR_LP5012, LP5012_REG_DEVICE_CONFIG0, LP5012_CHIP_EN)
                self._i2c_rgb.write_byte_data(ADDR_LP5012, LP5012_REG_DEVICE_CONFIG1, LP5012_CONFIG1_DEFAULT)
            return True
        except OSError:
            return False                 # no power yet (CORE_OK low) or a bus fault: the service retries

    def rgb_needs_init(self) -> bool:
        try:
            with self._lock:
                return not (self._i2c_rgb.read_byte_data(ADDR_LP5012, LP5012_REG_DEVICE_CONFIG0) & LP5012_CHIP_EN)
        except OSError:
            return True

    def set_rgb(self, index: int, red: int, green: int, blue: int, brightness: int):
        if not 1 <= index <= RGB_COUNT:
            raise ValueError(f"RGB LED {index} does not exist")
        n = index - 1
        with self._lock:
            self._i2c_rgb.write_i2c_block_data(ADDR_LP5012, LP5012_REG_OUT0_COLOR + 3 * n,
                                               [int(red) & 0xFF, int(green) & 0xFF, int(blue) & 0xFF])
            self._i2c_rgb.write_byte_data(ADDR_LP5012, LP5012_REG_LED0_BRIGHTNESS + n, int(brightness) & 0xFF)

    def read_rgb(self) -> dict:
        """OUTx_COLOR (12 bytes from 0x0B) and LEDx_BRIGHTNESS (4 bytes from
        0x07) read back from the LP5012 - the colour the chip drives. With
        CORE_OK low the chip is unpowered and the read raises OSError,
        which is the honest answer (the LEDs are dark and nobody can
        confirm it)."""
        with self._lock:
            colours = self._i2c_rgb.read_i2c_block_data(ADDR_LP5012, LP5012_REG_OUT0_COLOR, 3 * RGB_COUNT)
            levels = self._i2c_rgb.read_i2c_block_data(ADDR_LP5012, LP5012_REG_LED0_BRIGHTNESS, RGB_COUNT)
        return {n + 1: (colours[3 * n], colours[3 * n + 1], colours[3 * n + 2], levels[n]) for n in range(RGB_COUNT)}

    # -- fan ----------------------------------------------------------------------------------

    def _open_pwm(self):
        chip = Path(self.pwm_chip) if self.pwm_chip else select_pwm_chip()
        if chip is None:
            found = [str(p) for p in sorted(SYS_CLASS_PWM.glob("pwmchip*"))] if SYS_CLASS_PWM.exists() else []
            raise HardwareUnavailable(f"no PWM chip for device {RP1_PWM0_DEVICE} (dtoverlay=pwm,pin=12,func=4 missing?); "
                                      f"found: {found or 'none'}")
        channel = chip / "pwm0"
        try:
            if not channel.exists():
                (chip / "export").write_text("0")
                time.sleep(0.1)
            (channel / "period").write_text(str(FAN_PWM_PERIOD_NS))
            self._pwm_dir = channel
            self._write_pwm(fan_duty_ns(1.0))          # full speed until the service says otherwise
            (channel / "enable").write_text("1")
        except OSError as e:
            raise HardwareUnavailable(f"PWM channel {channel} cannot be driven: {e}") from e

    def _write_pwm(self, duty_ns: int):
        if self._pwm_dir is not None:
            (Path(self._pwm_dir) / "duty_cycle").write_text(str(int(duty_ns)))

    def set_fan(self, speed: float):
        self._write_pwm(fan_duty_ns(speed))

    def _tach_loop(self):
        while self._running:
            try:
                if self._tach_request.wait_edge_events(0.5):
                    events = self._tach_request.read_edge_events()
                    with self._lock:
                        self._tach_pulses += len(events)
            except Exception:  # noqa: BLE001 - a released request while closing
                if self._running:
                    time.sleep(0.5)

    def read_fan_rpm(self):
        with self._lock:
            now = time.monotonic()
            since, pulses_then = self._tach_window
            elapsed = now - since
            if elapsed < 0.5:
                return None
            pulses = self._tach_pulses - pulses_then
            self._tach_window = (now, self._tach_pulses)
        return pulses / FAN_PULSES_PER_REV / elapsed * 60.0

    # -- sensors --------------------------------------------------------------------------------

    def _init_ina237(self):
        from epw_os.core.logging import log
        try:
            device_id = self._read_word_be(ADDR_INA237, INA237_REG_DEVICE_ID)
            if (device_id & 0xFFF0) != (INA237_EXPECTED_DEVICE_ID & 0xFFF0):
                log.warning(f"CORE01: INA237 device id 0x{device_id:04X}, expected 0x{INA237_EXPECTED_DEVICE_ID:04X} - "
                            f"to confirm; the readings are taken anyway")
            self._write_word_be(ADDR_INA237, INA237_REG_CONFIG, INA237_CONFIG_ADCRANGE_40MV)
            self._write_word_be(ADDR_INA237, INA237_REG_ADC_CONFIG, INA237_ADC_CONFIG_CONTINUOUS_AVG64)
        except OSError as e:
            log.error(f"CORE01: INA237 not initialised - {e}")

    def _read_word_be(self, address: int, register: int) -> int:
        data = self._i2c.read_i2c_block_data(address, register, 2)
        return (data[0] << 8) | data[1]

    def _write_word_be(self, address: int, register: int, value: int):
        self._i2c.write_i2c_block_data(address, register, [(value >> 8) & 0xFF, value & 0xFF])

    def read_sht41(self) -> tuple:
        from smbus2 import i2c_msg
        try:
            with self._lock:
                self._i2c.i2c_rdwr(i2c_msg.write(ADDR_SHT41, [SHT41_MEASURE_HIGH_PRECISION]))
                time.sleep(SHT41_MEASURE_TIME_S)
                read = i2c_msg.read(ADDR_SHT41, 6)
                self._i2c.i2c_rdwr(read)
            return decode_sht4x(bytes(read))
        except OSError as e:
            raise SensorError(f"SHT41: {e}") from e

    def read_ina237(self) -> tuple:
        try:
            with self._lock:
                vshunt = self._read_word_be(ADDR_INA237, INA237_REG_VSHUNT)
                vbus = self._read_word_be(ADDR_INA237, INA237_REG_VBUS)
                dietemp = self._read_word_be(ADDR_INA237, INA237_REG_DIETEMP)
        except OSError as e:
            raise SensorError(f"INA237: {e}") from e
        return ina237_values(vshunt, vbus, dietemp)

    def read_ads1015(self, channel: int) -> float:
        if channel not in ADS1015_MUX:
            raise SensorError(f"ADS1015: no channel {channel}")
        try:
            with self._lock:
                self._write_word_be(ADDR_ADS1015, ADS1015_REG_CONFIG, ADS1015_CONFIG_SINGLE | ADS1015_MUX[channel])
                time.sleep(ADS1015_CONVERSION_TIME_S)
                raw = self._read_word_be(ADDR_ADS1015, ADS1015_REG_CONVERSION)
        except OSError as e:
            raise SensorError(f"ADS1015: {e}") from e
        return ads1015_volts(raw) * ADS1015_DIVIDER
