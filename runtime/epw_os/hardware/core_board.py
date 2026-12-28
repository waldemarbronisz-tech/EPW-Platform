"""CoreBoardService - what EPW OS does with the CORE01 board.

Runs its own thread at 50 Hz on top of a HardwareBackend (the real board
or the fake) and, every tick:

  watchdog   one level change on WD_KICK - ONLY while everything that has
             to be alive is alive: the controller's own periodic loop
             (the SafetyKernel health thread), the logic scan when a
             program is loaded, and the polling thread of every bus the
             project configures. A silent MODULE is not a reason: the
             thread that polls it is alive, the module is just not
             answering - that is an alarm, not a reboot.
  power      PWR_OK_N up (24 V going): no new write may start (core/
             write_gate.py); when the supply is back, the dip goes to the
             audit trail with its length.
  battery    on battery longer than the project's battery_shutdown_s: a
             safe shutdown - converted into a restart when the 24 V comes
             back while it is under way.
  button     a short press tests every LED; held for 3 s: a safe shutdown.
  RGB        the project's four CORE LED rules (constant or tag-driven;
             blink/pulse/heartbeat computed here), written on a change and
             again whenever the LED driver turns out reset by the board's
             watchdog.

and once a second: the sensors into tags and alarms (temperature,
humidity and dew point from the SHT41; 24 V, its current and the PSU
temperature from the INA237; 5 V and 3.3 V from the ADS1015), the fan
from the temperature (full speed on a sensor fault), the six status
LEDs.

Everything is read from the core; nothing here commands an output or
touches a protection: "the screen informs, the hardware protects".
"""
import math
import socket
import threading
import time

from epw_os.core import write_gate
from epw_os.core.logging import log
from epw_os.hardware.backend import RGB_COUNT, STATUS_LEDS, SensorError

TICK_S = 0.02                       # 50 Hz: WD_KICK changes level once per tick
SLOW_PERIOD_S = 1.0                 # sensors, fan, status LEDs
SHUTDOWN_GRACE_S = 3.0              # between the decision and the exit, for a 24 V that may come back
BUTTON_SHORT_S = 1.0
BUTTON_LONG_S = 3.0
LED_TEST_S = 2.0
FAN_FAULT_AFTER_S = 10.0
STUDIO_LED_HOLD_S = 15.0
NET_CHECK_PERIOD_S = 5.0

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
    "WatchdogKicking": ("BOOL", "WD_KICK is being toggled - every supervised loop is alive."),
}
ALARM_PRIORITY = {"CORE_TEMPERATURE": 3, "CORE_CONDENSATION": 3, "CORE_SUPPLY_24V": 3, "CORE_SUPPLY_5V": 3,
                  "CORE_SUPPLY_3V3": 3, "CORE_FAN": 2, "CORE_BATTERY": 2, "CORE_SENSOR_SHT41": 2,
                  "CORE_SENSOR_INA237": 2, "CORE_SENSOR_ADS1015": 2, "CORE_POWER_DIP": 2}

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


class CoreBoardService:
    def __init__(self, core, backend, config: dict, clock=time.monotonic, liveness=None):
        self.core = core
        self.backend = backend
        self.cfg = normalize_config(config)
        self.clock = clock
        self._liveness = liveness or self.default_liveness
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.RLock()
        now = clock()
        self.state = {
            "backend": getattr(backend, "name", "?"), "board": self.cfg["board"],
            "temperature": None, "humidity": None, "dew_point": None, "v24": None, "i24": None, "psu_temperature": None,
            "v5": None, "v3v3": None, "fan_speed": 0.0, "fan_rpm": None, "power_ok": True, "on_battery": False,
            "button": False, "kicking": False, "liveness": {}, "sensor_faults": [], "alarms": [],
            "leds": {name: False for name in STATUS_LEDS}, "rgb": {}, "shutdown_pending": None, "led_test_until": None,
        }
        self._last_slow = now - SLOW_PERIOD_S
        self._last_net_check = 0.0
        self._net_ok = False
        self._power_lost_at = None
        self._battery_since = None
        self._button_down_since = None
        self._button_long_done = False
        self._fan_slow_since = None
        self._rgb_sent = {}
        self._led_sent = {}
        self._active_alarms = set()
        self._tags_added = False

    # -- lifecycle ------------------------------------------------------------------------------

    def start(self):
        self.backend.open()
        self._add_tags()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="CoreBoard")
        self._thread.start()
        log.info(f"CORE board service started ({self.cfg['board']}, backend {self.state['backend']}).")

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        try:
            for name in STATUS_LEDS:
                self.backend.set_led(name, False)
            self.backend.close()
        except Exception as e:  # noqa: BLE001 - stopping
            log.warning(f"CORE board backend did not close cleanly: {e}")
        log.info("CORE board service stopped.")

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _run(self):
        while not self._stop.wait(TICK_S):
            try:
                self.tick(self.clock())
            except Exception:  # noqa: BLE001 - one bad tick must not stop the watchdog for good
                log.error("CORE board tick failed", exc_info=True)

    # -- one tick (public: tests drive it with their own clock) ---------------------------------------

    def tick(self, now: float):
        with self._lock:
            inputs = self.backend.read_inputs()
            self._watchdog()
            self._power(inputs, now)
            self._battery(inputs, now)
            self._button(inputs, now)
            if now - self._last_slow >= SLOW_PERIOD_S:
                self._last_slow = now
                self._sensors(now)
                self._fan(now)
                self._status_leds(now)
            self._rgb(now)
            self._shutdown_step(now)

    # -- watchdog ----------------------------------------------------------------------------------

    def default_liveness(self) -> dict:
        """{loop: alive} for every loop the watchdog supervises."""
        core = self.core
        out = {}
        kernel = getattr(core, "safety_kernel", None)
        thread = getattr(kernel, "_thread", None)
        out["main"] = bool(getattr(core, "is_running", False)) and thread is not None and thread.is_alive()
        logic = getattr(core, "logic_engine", None)
        if logic is not None:
            status = logic.get_status() if hasattr(logic, "get_status") else {}
            if status.get("loaded"):
                scan = getattr(logic, "_scan_thread", None)
                out["logic"] = bool(getattr(logic, "is_running", False)) and scan is not None and scan.is_alive()
        for driver in getattr(core, "modbus_drivers", None) or []:
            out[f"bus_{getattr(driver, 'bus_name', '?')}"] = bool(driver.is_alive())
        return out

    def _watchdog(self):
        liveness = self._liveness()
        alive = all(liveness.values()) if liveness else False
        if alive != self.state["kicking"]:
            if alive:
                log.info("CORE board: watchdog kicks resumed - every supervised loop is alive.")
            else:
                dead = sorted(name for name, ok in liveness.items() if not ok) or ["(nothing supervised)"]
                log.error(f"CORE board: watchdog kicks STOPPED - not alive: {', '.join(dead)}")
            self._publish("WatchdogKicking", alive)
        self.state["kicking"], self.state["liveness"] = alive, liveness
        if alive:
            self.backend.kick_watchdog()

    # -- power, battery, button -------------------------------------------------------------------------

    def _power(self, inputs: dict, now: float):
        ok = bool(inputs.get("power_ok", True))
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

    def _battery(self, inputs: dict, now: float):
        on_battery = bool(inputs.get("on_battery", False))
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

    def _button(self, inputs: dict, now: float):
        pressed = bool(inputs.get("button", False))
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
                self._status_leds(now)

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

    # -- sensors, fan, alarms ---------------------------------------------------------------------------------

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
        except SensorError as e:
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
        except SensorError as e:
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
        except SensorError as e:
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

    # -- LEDs ----------------------------------------------------------------------------------------------

    def _status_leds(self, now: float):
        test = self.state["led_test_until"] is not None and now < self.state["led_test_until"]
        if self.state["led_test_until"] is not None and not test:
            self.state["led_test_until"] = None
        if test:
            wanted = {name: True for name in STATUS_LEDS}
        else:
            pending = self.state["shutdown_pending"] is not None
            blink = int(now * 4) % 2 == 0
            alarms = self._core_active_alarms()
            wanted = {
                "NET": self._network_ok(now),
                "STUDIO": (now - float(getattr(self.core, "last_authenticated_api_access", 0.0) or 0.0)) < STUDIO_LED_HOLD_S
                if hasattr(self.core, "last_authenticated_api_access") else False,
                "TEMP": "CORE_TEMPERATURE" in self._active_alarms or "CORE_CONDENSATION" in self._active_alarms
                or "CORE_SENSOR_SHT41" in self._active_alarms,
                "ALARM": bool(alarms) or pending and blink,
                "BUS_A": self._bus_all_answering("A"),
                "BUS_B": self._bus_all_answering("B"),
            }
        for name, on in wanted.items():
            if self._led_sent.get(name) != on:
                self.backend.set_led(name, on)
                self._led_sent[name] = on
        self.state["leds"] = dict(wanted)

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
        self._net_ok = api_running and self._has_address()
        return self._net_ok

    @staticmethod
    def _has_address() -> bool:
        try:
            infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        except OSError:
            return False
        return any(not info[4][0].startswith("127.") for info in infos)

    def _rgb(self, now: float):
        rules = self.cfg["rgb"]
        test = self.state["led_test_until"] is not None and now < self.state["led_test_until"]
        if self.backend.rgb_needs_init():
            self.backend.rgb_init()
            self._rgb_sent = {}
        tags = getattr(self.core, "tag_manager", None)
        for n in range(1, RGB_COUNT + 1):
            if test:
                output = (255, 255, 255, 255)
            elif n <= len(rules):
                rule = rules[n - 1]
                tag = rule.get("tag", "") if isinstance(rule, dict) else getattr(rule, "tag", "")
                on_true = rule.get("on_true") if isinstance(rule, dict) else getattr(rule, "on_true", None)
                on_false = rule.get("on_false") if isinstance(rule, dict) else getattr(rule, "on_false", None)
                if tag:
                    value = tags.get_value(tag) if tags is not None else None
                    effect = on_true if value is True else on_false
                else:
                    effect = on_true
                output = rgb_effect_output(effect or {}, now)
            else:
                output = (0, 0, 0, 0)
            if self._rgb_sent.get(n) != output:
                self.backend.set_rgb(n, *output)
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
        if alarm_id not in self._active_alarms:
            self._active_alarms.add(alarm_id)
            self.state["alarms"] = sorted(self._active_alarms)
            if manager is not None:
                manager.trigger_alarm(alarm_id, message, priority=ALARM_PRIORITY.get(alarm_id, 2))

    def _clear(self, alarm_id: str):
        manager = getattr(self.core, "alarm_manager", None)
        if alarm_id in self._active_alarms:
            self._active_alarms.discard(alarm_id)
            self.state["alarms"] = sorted(self._active_alarms)
            if manager is not None:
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
