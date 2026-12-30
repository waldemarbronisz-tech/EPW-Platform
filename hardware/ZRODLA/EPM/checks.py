"""Kontrola odbiorcza EPM01 i FRONT05 z netlisty KiCada. Oczekiwania wpisane niezależnie od generatora (nóżki z kart).
Kod wyjścia != 0 przy błędach. Argument: katalog z projektami (domyślnie praca)."""
import itertools, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/work/revq"
bl, ile = [], 0


def ok(war, opis):
    global ile
    ile += 1
    if not war:
        bl.append(opis)


class N:
    def __init__(self, prj):
        out = "/tmp/%s_chk.net" % prj if len(sys.argv) > 1 else "%s/%s.net" % (W, prj)
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--output", out, "%s/%s/%s.kicad_sch" % (W, prj, prj)], capture_output=True, check=True)
        t = open(out, encoding="utf-8").read(); self.p, self.v, self.nets, self.fp = {}, {}, {}, {}
        for b in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
            r = re.search(r'\(ref "([^"]+)"', b)[1]; self.v[r] = re.search(r'\(value "([^"]*)"', b)[1]; self.fp[r] = re.search(r'\(footprint "([^"]*)"', b)[1]
        for b in re.split(r"\n    \(net \(code ", t[t.index("(nets"):])[1:]:
            nm = re.search(r'\(name "([^"]*)"', b)[1]; nd = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)(?: \(pinfunction "([^"]*)"\))? \(pintype "([^"]+)"', b)
            kr = nm.split("/")[-1]; self.nets[nm] = nd
            for r, p, _, _ in nd:
                self.p[(r, p)] = nm

    def g(self, r, p):
        return self.p.get((r, str(p)), "BRAK")

    def razem(self, *k):
        """wszystkie podane końcówki w jednej, prawdziwej sieci"""
        s = {self.g(r, p) for r, p in k}
        return len(s) == 1 and "BRAK" not in s and "unconnected" not in next(iter(s))

    def druga(self, siec, pre, wart=None):
        """druga końcówka elementów dwukońcówkowych na sieci: {ref: sieć}"""
        o = {}
        for r, p, _, _ in self.nets[siec]:
            if re.match(pre + r"\d", r) and (wart is None or self.v[r] == wart) and (r, "3") not in self.p:
                o[r] = self.g(r, "2" if p == "1" else "1")
        return o


E, F = N("EPM01"), N("FRONT05")
GM, G = E.g("U501", 2), E.g("U202", 2)
P3, L3, L5, V24, V5M = E.g("U501", 5), E.g("U202", 5), E.g("U202", 1), E.g("U201", 2), E.g("U501", 1)
ok(len({GM, G, P3, L3, L5, V24, V5M}) == 7, "szyny EPM01 zwarte lub zlane")
# ---- pojedyncze końcówki i konflikty wyjść
for k in (E, F):
    for nm, nd in k.nets.items():
        if len(nd) == 1 and "no_connect" not in nd[0][3]:
            ok(False, "wisząca końcówka %s.%s (%s)" % (nd[0][0], nd[0][1], nm))
        ok(sum(q[3] in ("output", "power_out") for q in nd) <= 1, "dwa wyjścia na sieci %s: %s" % (nm, [q[:2] for q in nd if q[3] in ("output", "power_out")]))
# ---- ADE9000: nóżki z tabeli 5 karty
ADE = {k: "U%d01" % (6 + k) for k in (1, 2, 3)}
CTX = {k: "X%d" % (1200 + k) for k in (1, 2, 3)}
for k, u in ADE.items():
    ok(E.v[u] == "ADE9000", u)
    ok([E.g(u, q) for q in (1, 27)] == [P3, P3] and all(E.g(u, q) == GM for q in (2, 4, 5, 15, 17, 18, 26, 28, 41)), u + " zasilanie, PM, masy")
    for q in (3, 25, 16):
        w = sorted(E.v[r] for r, s in E.druga(E.g(u, q), "C").items() if s == GM); ok(w == ["100nF", "4,7uF"] and len(E.nets[E.g(u, q)]) == 3, "%s.%d odsprzęganie %s" % (u, q, w))
    ok(E.razem((u, 6), ("U502", 2), ("U603", 10)), u + " RESET"); ok(E.razem((u, 37), ("R601", 2), ("U602", 2)) and E.razem(("R601", 1), ("U601", 15)), u + " SCLK"); ok(E.razem((u, 39), ("U601", 14)), u + " MOSI")
    ok(E.razem((u, 38), ("U602", 3 if k < 3 else 4)), u + " MISO"); ok(E.razem((u, 40), ("U601", 14 - k)), u + " SS"); ok(E.razem((u, 32), ("U602", 4 + k)), u + " IRQ1")
    ok(len({E.g(u, q) for q in (31,)} - {E.g("U603", 11)}) == 1, u + " IRQ0 przez diodę"); d = E.druga(E.g(u, 31), "D"); ok(len(d) == 1 and E.g(next(iter(d)), 1) == E.g(u, 31) and E.g(next(iter(d)), 2) == E.g("U603", 11) and "BAT54" in E.v[next(iter(d))], u + " dioda IRQ0: katoda do miernika")
    r = [x for x, s in E.druga(E.g(u, 29), "R").items() if s == E.g("U1251", (3, 6, 8)[k - 1])]; ok(len(r) == 1 and E.v[r[0]] == "33R", u + " zegar")
    ok(P3 in E.druga(E.g(u, 32), "R", "10k").values(), u + " podciągnięcie IRQ1")
    # prądy
    for f in (1, 2, 3):
        x, a = CTX[k], 2 * f - 1 + 3 * (k == 2); wp, wn = E.g(x, a), E.g(x, a + 1)
        for w, pin in ((wp, 5 + 2 * f), (wn, 6 + 2 * f)):
            ok([s for r, s in E.druga(w, "R").items() if E.v[r] == "5R1"] == [GM], "obciążenie przekładnika %d.%d" % (k, f))
            s1 = [s for r, s in E.druga(w, "R").items() if E.v[r] == "100R"]; ok(len(s1) == 1, "100R"); s1 = s1[0]
            s2 = [s for r, s in E.druga(s1, "R").items() if E.v[r] == "1k 0,1%"]; ok(s2 == [E.g(u, pin)], "filtr %s.%d" % (u, pin))
            ok(list(E.druga(E.g(u, pin), "C").values()) == [GM] and GM in E.druga(s1, "C").values(), "C filtru %s.%d" % (u, pin))
            dd = [r for r, q, _, _ in E.nets[s1] if r[0] == "D"]; ok(len(dd) == 1 and [E.g(dd[0], q) for q in (1, 2, 3)] == [GM, GM, s1], "BAV99 %s.%d" % (u, pin))
        ok([s for r, s in E.druga(wp, "D").items() if E.v[r] == "SMF5.0CA"] == [wn], "transil przekładnika %d.%d" % (k, f))
ok(all(E.g(CTX[3], q) == GM for q in (7, 8, 9)), "ekrany"); ok("unconnected" in E.g(CTX[1], 7) and "unconnected" in E.g(CTX[2], 3), "wolny zacisk przy styku")
# styki K1, K2: styk tylko na zaciskach, cewka z +5V_M przez tranzystor, dioda, ściągnięcie
STYK = {1: (CTX[1], 8, 9), 2: (CTX[2], 1, 2)}
for i in (1, 2):
    k, q, d, (x, a, b) = "K100%d" % i, "Q100%d" % i, "D100%d" % i, STYK[i]
    ok(E.v[k] == "G5NB-1A4-E DC5" and E.razem((k, 13), (x, a)) and E.razem((k, 14), (x, b)) and all(len(E.nets[E.g(x, w)]) == 2 for w in (a, b)), "styk K%d" % i)
    ok(E.g(k, "A1") == V5M and E.razem((k, "A2"), (q, 3), (d, 2)) and E.g(d, 1) == V5M and E.g(q, 2) == GM and "BSS138" in E.v[q], "cewka K%d" % i)
    ok(E.razem((q, 1), ("U603", 16 - i)) and GM in E.druga(E.g(q, 1), "R", "10k").values(), "sterowanie K%d" % i)
# napięcia: L z przodu, N rozgałęzione na trzy
for z, mier in ((1, (1,)), (2, (2, 3))):
    x = "X%d" % (1100 + z); PH = ((8, 6, 4), (9, 7, 5))[z - 1]; NN = (2, 3)[z - 1]
    ok(E.g(x, (1, 2)[z - 1]) == GM, "PE %d" % z); ok(all("unconnected" in E.g(x, w) for w in ((3, 5, 7, 9), (1, 4, 6, 8))[z - 1]), "wolne zaciski %d" % z)
    def droga(n, ile_, war):
        byl = set()
        for _ in range(ile_):
            d = {r: s for r, s in E.druga(n, "R").items() if r not in byl and E.v[r] == war}
            if len(d) != 1:
                return None
            r, n = next(iter(d.items())); byl.add(r)
        return n
    def dol_(n, op):
        ok([s for r, s in E.druga(n, "R").items() if E.v[r] == "1k 0,1%"] == [GM] and [(E.v[r], s) for r, s in E.druga(n, "C").items()] == [("22nF C0G", GM)], "dół dzielnika " + op)
        dd = [r for r, q, _, _ in E.nets[n] if r[0] == "D"]; ok(len(dd) == 1 and [E.g(dd[0], q) for q in (1, 2)] == [GM, GM], "BAV99 " + op)
    wn = droga(E.g(x, NN), 5, "205k"); gal = sorted(E.druga(wn, "R", "820k").values()); ok(len(gal) == 4, "gałęzie N %d" % z)
    for f in range(3):
        n = droga(E.g(x, PH[f]), 6, "820k"); ok(n is not None, "dzielnik"); dol_(n, "U%dL%d" % (z, f + 1)); ng = E.g(ADE[mier[0]], (19, 21, 23)[f]); ok(ng in gal, "N fazy %d" % f); dol_(ng, "U%dN%d" % (z, f + 1))
        ok(all(E.g(ADE[q], (20, 22, 24)[f]) == n and E.g(ADE[q], (19, 21, 23)[f]) == ng for q in mier), "napięcie U%dL%d" % (z, f + 1))
    ok(len({E.g(ADE[mier[0]], q) for q in (19, 21, 23)}) == 3, "osobne gałęzie N")
ok(all(len({E.g(u, w) for w in (13, 19, 21, 23)}) == 4 and [s for r, s in E.druga(E.g(u, 13), "R").items() if E.v[r] == "1k 0,1%"] == [GM] and [s for r, s in E.druga(E.g(u, 13), "R").items() if E.v[r] == "820k"] == [s for r, s in E.druga(E.g(u, 19), "R").items() if E.v[r] == "820k"] for u in ("U701", "U801")) and E.g("U901", 13) == GM and all(E.g(u, 14) == GM for u in ADE.values()), "kanał N-PE")
ok([E.g("Y1251", q) for q in (1, 2, 4)] == [P3, GM, P3], "generator"); ok(E.razem(("Y1251", 3), *[("U1251", w) for w in (1, 4, 9)]) and all(E.g("U1251", w) == P3 for w in (2, 5, 10)) and E.g("U1251", 14) == P3 and E.g("U1251", 7) == GM, "bufor zegara"); ok(P3 in E.druga(E.g("U603", 11), "R", "10k").values(), "IRQ0 podciągnięcie")
# ---- izolatory i zasilanie pomiaru
for u, a, b in (("U601", (L3, G), (P3, GM)), ("U602", (P3, GM), (L3, G)), ("U603", (L3, G), (P3, GM))):
    ok((E.g(u, 1), E.g(u, 8), E.g(u, 16), E.g(u, 9)) == a + b and E.v[u] == ("ISO7762F" if u == "U603" else "ISO7760"), "strony izolatora " + u)
ok([E.g("PS501", q) for q in (1, 2, 5, 7)] == [L5, G, GM, V5M] and E.g("U501", 3) == V5M, "PS501"); ok([E.g("U502", q) for q in (1, 3)] == [GM, P3] and E.v["U502"] == "MAX809S", "nadzór")
ok(E.razem(("U603", 7), ("U1502", 3)) and E.razem(("U603", 6), ("J301", 13), ("R304", 2)) | E.razem(("U603", 6), ("R304", 1)) and E.g("U603", 4) == G == E.g("U603", 5) and L3 in E.druga(E.g("U1502", 3), "R", "10k").values(), "zerowanie zezwoleń")
ok([E.g("U1502", q) for q in (2, 12, 21, 24)] == [G, G, G, L3] and E.razem(("U1502", 22), ("U1501", 14), ("U1503", 6), ("J302", 6)) and E.razem(("U1502", 23), ("U1501", 15), ("U1503", 5), ("J302", 7)), "I2C")
sas = {}
for nm, nd in E.nets.items():
    for r, _, _, _ in nd:
        sas.setdefault(r, set()).add(nm)
BAR = {"U601", "U602", "U603", "PS501", "C507"}


def obszar(start):
    s, st = set(), [start]
    while st:
        n = st.pop()
        if n in s or "unconnected" in n:
            continue
        s.add(n)
        for r, _, _, _ in E.nets[n]:
            if r not in BAR | {"PS401", "U401"} and r[0] != "X":
                st += list(sas[r] - s)
    return s


OM, OL, OR = obszar(GM), obszar(G), obszar(E.g("U401", 9))
ok(not OM & OL and not OM & OR and not OL & OR and len(OM) > 100, "bariera izolacji przerwana: %s" % sorted((OM & OL) | (OM & OR) | (OL & OR))[:6])
# ---- logika: przeliczenie bramek z netlisty
BR = [(u, a, y) for u in ("U1302", "U1303", "U1304", "U1307", "U1308", "U1310", "U1311") for a, y in (((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11))]
ok(all(E.v[u] == "74HC03" for u in ("U1302", "U1303", "U1304")), "otwarty dren")
BR += [(u, (a,), y) for u in ("U1301", "U1309") for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))]
IOP = tuple(range(4, 12)) + tuple(range(13, 17)); EN = {(j, k): IOP[4 * (j - 1) + k - 1] for j in (1, 2, 3) for k in (1, 2, 3)}; ENK = {1: E.g("U1502", 7), 2: E.g("U1502", 11)}
TO_ = {1: ("U1301", 11), 2: ("U1301", 13), 3: ("U1309", 9)}; TT_ = {1: ("U1309", 1), 2: ("U1309", 3), 3: ("U1309", 5)}
OCN = {1: ("U602", 12), 2: ("U602", 11), 3: ("U602", 10)}
OFK = {1: E.g("U1301", 1), 2: E.g("U1301", 3), 3: E.g("U1301", 5)}; FGND = F.g("U201", 2)
trip = {j: E.g("J302", 8 + j) for j in (1, 2, 3)}; trip.update({4: E.g("J301", 5), 5: E.g("J301", 17)}); TT_.update({4: ("U1301", 9), 5: ("U1309", 13)}); zle = n = 0
WY = [E.g("U1401", 3), E.g("U1401", 4), E.g("U1401", 5), E.g("U603", 2), E.g("U603", 3)]
def licz(v):
    od = {}
    for _ in range(14):
        for u, a, y in BR:
            x = [v.get(E.g(u, q)) for q in a]
            if None not in x and "unconnected" not in E.g(u, y):
                if E.v[u] == "74HC03":
                    od.setdefault(E.g(u, y), {})[(u, y)] = 1 - int(all(x)); v[E.g(u, y)] = min(od[E.g(u, y)].values())
                else:
                    v[E.g(u, y)] = 1 - int(all(x))
    return [v.get(q) for q in WY]
import random
random.seed(1)
def stan(oc, en, enk, tr, to, tt):
    v = {L3: 1, G: 0}
    for k in (1, 2, 3):
        v[OFK[k]] = 1 - oc[k - 1]; v[E.g(*TO_[k])] = to[k - 1]
        for j in (1, 2, 3): v[E.g("U1502", EN[(j, k)])] = en[j - 1][k - 1]
    for k in (1, 2): v[ENK[k]] = enk[k - 1]
    for k in range(1, 6): v[trip[k]] = tr[k - 1]; v[E.g(*TT_[k])] = tt[k - 1]
    pr = [int(any(a and b for a, b in zip(oc, en[j])) and not to[j]) for j in range(3)]; pg = [int(tr[k] and not tt[k]) for k in range(5)]
    return licz(v) == [pr[j] | pg[j] for j in range(3)] + [pr[k] & enk[k] | pg[3 + k] for k in (0, 1)]
B3 = list(itertools.product((0, 1), repeat=3)); B2 = list(itertools.product((0, 1), repeat=2)); Z3, Z5 = (0, 0, 0), (0,) * 5
for j in range(3):                                      # komplet stanów jednego wyjścia, pozostałe w spoczynku
    for oc in B3:
        for e in B3:
            for t, o, c in B3:
                for ek in B2:
                    f3 = lambda q: tuple(q if i == j else 0 for i in range(3)); f5 = lambda q: tuple(q if i == j else 0 for i in range(5)); n += 1
                    zle += not stan(oc, [e if i == j else Z3 for i in range(3)], ek, f5(t), f3(o), f5(c))
for k in (3, 4):
    for t, c, _ in B3:
        for oc in B3:
            n += 1; zle += not stan(oc, [Z3] * 3, (1, 1), tuple(t if i == k else 0 for i in range(5)), Z3, tuple(c if i == k else 0 for i in range(5)))
for _ in range(6000):                                   # wszystko naraz, losowo
    r = lambda m: tuple(random.randint(0, 1) for _ in range(m)); n += 1; zle += not stan(r(3), [r(3) for _ in range(3)], r(2), r(5), r(3), r(5))
ok(zle == 0 and n > 11000, "logika wyłączania: %d złych stanów z %d" % (zle, n)); print("logika: %d stanów, złych %d" % (n, zle))
for k in (4, 5):
    q = E.druga(E.g(*TT_[k]), "R"); ok(len(q) == 1 and E.v[next(iter(q))] == "1k", "1k przed czasówką %d" % k); sc = next(iter(q.values())); r = [x for x, s in E.druga(sc, "R").items() if s == trip[k]]
    ok(len(r) == 1 and E.v[r[0]] == "150k" and [E.v[q] for q, s in E.druga(sc, "C").items() if s == G] == ["4,7uF"], "czasówka %d" % k)
    ok(G in E.druga(trip[k], "R", "10k").values() and G in E.druga(WY[k - 1], "R", "10k").values(), "TRIP%d, IN%d bez ściągnięcia" % (k, k))
    ok(F.razem((("U502", 11), ("U503", 4))[k - 4], ("J201", 21 - (5, 17)[k - 4])) and F.razem((("U502", 13), ("U503", 2))[k - 4], ("Q501", 3)), "bramka watchdoga TRIP%d" % k)
for x in ("PO1", "PO2", "FO3"):
    q = [m for m in E.nets if m.split("/")[-1] == x]; ok(len(q) == 1 and L3 in E.druga(q[0], "R", "10k").values(), "podciągnięcie " + x)
ok([F.g("U503", q) for q in (3, 5)] == [FGND, F.g("L201", 2)], "zasilanie U503")
WEZ = {}
for k in (1, 2, 3):
    q = [s for r, s in E.druga(E.g(*OCN[k]), "R").items() if E.v[r] == "47k"]; ok(len(q) == 1 and q[0] == OFK[k] and L3 in E.druga(q[0], "C").values(), "filtr OC%d" % k)
    q = [s for r, s in E.druga(E.g(*OCN[k]), "R").items() if E.v[r] == "4k7"]; ok(len(q) == 1 and q[0] in (E.g("J301", 19), E.g("J302", 12), E.g("J302", 14)), "OC%d do taśmy przez 4k7" % k)
ok([E.g("U301", q) for q in (1, 2, 3)] == [L5, G, L5] and E.g("U301", 6) == E.g("J302", 1) and E.druga(E.g("U301", 5), "R", "24k3"), "klucz 5 V")
for i, q in enumerate((("U502", 1), ("U502", 4), ("U502", 9), ("U502", 12), ("U503", 1))):
    ok(FGND in F.druga(F.g(*q), "R", "10k").values(), "MTRIP%d bez ściągnięcia" % (i + 1))
for j in (1, 2, 3):
    fo = {1: ("U1309", 10), 2: ("U1310", 6), 3: ("U1304", 11)}[j]
    ok(L3 in E.druga(E.g("U130%d" % (j + 1), 3), "R", "10k").values() and E.razem(*[("U130%d" % (j + 1), q) for q in (3, 6, 8)]), "podciągnięcie FN%d" % j)
    for we in (TO_[j], TT_[j]):
        q = E.druga(E.g(*we), "R"); ok(len(q) == 1 and E.v[next(iter(q))] == "1k", "1k przed wejściem czasówki"); WEZ[we] = next(iter(q.values()))
    for sc, zr in ((WEZ[TO_[j]], E.g(*fo)), (WEZ[TT_[j]], trip[j])):
        r = [x for x, s in E.druga(sc, "R").items() if s == zr]; ok(len(r) == 1 and E.v[r[0]] == "150k" and [E.v[q] for q, s in E.druga(sc, "C").items() if s == G] == ["4,7uF"], "czasówka %d" % j)
    ok(G in E.druga(trip[j], "R").values(), "TRIP%d bez ściągnięcia do 0" % j); ok(G in E.druga(E.g("U1401", 2 + j), "R").values(), "IN%d bez ściągnięcia" % j)
    ok(F.razem(("U502", {1: 3, 2: 6, 3: 8}[j]), ("J202", 21 - 8 - j)) and F.razem(("U502", {1: 2, 2: 5, 3: 10}[j]), ("Q501", 3)), "bramka watchdoga TRIP%d" % j)
    for k in (1, 2, 3, 4):
        ok(G in [E.g(q, 9 - int(m)) for q, m, _, _ in E.nets[E.g("U1502", EN[(j, k)] if k < 4 else (7, 11, 16)[j - 1])] if q.startswith("RN")], "EN%d%d bez ściągnięcia do 0" % (j, k))
    a, b = {1: (28, 27), 2: (26, 25), 3: (18, 17)}[j]; ok(E.razem(("U1401", a), ("U1401", b), ("X201", 7 - j)), "W%d do zacisku" % j)
    w = E.g("X201", 7 - j); ok([(E.g(d, 1), E.g(d, 2)) for d in E.druga(w, "D")] == [(w, G)], "transil W%d" % j); ok(E.g("U1401", 20) in E.druga(w, "R").values(), "kontrola cewki W%d" % j)
ok(E.g("D1402", 2) == E.g("X201", 7) and E.g("D1402", 1) == E.g("U1401", 20), "D1402"); ok(E.g("D201", 2) == E.g("F201", 2) and E.g("D201", 1) == V24 and E.g("X201", 9) == E.g("F201", 1), "wejście 24 V")
ok(E.g("D205", 1) == E.g("X201", 9) and E.razem(("D205", 2), ("R206", 2)), "obwód ZŁA POLARYZACJA")
ok(abs(.8 * (1 + 54.9 / 10.2) - 5.1) < .05 and E.razem(("U201", 5), ("R207", 2), ("R208", 1)) and E.g("R207", 1) == L5 and E.g("R208", 2) == G, "dzielnik 5 V")
# ---- taśmy
for a, b in (("J301", "J201"), ("J302", "J202")):
    for n in range(1, 21):
        x, y = E.g(a, n).split("/")[-1], F.g(b, 21 - n).split("/")[-1]; x, y = x.replace("_F", "") if x != "F_5V" else "+5V", y.replace("_F", "")
        ok(x == y.replace("RSCLK_T", "RSCLK"), "taśma %s.%d: %s / %s" % (a, n, x, y))
        if x in ("GND", "+5V"):
            q = E.g(a, 21 - n).split("/")[-1]; ok(q.replace("F_5V", "+5V") == x, "taśma nie jest symetryczna na styku %d" % n)
# ---- procesor
alt = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "h723.json"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "h723.json")) else {}
from front05 import PINMAP, RSCLK
nr = {}
for k, (nm, al) in alt.items():
    nr[nm.split("(")[0].replace("_C", "")] = (k, al)
ok(len({v[0] for v in PINMAP.values()} | set(RSCLK)) == len(PINMAP) + 2, "nóżka procesora użyta dwa razy")
for s, (p, _, f) in PINMAP.items():
    k, al = nr[p]; ok(f == "GPIO" or f in al, "%s: %s nie ma funkcji %s" % (s, p, f)); ok(F.g("U301", k).split("/")[-1] == s, "%s nie dochodzi do nóżki %s" % (s, k))
for p, f in RSCLK.items():
    ok(f in nr[p][1], "zegar powrotny %s" % f)
FG, F3, F5 = F.g("U201", 2), F.g("L201", 2), F.g("U201", 4)
ok(len({FG, F3, F5}) == 3 and all(F.g("U301", k) == F3 for k in (11, 27, 50, 75, 100, 6)) and all(F.g("U301", k) == FG for k in (10, 26, 49, 74, 99, 19)), "zasilanie procesora")
ok(all(FG in F.druga(F.g("U301", k), "C").values() for k in (48, 73)) and F.g("U301", 48) != F3, "VCAP"); ok(F.razem(("U301", 21), ("U301", 20), ("L301", 2)), "VDDA")
ok(abs(.6 * (1 + 45.3 / 10) - 3.3) < .05 and F.razem(("U201", 5), ("R211", 2), ("R212", 1)) and F.razem(("U201", 3), ("L201", 1)), "przetwornica 3,3 V")
ok(all(F.razem(("U401", a), ("J401", b)) for a, b in ((21, 1), (20, 2), (23, 3), (22, 6))), "pary Ethernet"); ok(all(F.g("U401", 1) in F.druga(F.g("U401", n), "R", "49R9").values() for n in (20, 21, 22, 23)), "terminatory Ethernet")
ok(F.druga(F.g("U401", 2), "R", "10k") and F.druga(F.g("U401", 24), "R", "12k1") and F.g("U401", 25) == FG, "ustawienia U401")
ok(F.razem(("J501", 5), ("U301", 80)) and F.razem(("J501", 3), ("U301", 83)) and F.razem(("J501", 7), ("U301", 65)) and F.g("J501", 4) == F3 and F.g("J501", 6) == FG, "karta SD")
ok(all(F.razem(("U501", a), ("U301", b)) for a, b in ((1, 41), (6, 36), (5, 58), (2, 59), (3, 1), (7, 60))), "PSRAM")
OUT = (3, 6, 13, 16)
for m in (1, 2):
    for i in range(4):
        d = "D%d" % (600 + 4 * (m - 1) + i + 1)
        ok(all(F.razem(("U60%d" % m, OUT[i] + k), (d, q)) for k, q in enumerate((2, 1, 3))) and F.razem((d, 4), (d, 5), (d, 6), ("Q605", 3)), "dioda " + d)
ok(F.razem(("U601", 12), ("U602", 9)) and F.razem(("U601", 11), ("U602", 10)), "łańcuch diod")
ok(F.g("D616", 2) == FG and F.g("D616", 1) == F.g("J202", 16), "dioda ZŁA POLARYZACJA"); ok((F.g("Q501", 2), F.g("Q501", 1)) == (F3, F.g("R510", 2)) and F.razem(("Q501", 3), ("Q606", 1), ("Q601", 1)), "watchdog")
# ---- RS-485: izolator, nadajnik-odbiornik, terminator, tłumik (nóżki z kart ISO7731, THVD2410, NUP3105)
RG, R3, R5 = E.g("U401", 9), E.g("U401", 16), E.g("PS401", 7); RA, RB = E.g("U403", 6), E.g("U403", 7)
ok(len({RG, R3, R5, RA, RB, G, L3}) == 7 and E.v["U401"] == "ISO7731F" and E.v["U403"] == "THVD2410", "RS-485 szyny")
ok([E.g("U401", q) for q in (1, 2, 7, 8, 10, 15)] == [L3, G, L3, G, R3, RG], "U401 zasilanie i EN"); ok([E.g("U403", q) for q in (5, 8)] == [RG, R3], "U403 zasilanie")
ok(E.razem(("U401", 14), ("U403", 4)) and E.razem(("U401", 13), ("U403", 3), ("U403", 2)) and E.razem(("U401", 12), ("U403", 1)), "U401 - U403")
ok([E.g("U401", q).split("/")[-1] for q in (3, 4, 5)] == ["U_TXD", "U_DE", "U_RXD"], "U401 strona logiki"); ok(R3 in E.druga(E.g("U403", 1), "R", "10k").values(), "podciągnięcie wyjścia odbiornika")
ok(G in E.druga(E.g("U401", 4), "R", "10k").values() and L3 in E.druga(E.g("U401", 3), "R", "10k").values(), "stan spoczynkowy DE, TXD")
ok([E.g("D401", q) for q in (1, 2, 3)] == [RA, RB, RG] and E.v["D401"] == "NUP3105L", "tłumik RS-485"); ok([E.g("X201", q) for q in (3, 2, 1)] == [RA, RB, RG], "zacisk RS-485")
t1 = E.druga(RA, "F"); ok(list(t1) == ["F401"], "bezpiecznik terminatora"); t2 = E.druga(t1.get("F401", RA), "R", "100R 2W"); ok(list(t2) == ["R405"], "terminator"); ok(E.g("J401", 1) == t2.get("R405") and E.g("J401", 2) == RB, "zworka terminatora")
for k, nm in ((E, "EPM01"), (F, "FRONT05")):
    print("%s: %d elementów, %d sieci" % (nm, len(k.v), len([n for n in k.nets if "unconnected" not in n])))
print("sprawdzeń %d, błędów %d" % (ile, len(bl)))
for b in bl[:60]:
    print("  BŁĄD", b)
sys.exit(bool(bl))
