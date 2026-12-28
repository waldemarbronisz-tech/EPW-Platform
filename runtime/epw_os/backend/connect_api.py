"""REST endpoints of EPW CONNECT and the ENERGY MANAGER.

Same rules as backend/api.py: reading state needs no token (it is what a
User sees on the panel), everything that changes state does, and is
refused in LOCAL control. The configuration - addresses of devices on
the owner's network - is readable by an Engineer only; secrets are not
readable by anyone.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

# From backend/deps.py, never from backend/api.py: api.py includes THIS
# module's router at its own bottom, so importing the guards from there
# made the two import each other and the result depended on which was
# loaded first. See deps.py's docstring.
from epw_os.backend.deps import (Identity, _require_engineer, _require_engineer_readonly, _require_operator,
                                 _require_reader, get_core)
from epw_os.connect.profile import ProfileError

router = APIRouter(prefix="/api/v1")


class DeviceCommand(BaseModel):
    command: str
    value: float
    hold_s: Optional[float] = None


class EnergyMode(BaseModel):
    mode: str


class LoadRequest(BaseModel):
    value: Optional[bool] = None         # null = back to automatic
    duration_s: Optional[float] = None


def _manager(core, name):
    manager = getattr(core, name, None)
    if manager is None:
        raise HTTPException(status_code=503, detail=f"{name} not available")
    return manager


def _refused(reason):
    return HTTPException(status_code=403, detail={"error": "refused", "reason": reason})


@router.get("/connect")
def connect_status(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    return _manager(core, "connect_manager").status()


@router.get("/connect/devices/{device_id}/values")
def connect_values(device_id: str, core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    manager = _manager(core, "connect_manager")
    if device_id not in manager.devices:
        raise HTTPException(status_code=404, detail="unknown device")
    return manager.values(device_id)


@router.post("/connect/devices/{device_id}/test")
def connect_test(device_id: str, core=Depends(get_core), level: str = Depends(_require_engineer_readonly)):
    """Identity and one read. Writes nothing to the device."""
    return _manager(core, "connect_manager").test_connection(device_id)


@router.post("/connect/devices/{device_id}/command")
def connect_command(device_id: str, body: DeviceCommand, core=Depends(get_core), level: str = Depends(_require_operator)):
    result = _manager(core, "connect_manager").commands.execute(device_id, body.command, body.value, actor=level.actor, level=level, remote=True, hold_s=body.hold_s)
    if result["result"] == "REFUSED":
        raise _refused(result["reason"])
    return result


@router.get("/connect/config")
def connect_config(core=Depends(get_core), level: str = Depends(_require_engineer_readonly)):
    return _manager(core, "connect_manager").config


@router.put("/connect/config")
def connect_set_config(body: dict, core=Depends(get_core), level: str = Depends(_require_engineer)):
    """Stored on the controller; takes effect with the next project
    reload or restart, so that a half-edited list never starts polling."""
    try:
        _manager(core, "connect_manager").save_config(body, actor=level.actor)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"saved": True, "active_after": "project reload or restart"}


@router.get("/connect/profiles")
def connect_profiles(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    return list(_manager(core, "connect_manager").profiles().values())


@router.post("/connect/profiles")
def connect_import_profile(body: dict, core=Depends(get_core), level: str = Depends(_require_engineer)):
    try:
        return {"id": _manager(core, "connect_manager").import_profile(body, actor=level.actor), "verified": False}
    except ProfileError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/energy")
def energy_status(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    return _manager(core, "energy_manager").status()


@router.post("/energy/mode")
def energy_mode(body: EnergyMode, core=Depends(get_core), level: str = Depends(_require_operator)):
    ok, reason = _manager(core, "energy_manager").set_mode(body.mode, actor=level.actor, level=level, remote=True)
    if not ok:
        raise _refused(reason)
    return {"mode": body.mode}


@router.post("/energy/loads/{load_id}")
def energy_load(load_id: str, body: LoadRequest, core=Depends(get_core), level: str = Depends(_require_operator)):
    ok, reason = _manager(core, "energy_manager").set_load(load_id, body.value, actor=level.actor, level=level, remote=True, duration_s=body.duration_s)
    if not ok:
        raise _refused(reason)
    return {"load": load_id, "value": body.value}


@router.get("/energy/config")
def energy_config(core=Depends(get_core), level: str = Depends(_require_engineer_readonly)):
    return _manager(core, "energy_manager").cfg


@router.put("/energy/config")
def energy_set_config(body: dict, core=Depends(get_core), level: str = Depends(_require_engineer)):
    try:
        _manager(core, "energy_manager").save_config(body, actor=level.actor)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"saved": True, "active_after": "project reload or restart"}
