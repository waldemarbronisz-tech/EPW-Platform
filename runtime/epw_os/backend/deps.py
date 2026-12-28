"""The API's dependency guards, in a module neither router imports back.

WHY THIS FILE EXISTS. These guards used to live in backend/api.py, and
backend/connect_api.py + backend/modules_api.py imported them from there
- while api.py, at its bottom, imported those two modules' routers to
include them. A cycle, and one whose outcome depended on which module
Python happened to load first:

    import epw_os.backend.api first      -> works, 43 routes
    import epw_os.backend.connect_api    -> ImportError: cannot import
                                            name 'router' from partially
                                            initialized module

The failure mode was not a crash anybody would notice. api.py's import
of the routers is unguarded, so on the unlucky order the whole import
failed loudly - but on a machine that imported api.py first, everything
looked fine. The security test that walks app.routes and demands a login
on each one then covered /api/v1/connect, /energy and /modules on one
machine and silently skipped them on another.

Guards go here, api.py and both router modules import FROM here, and
nothing imports api.py back. Order stops mattering.

api.py re-exports every name below, so `api._require_reader` and friends
keep resolving for existing callers. A test that MONKEYPATCHES one of
them must patch it HERE, though: the guards call each other through this
module's own globals, so replacing the attribute on api.py would change
a name nothing reads.
"""
from typing import Optional

from fastapi import Depends, HTTPException, Request, Header

from epw_os.core.access_manager import AccessLevel
from epw_os.core.web_accounts import COOKIE_NAME


# Headers a reverse proxy adds. A request carrying any of them did NOT come
# from this controller itself even when its socket peer is 127.0.0.1 -
# `tailscale serve`, nginx and friends all connect from the loopback
# interface. Such a request is never treated as local (etap 4).
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-real-ip", "forwarded", "via",
                 "tailscale-user-login", "tailscale-user-name")
_LOCAL_ADDRESSES = ("127.0.0.1", "::1", "localhost")


# Models
# Dependency to retrieve the shared headless EPWCore
def get_core(request: Request):
    if not hasattr(request.app.state, "core"):
        raise HTTPException(status_code=503, detail="EPWCore not bound to API state.")
    return request.app.state.core


class Identity(str):
    """Who a request is - a str whose VALUE is the access level (so every
    existing `level` comparison and `level.actor` keeps working) with
    the person behind it attached, when there is one:

      kind      "session"     a person at a browser (password + cookie)
                "user_token"  a person's own remote token (Home Assistant)
                "level_token" a machine with a per-level token (Studio)
                "local"       anonymous read from the controller itself,
                              allowed only by api.open_local_reads
      user_id   the project's user id, or None for a machine
      name      the person's name, or None
      actor     what the audit trail records: "WEB:Jan Kowalski",
                "API:Jan Kowalski", "API:Engineer", "LOCAL:User" - a name
                whenever a person is known (etap 4: "kto, nie API:poziom")."""

    def __new__(cls, level: str, kind: str = "level_token", user_id=None, name=None):
        obj = str.__new__(cls, level)
        obj.kind = kind
        obj.user_id = user_id
        obj.name = name
        prefix = {"session": "WEB", "user_token": "API", "level_token": "API", "local": "LOCAL"}.get(kind, "API")
        obj.actor = f"{prefix}:{name}" if name else f"{prefix}:{level}"
        return obj

    @property
    def level(self) -> str:
        return str(self)


def _bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def _identify(core, request: Optional[Request], authorization: Optional[str]) -> Optional[Identity]:
    """The three ways in, in order: a browser session cookie, a person's
    remote token, a machine's level token. None = nobody."""
    if request is not None:
        token = request.cookies.get(COOKIE_NAME)
        accounts = getattr(core, "web_accounts", None)
        if token and accounts is not None:
            user = accounts.resolve_session(token)
            if user is not None:
                return Identity(user["level"], "session", user["id"], user.get("name") or user["id"])
    token = _bearer(authorization)
    if token:
        access = getattr(core, "access_manager", None)
        resolve_user = getattr(access, "resolve_remote_token", None)
        user = resolve_user(token) if callable(resolve_user) else None
        if user is not None:
            return Identity(user["level"], "user_token", user["id"], user.get("name") or user["id"])
        level = core.api_auth.resolve_level(token)
        if level:
            return Identity(level, "level_token")
    return None


def _client_host(request: Optional[Request]) -> str:
    client = getattr(request, "client", None) if request is not None else None
    return (client.host if client else "") or ""


def _is_proxied(request: Optional[Request]) -> bool:
    if request is None:
        return False
    return any(name in request.headers for name in PROXY_HEADERS)


def _from_controller_itself(request: Optional[Request]) -> bool:
    """A request from this very machine, not relayed by a proxy."""
    return _client_host(request) in _LOCAL_ADDRESSES and not _is_proxied(request)


def _open_local_reads(core) -> bool:
    pm = getattr(core, "project_manager", None)
    getter = getattr(pm, "get_api_settings", None)
    settings = getter() if callable(getter) else {}
    return bool((settings or {}).get("open_local_reads", False))


def _require_reader(request: Request, core=Depends(get_core), authorization: Optional[str] = Header(None)) -> Identity:
    """Etap 4: every read needs a login - a session, a person's token or a
    machine's token - with one exception, /api/v1/health, which carries
    no installation data. The controller's own setting
    api.open_local_reads (controller.local.json) lets reads from the
    controller ITSELF stay open; a request relayed by a proxy (`tailscale
    serve` and the like arrive from 127.0.0.1 too) is recognised by its
    headers and still has to log in. 401, not audited: a read refused is
    noise, not an attack worth a register entry."""
    identity = _identify(core, request, authorization)
    if identity is not None:
        return identity
    if _open_local_reads(core) and _from_controller_itself(request):
        return Identity(AccessLevel.USER, "local")
    raise HTTPException(status_code=401, detail="Login required: a session, a user token or an API token "
                                                "(Authorization: Bearer <token>).")


def _require_operator(request: Request, core=Depends(get_core), authorization: Optional[str] = Header(None)) -> Identity:
    """FastAPI dependency gating any state-changing endpoint (today:
    POST /api/v1/commands) at Operator or above - the same rule
    mv_control.md documents for the GUI's own Force buttons ("User nie
    steruje. Kropka" - GRANICE). The identity comes ENTIRELY from what the
    request presents (a session, a person's token, a level token - see
    _identify()); a missing, malformed, or unrecognized credential is
    nobody, exactly like an operator who never entered a PIN on the
    physical HMI. Every rejection here - not just a missing header, but
    also a valid-but-insufficient identity - is logged to the audit
    trail as a failed authentication (Task, DOWOD: "nieudane proby
    uwierzytelnienia trafiaja do dziennika audytowego"), with the
    identity actually resolved (or none) as the recorded actor - never a
    client-supplied name."""
    return _resolve_or_reject(core, authorization, AccessLevel.OPERATOR, "POST /api/v1/commands", request=request)


def _require_engineer(request: Request, core=Depends(get_core), authorization: Optional[str] = Header(None)) -> Identity:
    """Engineer gate for the project endpoints (task "wysyłanie projektu
    na sterownik przez REST": "tokenu na poziomie Engineer") - the same
    rule the panel's own File > Open (install) applies."""
    return _resolve_or_reject(core, authorization, AccessLevel.ENGINEER, "project install/download", request=request)


def _require_engineer_readonly(request: Request, core=Depends(get_core),
                               authorization: Optional[str] = Header(None)) -> Identity:
    """Engineer, but nothing changes on the controller (a force
    heartbeat keeps what is held; inspecting a backup applies nothing) -
    allowed in LOCAL control too."""
    return _resolve_or_reject(core, authorization, AccessLevel.ENGINEER, "engineer read", changes_state=False,
                              request=request)


def _refuse_if_local(core, what: str):
    """The control place (core/operating_mode.py, owner's decision
    2026-09-24): in LOCAL, no CHANGE may arrive over this link - the
    operator at the panel has locked it. Reads are untouched. 423 Locked,
    audited, so a Studio that was refused sees why."""
    manager = getattr(core, "operating_mode", None)
    allowed = manager.remote_allowed() if manager is not None and hasattr(manager, "remote_allowed") else True
    if allowed:
        return
    if core.audit_logger is not None:
        core.audit_logger.record("REMOTE_REFUSED_LOCAL", "API", f"{what}: the controller is in LOCAL control",
                                 success=False)
    raise HTTPException(status_code=423, detail={
        "error": "local_control",
        "reason": "The controller is in LOCAL control - changes over the engineering link are refused until the "
                  "operator at the panel switches to REMOTE.",
    })


def _resolve_or_reject(core, authorization, required_level, what: str, changes_state: bool = True,
                       request: Optional[Request] = None) -> Identity:
    if changes_state:
        _refuse_if_local(core, what)
    identity = _identify(core, request, authorization)
    level = str(identity) if identity is not None else None
    if not core.api_auth.has_access(level, required_level):
        actor = identity.actor if identity is not None else "API (no/invalid token)"
        if core.audit_logger is not None:
            core.audit_logger.record(
                "API_AUTH_FAILED", actor,
                f"{what} requires {required_level} level or higher", success=False,
            )
        raise HTTPException(
            status_code=401,
            detail=f"{required_level} (or higher) level required - sign in, or present a token "
                   f"(Authorization: Bearer <token>)",
        )
    note = getattr(core, "note_api_access", None)
    if callable(note):
        note(level)        # the CORE board's STUDIO LED: an authenticated engineering link is live
    return identity
