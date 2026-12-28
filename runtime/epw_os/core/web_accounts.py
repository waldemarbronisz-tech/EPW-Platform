"""Passwords and browser sessions for the controller's named accounts
(etap 4, "dostęp zdalny").

One account, three ways in, each for something else:
  PIN       the touchscreen (AccessManager, access.local.json)
  password  a person at a browser - THIS module: a strong hash, a file
            outside git, a session with an expiry, a limit on attempts
  token     a machine - Home Assistant, Studio, a script (AccessManager's
            per-user remote token, or ApiAuth's per-level token)

The account itself - who exists, their level, their zones, whether they
are enabled - is the project's user list (shared/project_format.py's
IntrusionUser, AccessManager.set_users()): it has to be the same person
at the keypad, in the browser and over MQTT, and the project already
carries it. What this module adds is one more credential for that
person, kept on THIS controller only, like their PIN. A user the
project disables or drops stops signing in by every road at once.

Passwords: PBKDF2-HMAC-SHA256, 16-byte random salt, 310 000 iterations
(OWASP's 2023 figure), stored as hex in web_accounts.local.json - never
the password, never in a log, never in an API answer. Sessions: a random
token in an HttpOnly cookie, kept in memory only (a restart signs
everybody out), idle and absolute expiry, checked against the user's
current record on EVERY request. Attempts: after LOCKOUT_THRESHOLD
failures for one login name or from one address, that name/address is
refused for LOCKOUT_SECONDS even with the right password.
"""
import hashlib
import json
import os
import secrets
import threading
import time
from typing import Optional

from epw_os.core.logging import log

PBKDF2_ITERATIONS = 310_000
SALT_BYTES = 16
MIN_PASSWORD_LENGTH = 8
LOCKOUT_THRESHOLD = 5
LOCKOUT_SECONDS = 300.0
SESSION_IDLE_SECONDS = 30 * 60
SESSION_MAX_SECONDS = 12 * 3600
COOKIE_NAME = "epw_session"


def hash_password(password: str, salt: bytes = None, iterations: int = PBKDF2_ITERATIONS) -> dict:
    salt = salt if salt is not None else secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return {"algorithm": "pbkdf2_sha256", "iterations": iterations, "salt": salt.hex(), "hash": digest.hex()}


def verify_password(password: str, record: dict) -> bool:
    try:
        salt = bytes.fromhex(record["salt"])
        iterations = int(record.get("iterations", PBKDF2_ITERATIONS))
        expected = bytes.fromhex(record["hash"])
    except (KeyError, TypeError, ValueError):
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return secrets.compare_digest(digest, expected)


class WebAccounts:
    DEFAULT_CONFIG_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "web_accounts.local.json"
    )

    def __init__(self, access_manager, config_path: str = None, clock=time.monotonic,
                 idle_seconds: float = SESSION_IDLE_SECONDS, max_seconds: float = SESSION_MAX_SECONDS,
                 event_bus=None):
        self.access_manager = access_manager
        self.config_path = config_path or os.environ.get("EPW_WEB_ACCOUNTS_FILE") or self.DEFAULT_CONFIG_PATH
        self.clock = clock
        self.idle_seconds = float(idle_seconds)
        self.max_seconds = float(max_seconds)
        self.event_bus = event_bus
        self._lock = threading.RLock()
        self._passwords = {}          # user id -> hash record
        self._sessions = {}           # token -> {"user_id", "created", "last_seen", "address"}
        self._failures = {}           # login name or address -> [count, locked_until]
        self._load()

    # -- storage --------------------------------------------------------------------------------

    def _load(self):
        if not os.path.exists(self.config_path):
            return
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            passwords = data.get("password_hashes", {})
            self._passwords = {str(k): dict(v) for k, v in passwords.items() if isinstance(v, dict)}
        except (OSError, ValueError) as e:
            log.error(f"web_accounts.local.json unreadable ({e}) - nobody can sign in with a password until it is fixed.")

    def _save(self):
        directory = os.path.dirname(self.config_path) or "."
        os.makedirs(directory, exist_ok=True)
        payload = json.dumps({"password_hashes": self._passwords}, indent=2)
        tmp = self.config_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(tmp, self.config_path)
        try:
            os.chmod(self.config_path, 0o600)
        except OSError:
            pass

    # -- the account behind a login name --------------------------------------------------------

    def _user(self, user_id: str):
        """The project's record for this login name (case-insensitive on
        the id), or None. A disabled user is returned too - callers check
        `enabled` themselves so they can say why they refused."""
        if not user_id or self.access_manager is None:
            return None
        getter = getattr(self.access_manager, "get_user", None)
        user = getter(user_id) if callable(getter) else None
        if user is None:
            listing = getattr(self.access_manager, "get_users", None)
            for candidate in (listing() if callable(listing) else []):
                if str(candidate.get("id", "")).lower() == str(user_id).lower():
                    user = dict(candidate)
                    break
        return user

    def has_password(self, user_id: str) -> bool:
        with self._lock:
            return user_id in self._passwords

    def set_password(self, user_id: str, password: str, actor: str = "") -> tuple:
        """(ok, reason). Refused for an unknown user, an empty or short
        password. Every existing session of that user is ended."""
        user = self._user(user_id)
        if user is None:
            return False, f"unknown user {user_id!r}"
        if not password or len(password) < MIN_PASSWORD_LENGTH:
            return False, f"the password must have at least {MIN_PASSWORD_LENGTH} characters"
        with self._lock:
            self._passwords[user["id"]] = hash_password(password)
            self._save()
            for token in [t for t, s in self._sessions.items() if s["user_id"] == user["id"]]:
                self._sessions.pop(token, None)
        log.info(f"Web password set for user {user['name']!r} by {actor or 'the controller'}.")
        return True, ""

    def clear_password(self, user_id: str) -> bool:
        with self._lock:
            existed = self._passwords.pop(user_id, None) is not None
            if existed:
                self._save()
            for token in [t for t, s in self._sessions.items() if s["user_id"] == user_id]:
                self._sessions.pop(token, None)
        return existed

    def accounts(self) -> list:
        """Every account as the Engineer sees it - never a hash, never a
        password: id, name, level, zones, enabled, and which credentials
        exist."""
        listing = getattr(self.access_manager, "get_users", None)
        users = listing() if callable(listing) else []
        with self._lock:
            return [dict(id=u["id"], name=u.get("name", u["id"]), level=u.get("level"), zones=list(u.get("zones") or []),
                         enabled=bool(u.get("enabled", True)), has_pin=bool(u.get("has_pin")),
                         has_remote_token=bool(u.get("has_remote_token")), has_password=u["id"] in self._passwords,
                         sessions=len([s for s in self._sessions.values() if s["user_id"] == u["id"]]))
                    for u in users]

    # -- attempts and lockout -------------------------------------------------------------------

    def _locked(self, key: str) -> bool:
        entry = self._failures.get(key)
        return bool(entry) and entry[1] > self.clock()

    def lockout_remaining_seconds(self, key: str) -> float:
        entry = self._failures.get(key)
        return max(0.0, entry[1] - self.clock()) if entry else 0.0

    def _failed(self, *keys):
        now = self.clock()
        for key in keys:
            if not key:
                continue
            count, _until = self._failures.get(key, [0, 0.0])
            count += 1
            until = now + LOCKOUT_SECONDS if count >= LOCKOUT_THRESHOLD else 0.0
            self._failures[key] = [count, until]

    def _succeeded(self, *keys):
        for key in keys:
            self._failures.pop(key, None)

    # -- sessions ----------------------------------------------------------------------------------

    def login(self, user_id: str, password: str, address: str = "") -> tuple:
        """(session token, user record, "") on success; (None, None,
        reason) otherwise. The reason is for the log - the browser gets
        one and the same "refused" whatever the cause, so a login name
        cannot be probed."""
        user_id = str(user_id or "").strip()
        with self._lock:
            if self._locked(user_id.lower()) or self._locked(address):
                return None, None, "locked out after repeated failures"
            user = self._user(user_id)
            record = self._passwords.get(user["id"]) if user else None
            if user is None or record is None:
                # Burn the same time as a real check so a missing account is not faster.
                verify_password(password or "", hash_password("x"))
                self._failed(user_id.lower(), address)
                return None, None, "unknown user or no password set"
            if not verify_password(password or "", record):
                self._failed(user_id.lower(), address)
                return None, None, "wrong password"
            if not user.get("enabled", True):
                self._failed(user_id.lower(), address)
                return None, None, "account disabled"
            self._succeeded(user_id.lower(), address)
            token = secrets.token_urlsafe(32)
            now = self.clock()
            self._sessions[token] = {"user_id": user["id"], "created": now, "last_seen": now, "address": address}
        log.info(f"Web session opened for {user['name']!r} from {address or '?'}.")
        if self.event_bus is not None:
            self.event_bus.emit("web_login", user["id"], True)
        return token, dict(user), ""

    def resolve_session(self, token: Optional[str]):
        """The user behind a session cookie, or None: unknown token, idle
        or absolute expiry, a user since disabled or dropped from the
        project. Touches the session's last_seen."""
        if not token:
            return None
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            now = self.clock()
            if now - session["last_seen"] > self.idle_seconds or now - session["created"] > self.max_seconds:
                self._sessions.pop(token, None)
                return None
            user = self._user(session["user_id"])
            if user is None or not user.get("enabled", True) or session["user_id"] not in self._passwords:
                self._sessions.pop(token, None)
                return None
            session["last_seen"] = now
            return dict(user)

    def logout(self, token: Optional[str]) -> bool:
        with self._lock:
            return self._sessions.pop(token, None) is not None if token else False

    def session_count(self) -> int:
        with self._lock:
            return len(self._sessions)
