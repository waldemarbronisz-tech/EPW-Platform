"""FRONT05: router i wylewki. 6 warstw: F, In2, In3, B sygnały, In1 masa, In4 +3V3."""
import json, os, sys
import pcbnew
import plac_front05 as pl
from trasa import trasuj

P, W, H = pl.P, pl.W, pl.H; EK = [n for n in pl.P.nets if n.endswith("EKRAN_E")][0]
PCB = os.path.join(P.dir, "FRONT05.kicad_pcb"); F, B = pcbnew.F_Cu, pcbnew.B_Cu
SZER = {"+5V": 0.4, "SW3": 0.4, "LED_5V": 0.2, "+3V3E": 0.2}
szer = lambda n: SZER.get(n.split("/")[-1], 0.2)
odst = lambda a, b: 1.5 if a and b and "unconnected" not in b and a.endswith("EKRAN_E") != b.endswith("EKRAN_E") else 0.1995
OBR = [(0.8, 0.4), (W - 0.8, 0.4), (W - 0.8, H - 0.4), (0.8, H - 0.4)]

if __name__ == "__main__":
    b = pcbnew.LoadBoard(PCB)
    for x in list(b.GetTracks()) + list(b.Zones()):
        b.Delete(x)
    n = sorted(q for q in P.nets if len(P.nets[q]) > 1)
    b.SetCopperLayerCount(6)
    w, zle = trasuj(b, W, H, [F, pcbnew.In2_Cu, pcbnew.In3_Cu, B], [("ekran", [EK], [OBR], {}), ("front", [q for q in n if q != EK], [OBR], {"GND": [OBR], "+3V3": [OBR]})], szer, odst, iters=int(os.environ.get("IT", "120")))
    json.dump(w, open("front05_revC_trasy.json", "w")); print("odcinków:", len(w), "kłopoty:", zle)
