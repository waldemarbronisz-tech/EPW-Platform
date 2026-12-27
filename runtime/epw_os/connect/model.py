"""Normalized points: names, units, sign conventions, quality.

Sign conventions (every profile converts to these, never the consumer):
    GRID.ACTIVE_POWER   > 0 import from the grid, < 0 export
    ESS.ACTIVE_POWER    > 0 discharging (gives power), < 0 charging
    ESS.BATTERY_CURRENT > 0 discharging
    PV.ACTIVE_POWER     >= 0 generation
    *.IMPORT_/EXPORT_/CHARGE_/DISCHARGE_POWER  always >= 0
"""
import re
import time
from dataclasses import dataclass, field
from typing import Any, Optional

GOOD, STALE, BAD, UNKNOWN = "GOOD", "STALE", "BAD", "UNKNOWN"
QUALITIES = (GOOD, STALE, BAD, UNKNOWN)

NUMBER, TEXT, BOOL = "NUMBER", "TEXT", "BOOL"


@dataclass(frozen=True)
class PointDef:
    name: str
    unit: str
    kind: str = NUMBER
    low: Optional[float] = None      # physically impossible outside low..high -> BAD
    high: Optional[float] = None
    description: str = ""


def _defs():
    p = PointDef
    kw, mw = 200_000.0, 1_000_000_000.0
    rows = [
        p("PV.ACTIVE_POWER", "W", low=-500, high=kw, description="AC generation"),
        p("PV.DC_POWER", "W", low=-500, high=kw), p("PV.DC_VOLTAGE", "V", low=0, high=1500), p("PV.DC_CURRENT", "A", low=-1, high=200),
        p("PV.DAILY_ENERGY", "kWh", low=0, high=10_000), p("PV.TOTAL_ENERGY", "kWh", low=0, high=mw),
        p("PV.INVERTER_STATUS", "", TEXT), p("PV.FAULT_CODE", "", TEXT), p("PV.TEMPERATURE", "°C", low=-60, high=150),
        p("GRID.ACTIVE_POWER", "W", low=-kw, high=kw, description="> 0 import, < 0 export"),
        p("GRID.IMPORT_POWER", "W", low=0, high=kw), p("GRID.EXPORT_POWER", "W", low=0, high=kw),
        p("GRID.REACTIVE_POWER", "var", low=-kw, high=kw), p("GRID.POWER_FACTOR", "", low=-1, high=1),
        p("GRID.FREQUENCY", "Hz", low=0, high=70), p("GRID.PRESENT", "", BOOL, description="validated grid presence"),
        p("GRID.IMPORT_ENERGY", "kWh", low=0, high=mw), p("GRID.EXPORT_ENERGY", "kWh", low=0, high=mw),
        p("ESS.SOC", "%", low=0, high=100), p("ESS.SOH", "%", low=0, high=100),
        p("ESS.BATTERY_VOLTAGE", "V", low=0, high=1500), p("ESS.BATTERY_CURRENT", "A", low=-1000, high=1000),
        p("ESS.ACTIVE_POWER", "W", low=-kw, high=kw, description="> 0 discharge, < 0 charge"),
        p("ESS.CHARGE_POWER", "W", low=0, high=kw), p("ESS.DISCHARGE_POWER", "W", low=0, high=kw),
        p("ESS.TEMPERATURE", "°C", low=-60, high=120), p("ESS.STATUS", "", TEXT), p("ESS.ALARM_STATUS", "", TEXT),
        p("HEATPUMP.OPERATING_MODE", "", TEXT), p("HEATPUMP.COMPRESSOR_RUNNING", "", BOOL),
        p("HEATPUMP.SUPPLY_TEMPERATURE", "°C", low=-60, high=120), p("HEATPUMP.RETURN_TEMPERATURE", "°C", low=-60, high=120),
        p("HEATPUMP.DHW_TEMPERATURE", "°C", low=-20, high=120), p("HEATPUMP.OUTDOOR_TEMPERATURE", "°C", low=-60, high=70),
        p("HEATPUMP.ELECTRIC_POWER", "W", low=0, high=kw), p("HEATPUMP.ALARM_STATUS", "", TEXT),
        p("HEATPUMP.DHW_SETPOINT", "°C", low=0, high=90), p("HEATPUMP.SG_READY_STATE", "", low=1, high=4),
        p("HEATING.BUFFER_TEMPERATURE", "°C", low=-20, high=120),
        p("VENTILATION.SUPPLY_TEMPERATURE", "°C", low=-60, high=90), p("VENTILATION.EXTRACT_TEMPERATURE", "°C", low=-60, high=90),
        p("VENTILATION.HUMIDITY", "%", low=0, high=100), p("VENTILATION.FAN_SPEED", "%", low=0, high=100), p("VENTILATION.FILTER_STATUS", "", TEXT),
        p("LOAD.ACTIVE_POWER", "W", low=-500, high=kw), p("LOAD.ENERGY", "kWh", low=0, high=mw),
        p("DEVICE.MODEL", "", TEXT), p("DEVICE.SERIAL", "", TEXT), p("DEVICE.ALARM_STATUS", "", TEXT),
    ]
    for ph in ("L1", "L2", "L3"):
        rows += [p(f"GRID.VOLTAGE_{ph}", "V", low=0, high=500), p(f"GRID.CURRENT_{ph}", "A", low=-1000, high=1000)]
    return {r.name: r for r in rows}


POINTS = _defs()
_ZONE = re.compile(r"^HEATING\.ZONE(\d{2})\.(TEMPERATURE|SETPOINT)$")


def point_def(name: str) -> Optional[PointDef]:
    if name in POINTS:
        return POINTS[name]
    if _ZONE.match(name or ""):
        return PointDef(name, "°C", low=-40, high=90)
    return None


@dataclass
class Reading:
    """One value as the rest of the system may use it."""
    point: str
    value: Any = None
    unit: str = ""
    quality: str = UNKNOWN
    timestamp: Optional[float] = None    # when the DEVICE last delivered it (controller clock)
    source: str = ""                     # device id
    comm_status: str = "UNKNOWN"
    max_age_s: float = 30.0
    calculated: bool = False             # derived by EPW, not measured
    reason: str = ""

    def age_s(self, now=None) -> Optional[float]:
        return None if self.timestamp is None else max(0.0, (now if now is not None else time.time()) - self.timestamp)

    def current_quality(self, now=None) -> str:
        """Quality at the moment of asking: a GOOD value nobody refreshed
        is STALE even when no thread was there to mark it."""
        if self.quality != GOOD:
            return self.quality
        age = self.age_s(now)
        return GOOD if age is not None and age <= self.max_age_s else STALE

    def as_dict(self, now=None) -> dict:
        age = self.age_s(now)
        return {"point": self.point, "value": self.value, "unit": self.unit, "quality": self.current_quality(now), "timestamp": self.timestamp,
                "age_s": None if age is None else round(age, 1), "max_age_s": self.max_age_s, "source": self.source, "comm_status": self.comm_status,
                "origin": "CALCULATED" if self.calculated else "MEASURED", "reason": self.reason}


def judge(point: PointDef, value) -> tuple:
    """(quality, reason) of a freshly decoded value against what is
    physically possible for the point."""
    if value is None:
        return BAD, "device reports the value as not available"
    if point.kind == NUMBER:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            return BAD, "not a number"
        if (point.low is not None and value < point.low) or (point.high is not None and value > point.high):
            return BAD, f"{value:g} {point.unit} is outside the possible range {point.low:g}..{point.high:g}"
    return GOOD, ""
