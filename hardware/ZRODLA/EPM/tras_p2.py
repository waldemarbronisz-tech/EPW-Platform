"""EPM01: tory ręczne (230 V, prądowe), router, wylewki, kontrola. python3 tras_epm01.py [--gotowe] [--warstwy 4|6]"""
import json, math, os, sys
import pcbnew
import plac_epm01 as pl
from siec import Plyta
from trasa import trasuj

P = Plyta("EPM01"); W, H = pl.W, pl.H
PCB = os.path.join(P.dir, "EPM01.kicad_pcb"); MM = pcbnew.FromMM
NW = 4 if "4" in sys.argv else 6
F, B, I1, I2, I3, I4 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu
LY = [F, B] if NW == 4 else [F, I2, I3, B]          # wewnątrz: In1 masa, In2 i In3 sygnały, In4 +3V3 / +5V_M
K = lambda n: n.split("/")[-1]
GM, G = "+", "GND"
GM = [n for n in P.nets if K(n) == "GND_M"][0]; V5M = [n for n in P.nets if K(n) == "+5V_M"][0]; V3L = "+3V3"
SZEROKIE = {"V_IN": 0.6, "V_F": 0.6, "+24V": 0.5, "+5V": 0.4, "SW": 0.6, "TRIP_IN": 0.6, "TRIP_V": 0.5, "W1": 0.4, "W2": 0.4, "W3": 0.4, "VP": 0.4, "VN": 0.4, "TW1": 0.4, "TW2": 0.4, "TD1": 0.4, "TD2": 0.4, "F_5V": 0.4, "-5V_M": 0.3, "M_5V_BUS": 0.4}


def szer(n):
    k = K(n)
    return SZEROKIE.get(k, 0.2) if not (k == "M_5V") else 0.2


def odst(a, b):
    if not b or "unconnected" in b:
        return 0.1995
    za, zb = P.zone(a), P.zone(b)
    if za == zb or za is None or zb is None:
        return 0.1995
    return pl.ODST.get((za, zb), pl.ODST.get((zb, za), 5.5))


def tor(b, net, layer, w, *pts):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(b.GetNetsByName()[net]); t.SetLocked(True); b.Add(t)


def reczne(b):
    pad = lambda r, p: [(q.GetPosition().x / 1e6, q.GetPosition().y / 1e6) for q in b.FindFootprintByReference(r).Pads() if q.GetNumber() == str(p)][0]
    for i in range(8):
        n0 = 1001 + 10 * i; n = P.of("R%d" % n0, 1); x = "X1001" if i < 4 else "X1002"
        z = [pad(x, p) for p in range(1, 10) if P.of(x, p) == n][0]; tor(b, n, F, 0.8, z, pad("R%d" % n0, 1))
        for j in range(5):
            tor(b, P.of("R%d" % (n0 + j), 2), F, 0.8, pad("R%d" % (n0 + j), 2), pad("R%d" % (n0 + j + 1), 1))
    def via(n, x, y):
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(0.7)); v.SetDrill(MM(0.35)); v.SetNet(b.GetNetsByName()[n]); v.SetLocked(True); b.Add(v)
    for p in range(3):                                 # tory prądowe: zacisk S -> bocznik i wspólna szyna boczników -> COM, góra i dół
        x0 = pl.POLA[p]; xs = [x0 + 5.08 * i for i in (2, 3, 5, 6)]; xc = x0 + 5.08 * 4
        for k, x in enumerate(xs):
            n = P.of("R%d" % (710 + 100 * p + 10 * k), 1)
            tor(b, n, F, 2.0, (x - 0.65, 73.0), (x - 0.65, 76.0)); tor(b, n, F, 3.2, (x, 76.6), (x, 81.25)); tor(b, n, B, 2.2, (x, 72.8), (x, 76.0)); tor(b, n, B, 3.2, (x, 76.6), (x, 81.25))
            for dx in (-1.1, -0.2):
                via(n, x + dx, 75.2)
            for dx in (-1.1, 0.0, 1.1):
                via(n, x + dx, 76.4)
            tor(b, GM, F, 1.8, (x + 0.6, 67.05), (x + 0.6, 70.0))
        tor(b, GM, F, 2.6, (xs[0] + 0.6, 70.0), (xs[3] + 0.6, 70.0)); tor(b, GM, B, 2.4, (xs[0], 68.45), (xs[3], 68.45))
        for ly in (F, B):
            tor(b, GM, ly, 3.6, (xc, 70.0 if ly == F else 68.45), (xc, 81.25))
        for dx in (-1.2, 0.0, 1.2):
            for y in (71.5, 72.7, 73.9):
                via(GM, xc + dx, y)


def main():
    b = pcbnew.LoadBoard(PCB)
    for r, dx in {"C1413": -0.13, "C1414": -0.13, "R1433": -0.13, "R312": 0.35}.items():   # dociągnięcie do pełnych odstępów barier
        f = b.FindFootprintByReference(r)
        if abs(f.GetPosition().x / 1e6 * 4 - round(f.GetPosition().x / 1e6 * 4)) < 0.01:
            f.Move(pcbnew.VECTOR2I(MM(dx), 0))
    for x in list(b.GetTracks()) + list(b.Zones()):
        b.Delete(x)
    b.SetCopperLayerCount(NW); reczne(b)
    b.Save(PCB) if "GR" not in os.environ or "logika" in os.environ["GR"] else None
    st = lambda z: sorted(n for n in P.nets if P.zone(n) == z and len(P.nets[n]) > 1)
    Lp, Mp = pl.L_OB, pl.M_OB
    gr = [("magistrala", st("R"), [pl.R_OB], {}), ("logika", st("L"), Lp, {G: Lp, V3L: Lp} if NW == 6 else {G: Lp}), ("pomiar", st("M"), Mp, {GM: Mp, V5M: Mp} if NW == 6 else {GM: Mp})]
    if "GR" in os.environ:                             # grupy po dwóch stronach bariery można liczyć równolegle
        gr = [g for g in gr if g[0] in os.environ["GR"].split(",")]
    w, zle = trasuj(b, W, H, LY, gr, szer, odst, iters=int(os.environ.get("IT", "45")))
    json.dump(w, open("epm01_p2_%s.json" % os.environ.get("GR", "wszystko").split(",")[-1], "w"))
    print("odcinków:", len(w), "kłopoty:", len(zle), zle)


if __name__ == "__main__":
    main()
