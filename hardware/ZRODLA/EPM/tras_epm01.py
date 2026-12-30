"""EPM01: tory ręczne (230 V, prądowe), router, wylewki, kontrola. python3 tras_epm01.py [--gotowe] [--warstwy 4|6]"""
import json, math, os, sys
import pcbnew
import plac_epm01 as pl
from siec import Plyta
from trasa import trasuj

P = Plyta("EPM01"); W, H = pl.W, pl.H
PCB = os.path.join(P.dir, "EPM01.kicad_pcb"); MM = pcbnew.FromMM
NW = int(os.environ.get("NW", "4"))
F, B, I1, I2, I3, I4 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu
LY = [F, B] if NW == 4 else [F, I2, I3, B]
K = lambda n: n.split("/")[-1]
GM, G = "+", "GND"
GM = [n for n in P.nets if K(n) == "GND_M"][0]; V5M = [n for n in P.nets if K(n) == "+3V3_M"][0]; V3L = "+3V3"
SZEROKIE = {"V_IN": 0.6, "V_F": 0.6, "+24V": 0.5, "+5V": 0.4, "SW": 0.4, "TRIP_IN": 1.0, "TRIP_V": 0.6, "W1": 0.5, "W2": 0.5, "W3": 0.5, "VP": 0.4, "VN": 0.4, "TW1": 0.4, "TW2": 0.4, "TD1": 0.4, "TD2": 0.4, "F_5V": 0.4, "-5V_M": 0.2, "M_5V_BUS": 0.4}


SW = 0.15 if "WASKO" in os.environ else 0.2
OD = 0.1478 if "WASKO" in os.environ else 0.1995


def szer(n):
    k = K(n)
    return SZEROKIE.get(k, SW)


MOCNE = ("SW", "BOOT", "TRIP_IN", "TRIP_V", "W1", "W2", "W3", "V_IN", "V_F", "+24V")


def odst(a, b):
    if b and P.zone(a) == P.zone(b) == "L" and "SKLADANIE" not in os.environ and K(a) not in MOCNE and K(b) in MOCNE:
        return 0.35 if K(b) in ("SW", "BOOT") else 0.24
    if not b or "unconnected" in b:
        return OD
    za, zb = P.zone(a), P.zone(b)
    if za == zb or za is None or zb is None:
        return OD
    return pl.ODST.get((za, zb), pl.ODST.get((zb, za), 5.5))


def tor(b, net, layer, w, *pts):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(b.GetNetsByName()[net]); t.SetLocked(True); b.Add(t)


def odsun(b):                                          # początek toru U1 L1 dalej od łba śruby H1
    for r in ("R1101", "R1102"):
        f = b.FindFootprintByReference(r); x = 14.45
        f.SetPosition(pcbnew.VECTOR2I(MM(x), f.GetPosition().y))


def reczne(b):
    odsun(b)
    pad = lambda r, p: [(q.GetPosition().x / 1e6, q.GetPosition().y / 1e6) for q in b.FindFootprintByReference(r).Pads() if q.GetNumber() == str(p)][0]
    for z in (0, 1):
        for i in range(4):
            r0 = 1100 + 80 * z + 10 * i; n = P.of("R%d" % (r0 + 1), 1); x = ("X1101", "X1102")[z]
            tor(b, n, F, 0.8, [pad(x, p) for p in range(1, 10) if P.of(x, p) == n][0], pad("R%d" % (r0 + 1), 1))
            for m in range(1, 6 if i < 3 else 5):
                tor(b, P.of("R%d" % (r0 + m), 2), F, 0.8, pad("R%d" % (r0 + m), 2), pad("R%d" % (r0 + m + 1), 1))
            if i == 3:                                 # wspólny węzeł N do trzech gałęzi
                n = P.of("R%d" % (r0 + 5), 2); q = pad("R%d" % (r0 + 5), 2); g = [pad("R%d" % (r0 + 6 + m), 1) for m in range(4)]
                tor(b, n, F, 0.4, q, (q[0], g[0][1])); tor(b, n, F, 0.4, g[0], g[3])
    for x, k, d in (("X1101", 1, 2.9), ("X1102", 2, 0.3)):       # PE zacisku do pasa masy pomiarowej, z dala od N
        z = pad(x, k)
        for ly in (F, B):
            if d > 1: tor(b, GM, ly, 1.9, z, (z[0] + d, z[1]))
            else: tor(b, GM, ly, 1.2, z, (z[0] + d, z[1] + 2.0), (z[0] + d, 41.5))
    for k, x, a in (("K1001", "X1201", 8), ("K1002", "X1202", 1)):      # styk przekaźnika -> zaciski, obie warstwy zewnętrzne
        p, q, za, zb = pad(k, 13), pad(k, 14), pad(x, a), pad(x, a + 1); o = q[0] - 5.0
        for ly in (F, B):
            tor(b, P.of(k, 13), ly, 1.6, p, (o, p[1] + (p[0] - o)), (o, za[1] - 7.6), (za[0], za[1] - 7.6 + za[0] - o), za); tor(b, P.of(k, 14), ly, 1.6, q, (zb[0], q[1] + zb[0] - q[0]), zb)
    sw = P.of("U201", 8); a, c, d = pad("U201", 8), pad("L201", 1), pad("D203", 1)       # węzeł SW po górze, z dala od FB i COMP
    tor(b, sw, F, 0.8, a, (143.4, a[1]), (144.5, c[1]), c); tor(b, sw, F, 1.2, d, (143.6, d[1]), (144.5, d[1] - 0.9), (144.5, c[1]))
    for k in (1, 2, 3):                                # zacisk przekładnika -> opornik
        for w in (1, 2, 3):
            q = 600 + 100 * k + 10 * w; x = "X%d" % (1200 + k); t = 2 * w - 1 + 3 * (k == 2)
            tor(b, P.of("R%d" % q, 1), F, 1.2, pad("R%d" % q, 1), pad(x, t)); tor(b, P.of("R%d" % (q + 1), 2), F, 1.2, pad("R%d" % (q + 1), 2), pad(x, t + 1))


def dociagnij(b):                                      # dociągnięcie do pełnej bariery 5,5 mm (po trasowaniu)
    if "SKLADANIE" in os.environ:
        for r, dx in ():
            f = b.FindFootprintByReference(r)
            if not f.IsLocked(): f.Move(pcbnew.VECTOR2I(MM(dx), 0)); f.SetLocked(True)


def main():
    b = pcbnew.LoadBoard(PCB)
    dociagnij(b)
    for x in list(b.GetTracks()) + list(b.Zones()):
        b.Delete(x)
    b.SetCopperLayerCount(NW); reczne(b)
    b.Save(PCB) if "GR" not in os.environ or "logika" in os.environ["GR"] else None
    st = lambda z: sorted(n for n in P.nets if P.zone(n) == z and len(P.nets[n]) > 1)
    Lp, Mp = pl.L_TR, pl.M_TR
    gr = [("magistrala", st("R"), [pl.R_OB], {}), ("moc", [n for n in st("L") if K(n) in MOCNE], Lp, {}), ("logika", [n for n in st("L") if K(n) not in MOCNE], Lp, {G: Lp, V3L: Lp}), ("pomiar", st("M"), Mp, {GM: Mp, V5M: Mp})]
    if "GR" in os.environ:                             # grupy po dwóch stronach bariery można liczyć równolegle
        gr = [g for g in gr if g[0] in os.environ["GR"].split(",")]
    if os.environ.get("GR") == "pomiar":               # część pomiarowa zna już gotowe trasy logiki: bariera liczona ścieżka do ścieżki
        import skladaj as sk
        sk.tory(b, json.load(open(os.environ.get("LOGIKA", "epm01_revD_logika.json"))))
    w, zle = trasuj(b, W, H, LY, gr, szer, odst, iters=int(os.environ.get("IT", "45")))
    json.dump(w, open(os.environ.get("OUT") or "epm01_revD_%s.json" % os.environ.get("GR", "wszystko").split(",")[-1], "w"))
    print("odcinków:", len(w), "kłopoty:", len(zle), zle)


if __name__ == "__main__":
    main()
