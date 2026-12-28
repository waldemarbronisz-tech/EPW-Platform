"""Simulated third-party devices for EPW CONNECT: PV inverter, grid meter,
storage, heat pump and ventilation, each a Modbus unit with the register
map of the epw_sim_* profiles, on one local TCP port - or on their own.

    python tools/connect_sim.py --port 1503

The house behind them is a small model: what the PV makes and the loads
take is balanced by the storage and the grid, so the energy manager can
be watched working. Fictitious maps - no real product is imitated.
"""
import argparse
import math
import struct
import sys
import time
from pathlib import Path

RUNTIME_ROOT = Path(__file__).resolve().parents[1]
if str(RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT))

from tools.modbus_sim import VirtualBus  # noqa: E402

PV, METER, ESS, HP, VENT = 1, 2, 3, 4, 5
IDENTITY = {PV: 0x5001, METER: 0x5002, ESS: 0x5003, HP: 0x5004, VENT: 0x5005}


def words(value, fmt=">i"):
    raw = struct.pack(fmt, int(round(value)))
    return [struct.unpack(">H", raw[i:i + 2])[0] for i in range(0, len(raw), 2)]


class SimulatedHouse:
    def __init__(self, port=0, capacity_wh=16000):
        self.bus = VirtualBus({u: {"ai": 20, "ao": 20} for u in IDENTITY}, port=port)
        for u, ident in IDENTITY.items():
            self.bus.units[u].holding[0] = ident
        self.pv_w, self.base_w, self.soc, self.capacity_wh = 0.0, 500.0, 60.0, capacity_wh
        self.ess_limit_w, self.dhw, self.voltage, self.loads = 5000.0, 45.0, 230.0, {}
        self.ess_w = self.grid_w = 0.0
        self.bus.units[HP].holding[10], self.bus.units[HP].holding[11] = 450, 2
        self.step(0)

    @property
    def port(self):
        return self.bus.port

    @property
    def heat_pump_w(self):
        return {1: 0, 2: 0, 3: 2500, 4: 3500}.get(self.bus.units[HP].holding[11], 0)

    def step(self, dt_s):
        need = self.base_w + sum(self.loads.values()) + self.heat_pump_w - self.pv_w
        ess = max(-self.ess_limit_w, min(self.ess_limit_w, need))
        if (ess > 0 and self.soc <= 10) or (ess < 0 and self.soc >= 100):
            ess = 0.0
        self.soc = min(100.0, max(0.0, self.soc - ess * dt_s / 36.0 / self.capacity_wh))
        self.ess_w, self.grid_w = ess, need - ess
        self.write()

    def put(self, unit, address, values):
        self.bus.units[unit].input_registers[address:address + len(values)] = values

    def write(self):
        self.put(PV, 0, words(self.pv_w) + [6500, 0, 0, 12345, 1 if self.pv_w > 0 else 0, 350])
        self.put(METER, 0, words(self.grid_w) + [5000 if self.voltage > 50 else 0] + [int(self.voltage * 10)] * 3)
        self.put(ESS, 0, [int(self.soc * 10)] + words(self.ess_w) + [520, 250, 2 if self.ess_w > 0 else 1 if self.ess_w < 0 else 0, 990])
        self.put(HP, 0, [int(self.heat_pump_w > 0), int(self.dhw * 10), *words(-50, ">h"), 350, self.heat_pump_w, 0])
        self.put(VENT, 0, [200, 220, 450, 40, 0])

    def silence(self, unit, silent=True):
        self.bus.silence(unit, silent)

    def close(self):
        self.bus.close()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--port", type=int, default=1503)
    a.add_argument("--speed", type=float, default=60.0, help="simulated seconds per second")
    args = a.parse_args()
    house = SimulatedHouse(args.port)
    print(f"127.0.0.1:{house.port} - units: PV 1, meter 2, storage 3, heat pump 4, ventilation 5. Ctrl+C ends.")
    t = 6 * 3600.0
    try:
        while True:
            t = (t + args.speed) % 86400
            house.pv_w = max(0.0, 12000 * math.sin(math.pi * (t / 3600 - 6) / 12))
            house.step(args.speed)
            print(f"\r{int(t // 3600):02}:{int(t % 3600 // 60):02}  PV {house.pv_w:6.0f}  grid {house.grid_w:6.0f}  ESS {house.ess_w:6.0f} W  SOC {house.soc:5.1f} %", end="", flush=True)
            time.sleep(1)
    except KeyboardInterrupt:
        house.close()


if __name__ == "__main__":
    main()
