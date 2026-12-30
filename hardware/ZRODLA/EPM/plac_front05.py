"""Rozmieszczenie FRONT05: diody jak na innych frontach EPW, procesor i złącza od spodu, RJ45 od spodu przy dolnej krawędzi (nad zaciskami prądowymi 3)."""
import sys
from plac import Uklad
from siec import Plyta
import plac_epm01 as gl

FX0, FY0, W, H = 0.3, 20.5, 155.6, 46.0
OTW = [(2.45, 3.85), (153.15, 3.85), (2.45, 42.25), (153.15, 42.25)]
P = Plyta("FRONT05"); S = gl.stale()
P.st = {n: "E" if n.endswith("EKRAN_E") else "L" for n in P.nets if "unconnected" not in n}   # ekran RJ45 osobno: 2 mm
ODST = {("E", "L"): 2.0}
X = lambda x: x - FX0


def stale():
    f = {"J201": (S["J301"][0] - FX0, S["J301"][1] - FY0, 0, 1), "J202": (S["J302"][0] - FX0, S["J302"][1] - FY0, 0, 1), "J401": (146.0, 28.8, 0, 1), "U301": (84.0, 23.0, 0, 1), "U401": (141.0, 18.2, 180, 1),
         "J501": (X(110.7), 13.6, 180, 0), "S501": (X(35.5), 36.0, 90, 0), "J301": (X(48.0), 38.0, 90, 0), "U601": (X(45.2), 28.6, 90, 1), "U602": (X(122.0), 38.5, 90, 0)}
    for i, (x, y) in enumerate(((137.0, 14.2), (145.0, 14.2), (137.0, 22.2), (145.0, 22.2))):
        f["D%d" % (601 + i)] = (X(x), y, 0, 0)
    for i in range(4):
        f["D%d" % (605 + i)] = (X(45.2 + 8.2 * (i - 1.5)), 15.0, 0, 0)
    for i, r in enumerate(("D611", "D612", "D613", "D614", "D615")):
        f[r] = (X(72.0), 11.0 + 5.2 * i, 180, 0)
    f["D616"] = (X(15.0), 36.0, 0, 0)
    for i in range(3):
        f["TP20%d" % (i + 1)] = (X(87.5), 10.0 + 4.6 * i, 0, 0)
    return f


KOTW = {"C%d" % (301 + i): [("U301", n)] for i, n in enumerate(("11", "27", "50", "75", "100"))}
KOTW.update({"C306": [("U301", "48")], "C307": [("U301", "73")], "C308": [("U301", "11")], "C309": [("U301", "75")], "C310": [("U301", "6")], "C311": [("U301", "21")], "C312": [("U301", "20"), ("U301", "21")], "C402": [("U401", "9")], "C403": [("U401", "1")], "C404": [("U401", "19")], "C401": [("L401", "2")],
             "C411": [("J401", "4")], "C412": [("J401", "5")], "C501": [("U501", "8")], "C502": [("J501", "4")], "C503": [("J501", "4")], "C506": [("U502", "14")], "C507": [("U503", "5")], "C601": [("U601", "19"), ("U601", "20")], "C602": [("U602", "19"), ("U602", "20")], "C201": [("U201", "4")], "C202": [("U201", "4")], "C203": [("L201", "2")], "C204": [("L201", "2")]})
KOTW.update({"R20%d" % (i + 1): [("U301", [p for r, p in P.nets[n] if r == "U301"][0])] for i, n in enumerate(("SCLK", "SDI", "CS1", "CS2", "CS3")) if n in P.nets})
WAGA = {n: 0.1 for n in P.nets if n in ("GND", "+3V3", "+5V") or n.endswith("+3V3E")}
for n in P.nets:
    k = n.split("/")[-1]
    if k in ("SW3", "OSC_IN", "OSC_OUT", "XI", "XO"):
        WAGA[n] = 6.0
    elif k == "SCLK":
        WAGA[n] = 6.0
    elif k in ("TXP", "TXN", "RXP", "RXN", "FB3", "VDDA", "RBIAS"):
        WAGA[n] = 3.0
NAPISY = [(X(5.8), 9.0, X(25.0), 41.0, 0), (X(28.6), 5.0, X(62.0), 19.0, 0), (X(66.0), 8.0, X(84.0), 36.0, 0), (X(129.5), 2.0, X(151.0), 27.0, 0), (X(103.0), 0.0, X(119.0), 5.0, 0), (131.6, 25.4, 137.5, 36.5, 0), (131.6, 29.4, 137.5, 36.5, 1)]   # dwa ostatnie: przejście par Ethernetu obok ekranu RJ45

if __name__ == "__main__":
    U = Uklad(P, W, H, {}, ODST, OTW, waga=WAGA, kotw=KOTW, dod={"U401": 0.9, "U301": 0.9, "U501": 0.4, "Y401": 0.3, "U602": 0.4}, luz=0.45, zakaz=NAPISY, rh=2.9)
    U.rob(stale(), przebiegi=int(sys.argv[1]) if len(sys.argv) > 1 else 6)
    print("bez miejsca:", U.bad); boxy, zle = {}, 0
    for r, (x, y, a, d) in U.pos.items():
        b, pl = U.ksz(r, a, d); boxy[r] = (x + b[0], y + b[1], x + b[2], y + b[3], d)
    for i, r in enumerate(boxy):
        for q in list(boxy)[:i]:
            p, k = boxy[r], boxy[q]
            if p[4] == k[4] and min(p[2], k[2]) - max(p[0], k[0]) > 0.02 and min(p[3], k[3]) - max(p[1], k[1]) > 0.02:
                print("NAKŁADA SIĘ", r, q); zle += 1
    U.zapisz(4, OTW, "MountingHole_2.7mm_M2.5", (0.4, 0, W - 0.4, H))
    print("strony: góra %d, dół %d; długość %.0f mm; błędów %d" % (sum(q[3] == 0 for q in U.pos.values()), sum(q[3] for q in U.pos.values()), U.dlug(), zle + len(U.bad)))
