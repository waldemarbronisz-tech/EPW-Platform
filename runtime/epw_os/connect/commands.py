"""The one path by which anything is ever written to a connected device.

A command passes only when ALL of these hold, checked in this order:
 1. the device is configured and its profile documents the command,
 2. "allow_control" was switched on for this very device (default: off),
 3. the caller's access level (Engineer by hand; Operator only when the
    project says so; the energy manager uses its own, separately granted
    actor),
 4. control place: a remote caller is refused in LOCAL,
 5. the device is ONLINE with a confirmed identity,
 6. the value is a finite number inside the manual's min..max,
 7. the change is not faster than min_interval_s (flash wear, compressor).
The result is read back where the profile says it can be, and every
attempt - passed or refused - is written to the audit trail.

Return to automatic: expire() calls `restore` of a command that has one
(e.g. "power limit 100 %") when its hold time runs out, so a controller
that loses interest does not leave a device limited for ever.
"""
import math
import threading
import time

from epw_os.connect.adapters import AdapterError
from epw_os.connect.device import ONLINE

OK, REFUSED, FAILED = "OK", "REFUSED", "FAILED"
ENERGY_MANAGER = "ENERGY_MANAGER"


class CommandGateway:
    def __init__(self, get_device, audit=None, has_level=None, remote_allowed=lambda: True, simulated=lambda: False, clock=time.time):
        self._device, self._audit, self._has_level = get_device, audit, has_level
        self._remote_allowed, self._simulated, self.clock = remote_allowed, simulated, clock
        self._last, self._holds, self._lock = {}, {}, threading.RLock()

    def _done(self, result, device_id, command_id, value, actor, reason=""):
        if self._audit:
            self._audit("CONNECT_COMMAND" if result != REFUSED else "CONNECT_COMMAND_REFUSED", actor, f"{device_id}.{command_id} = {value} -> {result}" + (f" ({reason})" if reason else ""),
                        success=result == OK)
        return {"result": result, "device": device_id, "command": command_id, "value": value, "reason": reason, "time": self.clock()}

    def execute(self, device_id, command_id, value, actor="", level=None, remote=False, hold_s=None) -> dict:
        def refuse(why):
            return self._done(REFUSED, device_id, command_id, value, actor, why)
        dev = self._device(device_id)
        if dev is None:
            return refuse("unknown device")
        cmd = next((c for c in dev.profile.get("commands", []) if c["id"] == command_id), None)
        if cmd is None:
            return refuse("the profile documents no such command")
        if not dev.allow_control:
            return refuse("control of this device is switched off")
        if level != ENERGY_MANAGER and (self._has_level is None or not self._has_level(level, cmd.get("level", "Engineer"))):
            return refuse(f"requires {cmd.get('level', 'Engineer')} level")
        if level == ENERGY_MANAGER and not cmd.get("energy_manager", False):
            return refuse("the profile does not release this command to the energy manager")
        if remote and not self._remote_allowed():
            return refuse("the controller is in LOCAL control")
        if self._simulated():
            return refuse("the controller is in SIMULATION MODE - nothing is sent to real devices")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return refuse("value is not a number")
        if not cmd["min"] <= value <= cmd["max"]:
            return refuse(f"outside {cmd['min']}..{cmd['max']}")
        with self._lock:
            key, now = (device_id, command_id), self.clock()
            last = self._last.get(key)
            wait = 0 if last is None else cmd.get("min_interval_s", 60) - (now - last)
            if wait > 0:
                return refuse(f"too soon, {wait:.0f} s to wait")
            with dev.io:
                if dev.state != ONLINE:
                    return refuse(f"device is {dev.state}")
                raw = int(round((value - cmd.get("offset", 0)) / cmd.get("scale", 1)))
                self._last[key] = now
                try:
                    dev.adapter.write(cmd, raw)
                    if cmd.get("readback", True):
                        got = dev.adapter.read_raw(cmd)
                        if got != raw:
                            return self._done(FAILED, device_id, command_id, value, actor, f"read back {got}, sent {raw}")
                except (AdapterError, OverflowError, ValueError, ArithmeticError) as e:
                    return self._done(FAILED, device_id, command_id, value, actor, str(e) or type(e).__name__)
            if hold_s and "restore" in cmd and value != cmd["restore"]:
                self._holds[key] = (now + float(hold_s), cmd["restore"])
            else:
                self._holds.pop(key, None)
        return self._done(OK, device_id, command_id, value, actor)

    def expire(self, now=None):
        """Gives timed-out commands back to the device's own control."""
        now = self.clock() if now is None else now
        for (device_id, command_id), (until, value) in list(self._holds.items()):
            if now >= until:
                r = self.execute(device_id, command_id, value, actor="EPW CONNECT (hold expired)", level=ENERGY_MANAGER)
                if r["result"] != OK:      # keep trying - rate limit or a silent device
                    with self._lock:
                        self._holds[(device_id, command_id)] = (now + 60, value)

    def holds(self):
        return [{"device": d, "command": c, "until": u, "restore": v} for (d, c), (u, v) in list(self._holds.items())]
