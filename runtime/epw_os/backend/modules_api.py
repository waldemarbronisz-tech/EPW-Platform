"""REST endpoints of the I/O modules on the controller's Modbus buses.

  GET  /api/v1/modules            every bus and every card as the drivers
                                  see them: identity, settings state,
                                  voltages, analog input status, and
                                  "front" - the readings a module's front
                                  is drawn from (etap D, Studio)
  POST /api/v1/modules/discover   {bus, first, last}: sweep the unit ids of
                                  one bus for modules (Engineer). Runs in
                                  that bus's own polling thread between
                                  the normal polls; reads IDENT only and
                                  writes nothing to any module.
  GET  /api/v1/modules/discover   progress and result of the sweep(s)

Same rules as backend/api.py: reading needs no token today, the sweep
needs an Engineer token - a read-only one, since nothing on the
controller changes, so it is allowed in LOCAL control too.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

# From backend/deps.py, never from backend/api.py: api.py includes THIS
# module's router at its own bottom, so importing the guards from there
# made the two import each other and the result depended on which was
# loaded first. See deps.py's docstring.
from epw_os.backend.deps import Identity, _require_engineer_readonly, _require_reader, get_core

router = APIRouter(prefix="/api/v1")


class DiscoverRequest(BaseModel):
    bus: str = "A"
    first: int = 1
    last: int = 247


def _drivers(core) -> dict:
    """{bus name: ModbusDriver} of the buses this controller runs."""
    drivers = getattr(core, "modbus_drivers", None)
    if drivers is None:
        drivers = [d for d in (getattr(core, "modbus_driver", None), getattr(core, "modbus_driver_b", None))
                   if d is not None]
    return {d.bus_name: d for d in drivers}


@router.get("/modules")
def modules(core=Depends(get_core), reader: Identity = Depends(_require_reader)):
    drivers = _drivers(core)
    modules = []
    for driver in drivers.values():
        for report in driver.module_status():
            # Etap D: what Studio's fronts are drawn from - the module's image
            # words, its voltage words, the decoded LED image and the
            # traffic stamps (ModbusDriver.led_image()). None until the
            # module has answered; nothing in it comes from a rule sent.
            front = getattr(driver, "led_image", None)
            report["front"] = front(report["id"]) if callable(front) else None
            modules.append(report)
    return {"buses": [d.bus_state() for d in drivers.values()], "modules": modules}


@router.post("/modules/discover")
def start_discovery(body: DiscoverRequest, core=Depends(get_core), level: str = Depends(_require_engineer_readonly)):
    drivers = _drivers(core)
    driver = drivers.get(str(body.bus or "A").upper())
    if driver is None:
        raise HTTPException(status_code=404, detail={"error": "no_such_bus", "bus": body.bus,
                                                     "available": sorted(drivers)})
    try:
        status = driver.start_discovery(body.first, body.last)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": "bad_range", "reason": str(e)}) from e
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail={"error": "discovery_refused", "reason": str(e)}) from e
    audit = getattr(core, "audit_logger", None)
    if audit is not None:
        audit.record("MODULE_DISCOVERY", level.actor, f"bus {driver.bus_name}: units {body.first}-{body.last}",
                     success=True)
    return status


@router.get("/modules/discover")
def discovery_status(core=Depends(get_core), reader: Identity = Depends(_require_reader), bus: Optional[str] = None):
    drivers = _drivers(core)
    if bus is not None:
        driver = drivers.get(str(bus).upper())
        if driver is None:
            raise HTTPException(status_code=404, detail={"error": "no_such_bus", "bus": bus})
        return driver.discovery_status()
    return {name: d.discovery_status() for name, d in drivers.items()}
