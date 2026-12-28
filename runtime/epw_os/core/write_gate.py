"""The controller's own "do not start a write now" switch.

CORE01 rev. D raises PWR_OK_N a few milliseconds before the 24 V supply
is really gone (the board's capacitors carry the Pi for that long). In
that window the only sensible thing is to NOT begin a new write to the
SD card: a file half-written at power loss is a file the next start
refuses (runtime_state.json, controller.local.json, projekt.epw's own
settings write-back, the historian's batches). atomic_write_json(),
ProjectManager.save_project() and the historian worker ask here first.

Headless, standard library, process-wide: whoever notices the power
going (hardware/core_board.py) calls suspend_writes(); when the supply
returns, resume_writes(). On a PC, or without the board, nothing ever
suspends and every caller behaves exactly as before.
"""
import threading
import time

_lock = threading.Lock()
_suspended_reason = None
_suspended_at = None


def suspend_writes(reason: str) -> None:
    global _suspended_reason, _suspended_at
    with _lock:
        if _suspended_reason is None:
            _suspended_at = time.monotonic()
        _suspended_reason = str(reason or "writes suspended")


def resume_writes() -> float:
    """Clears the suspension; returns how long it lasted (seconds), 0 when
    nothing was suspended."""
    global _suspended_reason, _suspended_at
    with _lock:
        held = (time.monotonic() - _suspended_at) if _suspended_at is not None else 0.0
        _suspended_reason, _suspended_at = None, None
        return held


def writes_allowed() -> bool:
    return _suspended_reason is None


def suspension_reason():
    return _suspended_reason


class WritesSuspended(OSError):
    """Raised by writers that refuse to start while the supply is going;
    an OSError, so every caller's existing "could not write" handling
    applies unchanged."""


def check_writes_allowed(what: str = "write") -> None:
    reason = _suspended_reason
    if reason is not None:
        raise WritesSuspended(f"{what} not started: {reason}")
