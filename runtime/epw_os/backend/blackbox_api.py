"""REST endpoints of the BLACK BOX (etap G, "pięć płytek").

  GET  /api/v1/blackbox              what the box holds: span, events,
                                     tags, dump files (a reader's login)
  GET  /api/v1/blackbox/state?at=    every tag at the moment `at` (epoch
                                     seconds; omitted = the latest) - the
                                     SAME TagSnapshot the panel's time
                                     slider draws (core/black_box.py)
  POST /api/v1/blackbox/dump         writes the buffer to a file
                                     (Operator), audited by name

Read-only on the installation: nothing here writes a tag, forces a
value or sends a command. A controller without a box answers 404.
"""
import os

from fastapi import APIRouter, Depends, HTTPException, Query

from epw_os.backend.deps import Identity, _require_operator, _require_reader, get_core

router = APIRouter(prefix="/api/v1")


def _box(core):
    box = getattr(core, "black_box", None)
    if box is None:
        raise HTTPException(status_code=404, detail="The black box is not available on this controller.")
    return box


@router.get("/blackbox")
def blackbox_status(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    return _box(core).status()


@router.get("/blackbox/state")
def blackbox_state(at: float = Query(None, description="epoch seconds; omitted = the latest moment"),
                   core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    box = _box(core)
    span = box.span()
    if span is None:
        raise HTTPException(status_code=409, detail="The black box is not recording.")
    moment = span[1] if at is None else float(at)
    snapshot = box.state_at(moment)
    return {"requested": moment, "at": snapshot.at, "span": list(span), "tags": snapshot.as_dict()}


@router.post("/blackbox/dump")
def blackbox_dump(core=Depends(get_core), level: Identity = Depends(_require_operator)):
    box = _box(core)
    try:
        path = box.dump(reason="api", actor=level.actor)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"path": path, "file": os.path.basename(path), **box.status()}
