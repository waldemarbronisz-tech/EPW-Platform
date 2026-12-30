"""CoreBoardService - what EPW OS does with the CORE01 board.

Two threads on top of a HardwareBackend (the real board or the fake):

THE FAST LOOP, 50 Hz, pins only (never I2C - a hung I2C bus must never
stop the watchdog, review 912dcba, points 3 and 4). Every tick, each
part on its own (one failing part never stops the others):
  inputs     PWR_OK_N, battery, button (polled; PWR_OK_N also arrives as
             an edge event from the backend's own thread, see below);
  watchdog   one level change on WD_KICK - ONLY while every supervised
             loop is doing its work: not "its thread is alive" (a blocked
             thread is alive) but "its last completed cycle is recent"
             (point 1). Supervised: the controller's own periodic loop
             (SafetyKernel - read through the age of its every-cycle call of
             TagManager.check_watchdogs(), safety_kernel.py itself
             untouched), the process
             loop (Qt / headless, EPWCore.heartbeat() once main.py registers
             it), the logic scan when a program is loaded, and the polling
             loop of every configured bus (ModbusDriver.is_responsive(),
             judged against that bus's longest legitimate cycle, so a
             silent MODULE is an alarm, never a reboot);
  power      PWR_OK_N up (24 V going): no new write may start (core/
             write_gate.py); when the supply is back, the dip goes to the
             audit trail with its length;
  battery    on battery longer than battery_shutdown_s: a safe shutdown -
             converted into a restart when the 24 V comes back while it
             is under way;
  button     a short press tests every LED; held for 3 s: a safe shutdown;
  shutdown   the pending shutdown's countdown.

THE SLOW LOOP, 10 Hz, everything that can block (I2C, the network):
  once a second the sensors into tags and alarms (SHT41 temperature,
  humidity, dew point; INA237 24 V, current, PSU temperature; ADS1015
  5 V and 3.3 V), the fan from the temperature (full speed on a sensor
  fault); every slow tick the six status LEDs (GPIO, cheap) and the four
  RGB LEDs - their LP5012 is powered from CORE_OK, the watchdog's own
  output, so it is dead until the kicks run: it is initialised only then,
  probed at most once a second, and never touched in open() (point 2).

Everything is read from the core; nothing here commands an output or
touches a protection: "the screen informs, the hardware protects".
"""
import math
import threading
import time
from pathlib import Path

from epw_os.core import write_gate
from epw_os.core.logging import log
from epw_os.hardware.backend import RGB_COUNT, STATUS_LEDS, SensorError

TICK_S = 0.02                       # the fast loop: WD_KICK changes level once per tick (50/s)
SLOW_TICK_S = 0.1                   # the slow loop: LEDs, RGB effects
SENSOR_PERIOD_S = 1.0               # sensors and fan
RGB_PROBE_PERIOD_S = 1.0            # how often the LED driver may be READ (is it still configured?)
SHUTDOWN_GRACE_S = 3.0              # between the decision and the exit, for a 24 V that may come back
BUTTON_SHORT_S = 1.0
BUTTON_LONG_S = 3.0
LED_TEST_S = 2.0
FAN_FAULT_AFTER_S = 10.0
STUDIO_LED_HOLD_S = 15.0
LED_READBACK_PERIOD_S = 1.0         # etap H: the pins and the LP5012 read back at most this often
NET_CHECK_PERIOD_S = 5.0
ERROR_LOG_PERIOD_S = 30.0           # one log line per failing part per this long
SYS_CLASS_NET = Path("/sys/class/net")

TAG_PREFIX = "Cabinet.Core."
TAGS = {
    "Temperature": ("REAL", "Temperature inside the controller (SHT41 on the CORE board), C, offset applied."),
    "Humidity": ("REAL", "Relative humidity inside the controller (SHT41), %."),
    "DewPoint": ("REAL", "Dew point computed from temperature and humidity, C."),
    "Supply24V": ("REAL", "24 V supply at the CORE board (INA237), V."),
    "Current24V": ("REAL", "Current drawn from the 24 V supply (INA237, 10 mOhm shunt), A."),
    "PsuTemperature": ("REAL", "Temperature at the DC/DC converter (INA237 die), C."),
    "Supply5V": ("REAL", "5 V rail (ADS1015 channel 0), V."),
    "Supply3V3": ("REAL", "3.3 V rail (ADS1015 channel 1), V."),
    "FanSpeed": ("REAL", "Fan drive, 0-100 %."),
    "FanRpm": ("REAL", "Fan speed from the tach, rpm."),
    "PowerOk": ("BOOL", "24 V supply present (PWR_OK_N low)."),
    "OnBattery": ("BOOL", "The controller runs from its battery."),
    "Button": ("BOOL", "The CORE board pushbutton is pressed."),
    "WatchdogKicking": ("BOOL", "WD_KICK is being toggled - every supervised loop is doing its work."),
}
ALARM_PRIORITY = {"CORE_TEMPERATURE": 3, "CORE_CONDENSATION": 3, "CORE_SUPPLY_24V": 3, "CORE_SUPPLY_5V": 3,
                  "CORE_SUPPLY_3V3": 3, "CORE_FAN": 2, "CORE_BATTERY": 2, "CORE_SENSOR_SHT41": 2,
                  "CORE_SENSOR_INA237": 2, "CORE_SENSOR_ADS1015": 2}

DEFAULT_CONFIG = {
    "board": "", "temperature_offset_c": 0.0, "temperature_alarm_c": 60.0, "condensation_margin_c": 2.0,
    "fan_on_c": 40.0, "fan_full_c": 60.0, "fan_min_rpm": 300, "v24_min": 20.4, "v24_max": 28.0,
    "v5_min": 4.5, "v5_max": 5.5, "v3v3_min": 3.0, "v3v3_max": 3.6, "battery_shutdown_s": 300, "rgb": [],
}

def normalize_config(config) -> dict:
    out = dict(DEFAULT_CONFIG)
    if isinstance(config, dict):
        for key in out:
            if key in config and config[key] is not None:
                out[key] = config[key]
    out["rgb"] = list(out["rgb"] or [])[:RGB_COUNT]
    return out


def dew_point_c(temperature_c: float, humidity_pct: float) -> float:
    """Magnus formula (a = 17.62, b = 243.12 C), the usual one for
    0..60 C; humidity clamped to 1..100 %."""
    rh = max(1.0, min(100.0, float(humidity_pct)))
    a, b = 17.62, 243.12
    gamma = math.log(rh / 100.0) + a * temperature_c / (b + temperature_c)
    return b * gamma / (a - gamma)


def fan_speed_for(temperature_c, fan_on_c: float, fan_full_c: float) -> float:
    """0 below fan_on_c, 1 at and above fan_full_c, linear between; a
    missing temperature (sensor fault) is full speed."""
    if temperature_c is None:
        return 1.0
    if fan_full_c <= fan_on_c:
        return 1.0 if temperature_c >= fan_on_c else 0.0
    return max(0.0, min(1.0, (float(temperature_c) - fan_on_c) / (fan_full_c - fan_on_c)))


def network_up(sys_class_net=SYS_CLASS_NET) -> bool:
    """Is any interface but `lo` up with a carrier? Read from the kernel's
    own interface state, never from the hostname - on Raspberry Pi OS
    the hostname resolves to 127.0.1.1 whatever the cable does (review
    912dcba, point 8)."""
    root = Path(sys_class_net)
    try:
        interfaces = [p for p in root.iterdir() if p.name != "lo"]
    except OSError:
        return False
    for interface in interfaces:
        try:
            if (interface / "operstate").read_text().strip() != "up":
                continue
        except OSError:
            continue
        try:
            carrier = (interface / "carrier").read_text().strip()
        except OSError:
            carrier = "1"
        if carrier == "1":
            return True
    return False


def rgb_effect_output(effect, now: float) -> tuple:
    """(red, green, blue, brightness) of an RgbEffect (dataclass or its
    dict) at time `now` - the module LEDs do this in firmware, the CORE
    LEDs do it here. Modes: OFF, ON, BLINK (half period on), PULSE
    (triangle), PATTERN (short flash every period), HEARTBEAT (two
    flashes then a pause)."""
    get = (lambda k, d=None: effect.get(k, d)) if isinstance(effect, dict) else (lambda k, d=None: getattr(effect, k, d))
    mode = str(get("mode", "OFF") or "OFF").upper()
    red, green, blue = (max(0, min(255, int(get(c, 0) or 0))) for c in ("red", "green", "blue"))
    brightness = max(0, min(255, int(get("brightness", 255) if get("brightness", 255) is not None else 255)))
    period = max(0.1, float(get("period_ms", 1000) or 1000) / 1000.0)
    phase = (now % period) / period
    if mode == "OFF":
        level = 0.0
    elif mode == "ON":
        level = 1.0
    elif mode == "BLINK":
        level = 1.0 if phase < 0.5 else 0.0
    elif mode == "PULSE":
        level = 1.0 - abs(2.0 * phase - 1.0)
    elif mode == "PATTERN":
        level = 1.0 if phase < 0.15 else 0.0
    elif mode == "HEARTBEAT":
        level = 1.0 if (phase < 0.1 or 0.2 <= phase < 0.3) else 0.0
    else:
        level = 0.0
    return red, green, blue, int(round(brightness * level))


RGB_DARK = (0, 0, 0, 0)


class CoreBoardService:
    def __init__(self, core, backend, config: dict, clock=time.monotonic, liveness=None):
        self.core = core
        self.backend = backend
        self.cfg = normalize_config(config)
        self.clock = clock
        self._liveness = liveness or self.default_liveness
        self._fast_thread = None
        self._slow_thread = None
        self._stop = threading.Event()
        self._lock = threading.RLock()        # the fast loop's state (pins, power, shutdown)
        self._alarm_lock = threading.Lock()   # the alarm set, touched by both loops
        now = clock()
        self.state = {
            "backend": getattr(backend, "name", "?"), "board": self.cfg["board"],
            "temperature": None, "humidity": None, "dew_point": None, "v24": None, "i24": None, "psu_temperature": None,
            "v5": None, "v3v3": None, "fan_speed": 0.0, "fan_rpm": None, "power_ok": True, "on_battery": False,
            "button": False, "kicking": False, "liveness": {}, "sensor_faults": [], "alarms": [],
            "leds": {name: False for name in STATUS_LEDS}, "rgb": {}, "rgb_ready": False,
            "shutdown_pending": None, "led_test_until": None, "errors": {},
            # Etap H (rozszerzenie): what the pins and the LED driver READ
            # BACK, as opposed to "leds"/"rgb" above (what was written).
            # None = the read failed or was never made.
            "leds_read": None, "rgb_read": None, "leds_read_at": None,
        }
        self._led_readback_at = None
        self._last_sensors = now - SENSOR_PERIOD_S
        self._last_net_check = 0.0
        self._net_ok = False
        self._power_lost_at = None
        self._battery_since = None
        self._button_down_since = None
        self._button_long_done = False
        self._fan_slow_since = None
        self._rgb_sent = {}
        self._rgb_probe_at = None
        self._led_sent = {}
        self._active_alarms = set()
        self._tags_added = False
        self._inputs_published = False
        self._error_logged_at = {}

    # -- lifecycle ------------------------------------------------------------------------------

    def start(self):
        self.backend.open()
        self._add_tags()
        callback = getattr(self.backend, "set_power_callback", None)
        if callable(callback):
            callback(self._on_power_edge)
        self._stop.clear()
        self._fast_thread = threading.Thread(target=self._run_fast, daemon=True, name="CoreBoard")
        self._slow_thread = threading.Thread(target=self._run_slow, daemon=True, name="CoreBoard-i2c")
        self._fast_thread.start()
        self._slow_thread.start()
        log.info(f"CORE board service started ({self.cfg['board']}, backend {self.state['backend']}).")

    def stop(self):
        self._stop.set()
        for thread in (self._fast_thread, self._slow_thread):
            if thread is not None:
                thread.join(timeout=2.0)
        self._fast_thread = self._slow_thread = None
        # A stopped program leaves the fan at FULL speed (review 912dcba,
        # point 6) and the status LEDs dark; whatever fails here is logged.
        self._guard("stop.fan", self.backend.set_fan, 1.0)
        for name in STATUS_LEDS:
            self._guard("stop.leds", self.backend.set_led, name, False)
        self._guard("stop.close", self.backend.close)
        log.info("CORE board service stopped.")

    def is_alive(self) -> bool:
        return (self._fast_thread is not None and self._fast_thread.is_alive()
                and self._slow_thread is not None and self._slow_thread.is_alive())

    def _run_fast(self):
        # Deadline scheduling: the tick's own duration does not stretch the
        # period, so WD_KICK keeps its 50 changes per second (the board
        # needs at least 20).
        deadline = time.monotonic() + TICK_S
        while not self._stop.wait(max(0.0, deadline - time.monotonic())):
            deadline += TICK_S
            if deadline < time.monotonic() - TICK_S:
                deadline = time.monotonic() + TICK_S      # fell behind (a suspended machine): do not burst
            self.tick(self.clock())

    def _run_slow(self):
        while not self._stop.wait(SLOW_TICK_S):
            self.slow_tick(self.clock())

    def _guard(self, part: str, fn, *args):
        """Runs one part of a tick; a failure is logged (once per part per
        ERROR_LOG_PERIOD_S) and never reaches the other parts - a dead LED
        driver must not block the watchdog or the shutdown (review 912dcba,
        point 3). Returns the part's result, or None when it failed."""
        try:
            result = fn(*args)
            self.state["errors"].pop(part, None)
            return result
        except Exception as e:  # noqa: BLE001 - this is the one place a part's failure is contained
            self.state["errors"][part] = f"{type(e).__name__}: {e}"
            now = self.clock()
            if now - self._error_logged_at.get(part, -ERROR_LOG_PERIOD_S) >= ERROR_LOG_PERIOD_S:
                self._error_logged_at[part] = now
                log.error(f"CORE board: {part} failed - {type(e).__name__}: {e}")
            return None

    # -- the fast tick (public: tests drive it with their own clock) -----------------------------------

    def tick(self, now: float):
        with self._lock:
            inputs = self._guard("inputs", self.backend.read_inputs)
            self._guard("watchdog", self._watchdog)
            if inputs is not None and not self._inputs_published:
                # The first reading goes to the tags as it is - a change-only
                # publish would leave an input that never changes "not read".
                self._inputs_published = True
                self._publish("PowerOk", bool(inputs.get("power_ok", True)))
                self._publish("OnBattery", bool(inputs.get("on_battery", False)))
                self._publish("Button", bool(inputs.get("button", False)))
            if inputs is not None:
                self._guard("power", self._apply_power, bool(inputs.get("power_ok", True)), now)
                self._guard("battery", self._battery, bool(inputs.get("on_battery", False)), now)
                self._guard("button", self._button, bool(inputs.get("button", False)), now)
            else:
                # The pins cannot be read: keep counting an already running
                # battery shutdown, judge nothing new.
                self._guard("battery", self._battery, self.state["on_battery"], now)
            self._guard("shutdown", self._shutdown_step, now)

    # -- the slow tick (I2C and the network; never holds the fast lock during a backend call) ---------------

    def slow_tick(self, now: float):
        if now - self._last_sensors >= SENSOR_PERIOD_S:
            self._last_sensors = now
            self._guard("sensors", self._sensors, now)
            self._guard("fan", self._fan, now)
        self._guard("leds", self._status_leds, now)
        self._guard("rgb", self._rgb, now)
        if self._led_readback_at is None or now - self._led_readback_at >= LED_READBACK_PERIOD_S:
            self._led_readback_at = now
            self._guard("led_readback", self._read_back_leds, now)

    # -- watchdog ----------------------------------------------------------------------------------

    def default_liveness(self) -> dict:
        """{loop: doing its work} for every loop the watchdog supervises -
        each judged by the age of what it last COMPLETED, not by whether
        its thread exists (review 912dcba, point 1):
          main     SafetyKernel's periodic loop: its call of TagManager.
                   check_watchdogs() (every cycle, stamped by TagManager
                   when made from the kernel's thread) is at most three
                   poll intervals (+1 s) old; thread alive until the
                   first cycle. safety_kernel.py itself is not touched.
          process  the Qt / headless loop, once main.py registered it:
                   EPWCore.heartbeat() within process_heartbeat_max_age_s.
          logic    the scan loop, while a program is loaded: last_scan_at
                   at most three cycle times (+1 s) old.
          bus_X    ModbusDriver.is_responsive(): the last complete polling
                   cycle within that bus's longest legitimate cycle (every
                   card timing out) - a silent module is not a hung loop."""
        core = self.core
        now = time.monotonic()
        out = {"main": bool(getattr(core, "is_running", False)) and self._kernel_working(core)}
        max_age = getattr(core, "process_heartbeat_max_age_s", None)
        if max_age:
            beat = getattr(core, "process_heartbeat_at", None)
            out["process"] = beat is not None and now - beat <= float(max_age)
        logic = getattr(core, "logic_engine", None)
        if logic is not None:
            status = logic.get_status() if hasattr(logic, "get_status") else {}
            if status.get("loaded"):
                out["logic"] = self._logic_working(logic, status, now)
        for driver in getattr(core, "modbus_drivers", None) or []:
            responsive = getattr(driver, "is_responsive", None)
            out[f"bus_{getattr(driver, 'bus_name', '?')}"] = bool(responsive() if callable(responsive) else driver.is_alive())
        return out

    @staticmethod
    def _kernel_working(core) -> bool:
        """The SafetyKernel's loop calls TagManager.check_watchdogs() at
        the start of every cycle; TagManager stamps that call when it
        comes from the kernel's own thread (safety_kernel_cycle_at). The
        stamp's age is the loop's health - safety_kernel.py untouched.
        Until the first cycle only the thread's existence can be checked."""
        kernel = getattr(core, "safety_kernel", None)
        if kernel is None:
            return True                      # nothing to supervise (a bare core in a test)
        thread = getattr(kernel, "_thread", None)
        if thread is None or not thread.is_alive():
            return False
        tags = getattr(core, "tag_manager", None)
        stamp = getattr(tags, "safety_kernel_cycle_at", None)
        if stamp is None:
            return True                      # started, first cycle not done yet
        interval = float(getattr(kernel, "poll_interval", 1.0) or 1.0)
        return time.monotonic() - float(stamp) <= max(3.0 * interval, 1.0) + 1.0

    @staticmethod
    def _logic_working(logic, status: dict, now: float) -> bool:
        if not getattr(logic, "is_running", False):
            return False
        last = getattr(logic, "last_scan_at", None)
        if last is None:
            scan = getattr(logic, "_scan_thread", None)
            return scan is not None and scan.is_alive()
        cycle_s = float(status.get("cycle_time_ms") or 100) / 1000.0
        return now - float(last) <= max(3.0 * cycle_s, 1.0) + 1.0

    def _watchdog(self):
        liveness = self._liveness()
        alive = all(liveness.values()) if liveness else False
        if alive != self.state["kicking"]:
            if alive:
                log.info("CORE board: watchdog kicks resumed - every supervised loop is doing its work.")
            else:
                dead = sorted(name for name, ok in liveness.items() if not ok) or ["(nothing supervised)"]
                log.error(f"CORE board: watchdog kicks STOPPED - not working: {', '.join(dead)}")
            self._publish("WatchdogKicking", alive)
        self.state["kicking"], self.state["liveness"] = alive, liveness
        if alive:
            self.backend.kick_watchdog()

    # -- power, battery, button -------------------------------------------------------------------------

    def _on_power_edge(self, power_ok: bool):
        """The backend's edge event on PWR_OK_N - from its thread, at once."""
        with self._lock:
            self._guard("power_edge", self._apply_power, bool(power_ok), self.clock())

    def _apply_power(self, ok: bool, now: float):
        if ok != self.state["power_ok"]:
            self.state["power_ok"] = ok
            self._publish("PowerOk", ok)
        if not ok and self._power_lost_at is None:
            self._power_lost_at = now
            write_gate.suspend_writes("24 V supply failing (PWR_OK_N)")
            log.error("CORE board: 24 V supply failing - no new writes are started.")
        elif ok and self._power_lost_at is not None:
            held = now - self._power_lost_at
            self._power_lost_at = None
            write_gate.resume_writes()
            self._audit("POWER_DIP", f"24 V supply dipped for {held:.3f} s; writes were suspended meanwhile")
            log.warning(f"CORE board: 24 V supply back after {held:.3f} s.")

    def _battery(self, on_battery: bool, now: float):
        if on_battery != self.state["on_battery"]:
            self.state["on_battery"] = on_battery
            self._publish("OnBattery", on_battery)
            if on_battery:
                self._battery_since = now
                self._alarm("CORE_BATTERY", "The controller runs from its battery - the 24 V supply is gone.")
                self._audit("BATTERY_POWER", "running from the battery")
            else:
                held = now - (self._battery_since or now)
                self._battery_since = None
                self._clear("CORE_BATTERY")
                self._audit("MAINS_POWER", f"24 V supply back after {held:.0f} s on the battery")
                pending = self.state["shutdown_pending"]
                if pending and pending.get("convertible"):
                    pending["restart"] = True
        if on_battery and self._battery_since is not None and self.state["shutdown_pending"] is None:
            limit = float(self.cfg["battery_shutdown_s"])
            if limit > 0 and now - self._battery_since >= limit:
                self._begin_shutdown(now, f"on the battery for {limit:.0f} s", convertible=True)

    def _button(self, pressed: bool, now: float):
        if pressed != self.state["button"]:
            self.state["button"] = pressed
            self._publish("Button", pressed)
        if pressed:
            if self._button_down_since is None:
                self._button_down_since, self._button_long_done = now, False
            elif not self._button_long_done and now - self._button_down_since >= BUTTON_LONG_S:
                self._button_long_done = True
                self._audit("BUTTON_SHUTDOWN", "pushbutton held - safe shutdown")
                self._begin_shutdown(now, "pushbutton held for 3 s", convertible=False)
        elif self._button_down_since is not None:
            held = now - self._button_down_since
            self._button_down_since = None
            if held < BUTTON_SHORT_S and not self._button_long_done:
                self.state["led_test_until"] = now + LED_TEST_S
                self._audit("LED_TEST", "pushbutton pressed - LED test")

    # -- shutdown ---------------------------------------------------------------------------------------

    def _begin_shutdown(self, now: float, reason: str, convertible: bool):
        if self.state["shutdown_pending"] is not None:
            return
        self.state["shutdown_pending"] = {"reason": reason, "at": now + SHUTDOWN_GRACE_S, "convertible": convertible,
                                          "restart": False}
        log.warning(f"CORE board: safe shutdown in {SHUTDOWN_GRACE_S:.0f} s - {reason}.")

    def _shutdown_step(self, now: float):
        pending = self.state["shutdown_pending"]
        if pending is None or now < pending["at"]:
            return
        self.state["shutdown_pending"] = None
        mains_back = self.state["power_ok"] and not self.state["on_battery"]
        if pending["convertible"] and (pending["restart"] or mains_back):
            self._request("request_restart", f"24 V back during the shutdown started because {pending['reason']}")
        else:
            self._request("request_shutdown", f"CORE board: {pending['reason']}")

    def _request(self, method: str, reason: str):
        fn = getattr(self.core, method, None)
        if callable(fn):
            fn(reason, "CORE board")
        else:
            log.error(f"CORE board: {method} not available - {reason}")

    # -- sensors, fan, alarms (the slow loop) -----------------------------------------------------------------

    def _sensors(self, now: float):
        faults = []
        cfg = self.cfg
        try:
            temperature, humidity = self.backend.read_sht41()
            temperature = float(temperature) + float(cfg["temperature_offset_c"])
            dew = dew_point_c(temperature, humidity)
            self.state.update(temperature=temperature, humidity=float(humidity), dew_point=dew)
            self._publish("Temperature", temperature)
            self._publish("Humidity", float(humidity))
            self._publish("DewPoint", dew)
            self._clear("CORE_SENSOR_SHT41")
            self._alarm_if(temperature > float(cfg["temperature_alarm_c"]), "CORE_TEMPERATURE",
                           f"Controller temperature {temperature:.1f} C above {cfg['temperature_alarm_c']} C.")
            self._alarm_if(temperature - dew < float(cfg["condensation_margin_c"]), "CORE_CONDENSATION",
                           f"Condensation risk: temperature {temperature:.1f} C, dew point {dew:.1f} C.")
        except (SensorError, OSError) as e:
            faults.append("SHT41")
            self.state.update(temperature=None, humidity=None, dew_point=None)
            self._mark_bad("Temperature", "Humidity", "DewPoint")
            self._alarm("CORE_SENSOR_SHT41", f"Temperature sensor not answering ({e}) - fan at full speed.")
        try:
            v24, i24, psu_temperature = self.backend.read_ina237()
            self.state.update(v24=float(v24), i24=float(i24), psu_temperature=float(psu_temperature))
            self._publish("Supply24V", float(v24))
            self._publish("Current24V", float(i24))
            self._publish("PsuTemperature", float(psu_temperature))
            self._clear("CORE_SENSOR_INA237")
            self._alarm_if(not float(cfg["v24_min"]) <= v24 <= float(cfg["v24_max"]), "CORE_SUPPLY_24V",
                           f"24 V supply at {v24:.2f} V, outside {cfg['v24_min']}-{cfg['v24_max']} V.")
        except (SensorError, OSError) as e:
            faults.append("INA237")
            self._mark_bad("Supply24V", "Current24V", "PsuTemperature")
            self._alarm("CORE_SENSOR_INA237", f"24 V monitor not answering ({e}).")
        try:
            v5 = float(self.backend.read_ads1015(0))
            v3v3 = float(self.backend.read_ads1015(1))
            self.state.update(v5=v5, v3v3=v3v3)
            self._publish("Supply5V", v5)
            self._publish("Supply3V3", v3v3)
            self._clear("CORE_SENSOR_ADS1015")
            self._alarm_if(not float(cfg["v5_min"]) <= v5 <= float(cfg["v5_max"]), "CORE_SUPPLY_5V",
                           f"5 V rail at {v5:.2f} V, outside {cfg['v5_min']}-{cfg['v5_max']} V.")
            self._alarm_if(not float(cfg["v3v3_min"]) <= v3v3 <= float(cfg["v3v3_max"]), "CORE_SUPPLY_3V3",
                           f"3.3 V rail at {v3v3:.2f} V, outside {cfg['v3v3_min']}-{cfg['v3v3_max']} V.")
        except (SensorError, OSError) as e:
            faults.append("ADS1015")
            self._mark_bad("Supply5V", "Supply3V3")
            self._alarm("CORE_SENSOR_ADS1015", f"Rail monitor not answering ({e}).")
        self.state["sensor_faults"] = faults

    def _fan(self, now: float):
        speed = fan_speed_for(self.state["temperature"], float(self.cfg["fan_on_c"]), float(self.cfg["fan_full_c"]))
        self.state["fan_speed"] = speed
        self.backend.set_fan(speed)
        self._publish("FanSpeed", round(speed * 100.0, 1))
        rpm = self.backend.read_fan_rpm()
        self.state["fan_rpm"] = rpm
        if rpm is not None:
            self._publish("FanRpm", float(rpm))
            if speed >= 0.3 and rpm < float(self.cfg["fan_min_rpm"]):
                self._fan_slow_since = self._fan_slow_since or now
                if now - self._fan_slow_since >= FAN_FAULT_AFTER_S:
                    self._alarm("CORE_FAN", f"Fan not turning: {rpm:.0f} rpm at {speed * 100:.0f} % drive.")
            else:
                self._fan_slow_since = None
                self._clear("CORE_FAN")

    # -- LEDs (the slow loop) ----------------------------------------------------------------------------------

    def _led_test_active(self, now: float) -> bool:
        until = self.state["led_test_until"]
        if until is None:
            return False
        if now < until:
            return True
        self.state["led_test_until"] = None
        return False

    def _status_leds(self, now: float):
        if self._led_test_active(now):
            wanted = {name: True for name in STATUS_LEDS}
        else:
            pending = self.state["shutdown_pending"] is not None
            blink = int(now * 4) % 2 == 0
            with self._alarm_lock:
                own = set(self._active_alarms)
            wanted = {
                "NET": self._network_ok(now),
                "STUDIO": (now - float(getattr(self.core, "last_authenticated_api_access", 0.0) or 0.0)) < STUDIO_LED_HOLD_S
                if hasattr(self.core, "last_authenticated_api_access") else False,
                "TEMP": bool(own & {"CORE_TEMPERATURE", "CORE_CONDENSATION", "CORE_SENSOR_SHT41"}),
                "ALARM": bool(self._core_active_alarms()) or (pending and blink),
                "BUS_A": self._bus_all_answering("A"),
                "BUS_B": self._bus_all_answering("B"),
            }
        for name, on in wanted.items():
            if self._led_sent.get(name) != on:
                self.backend.set_led(name, on)
                self._led_sent[name] = on
        self.state["leds"] = dict(wanted)

    def _read_back_leds(self, now: float):
        """Reads the LED pins and the LP5012 back - the screen draws the
        CORE front from THIS, never from what _status_leds()/_rgb() meant
        to set. A failed read leaves None (the front shows "unknown"),
        and a pin that reads differently from what was written is
        visible as exactly that. With the watchdog not kicking the board
        has taken the LEDs over and the chip is unpowered: nothing is
        read and the image says so."""
        # A reading that is not made now is not a reading: both halves
        # start as None every time, so a failed pin read can never leave
        # last second's LP5012 colours on screen as if they were current.
        self.state.update(leds_read=None, rgb_read=None, leds_read_at=now)
        if not self.state["kicking"]:
            return
        leds = self.backend.read_leds()
        self.state["leds_read"] = {name: (None if leds.get(name) is None else bool(leds.get(name)))
                                   for name in STATUS_LEDS}
        if self.state["rgb_ready"]:
            rgb = self.backend.read_rgb()
            self.state["rgb_read"] = {int(n): tuple(int(v) for v in value) for n, value in rgb.items()}

    def led_image(self) -> dict:
        """What shared.front_view.led_states_for_core() draws the CORE
        front from: the READ-BACK LED and RGB states, whether the watchdog
        kicks, the measured rails against their limits, PWR_OK and the
        bus traffic. Nothing here is what the service wanted to set."""
        with self._lock:
            state = dict(self.state)
        cfg = self.cfg

        def within(value, low, high):
            if value is None:
                return None
            return float(low) <= float(value) <= float(high)

        traffic = {}
        for driver in (getattr(self.core, "modbus_drivers", None) or []):
            reader = getattr(driver, "bus_traffic", None)
            if callable(reader):
                try:
                    traffic[getattr(driver, "bus_name", "?")] = reader()
                except Exception:  # noqa: BLE001 - a bus that cannot answer is "unknown", not a crash
                    traffic[getattr(driver, "bus_name", "?")] = {"tx": None, "rx": None}
        return {
            "kicking": bool(state["kicking"]),
            "leds": state["leds_read"], "rgb": state["rgb_read"], "read_at": state["leds_read_at"],
            "v24_ok": within(state["v24"], cfg["v24_min"], cfg["v24_max"]),
            "v5_ok": within(state["v5"], cfg["v5_min"], cfg["v5_max"]),
            "power_ok": state["power_ok"], "traffic": traffic,
            "intended": {"leds": dict(state["leds"]), "rgb": dict(state["rgb"])},
        }

    def _core_active_alarms(self) -> list:
        manager = getattr(self.core, "alarm_manager", None)
        getter = getattr(manager, "get_active_alarms", None)
        try:
            return list(getter()) if callable(getter) else []
        except Exception:  # noqa: BLE001
            return []

    def _bus_all_answering(self, bus_name: str) -> bool:
        drivers = [d for d in (getattr(self.core, "modbus_drivers", None) or []) if getattr(d, "bus_name", "") == bus_name]
        if not drivers:
            return False
        driver = drivers[0]
        if getattr(driver, "unavailable_reason", None) or not driver.is_alive():
            return False
        cards = driver.polled_card_ids()
        if not cards:
            return False
        devices = getattr(getattr(self.core, "device_manager", None), "devices", {}) or {}
        return all((devices.get(card) or {}).get("status") == "ONLINE" for card in cards)

    def _network_ok(self, now: float) -> bool:
        if now - self._last_net_check < NET_CHECK_PERIOD_S:
            return self._net_ok
        self._last_net_check = now
        health = getattr(self.core, "health_manager", None)
        api_running = True
        if health is not None and hasattr(health, "get_health"):
            api_running = health.get_health().get("API") == "RUNNING"
        self._net_ok = api_running and network_up(SYS_CLASS_NET)
        return self._net_ok

    def _rgb_tag_value(self, tag_name: str):
        """The tag's value when it exists and its quality is GOOD, else
        None - and None means the LED stays dark (review 912dcba, p. 10)."""
        tags = getattr(self.core, "tag_manager", None)
        if tags is None or not tag_name:
            return None
        tag = tags.get_tag(tag_name)
        if tag is None:
            return None
        quality = getattr(tag, "quality", None)
        quality = getattr(quality, "value", quality)
        if quality != "GOOD":
            return None
        return tag.value

    def _rgb(self, now: float):
        """The four RGB LEDs on the LP5012. The chip is powered from CORE_OK
        - the watchdog's output - so while the kicks are not running it is
        dead by design: nothing is attempted. Once they run it is
        initialised, and READ (did the watchdog reset it?) at most once
        per RGB_PROBE_PERIOD_S; the effects are written on a change."""
        if not self.state["kicking"]:
            if self.state["rgb_ready"]:
                self.state["rgb_ready"], self._rgb_sent = False, {}
            return
        if not self.state["rgb_ready"] or self._rgb_probe_at is None or now - self._rgb_probe_at >= RGB_PROBE_PERIOD_S:
            if self._rgb_probe_at is not None and now - self._rgb_probe_at < RGB_PROBE_PERIOD_S:
                return                                   # a failed attempt less than a second ago: wait
            self._rgb_probe_at = now
            if not self.state["rgb_ready"] or self.backend.rgb_needs_init():
                if self.backend.rgb_init() is False:
                    self.state["rgb_ready"] = False
                    return
                self._rgb_sent = {}
                self.state["rgb_ready"] = True
        rules = self.cfg["rgb"]
        test = self._led_test_active(now)
        for n in range(1, RGB_COUNT + 1):
            if test:
                output = (255, 255, 255, 255)
            elif n <= len(rules):
                rule = rules[n - 1]
                get = (lambda k, d=None, r=rule: r.get(k, d)) if isinstance(rule, dict) else (lambda k, d=None, r=rule: getattr(r, k, d))
                tag = get("tag", "") or ""
                if tag:
                    value = self._rgb_tag_value(tag)
                    effect = get("on_true") if value is True else get("on_false") if value is False else None
                else:
                    effect = get("on_true")
                output = rgb_effect_output(effect, now) if effect is not None else RGB_DARK
            else:
                output = RGB_DARK
            if self._rgb_sent.get(n) != output:
                try:
                    self.backend.set_rgb(n, *output)
                except OSError:
                    self.state["rgb_ready"] = False      # the chip is gone: back to the once-a-second probe
                    raise
                self._rgb_sent[n] = output
        self.state["rgb"] = dict(self._rgb_sent)

    # -- tags, alarms, audit ------------------------------------------------------------------------------------

    def _add_tags(self):
        tags = getattr(self.core, "tag_manager", None)
        if tags is None or self._tags_added:
            return
        from epw_os.core.tag_manager import TagQuality, TagType
        for suffix, (kind, description) in TAGS.items():
            tag_type = TagType.BOOL if kind == "BOOL" else TagType.REAL
            tags.add_tag(TAG_PREFIX + suffix, False if kind == "BOOL" else 0.0, tag_type, description=description,
                         timeout=0, source="HARDWARE", quality=TagQuality.NOT_INITIALIZED)
        self._tags_added = True

    def _publish(self, suffix: str, value):
        tags = getattr(self.core, "tag_manager", None)
        if tags is None:
            return
        try:
            from epw_os.core.tag_manager import TagQuality
            tags.update_tag(TAG_PREFIX + suffix, value, TagQuality.GOOD)
        except ValueError:
            pass

    def _mark_bad(self, *suffixes):
        tags = getattr(self.core, "tag_manager", None)
        if tags is None:
            return
        from epw_os.core.tag_manager import TagQuality
        for suffix in suffixes:
            tag = tags.get_tag(TAG_PREFIX + suffix)
            if tag is not None:
                try:
                    tags.update_tag(TAG_PREFIX + suffix, tag.value, TagQuality.BAD)
                except ValueError:
                    pass

    def _alarm_if(self, condition: bool, alarm_id: str, message: str):
        if condition:
            self._alarm(alarm_id, message)
        else:
            self._clear(alarm_id)

    def _alarm(self, alarm_id: str, message: str):
        manager = getattr(self.core, "alarm_manager", None)
        with self._alarm_lock:
            new = alarm_id not in self._active_alarms
            self._active_alarms.add(alarm_id)
            self.state["alarms"] = sorted(self._active_alarms)
        if new and manager is not None:
            manager.trigger_alarm(alarm_id, message, priority=ALARM_PRIORITY.get(alarm_id, 2))

    def _clear(self, alarm_id: str):
        manager = getattr(self.core, "alarm_manager", None)
        with self._alarm_lock:
            was = alarm_id in self._active_alarms
            self._active_alarms.discard(alarm_id)
            self.state["alarms"] = sorted(self._active_alarms)
        if was and manager is not None:
            manager.clear_alarm(alarm_id)

    def _audit(self, event_type: str, detail: str):
        audit = getattr(self.core, "audit_logger", None)
        if audit is not None:
            try:
                audit.record(event_type, "CORE board", detail, success=True)
            except Exception as e:  # noqa: BLE001 - the audit DB may be the very thing that cannot be written
                log.warning(f"CORE board: audit entry {event_type} not recorded: {e}")

    def status(self) -> dict:
        with self._lock:
            out = dict(self.state)
            out["alive"] = self.is_alive()
            out["writes_allowed"] = write_gate.writes_allowed()
            return out
