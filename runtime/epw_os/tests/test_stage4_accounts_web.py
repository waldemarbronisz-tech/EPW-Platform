"""Etap 4 - remote access: login on every read, named accounts with a
password and a session, the browser panel's one road to an output.

Proven here, against a real EPWCore on the virtual bus with an emulated
ADA-16 (nothing touched hardware):
  - every API route refuses an anonymous caller with 401 - the test walks
    the route table itself, the single exception is /api/v1/health;
  - a request relayed by a proxy from 127.0.0.1 has to log in even when
    the controller is set to leave its own reads open;
  - a person signs in with a password, the audit trail records WHO
    ("WEB:Jan Kowalski", never "API:Operator"), and a command from the
    browser goes through CommandManager: an output the logic program
    drives is refused with the logic's reason, a User-level account cannot
    command at all, LOCAL control refuses remote commands with its reason;
  - a disabled account gets in by none of the three roads (PIN, token,
    password) and loses an open session;
  - sessions expire, attempts are limited, no password or hash ever leaves
    the controller;
  - the panel files are served, the two dictionaries agree, the default
    listen address is the loopback interface.
"""
import gzip
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ["EPW_TESTING"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from epw_os.backend import api  # noqa: E402
from epw_os.backend import deps  # noqa: E402
from epw_os.tests._route_table import api_routes  # noqa: E402
from epw_os.backend.api import app  # noqa: E402
from epw_os.core import project_format as pf  # noqa: E402
from epw_os.core import web_accounts as wa  # noqa: E402
from epw_os.core.access_manager import AccessLevel  # noqa: E402
from epw_os.tests import _logic_program  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_stage4", _TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sim = _load_tool("modbus_sim")
emu = _load_tool("device_emulation")


def _wait(predicate, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


USERS = [
    pf.IntrusionUser(id="JAN", name="Jan Kowalski", level="Operator"),
    pf.IntrusionUser(id="ANNA", name="Anna Nowak", level="User"),
    pf.IntrusionUser(id="ZBYSZEK", name="Zbigniew Wójcik", level="Engineer"),
    pf.IntrusionUser(id="OLD", name="Były Pracownik", level="Operator", enabled=False),
]


def _project(directory: Path, bus_port: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    project = pf.new_project("Etap 4")
    project.modules = ["intrusion"]
    project.cards = [pf.Card("ADA1", "ADA-16", channel_kinds={"DI": 16, "DO": 16}, modbus_unit_id=1)]
    project.points = [pf.Point(address=f"ADA1.DI.{n}", description=f"Wejście {n}") for n in range(1, 17)]
    project.points += [pf.Point(address=f"ADA1.DO.{n}", description=f"Wyjście {n}") for n in range(1, 17)]
    project.devices = [pf.Device(id="KM1", behavior="SWITCHED", feedback=["ADA1.DI.1"], command=["ADA1.DO.2"])]
    project.intrusion_users = list(USERS)
    project.zones = [pf.Zone("Z1", "Parter")]
    project.modbus_bus = pf.ModbusBusConfig(transport="TCP", host="127.0.0.1", tcp_port=bus_port)
    # The logic program drives ADA1.DO.1 from ADA1.DI.3 - manual control of DO.1 is the logic's to refuse.
    project.logic_runtime = _logic_program.di_to_do("ADA1.DI.3", "ADA1.DO.1")
    path = directory / "projekt.epw"
    pf.save_project(project, path)
    (directory / "controller.local.json").write_text(json.dumps({
        "format": "EPW_CONTROLLER_SETTINGS", "schema_version": 1,
        "io_driver": {"driver": "MODBUS", "poll_interval_ms": 40, "timeout_s": 0.3, "retries": 0}}), encoding="utf-8")
    return path


@pytest.fixture
def controller(tmp_path, db, monkeypatch):
    """A real EPWCore on the virtual bus, its secrets in tmp_path (never
    the controller's own files), and a TestClient on its API."""
    from epw_os.core.epw_core import EPWCore
    monkeypatch.setenv("EPW_ACCESS_FILE", str(tmp_path / "access.local.json"))
    monkeypatch.setenv("EPW_API_TOKENS_FILE", str(tmp_path / "api_tokens.local.json"))
    monkeypatch.setenv("EPW_WEB_ACCOUNTS_FILE", str(tmp_path / "web_accounts.local.json"))
    bus = sim.VirtualBus({1: {"di": 16, "do": 16}})
    dispatcher = emu.EmulationDispatcher(bus)
    ada = emu.Ada16Emulator(bus, 1)
    dispatcher.attach(ada)
    core = EPWCore()
    core.project_manager.project_file = str(_project(tmp_path / "controller", bus.port))
    core.startup()
    app.state.core = core
    client = TestClient(app)
    try:
        assert _wait(lambda: core.logic_engine.is_running and ada.accepted)
        yield SimpleNamespace(core=core, client=client, ada=ada, bus=bus, tmp_path=tmp_path)
    finally:
        core.shutdown()
        bus.close()


def _login(client, user, password):
    response = client.post("/api/v1/session", json={"user": user, "password": password})
    return response


# --- every read needs a login -----------------------------------------------------------------------

_BODY = {"mode": "NORMAL", "device_tag": "x", "command": "x", "tag": "x", "value": True, "kind": "process", "id": "x",
         "bus": "A", "first": 1, "last": 2, "password": "xxxxxxxx", "user": "x", "current_password": "x"}


# Every router that MUST be mounted on `app`, by a path each one owns.
#
# Punkt 0: this replaces a `len(routes) >= 45` threshold, which could not
# see a missing router at all - it passed whenever the table was merely
# big enough, and a table stays big enough long after connect_api has
# dropped out of it. That is exactly how the login guard below stopped
# covering /api/v1/connect, /energy and /modules on some machines and not
# others, depending only on which module Python imported first (the
# cycle, now removed - see backend/deps.py).
#
# A path per router, not a count: when this fails it says WHICH router is
# gone, and lowering a number is not available as a repair.
_ROUTERS_THAT_MUST_BE_MOUNTED = {
    "backend/api.py": ("/api/v1/tags", "/api/v1/alarms", "/api/v1/commands", "/api/v1/session"),
    "backend/connect_api.py": ("/api/v1/connect", "/api/v1/energy"),
    "backend/modules_api.py": ("/api/v1/modules", "/api/v1/modules/discover"),
    "backend/blackbox_api.py": ("/api/v1/blackbox", "/api/v1/blackbox/state", "/api/v1/blackbox/dump"),
}


def test_every_router_is_actually_mounted_on_the_app():
    """Before asking whether each route needs a login, ask whether each
    router is there to be asked about. An absent router is not an open
    route - it is a route nothing tested, which is worse, because the
    guard below reports success either way."""
    # api_routes(), not a filter over app.routes: which of those entries
    # is an APIRoute is a FastAPI implementation detail that has already
    # changed once (0.111 flattens, 0.169 nests), and reading it directly
    # makes this test quietly check less on the newer shape.
    mounted = {route.path for route in api_routes(app)}
    missing = {module: [p for p in paths if p not in mounted]
               for module, paths in _ROUTERS_THAT_MUST_BE_MOUNTED.items()}
    missing = {module: paths for module, paths in missing.items() if paths}

    assert not missing, (
        "these routers did not attach to `app`, so nothing below checks them: "
        f"{missing}. Most likely an import cycle - see backend/deps.py."
    )


def test_every_api_route_refuses_an_anonymous_caller_except_health(controller):
    """Walks the route table: nothing may be forgotten by accident. The
    only open read is /api/v1/health (status + subsystem names, no
    installation data); POST /api/v1/session is the login itself."""
    client = controller.client
    seen = []
    for route in api_routes(app):
        if not route.path.startswith("/api/"):
            continue
        for method in route.methods:
            if method in ("HEAD", "OPTIONS"):
                continue
            path = route.path
            for name in route.param_names:
                path = path.replace("{" + name + "}", "x")
            if path == "/api/v1/session" and method == "POST":
                continue
            kwargs = {}
            if method in ("POST", "PUT"):
                kwargs["json"] = _BODY
            response = client.request(method, path, **kwargs)
            seen.append((method, path, response.status_code))
            if path == "/api/v1/health":
                assert response.status_code == 200, seen[-1]
                assert set(response.json()) == {"status", "subsystems"}      # no installation data
            else:
                assert response.status_code == 401, f"anonymous {method} {path} answered {response.status_code}"
    # Not a count. Every router's own paths must have been walked above -
    # a threshold passes on a truncated table, which is the whole reason
    # this test used to cover three fewer modules on some machines.
    walked = {path for _method, path, _status in seen}
    for module, paths in _ROUTERS_THAT_MUST_BE_MOUNTED.items():
        for path in paths:
            assert path in walked, f"{path} ({module}) was never walked - is its router mounted?"
    assert ("GET", "/api/v1/tags", 401) in seen and ("GET", "/api/v1/alarms", 401) in seen
    assert ("GET", "/api/v1/project", 401) in seen and ("GET", "/api/v1/connect", 401) in seen
    assert ("GET", "/api/v1/energy", 401) in seen and ("GET", "/api/v1/modules", 401) in seen
    # The API's own description is not served either.
    assert client.get("/openapi.json").status_code == 404 and client.get("/docs").status_code == 404


def test_reads_from_the_controller_itself_may_stay_open_but_a_proxied_request_must_log_in(controller, monkeypatch):
    client, core = controller.client, controller.core
    assert client.get("/api/v1/tags").status_code == 401                 # default: closed
    core.project_manager.config["api"] = {"open_local_reads": True}
    assert client.get("/api/v1/tags").status_code == 401, "the test client is not the controller itself"
    # Patched on deps, not on api: the guards live there now (punkt 0,
    # the import cycle) and call each other through THAT module's
    # globals. api.py re-exports the name, so patching it would
    # replace something nothing reads - and this test would pass
    # while the real guard carried on seeing the test client's host.
    monkeypatch.setattr(deps, "_client_host", lambda request: "127.0.0.1")
    assert client.get("/api/v1/tags").status_code == 200, "a read from the controller itself, as configured"
    assert client.get("/api/v1/session").json()["actor"] == "LOCAL:User"
    # `tailscale serve` and friends connect from 127.0.0.1 too - their headers give them away.
    for header in ({"X-Forwarded-For": "100.64.0.7"}, {"Tailscale-User-Login": "jan@example.com"},
                   {"X-Real-IP": "10.0.0.5"}, {"Forwarded": "for=10.0.0.5"}, {"Via": "1.1 proxy"}):
        assert client.get("/api/v1/tags", headers=header).status_code == 401, header
    # ...and an open local read still cannot command.
    assert client.post("/api/v1/commands", json={"device_tag": "KM1", "command": "CLOSE"}).status_code == 401


# --- a person, a password, a session --------------------------------------------------------------------

def test_a_person_signs_in_and_her_commands_are_audited_by_name_through_command_manager(controller):
    client, core, ada = controller.client, controller.core, controller.ada
    assert _login(client, "JAN", "nie-to-haslo").status_code == 401     # no password set yet
    ok, reason = core.web_accounts.set_password("JAN", "Kotlownia-2026", actor="test")
    assert ok, reason
    assert _login(client, "JAN", "zle-haslo").status_code == 401
    response = _login(client, "JAN", "Kotlownia-2026")
    assert response.status_code == 200
    assert response.json()["name"] == "Jan Kowalski" and response.json()["level"] == "Operator"
    assert wa.COOKIE_NAME in client.cookies
    who = client.get("/api/v1/session").json()
    assert (who["kind"], who["user"], who["actor"]) == ("session", "JAN", "WEB:Jan Kowalski")
    assert client.get("/api/v1/tags").status_code == 200

    # A command from the browser: CommandManager, the apparatus KM1 -> coil 2 on the emulated module.
    response = client.post("/api/v1/commands", json={"device_tag": "KM1", "command": "CLOSE"})
    assert response.status_code == 200, response.text
    assert response.json()["actor"] == "WEB:Jan Kowalski"
    assert _wait(lambda: ada.coil(2) is True)
    assert _wait(lambda: any(e.event_type == "API_COMMAND" and e.actor == "WEB:Jan Kowalski" and "KM1.CLOSE" in e.detail
                             for e in core.audit_logger.query(limit=50)))
    assert not any(e.actor == "API:Operator" for e in core.audit_logger.query(limit=50)
                   if e.event_type == "API_COMMAND")
    client.delete("/api/v1/session")
    assert client.get("/api/v1/tags").status_code == 401


def test_a_command_on_an_output_the_logic_drives_is_refused_with_the_logics_reason(controller):
    client, core, ada = controller.client, controller.core, controller.ada
    core.web_accounts.set_password("JAN", "Kotlownia-2026")
    assert _login(client, "JAN", "Kotlownia-2026").status_code == 200
    assert "ADA1.DO.1" in core.logic_engine.get_status()["driven_outputs"]
    response = client.post("/api/v1/commands", json={"device_tag": "ADA1.DO.1", "command": "CLOSE"})
    assert response.status_code == 403
    reasons = response.json()["detail"]["reasons"]
    assert any("driven by the logic program" in r for r in reasons), reasons
    time.sleep(0.2)
    assert ada.coil(1) is False, "the panel must not reach the output behind the logic's back"
    entry = next(e for e in core.audit_logger.query(limit=50) if e.event_type == "API_COMMAND")
    assert entry.actor == "WEB:Jan Kowalski" and entry.success is False and "driven by the logic" in entry.detail


def test_a_user_level_account_sees_but_cannot_command(controller):
    client, core, ada = controller.client, controller.core, controller.ada
    core.web_accounts.set_password("ANNA", "Tylko-Podglad-1")
    assert _login(client, "ANNA", "Tylko-Podglad-1").status_code == 200
    assert client.get("/api/v1/session").json()["level"] == "User"
    assert client.get("/api/v1/tags").status_code == 200 and client.get("/api/v1/alarms").status_code == 200
    response = client.post("/api/v1/commands", json={"device_tag": "KM1", "command": "CLOSE"})
    assert response.status_code == 401
    time.sleep(0.2)
    assert ada.coil(2) is False
    failed = [e for e in core.audit_logger.query(limit=50) if e.event_type == "API_AUTH_FAILED"]
    assert failed and failed[0].actor == "WEB:Anna Nowak" and "Operator" in failed[0].detail
    assert client.get("/api/v1/accounts").status_code == 401            # the account list is the Engineer's
    assert client.post("/api/v1/energy/mode", json={"mode": "MANUAL"}).status_code == 401


def test_local_control_at_the_panel_refuses_remote_commands_with_its_reason(controller):
    client, core = controller.client, controller.core
    core.web_accounts.set_password("JAN", "Kotlownia-2026")
    assert _login(client, "JAN", "Kotlownia-2026").status_code == 200
    ok, reason = core.operating_mode.set_control_place("LOCAL", actor="test", level=AccessLevel.OPERATOR)
    assert ok, reason
    assert client.get("/api/v1/session").json()["remote_allowed"] is False
    response = client.post("/api/v1/commands", json={"device_tag": "KM1", "command": "CLOSE"})
    assert response.status_code == 423
    assert "LOCAL control" in response.json()["detail"]["reason"]
    assert client.get("/api/v1/tags").status_code == 200                 # reads keep working
    core.operating_mode.set_control_place("REMOTE", actor="test", level=AccessLevel.OPERATOR)
    assert client.post("/api/v1/commands", json={"device_tag": "KM1", "command": "OPEN"}).status_code == 200


def test_a_disabled_account_gets_in_by_no_road_and_loses_an_open_session(controller):
    client, core = controller.client, controller.core
    access = core.access_manager
    # Every credential exists for the disabled person...
    assert access.set_user_pin("OLD", "4321", level=AccessLevel.ENGINEER)
    token = access.issue_remote_token("OLD", level=AccessLevel.ENGINEER)
    assert core.web_accounts.set_password("OLD", "Stare-Haslo-9")[0]
    # ...and none of them works.
    assert access.attempt_user_login("4321") is None                                   # the keypad
    assert client.get("/api/v1/tags", headers={"Authorization": f"Bearer {token}"}).status_code == 401   # a machine
    assert _login(client, "OLD", "Stare-Haslo-9").status_code == 401                 # the browser
    # An enabled person loses a live session the moment the project disables them.
    core.web_accounts.set_password("JAN", "Kotlownia-2026")
    assert _login(client, "JAN", "Kotlownia-2026").status_code == 200
    assert client.get("/api/v1/tags").status_code == 200
    users = [dict(id=u.id, name=u.name, level=u.level, zones=u.zones, enabled=(u.id != "JAN" and u.enabled)) for u in USERS]
    access.set_users(users)
    assert client.get("/api/v1/tags").status_code == 401
    assert _login(client, "JAN", "Kotlownia-2026").status_code == 401
    # A person's remote token identifies THEM in the audit trail, not a level.
    jan_token = access.issue_remote_token("ZBYSZEK", level=AccessLevel.ENGINEER)
    who = client.get("/api/v1/session", headers={"Authorization": f"Bearer {jan_token}"}).json()
    assert (who["kind"], who["actor"], who["level"]) == ("user_token", "API:Zbigniew Wójcik", "Engineer")


def test_accounts_are_listed_without_secrets_and_passwords_set_by_an_engineer_or_the_person(controller):
    client, core, tmp = controller.client, controller.core, controller.tmp_path
    core.web_accounts.set_password("ZBYSZEK", "Inzynier-2026!")
    assert _login(client, "ZBYSZEK", "Inzynier-2026!").status_code == 200
    body = client.get("/api/v1/accounts").json()
    accounts = {a["id"]: a for a in body["accounts"]}
    assert set(accounts) == {"JAN", "ANNA", "ZBYSZEK", "OLD"}
    assert accounts["ZBYSZEK"]["has_password"] is True and accounts["JAN"]["has_password"] is False
    assert accounts["OLD"]["enabled"] is False and accounts["ZBYSZEK"]["sessions"] == 1
    text = json.dumps(body)
    assert "Inzynier" not in text and "hash" not in text.lower() and "salt" not in text.lower()
    # The Engineer sets Anna's password; a short one is refused.
    assert client.put("/api/v1/accounts/ANNA/password", json={"password": "krotkie"}).status_code == 400
    assert client.put("/api/v1/accounts/ANNA/password", json={"password": "Anna-ma-haslo-1"}).status_code == 200
    stored = json.loads((tmp / "web_accounts.local.json").read_text(encoding="utf-8"))
    assert set(stored["password_hashes"]) == {"ZBYSZEK", "ANNA"}
    assert "Anna-ma-haslo-1" not in json.dumps(stored) and stored["password_hashes"]["ANNA"]["algorithm"] == "pbkdf2_sha256"
    assert stored["password_hashes"]["ANNA"]["iterations"] >= 300_000
    set_entries = [e for e in core.audit_logger.query(limit=50) if e.event_type == "WEB_PASSWORD_SET"]
    assert set_entries and set_entries[0].actor == "WEB:Zbigniew Wójcik" and "ANNA" in set_entries[0].detail
    client.delete("/api/v1/session")
    # Anna changes her own: the current password is required; another person's is not hers to change.
    anna = TestClient(app)
    assert _login(anna, "ANNA", "Anna-ma-haslo-1").status_code == 200
    assert anna.put("/api/v1/accounts/ANNA/password", json={"password": "Nowe-haslo-Anny"}).status_code == 403
    assert anna.put("/api/v1/accounts/ANNA/password",
                    json={"password": "Nowe-haslo-Anny", "current_password": "Anna-ma-haslo-1"}).status_code == 200
    # A changed password ends every session of that person, this one included.
    assert anna.get("/api/v1/tags").status_code == 401
    assert _login(anna, "ANNA", "Nowe-haslo-Anny").status_code == 200
    assert anna.put("/api/v1/accounts/JAN/password", json={"password": "Cudze-haslo-123"}).status_code == 403


# --- the session mechanics, without a controller ----------------------------------------------------------

class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class _Access:
    def __init__(self):
        self.users = {"JAN": {"id": "JAN", "name": "Jan", "level": "Operator", "zones": [], "enabled": True}}

    def get_user(self, user_id):
        return dict(self.users[user_id]) if user_id in self.users else None

    def get_users(self):
        return [dict(u, has_pin=False, has_remote_token=False) for u in self.users.values()]


def test_sessions_expire_attempts_are_limited_and_nothing_secret_is_stored_in_clear(tmp_path):
    clock = _Clock()
    accounts = wa.WebAccounts(_Access(), config_path=str(tmp_path / "web.json"), clock=clock, idle_seconds=60,
                              max_seconds=600)
    assert accounts.set_password("JAN", "short")[0] is False
    assert accounts.set_password("NIKT", "Nie-ma-takiego-1")[0] is False
    assert accounts.set_password("JAN", "Haslo-Jana-2026")[0] is True
    stored = (tmp_path / "web.json").read_text(encoding="utf-8")
    assert "Haslo-Jana-2026" not in stored and "pbkdf2_sha256" in stored
    # Idle expiry.
    token, user, _ = accounts.login("jan", "Haslo-Jana-2026", address="10.0.0.1")   # the login name is case-insensitive
    assert token and user["id"] == "JAN"
    clock.now += 59
    assert accounts.resolve_session(token) is not None
    clock.now += 61
    assert accounts.resolve_session(token) is None
    # Absolute expiry, however busy.
    token, _, _ = accounts.login("JAN", "Haslo-Jana-2026")
    for _ in range(20):
        clock.now += 50
        assert accounts.resolve_session(token) is not None or clock.now - 1000 > 600
    clock.now += 50
    assert accounts.resolve_session(token) is None
    # Attempts: five failures lock the login name AND the address, for LOCKOUT_SECONDS.
    for _ in range(wa.LOCKOUT_THRESHOLD):
        assert accounts.login("JAN", "zle", address="10.0.0.2")[0] is None
    assert accounts.login("JAN", "Haslo-Jana-2026", address="10.0.0.3")[0] is None        # the name is locked
    assert accounts.login("JAN", "Haslo-Jana-2026", address="10.0.0.2")[2] == "locked out after repeated failures"
    assert accounts.lockout_remaining_seconds("jan") > 0
    clock.now += wa.LOCKOUT_SECONDS + 1
    assert accounts.login("JAN", "Haslo-Jana-2026", address="10.0.0.2")[0] is not None
    # A restart forgets every session (they live in memory only).
    again = wa.WebAccounts(_Access(), config_path=str(tmp_path / "web.json"), clock=clock)
    assert again.has_password("JAN") and again.session_count() == 0
    assert again.resolve_session(token) is None
    # The hash scheme itself.
    record = wa.hash_password("abc")
    assert wa.verify_password("abc", record) and not wa.verify_password("abd", record)
    assert record["iterations"] == wa.PBKDF2_ITERATIONS and len(bytes.fromhex(record["salt"])) == wa.SALT_BYTES


# --- the panel files and the listen address --------------------------------------------------------------

def test_the_panel_is_served_its_dictionaries_agree_and_it_fetches_nothing_from_the_internet(controller):
    client = controller.client
    root = client.get("/", follow_redirects=False)
    assert root.status_code in (302, 307) and root.headers["location"] == "/panel/"
    page = client.get("/panel/")
    assert page.status_code == 200 and "panel.js" in page.text and "panel.css" in page.text
    assert "http://" not in page.text and "https://" not in page.text, "no external resources"
    js = client.get("/panel/panel.js").text
    assert "POST" in js and "/api/v1/commands" in js and "confirm(" in js, "one road: POST /api/v1/commands, confirmed"
    assert "https://" not in js and "http://" not in js
    assert "fetch(" in js and "import " not in js.split("\n")[0]
    i18n = client.get("/panel/i18n.json").json()
    assert set(i18n) == {"en", "pl"}
    assert set(i18n["en"]) == set(i18n["pl"]), set(i18n["en"]) ^ set(i18n["pl"])
    assert all(v.strip() for v in i18n["pl"].values()) and all(v.strip() for v in i18n["en"].values())
    for key in ("nav.overview", "nav.inputs", "nav.outputs", "nav.analog", "nav.alarms", "nav.modules", "nav.energy",
                "cmd.confirm", "status.local"):
        assert key in i18n["pl"]
    assert "{command}" in i18n["pl"]["cmd.confirm"] and "{target}" in i18n["pl"]["cmd.confirm"]
    # The panel's data endpoint for labels and commands - behind the login like everything else.
    assert client.get("/api/v1/points").status_code == 401
    controller.core.web_accounts.set_password("JAN", "Kotlownia-2026")
    _login(client, "JAN", "Kotlownia-2026")
    points = client.get("/api/v1/points").json()
    assert {p["address"] for p in points["points"]} >= {"ADA1.DI.1", "ADA1.DO.2"}
    assert any(c["id"] == "KM1.CLOSE" and c["output_tag"] == "ADA1.DO.2" for c in points["commands"])
    assert points["apparatuses"][0]["id"] == "KM1"


def test_the_api_listens_on_the_loopback_interface_by_default(controller):
    from epw_os.core.api_auth import is_local_host
    pm = controller.core.project_manager
    assert pm.get_api_host() == "127.0.0.1" and is_local_host(pm.get_api_host())
    assert pm.get_api_settings() == {"open_local_reads": False, "session_idle_minutes": 30.0,
                                     "session_max_hours": 12.0, "cookie_secure": False}
