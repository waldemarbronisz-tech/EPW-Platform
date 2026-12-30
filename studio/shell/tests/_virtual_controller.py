"""Etap D test fixture: a controller Studio can talk to WITHOUT running EPW
OS - the same REST paths the real one serves (stage 4 contract: every GET
but /health wants a Bearer token), fed by REAL runtime objects wherever
the thing under test is the runtime's behaviour and by canned JSON where
it is only the panel's rendering:

  /api/v1/modules, /modules/discover   a real drivers.modbus_driver.
                                       ModbusDriver on tools/modbus_sim.
                                       VirtualBus with the ADA-16/KARIS-8
                                       emulators - the sweep, the IDENT
                                       verdicts and the LED images are the
                                       runtime's own
  /api/v1/core-board                   a real hardware.core_board.
                                       CoreBoardService on the FakeBackend
  /api/v1/connect*, /api/v1/energy     canned bodies in the runtime's
                                       documented shape (what Studio
                                       renders, not what the runtime
                                       computes - that has its own tests
                                       under runtime/)
  /api/v1/tags, /forces, /health       what LiveMonitor needs

Nothing here is a second Modbus implementation: the bus is the
simulator, the master is the driver."""
import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("EPW_TESTING", "1")

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNTIME = REPO_ROOT / "runtime"
for p in (str(REPO_ROOT), str(RUNTIME)):
    if p not in sys.path:
        sys.path.insert(0, p)

# These helpers need the runtime's own dependencies (FastAPI, SQLAlchemy -
# runtime/requirements.txt), not just the shell's PySide6. A shell-only venv
# gets a named skip of the etap D modules, not an ImportError at collection;
# CI installs both files, so there they run.
import pytest  # noqa: E402

pytest.importorskip("fastapi", reason="etap D tests drive the real runtime: pip install -r runtime/requirements.txt")

from epw_os.core.events import EventBus  # noqa: E402
from epw_os.drivers.modbus_driver import ModbusDriver  # noqa: E402
from epw_os.backend.core_board_api import _jsonable  # noqa: E402

ENGINEER = "engineer-token"
OPERATOR = "operator-token"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(f"{name}_for_studio_tests", RUNTIME / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sim = _load_tool("modbus_sim")
emu = _load_tool("device_emulation")


def driver_settings(**extra):
    return {"poll_interval_ms": 30, "timeout_s": 0.25, "retries": 0, "silent_retry_max_s": 1.0,
            "diag_interval_s": 0.5, "settings_retry_max_s": 4.0, **extra}


def tcp_bus(bus):
    return {"transport": "TCP", "host": "127.0.0.1", "tcp_port": bus.port}


def project_view(project):
    from epw_os.core.project_epw import build_project_view
    return build_project_view(project)


def modules_arg(view):
    return {"settings": view["module_settings"], "rgb": view["module_rgb"]}


def core_board_body():
    """GET /api/v1/core-board of a controller with a CORE01-D on the
    FakeBackend, after 2.5 s of ticks - exactly what core_board_api
    returns, built with the runtime's own test helpers."""
    from epw_os.tests.test_led_colours_runtime import _Clock, _core_service, _ticks
    clock = _Clock()
    service, _backend, _alive = _core_service(clock)
    _ticks(service, clock, 2.5)
    return {"present": True, "board": "CORE01-D", "status": _jsonable(service.status()),
            "leds": _jsonable(service.led_image())}


CONNECT_STATUS = {
    "enabled": True, "issues": [],
    "devices": [{"id": "PV1", "profile": "epw_sim_pv_inverter", "state": "ONLINE", "error": None, "age_s": 1.2},
                {"id": "MET1", "profile": "epw_sim_meter", "state": "OFFLINE", "error": "timeout", "age_s": 48.0}],
    "holds": [],
}
CONNECT_VALUES = {
    "PV1": [{"point": "ACTIVE_POWER", "value": 3450.0, "unit": "W", "quality": "GOOD", "age_s": 1},
            {"point": "DAILY_ENERGY", "value": 12.4, "unit": "kWh", "quality": "GOOD", "age_s": 1,
             "origin": "CALCULATED"}],
    "MET1": [{"point": "GRID_POWER", "value": None, "unit": "W", "quality": "BAD", "age_s": 48}],
}
ENERGY_STATUS = {
    "enabled": True, "issues": [], "mode": "AUTOMATIC", "grid_state": "GRID_OK", "island_state": "GRID",
    "values": {"grid_power": -1200.0, "pv_power": 3450.0, "soc": 71.0, "surplus": 1000.0},
    "calculated": ["surplus"],
    "loads": [{"id": "BOILER", "name": "Bojler", "power_w": 2000.0, "priority": 10, "on": True,
               "reason": "surplus 1000 W >= margin", "manual": None, "error": None},
              {"id": "EV", "name": "Ładowarka", "power_w": 7000.0, "priority": 50, "on": False,
               "reason": "no surplus", "manual": None, "error": None}],
}


class VirtualController:
    """`drivers` is {bus name: ModbusDriver} already configured and
    started by the test; `core_board` the body of /core-board or None
    for a controller without a board."""

    def __init__(self, drivers: dict, core_board=None, connect=None, connect_values=None, energy=None, tags=None):
        self.drivers = drivers
        self.core_board = core_board
        self.connect = connect if connect is not None else CONNECT_STATUS
        self.connect_values = connect_values if connect_values is not None else CONNECT_VALUES
        self.energy = energy if energy is not None else ENERGY_STATUS
        self.tags = tags if tags is not None else {}
        self.requests = []
        controller = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _json(self, code, body):
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _level(self):
                auth = self.headers.get("Authorization") or ""
                if auth == f"Bearer {ENGINEER}":
                    return "Engineer"
                if auth == f"Bearer {OPERATOR}":
                    return "Operator"
                return None

            def do_GET(self):
                path, _, query = self.path.partition("?")
                controller.requests.append(("GET", path))
                if path == "/api/v1/health":
                    return self._json(200, {"status": "ok"})
                if self._level() is None:
                    return self._json(401, {"detail": "login required"})
                if path == "/api/v1/tags":
                    return self._json(200, controller.live_tags())
                if path == "/api/v1/forces":
                    return self._json(200, {})
                if path == "/api/v1/modules":
                    return self._json(200, controller.modules_body())
                if path == "/api/v1/modules/discover":
                    # like modules_api.discovery_status: ?bus=A -> that bus's status, else all buses
                    bus = dict(p.split("=", 1) for p in query.split("&") if "=" in p).get("bus")
                    if bus is not None:
                        driver = controller.drivers.get(bus.upper())
                        if driver is None:
                            return self._json(404, {"detail": {"error": "no_such_bus", "bus": bus}})
                        return self._json(200, driver.discovery_status())
                    return self._json(200, {name: d.discovery_status() for name, d in controller.drivers.items()})
                if path == "/api/v1/core-board":
                    if controller.core_board is None:
                        return self._json(200, {"present": False, "board": "", "status": None, "leds": None})
                    return self._json(200, controller.core_board)
                if path == "/api/v1/connect":
                    return self._json(200, controller.connect)
                if path == "/api/v1/connect/profiles":
                    return self._json(200, [{"id": "ctl_only_profile", "manufacturer": "Controller", "model": "only",
                                             "protocol": "modbus", "category": "meter", "points": []}])
                if path.startswith("/api/v1/connect/devices/") and path.endswith("/values"):
                    device_id = path[len("/api/v1/connect/devices/"):-len("/values")]
                    values = controller.connect_values.get(device_id)
                    if values is None:
                        return self._json(404, {"detail": "no such device"})
                    return self._json(200, values)
                if path == "/api/v1/energy":
                    return self._json(200, controller.energy)
                return self._json(404, {"detail": f"no route {path}"})

            def do_POST(self):
                path = self.path
                controller.requests.append(("POST", path))
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}") if length else {}
                level = self._level()
                if level is None:
                    return self._json(401, {"detail": "login required"})
                if path == "/api/v1/forces/heartbeat":
                    return self._json(200, {})
                if path == "/api/v1/modules/discover":
                    if level != "Engineer":
                        return self._json(403, {"detail": "Engineer required"})
                    driver = controller.drivers.get(str(body.get("bus") or "A").upper())
                    if driver is None:
                        return self._json(404, {"detail": {"error": "no_such_bus", "bus": body.get("bus")}})
                    try:
                        return self._json(200, driver.start_discovery(int(body.get("first", 1)),
                                                                      int(body.get("last", 127))))
                    except ValueError as e:
                        return self._json(400, {"detail": {"error": "bad_range", "reason": str(e)}})
                    except RuntimeError as e:
                        return self._json(409, {"detail": {"error": "discovery_refused", "reason": str(e)}})
                return self._json(404, {"detail": f"no route {path}"})

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def live_tags(self) -> list:
        """GET /api/v1/tags as the real API shapes it: a LIST of
        {"name", "value", "quality"} (LiveMonitor.poll refuses anything
        else) - the test's own tags plus Safety.<card>.Healthy from the
        drivers' module reports."""
        tags = dict(self.tags)
        for driver in self.drivers.values():
            for report in driver.module_status():
                tags[f"Safety.{report['id']}.Healthy"] = {"value": bool(report["online"]), "quality": "GOOD"}
        return [{"name": name, **entry} for name, entry in tags.items()]

    def modules_body(self) -> dict:
        modules = []
        for driver in self.drivers.values():
            for report in driver.module_status():
                report["front"] = driver.led_image(report["id"])
                modules.append(report)
        return {"buses": [d.bus_state() for d in self.drivers.values()], "modules": modules}

    def close(self):
        self._server.shutdown()
        self._server.server_close()


def start_driver(bus, view, bus_name="A", **settings) -> ModbusDriver:
    driver = ModbusDriver(EventBus(), bus_name=bus_name)
    driver.configure(tcp_bus(bus), view["devices"], driver_settings(**settings), modules_arg(view))
    driver.start()
    return driver
