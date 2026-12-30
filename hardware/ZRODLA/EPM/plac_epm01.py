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
M_OB = [[(0.0, 37.6), (47.0, 37.6), (47.0, 0.0), (51.3, 0.0), (51.3, 37.6), (92.2, 37.6), (92.2, 0.0), (94.3, 0.0), (94.3, 37.6), (96.0, 37.6), (96.0, YB + 3.3), (156.2, YB + 3.3), (156.2, H), (0.0, H)]]
STYKI = ("K1A", "K1B", "K2A", "K2B")
ODST = {("M", "L"): 5.5, ("M", "R"): 5.5, ("L", "R"): 2.5, ("HV", "M"): 5.5, ("N", "M"): 3.0, ("HV2", "M"): 1.5, ("HV", "L"): 5.5, ("HV2", "L"): 5.5, ("N", "L"): 5.5, ("HV", "R"): 5.5, ("N", "HV"): 5.5, **{(k, q): 5.5 for k in STYKI for q in ("M", "L", "R", "HV", "HV2", "N")}, **{(a, c): 3.0 if a[:2] == c[:2] else 5.5 for i, a in enumerate(STYKI) for c in STYKI[:i]}}
P = Plyta("EPM01")
L_TR = [[(99.9 if x == 99.8 else x, y) for x, y in q] for q in L_OB] 
M_TR = [[(x, 59.4 if y == YB + 3.3 else y) for x, y in q] for q in M_OB]


def stale():
    f = {}
    for x, k in (("X1101", 0), ("X1102", 1), ("X201", 2)):
        f[x] = (POLA[k] + 40.64, 5.65, 180, 0)
    for x, k in (("X1201", 0), ("X1202", 1), ("X1203", 2)):
        f[x] = (POLA[k], H - 5.65, 0, 0)
    U = Uklad(P, W, H, {}, {}, [])
    for x in ("X1101", "X1102"):
        U.poloz(x, *f[x])
    for z in (0, 1):
        for i in range(4):                             # łańcuch dzielnika prosto w dół od zacisku
            r0 = 1100 + 80 * z + 10 * i; n = P.of("R%d" % (r0 + 1), 1); x = ("X1101", "X1102")[z]
            px = [U.pp[x][p][0][0] for p in map(str, range(1, 10)) if P.of(x, p) == n][0]
            if z == 0 and i == 0: px += 3.5            # łańcuch L1 odsunięty od śruby H1
            for j in range(6 if i < 3 else 5):
                f["R%d" % (r0 + 1 + j)] = (px, 14.8 + 4.57 * j, 270, 0)
            if i < 3:
                f["R%d" % (r0 + 9)] = (px, 42.4, 270, 0); f["C%d" % (r0 + 7)] = (px + (1.75 if (z, i) != (1, 2) else -1.75), 42.4, 270, 0)
            else:
                for m in range(4):
                    xx = px + 2.7 * (m - 1.5) - 3.2 * z; q = r0 + 10 * (m + 1)
                    f["R%d" % (r0 + 6 + m)] = (xx, 37.65, 270, 0); f["R%d" % (q + 9)] = (xx, 42.4, 270, 0)
    for k in (1, 2, 3):
        for w in (1, 2, 3):
            q = 600 + 100 * k + 10 * w; a, r = (10.5 + 7.8 * (w - 1), 3.9) if k == 1 else (POLA[k - 1] + 5.08 * (2 * w - 2 + 3 * (k == 2)), 5.08)
            f["R%d" % q] = (a, 71.4, 90, 0); f["R%d" % (q + 1)] = (a + r, 71.4, 270, 0); f["D%d" % q] = (a + r / 2, 71.4, 180, 1)
    f.update({"K1001": (47.9, 51.3, 270, 0), "K1002": (65.0, 51.3, 270, 0)})
    f.update({"U701": (25.0, 55.5, 0, 0), "U801": (84.0, 55.5, 0, 0), "U901": (125.0, 65.0, 0, 1),
              "U601": (110.0, YB, 270, 0), "U602": (120.8, YB, 90, 0), "U603": (131.6, YB, 270, 0), "PS501": (142.5, 49.2, 0, 0), "C507": (152.4, YB - 5.0, 270, 0),
              "J301": (118.4, 45.0, 0, 0), "D401": (143.6, 10.8, 90, 1), "J302": (114.4, 29.4, 0, 0), "U401": (150.2, 30.0, 90, 0), "PS401": (139.4, 35.0, 180, 0),
              "F201": (105.25, 15.95, 180, 0), "D202": (105.25, 19.55, 180, 0), "U1401": (113.2, 20.5, 0, 0), "D1401": (120.8, 17.4, 90, 0), "D1402": (127.8, 17.4, 90, 0), "U201": (138.9, 40.3, 0, 0), "D203": (139.6, 44.8, 180, 0), "C202": (133.3, 40.2, 270, 0), "C204": (139.3, 37.0, 180, 1), "L201": (149.0, 41.6, 270, 0), "J401": (146.6, 14.0, 0, 0), "U403": (149.3, 21.3, 0, 0)})
    return f


STRONA = {r: (0,) for r in ("Q1001", "Q1002", "D1001", "D1002", "D1401", "D1402", "F201", "C201", "C1401", "L201", "J401", "U1401", "U201", "TP201", "TP202", "TP203", "TP204", "TP501", "TP502", "TP701", "TP801", "TP901", "D204")}
WYSOKIE = ("D_SMA", "D_SMB", "D_SMC", "C_1210", "Fuse_1812", "Fuse_Littelfuse", "CP_Elec", "L_", "SOIC-16W", "PinHeader")      # od spodu najwyżej 1,8 mm
STRONA.update({r: (0,) for r, c in P.comps.items() if any(w in c["fp"].split(":")[1] for w in WYSOKIE) and "L_0603" not in c["fp"]})
SZYNY = {n: 0.12 for n in P.nets if n.split("/")[-1] in ("GND", "+3V3", "GND_M", "+3V3_M")}
for n in P.nets:
    k = n.split("/")[-1]
    if k in ("SW", "BOOT"): SZYNY[n] = 8.0
    elif k in ("COMP", "CC", "FB_5V"): SZYNY[n] = 6.0
    elif k in ("RT", "REF", "AVO", "DVO", "CKO"): SZYNY[n] = 3.0
    elif k[:3] in ("IAP", "CKB", "IAN", "IBP", "IBN", "ICP", "ICN") or k in ("V_F", "TRIP_IN", "TRIP_V", "W1", "W2", "W3", "V_IN"): SZYNY[n] = 2.0
KOTW = {"D1001": [("K1001", "A1"), ("K1001", "A2")], "D1002": [("K1002", "A1"), ("K1002", "A2")], "Q1001": [("K1001", "A2")], "Q1002": [("K1002", "A2")], "C1001": [("K1002", "A1")], "C1002": [("K1001", "A1")]}
for i in (7, 8, 9):
    u, q = "U%d01" % i, 100 * i
    for c, n in ((1, 27), (2, 27), (3, 25), (4, 25), (5, 3), (6, 3), (7, 16), (8, 16)):
        KOTW["C%d" % (q + c)] = [(u, str(n))]
    for w in (1, 2, 3):
        for a in (0, 1):
            KOTW["C%d" % (q + 10 * w + 2 + a)] = [(u, str(5 + 2 * w + a))]
for i in (7, 8, 9):                                    # ogranicznik i kondensator tuż przy oporniku 100 R (inaczej długość sieci nie ściąga ich do siebie)
    for w in (1, 2, 3):
        for a in (0, 1):
            q = 100 * i + 10 * w; KOTW["R%d" % (q + 2 + a)] = [("R%d" % (q + a), "12"[a])]; KOTW["D%d" % (q + 1 + a)] = KOTW["C%d" % (q + a)] = [("R%d" % (q + 2 + a), "2")]
    KOTW["D%d" % (100 * i + 1)] = [("U%d01" % i, "31")]
KOTW.update({"C135%d" % k: [("U1301", str((1, 3, 5)[k - 1]))] for k in (1, 2, 3)})
for i, u in enumerate(("U1301", "U1302", "U1303", "U1304", "U1307", "U1308", "U1309", "U1310", "U1311")):
    KOTW["C%d" % (1320 + i)] = [(u, "14")]
KOTW.update({"C401": [("PS401", "1")], "C402": [("PS401", "7")], "C403": [("U402", "1")], "C404": [("U402", "5")], "D1405": [("X201", "4")], "C406": [("U401", "1")], "C405": [("U401", "16")], "C302": [("U301", "1")], "C303": [("U301", "1")], "D1403": [("X201", "6")], "D1404": [("X201", "5")], "U301": [("J302", "1"), ("J302", "2")], "R316": [("U301", "5")], "R601": [("U601", "15")], "C408": [("U403", "8")], "R406": [("U403", "1")], "C601": [("U601", "1")], "C602": [("U601", "16")], "C603": [("U602", "1")], "C604": [("U602", "16")], "C605": [("U603", "1")], "C606": [("U603", "16")],
             "C1251": [("Y1251", "4")], "C1252": [("U1251", "14")], "C508": [("U502", "3")], "C1505": [("U1501", "16")], "C1506": [("U1502", "24")], "C1507": [("U1503", "8")], "C501": [("PS501", "1")], "C502": [("PS501", "7")], "C503": [("U501", "1")], "C504": [("U501", "5")], "C505": [("U501", "5")],
             "C202": [("U201", "2")], "C203": [("U201", "2")], "C209": [("U202", "1")], "C210": [("U202", "5")], "C211": [("U202", "5")], "C204": [("U201", "1"), ("U201", "8")], "R204": [("U201", "6")], "C208": [("U201", "6")], "C207": [("R204", "2")], "R208": [("U201", "5")], "R207": [("U201", "5")], "R203": [("U201", "4")], "C205": [("L201", "2")], "C206": [("L201", "2")], "C1402": [("U1401", "20")], "C1403": [("U1401", "20")], "C301": [("J302", "1"), ("J302", "2")]})
DOD = {**{"U%d" % k: float(__import__("os").environ.get("DODL", "0.2")) for k in (1301, 1302, 1303, 1304, 1307, 1308, 1309, 1310, 1311, 1502, 1501)}, "U701": 0.8, "U801": 0.8, "U901": 0.8}
ZAKAZ = [(31.7, 56.0, 69.4, H, 2), (92.6, 0, 94.8, 42.0, 2), (143.1, 37.4, 145.3, 45.6, 0), (142.3, 40.0, 143.9, 43.0, 1), (47.2, 0, 56.0, 15.2, 0), (100.2, 0, 109.0, 15.2, 0), (47.2, 72.4, 56.0, H, 0), (100.2, 71.7, 109.0, H, 0),      # ścianki między polami zacisków
         (0, 0, W, 8.4, 1), (0, H - 8.4, W, H, 1), (0, 0, W, 12.0, 0), (0, H - 12.0, W, H, 0)]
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
