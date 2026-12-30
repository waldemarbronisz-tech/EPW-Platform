"""Rozmieszczenie EPM01: napięcia i 24 V u góry, prądy u dołu, bariera izolacji y = 52,4-59,6 (prawa część) i x = 96-100."""
import sys
from plac import Uklad
from siec import Plyta

W, H = 156.2, 86.9
POLA = [5.0, 57.8, 110.6]
OTW = [(5.0, 15.0), (151.2, 15.0), (5.0, 71.9), (151.2, 71.9)]
YB = 56.0                                              # środek bariery poziomej
R_OB = [(138.6, 0.0), (156.2, 0.0), (156.2, 26.0), (138.6, 26.0)]
L_OB = [[(99.8, 0.0), (136.1, 0.0), (136.1, 28.5), (156.2, 28.5), (156.2, YB - 3.3), (99.8, YB - 3.3)]]
M_OB = [[(0.0, 37.6), (43.0, 37.6), (43.0, 0.0), (60.4, 0.0), (60.4, 37.6), (96.0, 37.6), (96.0, YB + 3.3), (156.2, YB + 3.3), (156.2, H), (0.0, H)]]
ODST = {("M", "L"): 5.5, ("M", "R"): 5.5, ("L", "R"): 2.5, ("HV", "M"): 5.5, ("N", "M"): 1.5, ("HV2", "M"): 1.5, ("HV", "L"): 5.5, ("HV2", "L"): 5.5, ("N", "L"): 5.5, ("HV", "R"): 5.5}
P = Plyta("EPM01")


def stale():
    f = {}
    for x, k in (("X1001", 0), ("X1002", 1), ("X201", 2)):
        f[x] = (POLA[k] + 40.64, 5.65, 180, 0)
    for x, k in (("X701", 0), ("X801", 1), ("X901", 2)):
        f[x] = (POLA[k], H - 5.65, 0, 0)
    U = Uklad(P, W, H, {}, {}, [])
    for x in ("X1001", "X1002"):
        U.poloz(x, *f[x])
    for i in range(8):                                 # łańcuch 6 x 820k prosto w dół od zacisku, na końcu 10k i 330p
        r1 = "R%d" % (1001 + 10 * i); n = P.of(r1, 1); x = "X1001" if i < 4 else "X1002"
        px = [U.pp[x][p][0][0] for p in map(str, range(1, 10)) if P.of(x, p) == n][0]
        for j in range(6):
            f["R%d" % (1001 + 10 * i + j)] = (px, 14.8 + 4.57 * j, 270, 0)
        d = 1 if P.of("R%d" % (1007 + 10 * i), 1).endswith("GND_M") else 0
        f["R%d" % (1007 + 10 * i)] = (px, 42.4, 270, 0)
        f["C%d" % (1001 + i)] = (px + (1.75 if i != 6 else -1.75), 42.4, 270, 0)
    for p in (1, 2, 3):
        n0 = 600 + 100 * p
        for k in range(1, 5):
            px = POLA[p - 1] + 5.08 * (2, 3, 5, 6)[k - 1]; q = n0 + 10 * k
            f["R%d" % q] = (px, 70.0, 90, 0)              # bocznik: S1 od strony zacisku
            f["D%d" % q] = (px, 70.6, 90, 1); f.update({"D%d" % (q + 2): (px, 62.9, 270, 1)} if p < 3 else {})
    f.update({"U601": (107.2, YB, 270, 0), "U602": (118.6, YB, 90, 0), "T501": (133.3, YB, 270, 0), "U604": (107.2, YB, 90, 1), "U603": (118.6, YB, 270, 1), "C507": (142.6, YB - 5.0, 270, 0),
              "J301": (114.4, 45.0, 0, 0), "J302": (114.4, 38.2, 0, 0), "U401": (150.2, 27.25 + 2.0, 90, 0), "PS401": (139.4, 35.0, 180, 0),
              "U1101": (51.8, 45.0, 270, 0), "U1102": (51.8, 58.8, 270, 0), "J401": (146.6, 14.3, 0, 0), "U1103": (86.0, 52.3, 270, 0)})
    return f


STRONA = {**{"D9%d2" % k: (1,) for k in (1, 2, 3, 4)}, **{r: (0,) for r in ("C201", "C1401", "L201", "J401", "U1401", "U201", "D203", "TP201", "TP202", "TP203", "TP204", "TP501", "TP502", "TP503", "TP504", "D204")}}
SZYNY = {n: 0.12 for n in P.nets if n.split("/")[-1] in ("GND", "+3V3", "GND_M", "+3V3_M", "+5V_M", "-5V_M")}
for n in P.nets:                                        # pętle przetwornic krótko, wejścia wzmacniaczy krótko
    k = n.split("/")[-1]
    if k in ("TW1", "TW2", "TD1", "TD2", "SW", "BOOT"):
        SZYNY[n] = 8.0
    elif k in ("VP", "VN", "FB_5V", "COMP", "CC", "RT"):
        SZYNY[n] = 3.0
    elif k[:2] in ("PL", "MI") or k in ("FBN", "V_F", "TRIP_IN", "TRIP_V", "W1", "W2", "W3", "V_IN"):
        SZYNY[n] = 2.0
KOTW = {}
for i in (1, 2, 3):                                     # kondensatory przetworników przy ich nóżkach
    u, q = "U110%d" % i, 1100 + 10 * i
    for c, n in ((0, 1), (1, 37), (2, 38), (3, 48), (4, 37), (5, 23), (6, 36), (7, 39), (8, 44), (9, 42)):
        KOTW["C%d" % (q + c)] = [(u, str(n))]
for p in (1, 2, 3):
    n0 = 600 + 100 * p
    KOTW.update({"C%d" % (n0 + 1): [("U%d" % (n0 + 1), "4")], "C%d" % (n0 + 2): [("U%d" % (n0 + 1), "11")], "C%d" % (n0 + 3): [("U%d" % (n0 + 2), "16")], "C%d" % (n0 + 4): [("U%d" % (n0 + 2), "7")]})
for i, u in enumerate(("U1301", "U1302", "U1303", "U1304", "U1305", "U1306", "U1307", "U1308", "U1309")):
    KOTW["C%d" % (1320 + i)] = [(u, "14")]
for i in range(5):
    KOTW["C%d" % (1201 + i)] = [("U%d" % (1211 + i), "3"), ("U%d" % (1211 + i), "12")]
KOTW.update({"C1206": [("U1205", "1")], "C1207": [("U1206", "4")], "C1208": [("U1206", "11")], "C1209": [("U1207", "14")], "C601": [("U601", "1")], "C602": [("U601", "16")], "C603": [("U602", "1")], "C604": [("U602", "16")], "C605": [("U603", "1")], "C606": [("U603", "16")],
             "C607": [("U604", "3")], "C608": [("U604", "14")], "C609": [("U605", "8")], "C1505": [("U1501", "16")], "C1506": [("U1502", "24")], "C1507": [("U1503", "8")], "C1508": [("U1504", "8")], "C501": [("T501", "2")], "C502": [("U501", "2")], "C503": [("U501", "2")],
             "C504": [("D501", "1"), ("D502", "1")], "C505": [("D502", "1")], "C508": [("U502", "1")], "C509": [("U502", "5")], "C510": [("U502", "5")], "C506": [("U503", "8")], "C513": [("U503", "1")], "C514": [("U503", "1")], "C515": [("U504", "1")], "C516": [("U504", "5")], "C517": [("U505", "3")],
             "C202": [("U201", "2")], "C203": [("U201", "2")], "C209": [("U202", "1")], "C210": [("U202", "5")], "C211": [("U202", "5")], "C205": [("L201", "2")], "C206": [("L201", "2")], "C1402": [("U1401", "20")], "C1403": [("U1401", "20")], "C301": [("J302", "1"), ("J302", "2")]})

DOD = {"U1101": 1.0, "U1102": 1.0, "U1103": 1.0}
DOD.update({r: 0.35 for r in P.comps if r[0] == "U" and r not in DOD and P.zone(P.of(r, 8) or "") == "M"})
ZAKAZ = [(47.2, 0, 56.0, 15.2, 0), (100.2, 0, 109.0, 15.2, 0), (47.2, 71.7, 56.0, H, 0), (100.2, 71.7, 109.0, H, 0),      # ścianki między polami zacisków
         (0, 0, W, 8.4, 1), (0, H - 8.4, W, H, 1), (0, 0, W, 12.0, 0), (0, H - 12.0, W, H, 0)]
ZAKAZ += [(a + 5.08 * 2 - 2.4, 66.6, a + 5.08 * 6 + 2.6, H - 4, s) for a in POLA for s in (0, 1)]   # tory prądowe: zacisk - bocznik - COM
if __name__ == "__main__":
    f = stale()
    U = Uklad(P, W, H, dict(L=L_OB, M=M_OB, R=[R_OB]), ODST, OTW, waga=SZYNY, kotw=KOTW, strona=STRONA, dod=DOD, luz=0.35, zakaz=ZAKAZ)
    U.rob(f, przebiegi=int(sys.argv[1]) if len(sys.argv) > 1 else 5)
    print("bez miejsca:", U.bad)
    zle = 0                                            # kontrola elementów o zadanych pozycjach
    boxy = {}
    for r, (x, y, a, d) in U.pos.items():
        b, pl = U.ksz(r, a, d); boxy[r] = (x + b[0], y + b[1], x + b[2], y + b[3], d)
    for i, r in enumerate(boxy):
        for q in list(boxy)[:i]:
            p, k = boxy[r], boxy[q]
            if p[4] == k[4] and min(p[2], k[2]) - max(p[0], k[0]) > 0.02 and min(p[3], k[3]) - max(p[1], k[1]) > 0.02:
                print("NAKŁADA SIĘ", r, q); zle += 1
    U.zapisz(4, OTW, "MountingHole_3.2mm_M3", (0.05, 0.05, W - 0.05, H - 0.05))
    print("strony: góra %d, dół %d; długość %.0f mm; błędów %d" % (sum(q[3] == 0 for q in U.pos.values()), sum(q[3] for q in U.pos.values()), U.dlug(), zle + len(U.bad)))
