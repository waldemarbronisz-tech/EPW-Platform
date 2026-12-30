"""REST endpoint of the CORE01 board under the controller (etap D).

  GET /api/v1/core-board    what the board service measures and what its
                            LEDs READ BACK (hardware/core_board.py:
                            status() + led_image()) - for Studio's
                            "Płyta CORE" page, the same picture the
                            controller's own "Device network" page draws.

Read-only, a reader's login like every other GET. A controller without a
board (a PC, CI, `board` "" in the project) answers {"present": false}
with the project's board name - so Studio can say "no board" instead of
drawing a front nobody measured.
"""
from fastapi import APIRouter, Depends

from epw_os.backend.deps import Identity, _require_reader, get_core

router = APIRouter(prefix="/api/v1")


@router.get("/core-board")
def core_board(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    service = getattr(core, "core_board", None)
    project_manager = getattr(core, "project_manager", None)
    section = {}
    if project_manager is not None:
        config = getattr(project_manager, "config", None) or {}
        section = config.get("core") if isinstance(config.get("core"), dict) else {}
    if service is None:
        return {"present": False, "board": str(section.get("board") or ""), "status": None, "leds": None}
    return {"present": True, "board": str(section.get("board") or ""),
            "status": _jsonable(service.status()), "leds": _jsonable(service.led_image())}


def _jsonable(value):
    """Dict keys that are ints (the LP5012's LED numbers) become strings,
    sets become lists - what JSON can carry; everything else untouched."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_jsonable(v) for v in value]
    return value
