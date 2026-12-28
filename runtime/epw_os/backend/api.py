"""REST API (Task: "zamknac luke bezpieczenstwa w REST API").

Runs alongside the GUI, always, on its own thread (see main.py's
run_backend()) - so anything reachable here is reachable without ever
touching a PIN prompt in the desktop UI. Three real defects existed
before this task and are fixed here:

BLAD 1 (KRYTYCZNY): POST /api/v1/commands called
CommandManager.request_command() directly, with zero access-level
check anywhere in the chain (CommandManager itself checks only
safety_kernel/logic_engine - never access level; that gate lives
entirely in GUI click handlers, which this endpoint bypassed
completely) - anyone reaching the port could issue any command with no
PIN and no level. Fixed by requiring a bearer token (Authorization:
Bearer <token>) resolved through the new ApiAuth
(epw_os/core/api_auth.py) - see that module's own docstring for the
full design and epw_os/help/{en,pl}/api_what.md / SESSION_REPORT.md for
the authentication-mechanism trade-off writeup. The caller's level is
determined ENTIRELY by which token they present - the old "user" field
in the request body, which the audit log simply believed, is gone.

BLAD 2: GET /api/v1/tags iterated a hardcoded empty list
("for name, tag in []") - always returned []. Fixed: reads
TagManager.list_tags() for real, with an optional "?prefix=" filter
(the tag count in this app is a few hundred, not enough to justify
real pagination - see SESSION_REPORT.md for the sizing reasoning).

BLAD 4: POST /api/v1/commands ended on a bare "pass" (returning null)
whenever a command was actually accepted - the caller got no
confirmation, no command id, nothing. Fixed: returns the real
CommandRecord's id/state/reason/timestamp, using
request_command_ex() (the exact same dispatch path the GUI's own Force
buttons use, not the older request_command() wrapper) so the response
reflects the real, full command lifecycle, not a boolean summary of it.

GET endpoints (health/tags/alarms) stay unauthenticated on purpose:
they are read-only, and every GUI page in this app is viewable at User
level with no PIN at all (see al_matrix.md) - an unauthenticated API
caller is exactly a User-equivalent, and User already sees this much
in the GUI. Only a genuinely state-changing endpoint - today, only
POST /api/v1/commands - requires authentication (GRANICE's own
wording: "Endpointy ZMIENIAJACE STAN... MUSZA wymagac
uwierzytelnienia").
"""
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Request, Header, Response
from pydantic import BaseModel
import logging
import os
import tempfile
import threading
import time

from epw_os.core.access_manager import AccessLevel
from epw_os.core.web_accounts import COOKIE_NAME

# No interactive docs and no OpenAPI document: etap 4 ("logowanie także na
# odczytach, bez wyjątków poza prostym /health") - the API's own
# description of itself is not served to an anonymous caller either.
app = FastAPI(title="EPW OS API", docs_url=None, redoc_url=None, openapi_url=None)
logger = logging.getLogger("API")

# Headers a reverse proxy adds. A request carrying any of them did NOT come
# from this controller itself even when its socket peer is 127.0.0.1 -
# `tailscale serve`, nginx and friends all connect from the loopback
# interface. Such a request is never treated as local (etap 4).
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-real-ip", "forwarded", "via",
                 "tailscale-user-login", "tailscale-user-name")
_LOCAL_ADDRESSES = ("127.0.0.1", "::1", "localhost")


# Models
class ForceRequest(BaseModel):
    tag: str
    value: object


class BitWriteRequest(BaseModel):
    value: object


class ProtectionTestRequest(BaseModel):
    kind: str        # "process" | "apparatus"
    id: str          # the process protection's id, or the apparatus id


class ModeRequest(BaseModel):
    mode: str        # core/operating_mode.py MODES


class CommandRequest(BaseModel):
    device_tag: str
    command: str
    # Deliberately no "user" field (Task, BLAD 1 - nonnegotiable
    # requirement: "Pole 'user' w obecnej postaci ma zniknac albo
    # przestac miec znaczenie dla uprawnien"). The caller's identity is
    # the access level their bearer token resolves to - see
    # _require_operator() below - never anything the request body says.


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


@app.get("/api/v1/health")
def get_health(core=Depends(get_core)):
    """Returns the subsystem health states."""
    return {
        "status": "UP" if core.is_running else "DOWN",
        "subsystems": core.health_manager.get_health(),
    }


@app.get("/api/v1/logic")
def get_logic(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """What the logic program is doing right now: whether a program is
    loaded at all, whether the scan is running, its cycle time, how many
    scans it has run, the longest one, which outputs it drives and why it
    is not running if it is not.

    /api/v1/health only ever says RUNNING/FAULT/DEGRADED for the whole
    subsystem - true but not enough to tell "no logic in this project"
    from "the program was refused". Read-only and unauthenticated, like
    the other views (forces, alarms): what the controller is executing is
    deliberately visible to everyone.
    """
    engine = getattr(core, "logic_engine", None)
    if engine is None:
        raise HTTPException(status_code=404, detail="This controller has no logic engine.")
    return engine.get_status()


@app.post("/api/v1/logic/reload")
def reload_logic(core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Puts the project's current logic program into the scan without
    restarting the controller (Engineer token, audited) - see
    EPWCore.reload_logic()."""
    result = core.reload_logic(actor=level.actor, level=None)
    if not result["success"]:
        raise HTTPException(status_code=409, detail={"error": "logic_reload_failed",
                                                     "reason": result["reason"],
                                                     "status": result["status"]})
    return result


@app.get("/api/v1/tags")
def get_tags(core=Depends(get_core), reader: Identity = Depends(_require_reader), prefix: Optional[str] = None):
    """Returns current tag values and qualities. BLAD 2 fix: this used
    to iterate a hardcoded empty list and always return [] - now reads
    the real TagManager. Optional "?prefix=" narrows the result to tag
    names starting with that string (e.g. "?prefix=DI") - a few hundred
    tags is not enough to justify real pagination (see
    SESSION_REPORT.md), but a caller that only wants one device's worth
    of tags shouldn't have to filter the full list client-side."""
    tags = core.tag_manager.list_tags()
    if prefix:
        tags = [t for t in tags if t.name.startswith(prefix)]
    return [
        {
            "name": t.name,
            "value": t.value,
            "quality": t.quality.value,
            "data_type": t.data_type.value,
            "timestamp": t.timestamp,
        }
        for t in tags
    ]


@app.get("/api/v1/tags/export")
def export_tags(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Signal (tag) list export for Logic Studio/Synoptic Editor (Task:
    "eksport listy wszystkich tagow systemowych do pliku... Eksport
    przez REST API... zeby Logic Studio moglo pobrac ja bez plikow, gdy
    sterownik jest dostepny"). Same structure the GUI's Tools > Export
    Signal List... menu action writes to a file (see
    epw_os.core.tag_export.build_tag_list_export() - the one function
    both paths call), just returned as a live response instead. Read-
    only, unauthenticated - same "GET endpoints stay unauthenticated on
    purpose, a caller here is exactly a User-equivalent" reasoning this
    module's own docstring already gives for /health, /tags, /alarms
    (Task: "uwierzytelnianie jak przy innych endpointach odczytu")."""
    from epw_os.core.tag_export import build_tag_list_export
    return build_tag_list_export(core.tag_manager, getattr(core, "project_manager", None))


@app.get("/api/v1/tags/{tag_name}")
def get_tag(tag_name: str, core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Returns a specific tag."""
    tag = core.tag_manager.get_tag(tag_name)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    return {
        "name": tag.name,
        "value": tag.value,
        "quality": tag.quality.value,
        "data_type": tag.data_type.value,
        "timestamp": tag.timestamp,
    }


@app.get("/api/v1/alarms")
def get_alarms(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Returns all active alarms."""
    return [
        {
            "id": a.id,
            "message": a.message,
            "priority": a.priority,
            "state": a.state.value,
            "activation_time": a.activation_time,
        }
        for a in core.alarm_manager.get_active_alarms()
    ]


@app.get("/api/v1/project")
def get_project(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Which project this controller runs and which revision of it (task
    "runtime czyta projekt.epw", 5.2): name, description, author, dates,
    `revision`, `modified_by` ("studio" or "panel"), the module
    composition and counts. What Studio reads before sending a project,
    so it can stop when the controller already holds a newer revision
    (SPEC_PROJEKT_EPW.md, "Wersjonowanie"). Read-only and unauthenticated
    - the same reasoning as /health, /tags and /alarms: nothing here is
    beyond what a User-level panel viewer already sees."""
    return core.project_manager.get_project_header()


@app.post("/api/v1/commands")
def issue_command(cmd: CommandRequest, core=Depends(get_core), level: str = Depends(_require_operator)):
    """Issues a command through the exact same path a real Force button
    uses (BLAD 4 fix: request_command_ex(), not the older
    request_command() wrapper - see module docstring) - full
    safety_kernel/logic_engine validation, no shortcut. "actor" is the
    access level the caller's bearer token resolved to - the identity
    that reaches CommandManager and the audit trail, never anything the
    request body claims (BLAD 1 - GRANICE: "dziennik audytowy ma
    zapisywac tozsamosc USTALONA przez system, a nie podawana w
    zapytaniu")."""
    actor = level.actor
    record = core.command_manager.request_command_ex(cmd.device_tag, cmd.command, user=actor, source="API")
    success = record.state not in ("BLOCKED", "FAILED")

    if core.audit_logger is not None:
        detail = f"{cmd.device_tag}.{cmd.command} -> {record.state}"
        if record.reason:
            detail += f" ({record.reason})"
        core.audit_logger.record("API_COMMAND", actor, detail, success=success)

    if not success:
        # BLAD 4 fix kept the ORIGINAL response shape for this path
        # (status 403, {"error", "reasons"}) - only the accepted path
        # below used to be broken (a bare "pass").
        raise HTTPException(status_code=403, detail={"error": "Command Blocked", "reasons": [record.reason]})

    return {
        "command_id": record.id,
        "state": record.state,
        "reason": record.reason,
        "requested_at": record.requested_at,
        "actor": actor,
    }


# --- the project file itself (task "wysyłanie projektu na sterownik przez REST") ----

@app.get("/api/v1/project/settings")
def get_project_settings(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """The controller's settings as {path: value} plus the header's
    revision/settings_hash - what Studio diffs against its own project
    before sending, to show "tu 25 A, tam 40 A" instead of overwriting
    (SPEC "Wersjonowanie"). Read-only, unauthenticated: every value here
    is on a panel page a User-level viewer already sees."""
    pm = core.project_manager
    project = getattr(pm, "project", None)
    header = pm.get_project_header()
    if project is None:
        return {"loaded": False, "revision": header.get("revision"), "settings_hash": None, "settings": {},
                "load_error": header.get("load_error")}
    from epw_os.core import project_format as pf
    return {"loaded": True, "revision": project.revision, "modified_by": project.modified_by,
            "settings_hash": pf.settings_hash(project), "settings": pf.settings_snapshot(project)}


@app.get("/api/v1/project/file")
def download_project_file(core=Depends(get_core), level: str = Depends(_require_engineer)):
    """projekt.epw exactly as it is on the controller ("Zgraj z
    urządzenia" - with the settings changed on the panel inside)."""
    payload = core.project_manager.project_file_bytes()
    if payload is None:
        raise HTTPException(status_code=404, detail="This controller has no projekt.epw.")
    if core.audit_logger is not None:
        core.audit_logger.record("API_PROJECT_DOWNLOADED", level.actor, core.project_manager.project_file,
                                 success=True)
    return Response(content=payload, media_type="application/gzip",
                    headers={"Content-Disposition": 'attachment; filename="projekt.epw"'})


# --- forcing (SPEC "Wymuszanie stanów - dozwolone, obwarowane"; core/force_manager.py) -----

def _forces_body(manager) -> dict:
    return {"forces": manager.snapshot(), "heartbeat_timeout_s": manager.heartbeat_timeout_s,
            "seconds_since_heartbeat": manager.seconds_since_heartbeat()}


@app.get("/api/v1/forces")
def get_forces(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Every active force - what Studio marks and what the panel's own
    indicator counts. Read-only, unauthenticated like the other views:
    a force is deliberately visible to everyone."""
    manager = getattr(core, "force_manager", None)
    if manager is None:
        return {"forces": [], "heartbeat_timeout_s": None, "seconds_since_heartbeat": None}
    return _forces_body(manager)


@app.post("/api/v1/forces")
def set_force(body: ForceRequest, core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Pins an input or drives an output (Engineer token). Refused for
    anything off the project's points or on the protection path - the
    refusal is audited too. Counts as a heartbeat."""
    manager = getattr(core, "force_manager", None)
    if manager is None:
        raise HTTPException(status_code=404, detail="Forcing is not available on this controller.")
    ok, reason = manager.force(body.tag, body.value, actor=level.actor)
    if not ok:
        raise HTTPException(status_code=403, detail={"error": "force_refused", "reason": reason})
    return {"forced": True, "tag": body.tag, "value": body.value, **_forces_body(manager)}


@app.post("/api/v1/bits/{bit_id}")
def write_internal_bit(bit_id: str, body: BitWriteRequest, core=Depends(get_core),
                       reader: Identity = Depends(_require_reader)):
    """Sets an internal IN bit from outside the logic (internal bits
    IN/OUT). The gate decides: the bit must be IN, the project must
    allow remote writes to it, and the caller's level must reach what the
    bit demands. Every write and refusal is audited by the gate - with
    the person's name when one is signed in."""
    _refuse_if_local(core, f"POST /api/v1/bits/{bit_id}")
    gate = getattr(core, "internal_bits", None)
    if gate is None:
        raise HTTPException(status_code=404, detail="Internal bits are not available on this controller.")
    level = None if reader.kind == "local" else str(reader)
    ok, reason = gate.write(bit_id, body.value, actor=reader.actor, source="REST", level=level)
    if not ok:
        raise HTTPException(status_code=403, detail={"error": "bit_write_refused", "reason": reason})
    tag = core.tag_manager.get_tag(bit_id)
    return {"written": True, "bit": bit_id, "value": tag.value if tag is not None else body.value}


@app.post("/api/v1/forces/heartbeat")
def force_heartbeat(core=Depends(get_core), level: str = Depends(_require_engineer_readonly)):
    """Studio calls this while it holds forces; silence for longer than
    heartbeat_timeout_s releases them all (a closed laptop, a lost
    link)."""
    manager = getattr(core, "force_manager", None)
    if manager is None:
        raise HTTPException(status_code=404, detail="Forcing is not available on this controller.")
    manager.heartbeat()
    return _forces_body(manager)


@app.delete("/api/v1/forces/{tag_name}")
def release_force(tag_name: str, core=Depends(get_core), level: str = Depends(_require_engineer)):
    manager = getattr(core, "force_manager", None)
    if manager is None or not manager.release(tag_name, actor=level.actor):
        raise HTTPException(status_code=404, detail=f"{tag_name} is not forced.")
    return {"released": True, "tag": tag_name, **_forces_body(manager)}


@app.delete("/api/v1/forces")
def release_all_forces(core=Depends(get_core), level: str = Depends(_require_engineer)):
    """"Zdjęcie wszystkiego jednym poleceniem"."""
    manager = getattr(core, "force_manager", None)
    if manager is None:
        raise HTTPException(status_code=404, detail="Forcing is not available on this controller.")
    count = manager.release_all(actor=level.actor, reason="released from Studio")
    return {"released": count, **_forces_body(manager)}


# --- the operating mode (MODE.* / REQ.MODE.*, core/operating_mode.py) ----------------------

@app.get("/api/v1/control-place")
def get_control_place(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """LOCAL or REMOTE - whether this link may change anything right now.
    Set from the panel only; this endpoint is read-only by design."""
    manager = getattr(core, "operating_mode", None)
    place = getattr(manager, "control_place", None)
    return {"control_place": place, "remote_allowed": bool(manager and manager.remote_allowed())}


@app.get("/api/v1/mode")
def get_operating_mode(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """The controller's operating mode, the modes it knows and the level
    each one needs - the same table the panel and the logic use."""
    from epw_os.core import operating_mode as modes
    manager = getattr(core, "operating_mode", None)
    return {"mode": manager.mode if manager is not None else None, "modes": list(modes.MODES),
            "required_level": dict(modes.REQUIRED_LEVEL)}


@app.post("/api/v1/mode")
def set_operating_mode(body: ModeRequest, request: Request, core=Depends(get_core),
                       authorization: Optional[str] = Header(None)):
    """Changes the operating mode. The level the token resolves to must
    reach what the mode demands (Operator for NORMAL/AUTO/MANUAL/
    EMERGENCY, Engineer for SERVICE/MAINTENANCE/TEST) - refusals are
    audited, like every other refusal of this endpoint family."""
    from epw_os.core import operating_mode as modes
    manager = getattr(core, "operating_mode", None)
    if manager is None:
        raise HTTPException(status_code=404, detail="This controller has no operating mode manager.")
    if body.mode not in modes.MODES:
        raise HTTPException(status_code=400, detail={"error": "unknown_mode", "mode": body.mode,
                                                     "modes": list(modes.MODES)})
    level = _resolve_or_reject(core, authorization, modes.REQUIRED_LEVEL[body.mode], f"POST /api/v1/mode {body.mode}",
                               request=request)
    ok, reason = manager.set_mode(body.mode, actor=level.actor, level=str(level))
    if not ok:
        raise HTTPException(status_code=403, detail={"error": "mode_refused", "reason": reason})
    return {"mode": manager.mode}


# --- protection tests (SPEC "Wymuszanie stanów - Powiązanie": the internal Omicron) --------

@app.get("/api/v1/protection-tests")
def list_protection_tests(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Every report kept on the controller, the test in progress and what
    can be tested (process protections, commandable apparatuses)."""
    runner = getattr(core, "protection_tests", None)
    if runner is None:
        return {"available": False, "reports": [], "running": None, "candidates": {"process": [], "apparatus": []}}
    return {"available": True, "reports": runner.list_reports(), "running": runner.running(),
            "candidates": runner.candidates()}


@app.post("/api/v1/protection-tests")
def start_protection_test(body: ProtectionTestRequest, core=Depends(get_core),
                          level: str = Depends(_require_engineer)):
    """Starts one test (Engineer token). Answers at once with the report
    as RUNNING (poll GET /api/v1/protection-tests/<id>) or BLOCKED."""
    runner = getattr(core, "protection_tests", None)
    if runner is None:
        raise HTTPException(status_code=404, detail="Protection tests are not available on this controller.")
    actor = level.actor
    if body.kind == "process":
        report = runner.start_process_test(body.id, actor=actor)
    elif body.kind == "apparatus":
        report = runner.start_apparatus_test(body.id, actor=actor)
    else:
        raise HTTPException(status_code=400, detail={"error": "unknown_kind", "kind": body.kind})
    if report["result"] == "BLOCKED":
        raise HTTPException(status_code=409, detail={"error": "test_blocked", "reason": report["reason"], "report": report})
    return report


@app.get("/api/v1/protection-tests/{test_id}")
def get_protection_test(test_id: str, core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    runner = getattr(core, "protection_tests", None)
    report = runner.get(test_id) if runner is not None else None
    if report is None:
        raise HTTPException(status_code=404, detail=f"No protection test {test_id}.")
    return report


@app.get("/api/v1/controller/backup")
def get_controller_backup(core=Depends(get_core), level: str = Depends(_require_engineer)):
    """This controller's own backup - everything that exists nowhere
    else: the switching counters, the arming state, the alarm memory,
    the retentive logic bits, the audit log, the local settings, and
    projekt.epw itself so the bundle is self-sufficient.

    It carries NO secret: no PIN hash, no alarm user's keypad code, no
    remote or API token, no broker password. A bundle is a file that
    leaves the site, and a four-digit PIN behind a hash is not a secret.
    What it carries instead is an inventory - who HAD a code, who had a
    token - so a restore can print exactly what to re-issue, by name.
    See core/controller_backup.py.

    Engineer token, audited."""
    actor = level.actor
    try:
        data = core.backup_bundle(actor=actor, level=None)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail={"error": "access_denied", "reason": str(e)})
    name = f"epw-backup-{int(time.time())}.epwbak"
    return Response(content=data, media_type="application/gzip",
                    headers={"content-disposition": f'attachment; filename="{name}"'})


@app.post("/api/v1/controller/backup/inspect")
async def inspect_controller_backup(request: Request, core=Depends(get_core),
                                     level: str = Depends(_require_engineer_readonly)):
    """What is in a bundle, without applying it. A restore overwrites a
    running controller, so it has to be possible to look first."""
    from epw_os.core import controller_backup

    payload = await request.body()
    if not payload:
        raise HTTPException(status_code=400, detail={"error": "empty_body"})
    try:
        bundle = controller_backup.read_backup(payload)
    except controller_backup.BackupError as e:
        raise HTTPException(status_code=400, detail={"error": "bad_backup", "reason": str(e)})
    return {"summary": controller_backup.describe_backup(bundle),
            "checklist": controller_backup.reissue_checklist(bundle)}


@app.post("/api/v1/controller/restore")
async def restore_controller(request: Request, restore_audit: bool = False,
                             core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Puts a backup onto this controller and takes the restored project
    into service, without restarting (the same rebuild an install goes
    through - see EPWCore.reload_project).

    A bundle that cannot be trusted - wrong format, wrong schema
    version, altered since it was written - is refused before anything
    is written. A restore is never half-applied.

    The answer carries `checklist`: the secrets nobody can restore for
    you, by name. Engineer token, audited."""
    actor = level.actor
    payload = await request.body()
    if not payload:
        raise HTTPException(status_code=400, detail={"error": "empty_body"})
    result = core.restore_from_backup(payload, actor=actor, level=None,
                                       restore_audit=bool(restore_audit))
    if not result.get("success") and result.get("reason"):
        raise HTTPException(status_code=400, detail={"error": "restore_failed",
                                                     "reason": result["reason"],
                                                     "checklist": result.get("checklist", [])})
    return result


@app.get("/api/v1/controller/settings")
def get_controller_settings(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """What stays on THIS controller and is not in the project
    (controller.local.json: language, REST host/port, retentions, the
    database size warning, the I/O driver, file paths) - read-only, so
    Studio can show everything the controller holds ("Studio powinno
    móc zaczytać kompletnie wszystkie informacje ze sterownika",
    2026-09-18). Unauthenticated like /project/settings: every value is
    on an Engineer dialog of the panel, none is a secret (the MQTT
    password and the API tokens never sit in this file)."""
    pm = core.project_manager
    return {"source": "controller.local.json" if pm.is_epw_project() else "project.json",
            "path": pm.settings_file if pm.is_epw_project() else None,
            "language": pm.get_language(), "settings": pm.local_settings()}


@app.get("/api/v1/counters")
def get_switching_counters(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Every switching counter as the panel shows it (closes, opens,
    closed time, threshold). {"available": false} when the module is
    not in the composition."""
    manager = getattr(core, "switching_counters", None)
    if manager is None:
        return {"available": False, "counters": {}}
    return {"available": True, "counters": manager.get_all_snapshots()}


@app.post("/api/v1/counters/{tag_name}/reset")
def reset_switching_counter(tag_name: str, core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Zeroes one counter (after a device was replaced) - the same
    SwitchingCounterManager.reset_counter() the panel's own Engineer
    context menu calls, so the threshold stays and the audit trail gets
    the same COUNTER_RESET entry with the API actor (decided 2026-09-18:
    "liczniki powinny mieć możliwość zerowania poprzez Studio lub przez
    inżyniera w runtime")."""
    manager = getattr(core, "switching_counters", None)
    if manager is None:
        raise HTTPException(status_code=404, detail="Switching counters are not in this controller's composition.")
    if tag_name not in manager.get_all_snapshots():
        raise HTTPException(status_code=404, detail=f"No switching counter for {tag_name}.")
    actor = level.actor
    old = manager.reset_counter(tag_name)
    manager.flush_to_project()
    if core.audit_logger is not None:
        core.audit_logger.record("COUNTER_RESET", actor,
                                 f"{tag_name}: switching counter reset (was {old['closes']} closes, "
                                 f"{old['opens']} opens)")
    return {"reset": True, "tag": tag_name, "previous": old, "actor": actor}


@app.post("/api/v1/project/install")
async def install_project(request: Request, expected_revision: Optional[int] = None, restart: bool = True,
                          reload: bool = True,
                          core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Installs the projekt.epw in the request body as this controller's
    project (ProjectManager.install_project_file: checked by the shared
    reader first, previous file kept as .bak, rolled back at the next
    start if the new one is refused there) and puts it into service.

    By default the controller REBUILDS ITSELF from the new file without
    restarting (EPWCore.reload_project): cards, points, apparatuses,
    commands, the alarm system, the protections, the logic and the panel
    are all replaced in place. `?reload=false` installs the file and
    leaves it for the next start; `?restart=true&reload=false` is the
    old behaviour, a restart a moment after answering. A restart is
    never scheduled on top of a reload that worked - there would be
    nothing left to restart for.

    `expected_revision` is the revision Studio read from GET
    /api/v1/project before deciding to send: when the controller's
    revision differs by then (the panel saved a setting in between), the
    install is refused with 409 and the current header, so Studio looks
    again instead of overwriting blind (SPEC "Wersjonowanie": "rozjazd =
    ZATRZYMAĆ SIĘ")."""
    actor = level.actor
    pm = core.project_manager
    header = pm.get_project_header()
    current = header.get("revision")
    if expected_revision is not None and current is not None and current != expected_revision:
        if core.audit_logger is not None:
            core.audit_logger.record("API_PROJECT_INSTALL_REFUSED", actor,
                                     f"expected revision {expected_revision}, controller has {current}", success=False)
        raise HTTPException(status_code=409, detail={"error": "revision_mismatch", "expected_revision": expected_revision,
                                                     "controller": header})
    payload = await request.body()
    if not payload:
        raise HTTPException(status_code=400, detail={"error": "empty_body"})
    target_dir = os.path.dirname(os.path.abspath(pm.project_file)) or "."
    fd, temporary = tempfile.mkstemp(prefix="upload.", suffix=".epw", dir=target_dir)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
        ok, error = pm.install_project_file(temporary, actor=actor)
    finally:
        try:
            os.remove(temporary)
        except OSError:
            pass
    if not ok:
        if core.audit_logger is not None:
            core.audit_logger.record("API_PROJECT_INSTALL_REFUSED", actor, error["text"], success=False)
        raise HTTPException(status_code=400, detail={"error": "project_refused", "reason": error})
    from epw_os.core import project_format as pf
    installed = pf.read_project(pm.project_file)
    revision = installed.project.revision if installed.ok else None
    settings_hash = pf.settings_hash(installed.project) if installed.ok else None
    reloaded = None
    if reload:
        # Synchronous, inside the request: the caller (Studio) is told
        # whether the controller is actually RUNNING the project it just
        # sent, which is the only answer worth having. A refused reload
        # leaves the previous project running.
        result = core.reload_project(actor=actor, level=None)
        reloaded = {"success": result["success"], "reason": result["reason"],
                    "removed_tags": result["removed_tags"],
                    "issues": [issue["text"] for issue in result["issues"]],
                    "logic": {"success": result["logic"].get("success"),
                              "reason": result["logic"].get("reason", "")}}
    if restart and not (reloaded and reloaded["success"]):
        # Answer first, then go down: the request must complete before
        # the process exits.
        threading.Timer(1.5, core.request_restart,
                        args=(f"project installed via REST (revision {revision})", actor)).start()
        restart_scheduled = True
    else:
        restart_scheduled = False
    return {"installed": True, "path": pm.project_file, "revision": revision, "settings_hash": settings_hash,
            "previous_revision": current, "restart_scheduled": restart_scheduled,
            "reloaded": reloaded, "actor": actor}


# --- sessions, accounts, the browser panel (etap 4, "dostęp zdalny") --------------------

class LoginRequest(BaseModel):
    user: str
    password: str


class PasswordRequest(BaseModel):
    password: str
    current_password: Optional[str] = None


def _cookie_secure(core) -> bool:
    pm = getattr(core, "project_manager", None)
    getter = getattr(pm, "get_api_settings", None)
    settings = getter() if callable(getter) else {}
    return bool((settings or {}).get("cookie_secure", False))


@app.post("/api/v1/session")
def open_session(body: LoginRequest, request: Request, response: Response, core=Depends(get_core)):
    """A person signs in with the password of their account (core/
    web_accounts.py): on success an HttpOnly session cookie, on failure
    one and the same 401 whatever the cause (the log has the cause), and
    an audit entry either way - with the login name as presented, marked
    as a claim, never as an identity."""
    accounts = getattr(core, "web_accounts", None)
    if accounts is None:
        raise HTTPException(status_code=503, detail="Password sign-in is not available on this controller.")
    token, user, reason = accounts.login(body.user, body.password, address=_client_host(request))
    audit = getattr(core, "audit_logger", None)
    if token is None:
        if audit is not None:
            audit.record("WEB_LOGIN_FAILED", f"WEB:claimed {body.user!r}", f"{reason}; from {_client_host(request) or '?'}",
                         success=False)
        raise HTTPException(status_code=401, detail="Sign-in refused.")
    if audit is not None:
        audit.record("WEB_LOGIN", f"WEB:{user.get('name') or user['id']}", f"from {_client_host(request) or '?'}",
                     success=True)
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="strict", secure=_cookie_secure(core), path="/")
    return {"user": user["id"], "name": user.get("name") or user["id"], "level": user["level"],
            "zones": list(user.get("zones") or [])}


@app.get("/api/v1/session")
def whoami(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """Who this request is - what the panel shows in its corner and what
    decides which buttons it offers. Never a token, never a hash."""
    manager = getattr(core, "operating_mode", None)
    return {"kind": reader.kind, "level": str(reader), "user": reader.user_id, "name": reader.name,
            "actor": reader.actor, "remote_allowed": bool(manager is None or manager.remote_allowed())}


@app.delete("/api/v1/session")
def close_session(request: Request, response: Response, core=Depends(get_core)):
    accounts = getattr(core, "web_accounts", None)
    token = request.cookies.get(COOKIE_NAME)
    identity = _identify(core, request, None)
    if identity is None:
        raise HTTPException(status_code=401, detail="No session to close.")
    if accounts is not None and accounts.logout(token):
        audit = getattr(core, "audit_logger", None)
        if audit is not None and identity is not None:
            audit.record("WEB_LOGOUT", identity.actor, "", success=True)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"signed_out": True}


@app.get("/api/v1/accounts")
def list_accounts(core=Depends(get_core), level: Identity = Depends(_require_engineer_readonly)):
    """The controller's accounts as the Engineer sees them: who exists
    (from the project), their level and zones, which of the three
    credentials each one has. Never a PIN, a token or a hash."""
    accounts = getattr(core, "web_accounts", None)
    if accounts is None:
        raise HTTPException(status_code=503, detail="Accounts are not available on this controller.")
    return {"accounts": accounts.accounts(),
            "note": "Accounts (identity, level, zones, enabled) are the project's user list, edited in Studio; "
                    "the PIN, the password and the remote token of each are set on this controller."}


@app.put("/api/v1/accounts/{user_id}/password")
def set_account_password(user_id: str, body: PasswordRequest, request: Request, core=Depends(get_core),
                         authorization: Optional[str] = Header(None)):
    """Sets a person's web password: an Engineer for anybody, a signed-in
    person for themselves (with their current password). Audited with
    who did it, for whom; the password itself never leaves this request."""
    accounts = getattr(core, "web_accounts", None)
    if accounts is None:
        raise HTTPException(status_code=503, detail="Accounts are not available on this controller.")
    identity = _identify(core, request, authorization)
    if identity is None:
        raise HTTPException(status_code=401, detail="Sign in first.")
    is_self = identity.user_id is not None and identity.user_id == user_id
    if not is_self and not core.api_auth.has_access(str(identity), AccessLevel.ENGINEER):
        raise HTTPException(status_code=403, detail="Only an Engineer may set another person's password.")
    if is_self and not core.api_auth.has_access(str(identity), AccessLevel.ENGINEER):
        if not body.current_password or accounts.login(user_id, body.current_password, address="")[0] is None:
            raise HTTPException(status_code=403, detail="The current password is required to change your own.")
    _refuse_if_local(core, f"PUT /api/v1/accounts/{user_id}/password")
    ok, reason = accounts.set_password(user_id, body.password, actor=identity.actor)
    audit = getattr(core, "audit_logger", None)
    if audit is not None:
        audit.record("WEB_PASSWORD_SET" if ok else "WEB_PASSWORD_REFUSED", identity.actor,
                     f"user {user_id}" + ("" if ok else f": {reason}"), success=ok)
    if not ok:
        raise HTTPException(status_code=400, detail={"error": "password_refused", "reason": reason})
    return {"user": user_id, "password_set": True}


@app.delete("/api/v1/accounts/{user_id}/password")
def clear_account_password(user_id: str, core=Depends(get_core), level: Identity = Depends(_require_engineer)):
    accounts = getattr(core, "web_accounts", None)
    if accounts is None:
        raise HTTPException(status_code=503, detail="Accounts are not available on this controller.")
    existed = accounts.clear_password(user_id)
    audit = getattr(core, "audit_logger", None)
    if audit is not None:
        audit.record("WEB_PASSWORD_CLEARED", level.actor, f"user {user_id}", success=existed)
    return {"user": user_id, "password_set": False, "existed": existed}


@app.get("/api/v1/points")
def get_points(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    """What the browser panel needs to label and scale what it shows: the
    point registry (address, kind, description, location, the analog
    scaling), the apparatuses with their commands, and every command the
    controller knows (CommandManager's own definitions - the only ones a
    POST /api/v1/commands can name)."""
    pm = getattr(core, "project_manager", None)
    registry = pm.get_point_registry() if pm is not None and hasattr(pm, "get_point_registry") else []
    analog = {}
    for record in (pm.get_analog_points() if pm is not None and hasattr(pm, "get_analog_points") else []):
        analog[record.get("tag")] = {k: record.get(k) for k in
                                     ("signal_type", "raw_min", "raw_max", "eng_min", "eng_max", "unit", "decimals")}
    points = []
    for point in registry:
        entry = dict(point)
        if entry.get("address") in analog:
            entry["analog"] = analog[entry["address"]]
        points.append(entry)
    manager = getattr(core, "command_manager", None)
    definitions = getattr(manager, "_definitions", {}) or {}
    commands = [{"id": key, "target": d.target, "action": d.action, "output_tag": d.output_tag}
                for key, d in sorted(definitions.items())]
    return {"points": points,
            "apparatuses": pm.get_apparatuses() if pm is not None and hasattr(pm, "get_apparatuses") else [],
            "commands": commands}


# The panel itself: plain files (no framework, no build step, nothing
# fetched from the internet), served next to the API. The files carry no
# installation data - every number on them comes from the endpoints
# above, which require a login.
_WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
if os.path.isdir(_WEB_DIR):
    from fastapi.staticfiles import StaticFiles  # noqa: E402
    from fastapi.responses import RedirectResponse  # noqa: E402

    @app.get("/", include_in_schema=False)
    def panel_root():
        return RedirectResponse(url="/panel/")

    app.mount("/panel", StaticFiles(directory=_WEB_DIR, html=True), name="panel")


# --- EPW CONNECT and ENERGY MANAGER (own module; it uses the guards above) ---------
from epw_os.backend.connect_api import router as _connect_router  # noqa: E402
from epw_os.backend.modules_api import router as _modules_router  # noqa: E402

app.include_router(_connect_router)
app.include_router(_modules_router)
