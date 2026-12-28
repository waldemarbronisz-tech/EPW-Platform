"""One connected device: identity first, then polling at the profile's
rates, exponential backoff when it is silent, and values that lose their
GOOD quality by themselves when nobody refreshes them.

A read that fails NEVER replaces a value with zero: the last value stays
visible, its quality turns STALE (too old) or BAD (the device said
"not available" or something impossible).
"""
import threading
import time
from collections import deque

from epw_os.connect.adapters import SUNSPEC_POINTS, AdapterError
from epw_os.connect.model import BAD, GOOD, NUMBER, STALE, UNKNOWN, Reading, judge, point_def

# connection states
DISABLED, CONNECTING, ONLINE, OFFLINE, WRONG_DEVICE = "DISABLED", "CONNECTING", "ONLINE", "OFFLINE", "WRONG_DEVICE"

BACKOFF_START_S, BACKOFF_MAX_S, IDENTITY_RETRY_S, OFFLINE_AFTER = 2.0, 300.0, 300.0, 3


class ConnectedDevice:
    def __init__(self, device_id: str, name: str, profile: dict, adapter, enabled=True, allow_control=False, clock=time.time):
        self.id, self.name, self.profile, self.adapter = device_id, name, profile, adapter
        self.enabled, self.allow_control, self.clock = enabled, bool(allow_control), clock
        self.points = profile.get("points") or (SUNSPEC_POINTS if profile["protocol"] == "sunspec" else [])
        self.state = CONNECTING if enabled else DISABLED
        self.identity = ""
        self.io, self.lock = threading.RLock(), threading.RLock()      # the wire / the values; io is always taken first
        self.readings, self._due = {}, {}
        for d in self.points:
            pd = point_def(d["point"])
            self.readings[pd.name] = Reading(pd.name, unit=pd.unit, source=device_id, max_age_s=float(d.get("max_age_s") or max(15.0, 3 * float(d.get("poll_s", 5)))),
                                             comm_status=self.state)
            self._due[pd.name] = 0.0
        self.next_poll = 0.0
        self.last_success = None
        self.last_error = ""
        self.requests = self.failures = self.consecutive = self.reconnects = 0
        self.latency_ms = None
        self.log = deque(maxlen=50)          # (time, text) - the communication log of this device

    # --- polling -------------------------------------------------------------------

    def _note(self, text):
        if not self.log or self.log[-1][1] != text:
            self.log.append((self.clock(), text))

    def _state(self, state):
        if state != self.state:
            self._note(f"{self.state} -> {state}")
            self.state = state
        for r in self.readings.values():
            r.comm_status = state

    def backoff_s(self) -> float:
        return min(BACKOFF_MAX_S, BACKOFF_START_S * 2 ** max(0, self.consecutive - 1))

    def poll(self, now=None) -> bool:
        """One cycle if it is due. True when the device was asked. Talks
        under `io` only: whoever shows the values never waits for a
        device that does not answer."""
        now = self.clock() if now is None else now
        with self.io:
            if not self.enabled or now < self.next_poll:
                self.age(now)
                return False
            started, values, due, error, wrong = time.perf_counter(), {}, [], None, None
            was_online = self.state == ONLINE
            try:
                if not was_online:
                    ok, text = self.adapter.identify()
                    self.identity, wrong = text, None if ok else text
                if wrong is None:
                    due = [d for d in self.points if self._due[d["point"]] <= now]
                    values = self.adapter.read(due) if due else {}
            except AdapterError as e:
                error = str(e)
            with self.lock:
                self.requests += 1
                if wrong is not None:
                    self.last_error = wrong
                    self._state(WRONG_DEVICE)
                    for r in self.readings.values():      # numbers from a stranger mean nothing
                        r.quality, r.reason = BAD, "the device is not the one the profile describes"
                    self.next_poll = now + IDENTITY_RETRY_S
                elif error is not None:
                    self.failures += 1
                    self.consecutive += 1
                    self.last_error = error
                    self._note(error)
                    if not was_online or self.consecutive >= OFFLINE_AFTER:
                        self._state(OFFLINE)
                    self.next_poll = now + self.backoff_s()
                else:
                    if not was_online and self.last_success is not None:
                        self.reconnects += 1
                    self._store(values, due, now)
                    self.latency_ms = round((time.perf_counter() - started) * 1000, 1)
                    self.last_success, self.consecutive, self.last_error = now, 0, ""
                    self._state(ONLINE)
                    self.next_poll = max(now + 0.2, min(self._due.values(), default=now + 5))
                self.age(now)
            return True

    def _store(self, values, due, now):
        for d in due:
            self._due[d["point"]] = now + float(d.get("poll_s", 5))
        for name, value in values.items():
            r = self.readings.get(name)
            if r is None:
                continue
            quality, reason = judge(point_def(name), value)
            if quality == GOOD:
                r.value, r.quality, r.reason, r.timestamp = value, GOOD, "", now
            else:
                r.quality, r.reason = quality, reason         # the last good value and ITS time stay

    def age(self, now=None):
        now = self.clock() if now is None else now
        for r in self.readings.values():        # callers hold the lock or own the only thread
            if r.quality == GOOD and r.current_quality(now) == STALE:
                r.quality, r.reason = STALE, f"not refreshed for {r.age_s(now):.0f} s"

    # --- what others see --------------------------------------------------------------

    def snapshot(self, now=None) -> dict:
        """{point: copy of Reading} - consistent, safe to keep."""
        from copy import copy
        with self.lock:
            self.age(now)
            return {k: copy(v) for k, v in self.readings.items()}

    def diagnostics(self) -> dict:
        with self.lock:
            p = self.profile
            return {"id": self.id, "name": self.name, "manufacturer": p["manufacturer"], "model": p["model"], "category": p["category"], "protocol": p["protocol"],
                    "profile": p["id"], "profile_verified": bool(p.get("verified")), "state": self.state, "identity": self.identity, "enabled": self.enabled,
                    "allow_control": self.allow_control, "last_success": self.last_success, "last_error": self.last_error, "requests": self.requests,
                    "failures": self.failures, "error_rate": round(self.failures / self.requests, 3) if self.requests else 0.0, "reconnects": self.reconnects,
                    "latency_ms": self.latency_ms, "log": [{"time": t, "text": s} for t, s in self.log]}


__all__ = ["ConnectedDevice", "DISABLED", "CONNECTING", "ONLINE", "OFFLINE", "WRONG_DEVICE", "UNKNOWN", "NUMBER"]
