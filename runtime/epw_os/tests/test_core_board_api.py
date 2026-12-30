"""Etap D: GET /api/v1/core-board - the CORE01 board as Studio's "Płyta
CORE" page reads it. A reader's login like every other GET; what it
carries is the service's own status() and led_image() (what the pins and
the LP5012 READ BACK), never a value this endpoint made up. A controller
without a board says so instead of inventing one."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ["EPW_TESTING"] = "1"

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from epw_os.backend.api import app  # noqa: E402
from epw_os.core.api_auth import ApiAuth  # noqa: E402
from epw_os.hardware import core_board as cb  # noqa: E402
from epw_os.tests.test_led_colours_runtime import _Clock, _core_service, _ticks  # noqa: E402

TOKEN = "stage-d-reader"


def _auth(tmp_path):
    auth = ApiAuth(str(tmp_path / "api_tokens.local.json"))
    auth._token_hashes["Operator"] = auth._hash_token(TOKEN)
    return auth


def _client(core):
    app.state.core = core
    return TestClient(app)


def test_without_a_board_the_endpoint_says_so_and_names_the_projects_board(tmp_path):
    core = SimpleNamespace(api_auth=_auth(tmp_path), core_board=None,
                           project_manager=SimpleNamespace(config={"core": {"board": ""}},
                                                           get_api_settings=lambda: {}))
    client = _client(core)
    assert client.get("/api/v1/core-board").status_code == 401, "a read without a login is refused like every other"
    body = client.get("/api/v1/core-board", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert body == {"present": False, "board": "", "status": None, "leds": None}


def test_with_a_board_the_endpoint_carries_the_read_back_leds_and_the_measurements(tmp_path):
    clock = _Clock()
    service, backend, alive = _core_service(clock)

    _ticks(service, clock, 2.5)
    core = SimpleNamespace(api_auth=_auth(tmp_path), core_board=service,
                           project_manager=SimpleNamespace(config={"core": {"board": "CORE01-D"}},
                                                           get_api_settings=lambda: {}))
    client = _client(core)
    body = client.get("/api/v1/core-board", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert body["present"] is True and body["board"] == "CORE01-D"
    status, leds = body["status"], body["leds"]
    assert status["kicking"] is True and isinstance(status["v24"], (int, float)) and isinstance(status["temperature"], (int, float))
    assert status["board"] == "CORE01-D" and isinstance(status["alarms"], list)
    # The LED picture is what the pins READ BACK, with the intent beside it
    # for comparison - the same two things led_image() returns.
    assert leds["kicking"] is True and isinstance(leds["leds"], dict) and isinstance(leds["rgb"], dict)
    assert set(leds["intended"]) == {"leds", "rgb"}
    assert leds["v24_ok"] is True
    # JSON cannot key a dict by an int: the LP5012's LED numbers arrive as strings.
    assert all(isinstance(k, str) for k in leds["rgb"]), leds["rgb"]
    assert leds["rgb"]["1"] == list(backend.rgb[1]) if 1 in backend.rgb else True
