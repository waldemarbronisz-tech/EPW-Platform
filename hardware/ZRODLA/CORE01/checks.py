"""Kontrola odbiorcza CPU01 + ADA01 oraz zgodności złącza głowa-baza.
Uruchomienie: python3 checks.py (po cpu01.py i ada01.py). Kod wyjścia != 0 przy błędach."""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cpu01 import FREE, PINMAP  # noqa: E402
from ksch import symbol_pins  # noqa: E402
from parts import STACK  # noqa: E402

WORK = "/home/claude/work/revkn"
errors = []


class Net:
    def __init__(self, prj):
        self.prj = prj
        self.dir = os.path.join(WORK, prj)
        out = os.path.join(WORK, prj + ".net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--output", out,
                        os.path.join(self.dir, prj + ".kicad_sch")], capture_output=True, check=True)
        t = open(out, encoding="utf-8").read()
        self.comps, self.nets, self.p2n = {}, {}, {}
        for blk in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
            ref = re.search(r'\(ref "([^"]+)"', blk).group(1)
            fp = re.search(r'\(footprint "([^"]*)"', blk)
            self.comps[ref] = dict(value=re.search(r'\(value "([^"]*)"', blk).group(1), fp=fp.group(1) if fp else "",
                                   dnp='(property (name "dnp"))' in blk, props=dict(re.findall(r'\(property \(name "([^"]+)"\) \(value "([^"]*)"\)', blk)))
        for blk in re.split(r"\n    \(net \(code ", t[t.index("(nets"):])[1:]:
            nm = re.search(r'\(name "([^"]*)"\)', blk).group(1)
            self.nets[nm] = re.findall(
                r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)(?: \(pinfunction "([^"]*)"\))? \(pintype "([^"]+)"\)', blk)
            for r, p, f, ty in self.nets[nm]:
                self.p2n[(r, p)] = nm

    def err(self, m):
        errors.append("%s: %s" % (self.prj, m))

    def of(self, ref, pin):
        return self.p2n.get((ref, str(pin)))

    def same(self, a, b, what):
        na, nb = self.of(*a), self.of(*b)
        if na is None or na != nb:
            self.err("POŁĄCZENIE %s: %s=%s, %s=%s" % (what, a, na, b, nb))

    def on(self, a, net, what):
        if self.of(*a) != net:
            self.err("POŁĄCZENIE %s: %s w sieci %s, oczekiwano %s" % (what, a, self.of(*a), net))

    def two(self, ref, n1, n2):
        got = {self.of(ref, 1), self.of(ref, 2)}
        if got != {n1, n2} or None in got:
            self.err("ELEMENT %s: %s, oczekiwano %s" % (ref, got, {n1, n2}))

    def common(self, nc_ok, flagged, barrier, seeds):
        for nm, nodes in self.nets.items():
            if len(nodes) == 1 and (nodes[0][0], nodes[0][1]) not in nc_ok:
                self.err("PIN NIEPODŁĄCZONY: %s" % (nodes[0],))
            if len(nodes) == 1:
                continue
            tys = [n[3] for n in nodes]
            if sum(x in ("output", "power_out") for x in tys) > 1:
                self.err("KONFLIKT WYJŚĆ %s: %s" % (nm, nodes))
            if all(x == "input" for x in tys):
                self.err("SIEĆ BEZ ŹRÓDŁA %s" % nm)
            if "power_in" in tys and "power_out" not in tys and nm not in flagged:
                self.err("ZASILANIE: %s bez źródła" % nm)
        for r, p in nc_ok:
            if len(self.nets.get(self.of(r, p), [0])) != 1:
                self.err("PIN %s-%s miał być wolny, jest w sieci %s" % (r, p, self.of(r, p)))
        by = {}
        for (r, p), nm in self.p2n.items():
            by.setdefault(r, []).append((p, nm))
        for r, l in by.items():
            if len(l) == 2 and l[0][1] == l[1][1]:
                self.err("ZWARTY ELEMENT %s" % r)
        par = {n: n for n in self.nets}

        def find(a):
            while par[a] != a:
                a = par[a]
            return a
        for r, l in by.items():
            for g in barrier.get(r, [{p for p, _ in l}]):
                ns = [nm for p, nm in l if p in g]
                for a in ns[1:]:
                    par[find(ns[0])] = find(a)
        roots, cnt = {}, {}
        self.zone = lambda n: roots.get(find(n))
        for name, n in seeds.items():
            r = find(n)
            if r in roots:
                self.err("STREFY POŁĄCZONE: %s i %s" % (roots[r], name))
            roots[r] = name
        for n, nodes in self.nets.items():
            if len(nodes) > 1:
                z = roots.get(find(n))
                if z is None:
                    self.err("SIEĆ POZA STREFAMI: %s" % n)
                cnt[z] = cnt.get(z, 0) + 1
        for ref, c in self.comps.items():
            lib, _, fp = c["fp"].partition(":")
            base = os.path.join(self.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
            path = os.path.join(base, lib + ".pretty", fp + ".kicad_mod")
            if not os.path.exists(path):
                self.err("FOOTPRINT: %s -> %s" % (ref, c["fp"]))
                continue
            pads = set(re.findall(r'\(pad "?([^"\s)]+)"? ', open(path, encoding="utf-8").read()))
            miss = {p for (r, p) in self.p2n if r == ref} - pads
            if miss:
                self.err("FOOTPRINT: %s (%s) nie ma padów %s" % (ref, c["fp"], sorted(miss)))
            for k in ("Producent", "Typ"):
                if not c["props"].get(k):
                    self.err("BOM: %s bez pola %s" % (ref, k))
        print("%s: %d elementów, %d sieci, strefy: %s" % (self.prj, len(self.comps), len(self.nets), cnt))


def opto(n4):
    return [{str(i) for i in range(1, 2 * n4 + 1)}, {str(i) for i in range(2 * n4 + 1, 4 * n4 + 1)}]


def rs_barrier(n):
    return {"U%d" % (n + 1): [{str(i) for i in range(1, 9)}, {str(i) for i in range(9, 17)}], "PS%d" % (n + 1): [{"1", "2"}, {"5", "7"}]}


def check_rs(N, n, sh, pre, tx, rx, de, term, fe=None):
    """Kanał RS-485: pin po pinie, wartości i kondensatory."""
    v5, v3, g, a, b = [sh + pre + x for x in ("5V", "3V3", "0V", "A", "B")]
    u, ld, ps = "U%d" % (n + 1), "U%d" % (n + 2), "PS%d" % (n + 1)
    tr = "U%d" % (n + 3); ro, dem, di, ta, tb = [sh + pre + x for x in ("RO", "DE", "DI", "TA", "TB")]
    for p, net in ((1, "+3V3"), (2, "GND"), (3, tx), (4, de), (5, rx), (7, "+3V3"), (8, "GND"), (9, g), (10, v3), (12, ro), (13, dem), (14, di), (15, g), (16, v3)):
        N.on((u, p), net, "ISO7731")
    for p, net in ((1, ro), (2, dem), (3, dem), (4, di), (5, g), (6, a), (7, b), (8, v3)):
        N.on((tr, p), net, "THVD2410")
    for p, net in ((1, "+5V"), (2, "GND"), (5, g), (7, v5)):
        N.on((ps, p), net, "przetwornica izolowana")
    for p, net in ((1, v5), (2, g), (3, v5), (5, v3)):
        N.on((ld, p), net, "stabilizator magistrali")
    R = lambda k: "R%d" % (n + k)
    N.two(R(1), v5, g)
    if fe:
        if R(2) in N.comps:
            N.err("%s: dzielnik na DE (2,24 V < VIH 2,31 V)" % R(2))
    else:
        N.two(R(2), "GND", de)
    N.two(R(3), "+3V3", tx)
    N.two(R(4), "+3V3", rx)
    N.two("F%d" % (n + 1), a, ta)
    N.two(R(5), ta, tb)
    N.on(("J%d" % (n + 1), 1), tb, "terminator")
    N.on(("J%d" % (n + 1), 2), b, "terminator")
    N.two(R(6), v3, ro)
    for p, net in ((1, a), (2, b), (3, g)):
        N.on(("D%d" % (n + 1), p), net, "NUP3105")
    for k, net in enumerate((a, b, g, a, b, g) if term == 6 else (a, b, g, fe)):
        N.on(("X%d" % (n + 1), k + 1), net, "zacisk RS-485")
    vals = {R(1): "270R", R(3): "10k", R(4): "10k", R(5): "100R 2W", "F%d" % (n + 1): "PTC 50mA 60V", u: "ISO7731F", tr: "THVD2410", ld: "AP2112K-3.3", ps: "F0505S-1WR3", "D%d" % (n + 1): "NUP3105L",
            "C%d" % (n + 1): "4,7uF", "C%d" % (n + 2): "10uF", "C%d" % (n + 3): "1uF", "C%d" % (n + 4): "10uF"}
    caps = {"C%d" % (n + k): nn for k, nn in {1: ("+5V", "GND"), 2: (v5, g), 3: (v5, g), 4: (v3, g), 5: (v3, g), 6: ("+3V3", "GND"), 8: (v3, g)}.items()}
    vals.update({R(6): "10k", "C%d" % (n + 8): "100nF", "C%d" % (n + 5): "100nF", "C%d" % (n + 6): "100nF", "J%d" % (n + 1): "TERMINATOR", "X%d" % (n + 1): "RS-485"})
    if not fe:
        vals[R(2)] = "10k"
    if fe:
        N.two(R(8), g, fe)
        caps["C%d" % (n + 7)] = (g, fe)
        vals.update({R(8): "1M", "C%d" % (n + 7): "1nF/2kV"})
    return vals, caps


# ============================== CPU01 ==============================
C = Net("CPU01")
pinno = {p["name"]: n for n, p in symbol_pins("MCU_ST_STM32G4:STM32G431CBTx").items()}
SW = "/Komunikacja RS-485/"
ST = "/Sterownik/"
C.common(nc_ok={("U301", pinno[n]) for n in FREE} | {("U203", "4"), ("U502", "4"), ("U501", "6"), ("U501", "11"), ("U202", "4"), ("J401", "21")},
         flagged={"+24V", "GND", "+5V", ST + "VDDA", "+3V3", SW + "M_0V"},
         barrier=dict(rs_barrier(500), U402=opto(1)),
         seeds={"sterownik": "GND", "RS-485": SW + "M_0V", "wejście EPM": C.of("X402", 1)})
for sig, (pn, shp, fn) in PINMAP.items():
    if len(C.nets.get(C.of("U301", pinno[pn]), [])) < 2 or C.of("U301", pinno[pn]) != sig:
        C.err("MCU %s: oczekiwano %s, jest %s" % (pn, sig, C.of("U301", pinno[pn])))
ex = [int(v[0][2:]) for v in PINMAP.values() if v[2].startswith("EXTI")]
if len(set(ex)) != len(ex):
    C.err("EXTI: kolizja linii %s" % ex)
for n in ("1", "24", "36", "48"):
    C.on(("U301", n), "+3V3", "zasilanie MCU")
for n in ("19", "23", "35", "47"):
    C.on(("U301", n), "GND", "masa MCU")
for n in ("20", "21"):
    C.on(("U301", n), ST + "VDDA", "VDDA/VREF+")
C.two("L301", "+3V3", ST + "VDDA")
C.same(("Y301", 1), ("U301", 5), "OSC_IN")
C.same(("Y301", 3), ("U301", 6), "OSC_OUT")
C.two("C308", ST + "OSC_IN", "GND")
C.two("C309", ST + "OSC_OUT", "GND")
C.two("C310", ST + "NRST", "GND")
C.two("R304", ST + "BOOT0", "GND")
for n, t in ((1, "+3V3"), (5, "GND")):
    C.on(("J301", n), t, "SWD")
C.same(("J301", 2), ("U301", 37), "SWDIO")
C.same(("J301", 3), ("U301", 38), "SWCLK")
C.same(("J301", 4), ("U301", 7), "NRST")
for i in range(8):
    C.on(("S301", i + 1), "ADDR%d" % i if i < 7 else "CFG", "adres")
    C.on(("S301", 16 - i), "GND", "adres")
# zasilanie
for a in (1, 3):
    C.on(("X201", a), "/Zasilanie/V_IN", "+24 V na zacisku")
for a in (2, 4):
    C.on(("X201", a), "GND", "0 V na zacisku")
C.on(("D201", 1), "+24V", "katoda D201")
C.two("F201", "/Zasilanie/V_IN", C.of("D201", 2))
C.two("D202", C.of("D201", 2), "GND")
C.on(("C201", 1), "+24V", "plus C201")
PW = "/Zasilanie/"
for n, net in ((2, "GND"), (3, PW + "FB_5V"), (5, "+24V")):
    C.on(("U202", n), net, "LMR16006")
C.two("C209", C.of("U202", 1), C.of("U202", 6))
C.on(("D204", 1), C.of("U202", 6), "katoda D204")
C.on(("D204", 2), "GND", "anoda D204")
C.two("L201", C.of("U202", 6), "+5V")
C.two("R202", "+5V", PW + "FB_5V")
C.two("R203", PW + "FB_5V", "GND")
for n, net in ((1, "+5V"), (2, "GND"), (3, "+5V"), (5, "+3V3")):
    C.on(("U203", n), net, "U203")
# watchdog
C.two("R411", "WD_KICK", [n for n in (C.of("C405", 1), C.of("C405", 2)) if n != C.of("D405", 2)][0])
C.same(("D405", 2), ("D406", 1), "węzeł pompy")
C.on(("D405", 1), "+3V3", "katoda D405")
C.two("C406", "+3V3", C.of("D406", 2))
C.two("R408", C.of("D406", 2), C.of("Q401", 1))
C.two("R409", "+3V3", C.of("Q401", 1))
C.on(("Q401", 2), "+3V3", "emiter Q401 (BC857: 1 B, 2 E, 3 C)")
C.on(("Q401", 3), "B_OUT_EN", "kolektor Q401")
C.two("R410", "B_OUT_EN", "GND")
# wyzwolenie EPM
C.same(("U402", 1), ("D404", 1), "D404 przeciwsobnie")
C.same(("U402", 2), ("D404", 2), "D404 przeciwsobnie")
C.two("R404", C.of("X402", 1), C.of("U402", 1))
C.same(("X402", 2), ("U402", 2), "minus wejścia EPM")
C.on(("U402", 3), "GND", "emiter U402")
C.on(("U402", 4), "TRIP_IN", "kolektor U402")
C.two("R405", "+3V3", "TRIP_IN")
C.two("R416", C.of("U402", 1), C.of("U402", 2))
C.two("C407", "TRIP_IN", "GND")
# RS-485
RSV, RSC = check_rs(C, 500, SW, "M_", "U_TXD", "U_RXD", "U_DE", 6)
for r, a, b in (("R509", "+3V3", "I2C_SCL"), ("R510", "+3V3", "I2C_SDA"), ("R413", "+3V3", "B_INT_N"),
                ("R414", "+3V3", "B_ID0"), ("R415", "+3V3", "B_ID1")):
    C.two(r, a, b)

# ============================== ADA01 ==============================
A = Net("ADA01")
LG = {"/Wyjścia DO01-DO08 (grupa A)/GNDCC_A", "/Wyjścia DO09-DO16 (grupa B)/GNDCC_B"}
A.common(nc_ok={(u, str(p)) for u in ("U301", "U401") for p in (1, 8, 9, 10, 11, 12, 16, 17, 18, 20)}
         | {("J201", str(n)) for n, v in STACK.items() if v[1] is None},
         flagged={"+3V3", "GND", "+5V", "COM_A", "COM_B", "GND_A", "GND_B"} | LG,
         barrier=dict([(u, [{str(i) for i in range(1, 19)}, {str(i) for i in range(19, 38)}]) for u in ("U301", "U401")]
                      + [("U%d0%d" % (q, i), opto(4)) for i in (1, 2, 3, 4) for q in (5, 6)] + [(r, [{"1"}, {"2"}]) for r in ("R304", "R404", "R303", "R403")]),
         seeds={"sterownik": "GND", "grupa A": "GND_A", "grupa B": "GND_B", "wejścia A": A.of("X601", 1), "wejścia B": A.of("X602", 1)})
for ch in range(1, 17):
    g, U, X = ("A", "U301", "X301") if ch <= 8 else ("B", "U401", "X401")
    k = (ch - 1) % 8
    net = "DO%02d" % ch
    A.on((U, 36 - 2 * k), net, "wyjście")
    A.on((U, 35 - 2 * k), net, "wyjście, drugie wyprowadzenie")
    A.on((X, k + 2), net, "zacisk")
    ds, led, rr, u, n4 = "D%d" % (516 + ch), "D%d" % (500 + ch), "R%d" % (500 + ch), "U%d" % (501 + (ch - 1) // 4), (ch - 1) % 4
    A.on((ds, 2), net, "anoda diody szeregowej")
    A.same((ds, 1), (led, 2), "dioda -> LED")
    A.two(rr, A.of(led, 1), A.of(u, 1 + 2 * n4))
    A.on((u, 2 + 2 * n4), "GND_" + g, "katoda transoptora")
    A.on((u, 15 - 2 * n4), "GND", "emiter transoptora")
    A.same((u, 16 - 2 * n4), ("U505", 3 + ch if ch <= 8 else 4 + ch), "kolektor -> TCA9555")
    pull = [(r, p) for r, p, f, ty in A.nets[A.of(u, 16 - 2 * n4)] if r.startswith("RN")]
    if len(pull) != 1 or A.of(pull[0][0], 9 - int(pull[0][1])) != "+3V3":
        A.err("ODCZYT DO%02d: podciągnięcie %s" % (ch, pull))
DIS = "/Wejścia DI01-DI16/"
for ch in range(1, 17):
    X, g0 = ("X601", DIS + "DI_0V_A") if ch <= 8 else ("X602", DIS + "DI_0V_B")
    u, n4 = "U%d" % (601 + (ch - 1) // 4), (ch - 1) % 4
    ds, led, rr, rp = "D%d" % (616 + ch), "D%d" % (600 + ch), "R%d" % (600 + ch), "R%d" % (616 + ch)
    A.on((X, (ch - 1) % 8 + 2), DIS + "DI%02d" % ch, "zacisk DI")
    A.on((ds, 2), DIS + "DI%02d" % ch, "anoda diody szeregowej DI")
    A.same((ds, 1), (led, 2), "dioda -> LED")
    A.two(rr, A.of(led, 1), A.of(u, 1 + 2 * n4))
    A.two(rp, A.of(u, 1 + 2 * n4), g0)
    A.on((u, 2 + 2 * n4), g0, "katoda transoptora DI")
    A.on((u, 15 - 2 * n4), "GND", "emiter transoptora DI")
    A.same((u, 16 - 2 * n4), ("U605", 3 + ch if ch <= 8 else 4 + ch), "kolektor -> TCA9555 DI")
    pull = [(r, p) for r, p, f, ty in A.nets[A.of(u, 16 - 2 * n4)] if r.startswith("RN")]
    if len(pull) != 1 or A.of(pull[0][0], 9 - int(pull[0][1])) != "+3V3":
        A.err("DI%02d: podciągnięcie %s" % (ch, pull))
for X, g0 in (("X601", "DI_0V_A"), ("X602", "DI_0V_B")):
    for p in (1, 10):
        A.on((X, p), DIS + g0, "0 V wejść")
for n, net in ((1, "INT_DI"), (22, "I2C_SCL"), (23, "I2C_SDA"), (24, "+3V3"), (12, "GND"), (2, "GND"), (3, "GND"), (21, "+3V3")):
    A.on(("U605", n), net, "TCA9555 DI (adres 0x21)")
A.two("R633", "+3V3", "INT_DI")
for g, n in (("A", 300), ("B", 400)):
    U, X = "U%d" % (n + 1), "X%d" % (n + 1)
    for pn, net in ((37, "COM_" + g), (2, "+3V3"), (15, "GND"), (3, "DRV_EN"), (4, "DRV_SS_N"), (5, "DRV_CLK"),
                    (7, "DRV_ALARM_" + g), (14, "DRV_ALARM_" + g)):
        A.on((U, pn), net, U)
    A.on((X, 1), "COM_" + g, "zacisk COM")
    A.on((X, 10), "GND_" + g, "zacisk 0 V")
    A.same((U, 19), ("D%d" % (n + 1), 2), "GNDCC -> anoda")
    A.on(("D%d" % (n + 1), 1), "GND_" + g, "katoda diody masy")
    mid = [x for x in (A.of("R%d" % (n + 4), 1), A.of("R%d" % (n + 4), 2)) if x != "GND"][0]
    A.two("R%d" % (n + 4), "GND", mid)
    A.two("F%d" % (n + 1), "GND_" + g, mid)
    A.two("R%d" % (n + 3), "GND_" + g, "GND")
    A.two("R%d" % (n + 1), "+3V3", "DRV_ALARM_" + g)
    A.two("D%d" % (n + 2), "COM_" + g, "GND_" + g)
A.on(("U301", 6), "DRV_MOSI", "SDI A")
A.same(("U301", 13), ("U401", 6), "kaskada")
A.on(("U401", 13), "DRV_MISO", "SDO B")
for n, net in ((1, "INT_FB"), (22, "I2C_SCL"), (23, "I2C_SDA"), (24, "+3V3"), (12, "GND"), (2, "GND"), (3, "GND"), (21, "GND")):
    A.on(("U505", n), net, "TCA9555")
A.two("R201", "DRV_EN", "GND")
A.two("R202", "DRV_SS_N", "+3V3")

# ============================== złącze głowa-baza ==============================
MEAN = {"B_SCK": "DRV_CLK", "B_MOSI": "DRV_MOSI", "B_MISO": "DRV_MISO", "B_SS_N": "DRV_SS_N", "B_OUT_EN": "DRV_EN",
        "B_IO1": "DRV_ALARM_A", "B_IO2": "DRV_ALARM_B", "B_INT_N": "INT_FB", "B_ID0": "/Złącze głowy CPU01/ID0",
        "B_ID1": "/Złącze głowy CPU01/ID1", "B_IO3": "INT_DI", "I2C_SCL": "I2C_SCL", "I2C_SDA": "I2C_SDA", "GND": "GND", "+3V3": "+3V3", "+5V": "+5V"}
for n in range(1, 25):
    h, b = C.of("J401", n), A.of("J201", n)
    if n == 21:
        if len(C.nets[h]) != 1 or len(A.nets[b]) != 1:
            errors.append("ZŁĄCZE styk 21 (klucz) musi być wolny")
    elif h == "B_IO4":
        if len(A.nets[b]) != 1:
            errors.append("ZŁĄCZE styk %d: baza powinna być wolna" % n)
    elif MEAN.get(h) != b:
        errors.append("ZŁĄCZE styk %d: głowa %s, baza %s" % (n, h, b))
A.two("R203", "+3V3", MEAN["B_ID0"])
A.two("R204", "GND", MEAN["B_ID1"])


# ============================== kontrole niezależne od generatora ==============================
# Funkcje wyprowadzeń STM32G431CB LQFP48 wpisane ręcznie; dodatkowo porównane z biblioteką KiCada.
MCU = {"31": ("U_TXD", "USART1_TX"), "32": ("U_RXD", "USART1_RX"), "34": ("U_DE", "USART1_DE"), "27": ("B_SCK", "SPI2_SCK"),
       "28": ("B_MISO", "SPI2_MISO"), "29": ("B_MOSI", "SPI2_MOSI"), "39": ("I2C_SCL", "I2C1_SCL"), "44": ("I2C_SDA", "I2C1_SDA"),
       "26": ("B_SS_N", None), "22": ("WD_KICK", None), "16": ("B_INT_N", None), "17": ("TRIP_IN", None), "18": ("B_IO1", None),
       "25": ("B_IO2", None), "3": ("B_ID0", None), "4": ("B_ID1", None),
       "30": ("ADDR0", None), "33": ("ADDR1", None), "40": ("ADDR2", None), "42": ("ADDR3", None), "46": ("ADDR4", None), "41": ("ADDR5", None), "43": ("ADDR6", None), "15": ("CFG", None),
       "12": ("B_IO3", None), "13": ("B_IO4", None),
       "8": ("LED_RUN", None), "9": ("LED_COMM", None), "10": ("LED_ERR", None)}
lib = open("/usr/share/kicad/symbols/MCU_ST_STM32G4.kicad_sym", encoding="utf-8").read()
sym = lib[lib.index('(symbol "STM32G431CBTx"'):]
sym = sym[:sym.index('\n  (symbol "', 10)]
ext = re.search(r'\(extends "([^"]+)"', sym)
if ext:
    sym = lib[lib.index('(symbol "%s"' % ext.group(1)):]
    sym = sym[:sym.index('\n  (symbol "', 10)]
for pin, (net, af) in MCU.items():
    C.on(("U301", pin), net, "MCU wyprowadzenie %s" % pin)
    if af:
        blk = [b for b in sym.split("(pin ")[1:] if re.search(r'\(number "%s"' % pin, b)][0]
        if af not in blk:
            C.err("MCU: wyprowadzenie %s nie ma funkcji %s w bibliotece" % (pin, af))

VAL_C = {"R411": "1k", "R408": "47k", "R409": "220k", "R410": "10k", "C405": "100nF", "C406": "1uF", "R404": "10k", "R416": "2k2",
         "R405": "22k", "C407": "10nF", "R509": "4k7", "R510": "4k7", "R304": "10k", "R413": "10k", "R414": "10k", "R415": "10k",
         "R301": "1k", "R302": "1k", "R303": "1k", "R201": "1k5", "R202": "54k9", "R203": "10k", "C201": "47uF/50V", "C202": "22uF", "C203": "22uF",
         "C204": "1uF", "C205": "10uF", "C207": "2,2uF/100V", "C208": "2,2uF/100V", "C209": "100nF", "C308": "12pF", "C309": "12pF", "L201": "33uH",
         "Q401": "BC857B", "U203": "AP2112K-3.3", "U202": "LMR16006X", "D204": "SS110", "D201": "SS110", "D202": "SMAJ30CA", "F201": "MF-SM030", "L301": "600R@100MHz"}
VAL_C.update(RSV)
VAL_A = dict([("R5%02d" % i, "8k2") for i in range(1, 17)] + [("RN50%d" % i, "4x10k") for i in range(1, 5)]
             + [("R%d02" % g, "4k7") for g in (3, 4)] + [("R%d03" % g, "1M") for g in (3, 4)] + [("R%d04" % g, "0R") for g in (3, 4)]
             + [("C%d02" % g, "4,7uF") for g in (3, 4)] + [("D%d01" % g, "SS110") for g in (3, 4)] + [("D%d02" % g, "SMCJ28CA") for g in (3, 4)]
             + [("F%d01" % g, "MF-MSMF014") for g in (3, 4)] + [("R201", "47k"), ("R202", "10k"), ("R203", "10k"), ("R204", "1k"), ("R633", "10k")]
             + [("R6%02d" % i, "4k7" if i <= 16 else "2k2") for i in range(1, 33)] + [("RN60%d" % i, "4x10k") for i in range(1, 5)])
CAP_C = {"C201": ("+24V", "GND"), "C207": ("+24V", "GND"), "C208": ("+24V", "GND"), "C202": ("+5V", "GND"), "C203": ("+5V", "GND"),
         "C204": ("+5V", "GND"), "C205": ("+3V3", "GND"), "C206": ("+3V3", "GND"), "C306": (ST + "VDDA", "GND"), "C307": (ST + "VDDA", "GND")}
CAP_C.update({c: ("+3V3", "GND") for c in ("C301", "C302", "C303", "C304", "C305")})
CAP_C.update(RSC)
CAP_A = {"C201": ("+3V3", "GND"), "C301": ("+3V3", "GND"), "C401": ("+3V3", "GND"), "C501": ("+3V3", "GND"), "C601": ("+3V3", "GND")}
for g, n, sh in (("A", 3, "/Wyjścia DO01-DO08 (grupa A)/"), ("B", 4, "/Wyjścia DO09-DO16 (grupa B)/")):
    for k in ("02", "03"):
        CAP_A["C%d%s" % (n, k)] = ("COM_" + g, sh + "GNDCC_" + g)
    A.two("R%d02" % n, "GND_" + g, sh + "GNDCC_" + g)
# ============================== CORE01 ==============================
K = Net("CORE01")
Z, PI_, UA, NA, BA, BB = "/Zasilanie 24 V na 5 V/", "/Złącze Raspberry Pi/", "/Podwójny UART na SPI/", "/Nadzór i przycisk/", "/Magistrala RS-485 A/", "/Magistrala RS-485 B/"
from core01 import PI  # noqa: E402
K.common(nc_ok={("J301", str(n)) for n in range(1, 41) if n not in PI} | {("U401", str(p)) for p in (18, 19, 20, 21, 25, 26, 27, 28)}
         | {("K701", "5"), ("K701", "6"), ("K701", "7")} | {(u, p) for u in ("U501", "U601") for p in ("6", "11")} | {("U502", "4"), ("U602", "4"), ("U802", "3"), ("U901", "2")},
         flagged={"+24V", "GND", "+5V", "+3V3", BA + "BUS_0V", BB + "BUS_0V", UA + "X1"},
         barrier=dict(list(rs_barrier(500).items()) + list(rs_barrier(600).items()) + [("X201", [{"1", "2"}, {"3", "4"}]), ("X501", [{"1", "2", "3"}, {"4"}]), ("X601", [{"1", "2", "3"}, {"4"}]), ("K701", [{"1", "8"}, {"2", "3", "4"}, {"5", "6", "7"}])]
                      + [(r, [{"1"}, {"2"}]) for r in ("R508", "R608", "C507", "C607", "C205")]),
         seeds={"sterownik": "GND", "magistrala A": BA + "BUS_0V", "magistrala B": BB + "BUS_0V", "uziemienie": "FE", "styk stanu": NA + "ST_COM"})
# styki Raspberry Pi wpisane ręcznie z dokumentacji (niezależnie od generatora)
HAT = {1: "+3V3", 17: "+3V3", 19: "SPI_MOSI", 21: "SPI_MISO", 23: "SPI_SCLK", 24: "SPI_CE0_N", 27: PI_ + "ID_SD", 28: PI_ + "ID_SC",
       18: "UART_RST_N", 22: "UART_IRQ_N", 11: "WD_KICK", 13: "PWR_OK_N", 15: "LED_NET", 16: "LED_ERR", 37: "BTN_IO",
       3: "I2C_SDA", 5: "I2C_SCL", 29: "LED_STUDIO", 31: "LED_TEMP", 33: "LED_BUSA", 35: "LED_BUSB", 32: "FAN_PWM", 36: "FAN_TACH", 8: "HB_SDA", 10: "HB_SCL", 7: "BAT_N"}
HAT.update({n: "GND" for n in (6, 9, 14, 20, 25, 30, 34, 39)})
for n, net in HAT.items():
    K.on(("J301", n), net, "złącze Raspberry Pi")
for p, net in ((1, UA + "RTS_A"), (2, "GND"), (3, "TX_A"), (4, "RX_A"), (5, "UART_RST_N"), (6, UA + "X1"), (7, UA + "X2"), (8, "+3V3"), (9, "GND"), (10, "SPI_CE0_N"),
               (11, "SPI_MOSI"), (12, "SPI_MISO"), (13, "SPI_SCLK"), (14, "GND"), (15, "UART_IRQ_N"), (16, "GND"), (17, UA + "RTS_B"), (22, "GND"), (23, "TX_B"), (24, "RX_B")):
    K.on(("U401", p), net, "SC16IS752")
K.on(("Y401", 1), UA + "X1", "kwarc")
K.on(("Y401", 3), UA + "X2", "kwarc")
for i, ch in enumerate("AB"):
    q = "Q%d" % (401 + i)
    K.on((q, 1), UA + "RTS_" + ch, "bramka")
    K.on((q, 2), "GND", "źródło")
    K.on((q, 3), "DE_" + ch, "dren")
    K.two("R%d" % (403 + i), "+3V3", "DE_" + ch)
K.two("R409", "+3V3", UA + "RTS_A")
K.two("R410", "+3V3", UA + "RTS_B")
K.two("R401", "+3V3", "UART_IRQ_N")
K.two("R402", "+3V3", "UART_RST_N")
for p, net in ((1, "GND"), (2, "GND"), (3, "GND"), (4, "GND"), (5, PI_ + "ID_SD"), (6, PI_ + "ID_SC"), (7, PI_ + "EE_WP"), (8, "+3V3")):
    K.on(("U301", p), net, "EEPROM")
K.two("R301", "+3V3", PI_ + "ID_SD")
K.two("R302", "+3V3", PI_ + "ID_SC")
K.two("R303", "+3V3", PI_ + "EE_WP")
# zasilanie
SWN = K.of("U201", 8)
for p, net in ((2, "+24V"), (3, Z + "EN_5V"), (4, Z + "RT"), (5, Z + "FB_5V"), (6, Z + "COMP"), (7, "GND"), (9, "GND")):
    K.on(("U201", p), net, "TPS54560")
K.on(("J303", 1), "+5V", "zasilanie Raspberry Pi")
K.on(("J303", 2), "GND", "zasilanie Raspberry Pi")
for n in (2, 4):
    if len(K.nets[K.of("J301", n)]) != 1:
        K.err("J301 styk %d (+5 V Raspberry Pi) musi zostać wolny" % n)
K.two("C206", K.of("U201", 1), SWN)
K.on(("D203", 1), SWN, "katoda D203")
K.on(("D203", 2), "GND", "anoda D203")
K.two("L201", SWN, "+5V")
K.two("R201", "+24V", Z + "EN_5V")
K.two("R202", "GND", Z + "EN_5V")
K.two("R203", "GND", Z + "RT")
K.two("R205", "+5V", Z + "FB_5V")
K.two("R206", "GND", Z + "FB_5V")
K.two("R204", Z + "COMP", K.of("C207", 1))
K.on(("C207", 2), "GND", "kompensacja")
K.two("C208", Z + "COMP", "GND")
K.two("F201", K.of("X201", 1), "V24_F")
K.on(("X201", 1), Z + "V_IN", "plus 24 V")
K.on(("D204", 1), Z + "V_IN", "katoda diody złej polaryzacji"); K.two("R208", "REV_K", K.of("D204", 2))
# pomiar 5 V i 3,3 V (piny ADS1015 z karty TI: 1 ADDR, 2 ALERT, 3 GND, 4-7 AIN0-3, 8 VDD, 9 SDA, 10 SCL)
DG = "/Pomiar 5 V i 3,3 V, praca z akumulatora/"
for p, net in ((1, "GND"), (3, "GND"), (4, DG + "A_5V"), (5, DG + "A_3V3"), (6, "GND"), (7, "GND"), (8, "+3V3"), (9, "I2C_SDA"), (10, "I2C_SCL")):
    K.on(("U901", p), net, "ADS1015")
for r_, a, b in (("R901", "+5V", DG + "A_5V"), ("R902", DG + "A_5V", "GND"), ("R903", "+3V3", DG + "A_3V3"), ("R904", DG + "A_3V3", "GND"), ("R905", "+24V", K.of("X901", 1)), ("R906", DG + "BAT_A", "GND"), ("R908", K.of("X901", 2), DG + "BAT_A"), ("R907", "+3V3", "BAT_N"),
                 ("R814", "HB_SDA", "/Pomiary, wentylator i front/F_SDA"), ("R815", "HB_SCL", "/Pomiary, wentylator i front/F_SCL")):
    K.two(r_, a, b)
for p, net in ((1, DG + "BAT_A"), (2, "GND"), (3, "GND"), (4, "BAT_N")):
    K.on(("U902", p), net, "wejście akumulatora")
K.on(("D901", 1), DG + "BAT_A", "katoda D901"); K.on(("D901", 2), "GND", "anoda D901")
for r_, net in (("TP901", "CORE_OK"), ("TP902", "UART_RST_N"), ("TP903", "TX_A"), ("TP904", "RX_A")):
    K.on((r_, 1), net, "punkt serwisowy")
K.on(("X201", 2), "GND", "0 V")
K.on(("X201", 3), "FE", "FE")
K.on(("X201", 4), "FE", "FE")
K.two("D201", "V24_F", "GND")
K.on(("D202", 1), "V24_P", "katoda D202")
K.on(("D202", 2), "V24_F", "anoda D202")
K.on(("C201", 1), "+24V", "plus C201")
# nadzór
xn = K.of("D701", 2)
K.on(("D701", 1), "+3V3", "katoda D701")
K.on(("D702", 1), xn, "katoda D702")
nb = K.of("D702", 2)
K.two("C702", "+3V3", nb)
K.two("R702", nb, K.of("Q701", 1))
K.two("R703", "+3V3", K.of("Q701", 1))
K.on(("Q701", 2), "+3V3", "emiter Q701")
K.on(("Q701", 3), "CORE_OK", "kolektor Q701")
K.two("R701", "WD_KICK", [q for q in (K.of("C701", 1), K.of("C701", 2)) if q != xn][0])
K.two("R704", "CORE_OK", "GND")
K.two("R705", "CORE_OK", K.of("Q702", 1))
K.on(("Q702", 2), "GND", "emiter Q702")
for p, net in ((1, "+5V"), (8, NA + "K_COIL"), (3, NA + "ST_COM"), (2, NA + "ST_NC"), (4, NA + "ST_NO")):
    K.on(("K701", p), net, "przekaźnik")
K.on(("Q702", 3), NA + "K_COIL", "kolektor Q702")
K.on(("D703", 1), "+5V", "katoda D703")
K.on(("D703", 2), NA + "K_COIL", "anoda D703")
for p, net in ((1, "ST_COM"), (2, "ST_NO"), (3, "ST_NC")):
    K.on(("X701", p), NA + net, "zacisk stanu")
K.on(("D704", 1), "V24_F", "katoda diody Zenera")
K.two("R706", K.of("D704", 2), K.of("Q703", 1))
K.two("R707", K.of("Q703", 1), "GND")
K.on(("D705", 1), K.of("Q703", 1), "katoda D705")
K.on(("D705", 2), "GND", "anoda D705")
K.on(("Q703", 2), "GND", "emiter Q703")
K.on(("Q703", 3), "PWR_OK_N", "kolektor Q703")
K.two("R708", "+3V3", "PWR_OK_N")
K.two("R709", "+3V3", "BTN_N")
K.two("R812", "BTN_N", "BTN_IO")
K.two("F803", "+3V3", "/Pomiary, wentylator i front/F_3V3")
K.two("R207", "V24_P", "+24V")
# pomiary, wentylator, front (układ wyprowadzeń z kart TI, Sensirion, Noctua)
M = "/Pomiary, wentylator i front/"
for p, net in ((1, "I2C_SDA"), (2, "I2C_SCL"), (3, "+3V3"), (4, "GND")):
    K.on(("U801", p), net, "SHT41")
for p, net in ((1, "GND"), (2, "GND"), (4, "I2C_SDA"), (5, "I2C_SCL"), (6, "+3V3"), (7, "GND"), (8, "+24V"), (9, "+24V"), (10, "V24_P")):
    K.on(("U802", p), net, "INA237")
for p, net in ((1, "GND"), (2, M + "FAN_SW"), (3, M + "TACH")):
    K.on(("J801", p), net, "wentylator")
K.two("F801", "+5V", M + "FAN_5V")
for p, net in ((1, M + "FAN_G"), (2, M + "FAN_5V"), (3, M + "FAN_SW")):      # AO3401A: 1 = G, 2 = S, 3 = D
    K.on(("Q802", p), net, "klucz wentylatora")
K.two("R805", M + "FAN_5V", M + "FAN_G"); K.on(("D801", 1), M + "FAN_SW", "katoda diody zwrotnej"); K.on(("D801", 2), "GND", "anoda diody zwrotnej")
for p, net in ((1, "FAN_PWM"), (2, "GND"), (3, M + "FAN_G")):
    K.on(("Q801", p), net, "sterowanie wentylatora")
for r, a, b in (("R801", "+3V3", "FAN_PWM"), ("R802", "+3V3", M + "TACH"), ("R803", M + "TACH", "FAN_TACH"), ("R804", "+24V", M + "F_24V"), ("F802", "+5V", M + "F_5V"), ("R806", "TX_A", M + "F_TX_A"),
                ("R807", "RX_A", M + "F_RX_A"), ("R808", "TX_B", M + "F_TX_B"), ("R809", "RX_B", M + "F_RX_B"), ("R810", "CORE_OK", M + "F_OK")):
    K.two(r, a, b)
for r, l in zip(range(816, 822), ("BUSA", "BUSB", "NET", "STUDIO", "TEMP", "ERR")):
    K.two("R%d" % r, "LED_" + l, M + "F_" + l)
for r, net in (("TP801", "+24V"), ("TP802", "+5V"), ("TP803", "+3V3"), ("TP804", "GND")):
    K.on((r, 1), net, "punkt pomiarowy")
# ============================== FRONT01 ==============================
P = Net("FRONT01")
W = "/Diody i przycisk/"
P.common(nc_ok={("U202", "11")}, flagged={"+3V3", "GND"}, barrier={}, seeds={"sterownik": "GND"})
# taśma: każdy styk J802 na CORE01 i J201 na froncie wpisany ręcznie
GW = lambda q: q if q in ("F_SCL", "F_SDA", "F_OK", "REV_K", "F_5V", "GND", "+3V3") else W + q      # sieci frontu wspólne dla obu arkuszy
for n, a, b in ((1, M + "F_3V3", "+3V3"), (2, "GND", "GND"), (3, M + "F_SCL", "F_SCL"), (4, M + "F_SDA", "F_SDA"), (5, "BTN_N", W + "BTN_N"), (6, M + "F_OK", "F_OK"), (7, M + "F_BUSA", W + "LED_BUSA"),
                (8, M + "F_BUSB", W + "LED_BUSB"), (9, "GND", "GND"), (10, M + "F_5V", "F_5V"), (11, M + "F_24V", W + "F_24V"), (12, M + "F_TX_A", W + "F_TX_A"), (13, M + "F_RX_A", W + "F_RX_A"),
                (14, M + "F_TX_B", W + "F_TX_B"), (15, M + "F_RX_B", W + "F_RX_B"), (16, M + "F_NET", W + "LED_NET"), (17, M + "F_STUDIO", W + "LED_STUDIO"), (18, M + "F_TEMP", W + "LED_TEMP"),
                (19, M + "F_ERR", W + "LED_ERR"), (20, "REV_K", "REV_K")):
    K.on(("J802", n), a, "taśma frontu")
    P.on(("J201", 21 - n), b, "taśma frontu")
K.on(("J802", "MP"), "GND", "taśma frontu"); P.on(("J201", "MP"), "GND", "taśma frontu")
# diody RGB (piny z kart TI SLVSEH2B i Everlight DSE-0008393)
for p, net in ((1, "GND"), (2, "GND"), (3, "GND"), (4, "+3V3"), (5, "F_SDA"), (6, "GND"), (7, "F_SCL"), (8, "F_OK"), (18, "GND")):
    P.on(("U202", p), net, "LP5012")
P.two("R231", P.of("U202", 9), "GND"); P.two("C231", P.of("U202", 10), "GND"); P.two("R232", "+3V3", "F_SDA"); P.two("R233", "+3V3", "F_SCL")
for i, wy in enumerate(((12, 13, 14), (15, 16, 17), (19, 20, 21), (22, 23, 24))):
    for q, (an_, ka_) in zip(wy, ((5, 2), (4, 1), (6, 3))):
        P.on(("D%d" % (231 + i), an_), "F_5V", "anoda RGB"); P.same(("D%d" % (231 + i), ka_), ("U202", q), "katoda RGB")
P.on(("D235", 2), "GND", "anoda diody złej polaryzacji"); P.on(("D235", 1), "REV_K", "katoda"); P.two("R234", "GND", "REV_K")
for r_, net in (("TP201", "F_5V"), ("TP202", "+3V3"), ("TP203", "GND")):
    P.on((r_, 1), net, "punkt serwisowy")
for d, r, a, k in ((201, None, "F_24V", "GND"), (202, 214, "F_5V", "GND"), (203, 203, "OK", "GND"), (204, 204, "LED_BUSA", "COM_OS"), (205, 205, "L_TX_A", "GND"), (206, 206, "L_RX_A", "GND"),
                   (207, 207, "LED_BUSB", "COM_OS"), (208, 208, "L_TX_B", "GND"), (209, 209, "L_RX_B", "GND"), (210, 210, "LED_NET", "COM_OS"), (211, 211, "LED_STUDIO", "COM_OS"),
                   (212, 212, "LED_TEMP", "COM_OS"), (213, 213, "F_5V", "ALARM_K")):
    f_ = GW
    P.on(("D%d" % d, 1), f_(k), "katoda diody")
    if r:
        P.two("R%d" % r, f_(a), P.of("D%d" % d, 2))
    else:
        P.on(("D%d" % d, 2), f_(a), "anoda diody")
for i, (ch, a, y) in enumerate((("TX_A", 1, 2), ("RX_A", 3, 4), ("TX_B", 5, 6), ("RX_B", 9, 8))):
    nd = P.of("U201", a)
    P.on(("D%d" % (221 + i), 1), W + "F_" + ch, "katoda: zero na linii rozładowuje kondensator")
    P.on(("D%d" % (221 + i), 2), nd, "anoda")
    P.two("R%d" % (221 + i), "+3V3", nd)
    P.two("C%d" % (201 + i), nd, "GND")
    P.on(("U201", y), W + "L_" + ch, "wyjście bramki")
for p, net in ((11, "F_OK"), (10, W + "FAULT"), (13, W + "FAULT"), (12, W + "OK"), (14, "+3V3"), (7, "GND")):
    P.on(("U201", p), net, "74LVC14")
for q, g, d in (("Q201", "LED_ERR", "ALARM_K"), ("Q202", "AL_G", "ALARM_K"), ("Q204", "OK", "AL_G"), ("Q203", "OK", "COM_OS")):
    P.on((q, 1), W + g, "bramka")
    P.on((q, 2), "GND", "źródło")
    P.on((q, 3), W + d, "dren")
P.two("S201", W + "BTN_N", "GND")
P.two("R201", W + "LED_ERR", "GND")
P.two("R202", "F_OK", "GND")
P.two("R215", "F_5V", W + "AL_G")
P.two("R216", W + "OK", "GND")
VAL_P = {"R%d" % i: "1k" for i in range(203, 213)}
VAL_P.update({"R%d" % i: "100k" for i in (201, 202, 215, 216)})
VAL_P.update({"R213": "2k2", "R214": "1k5", "R221": "220k", "R222": "220k", "R223": "220k", "R224": "220k"})
VAL_P.update({"R202": "1M", "R231": "10k2", "R232": "4k7", "R233": "4k7", "R234": "100k", "C231": "1uF", "C232": "1uF", "C233": "10uF"})
CAP_P = {"C205": ("+3V3", "GND"), "C232": ("+3V3", "GND"), "C233": ("F_5V", "GND"), "C231": (P.of("U202", 10), "GND")}
VAL_K = {"U201": "TPS54560B", "R201": "887k", "R202": "76k8", "R203": "243k", "R204": "16k9", "C207": "4,7nF", "C208": "47pF", "C206": "100nF", "L201": "8,2uH",
         "D203": "B560C", "D202": "SK510", "D201": "SMCJ28CA", "R205": "54k9", "R206": "10k2", "F201": "T3A", "C201": "330uF/50V", "C205": "1nF/2kV",
         "C209": "47uF/10V", "C210": "47uF/10V", "C211": "47uF/10V", "C202": "4,7uF", "C203": "4,7uF", "C204": "4,7uF", "C212": "100nF", "Y401": "14,7456 MHz", "C401": "22pF", "C402": "22pF",
         "R401": "1k", "R402": "10k", "R403": "4k7", "R404": "4k7", "R301": "3k9", "R302": "3k9", "R303": "10k", "C701": "1uF", "C702": "10uF", "R701": "1k", "R702": "1k",
         "R703": "220k", "R409": "10k", "R410": "10k", "R704": "10k", "R705": "4k7", "Q701": "AO3401A", "Q702": "BC847B", "Q703": "BC847B", "D704": "18V", "R706": "10k", "R707": "10k", "R708": "10k", "R709": "10k",
         "R207": "10m", "R801": "10k", "R802": "10k", "R803": "1k", "R804": "10k", "F802": "PTC 0,35A", "R208": "4k7", "R814": "100R", "R815": "100R", "R901": "10k", "R902": "10k", "R903": "10k", "R904": "10k", "R905": "2k7", "R908": "2k7", **{"R%d" % q: "330R" for q in range(816, 822)}, "R906": "2k2", "R907": "10k", "F803": "PTC 0,35A", "R812": "1k", "R806": "1k", "R807": "1k", "R808": "1k", "R809": "1k", "R810": "100k", "F801": "PTC 0,35A"}
CAP_K = {"C202": ("+24V", "GND"), "C203": ("+24V", "GND"), "C204": ("+24V", "GND"), "C212": ("+24V", "GND"), "C205": ("FE", "GND"), "C209": ("+5V", "GND"), "C210": ("+5V", "GND"),
         "C211": ("+5V", "GND"), "C301": ("+3V3", "GND"), "C302": ("+5V", "GND"), "C401": (UA + "X1", "GND"), "C402": (UA + "X2", "GND"), "C403": ("+3V3", "GND"),
         "C404": ("+3V3", "GND"), "C703": ("BTN_N", "GND"),
         "C801": ("+3V3", "GND"), "C802": ("+3V3", "GND"), "C803": (M + "FAN_5V", "GND"), "C804": ("FAN_TACH", "GND"), "C901": ("+3V3", "GND"), "C902": (DG + "A_5V", "GND"), "C903": (DG + "A_3V3", "GND"), "C904": ("BAT_N", "GND")}
for n, sh, ch in ((500, BA, "A"), (600, BB, "B")):
    v_, c_ = check_rs(K, n, sh, "BUS_", "TX_" + ch, "RX_" + ch, "DE_" + ch, 4, "FE")
    VAL_K.update(v_)
    CAP_K.update(c_)

# wartości pozostałych elementów, wpisane ręcznie
REST = {"CPU01": [("C20[3]|C30[1-4]|C307|C310|C206", "100nF"), ("C305", "10uF"), ("C306", "1uF"), ("C209", "100nF"), ("D30[13]", None), ("D203|D301", "zielona"), ("D302", "żółta"), ("D303", "czerwona"),
                  ("D40[456]", "1N4148WS"), ("U402", "TLP291"), ("U301", "STM32G431CBT6"), ("Y301", "8 MHz"), ("S301", "ADRES"), ("J301", "SWD"), ("J401", "2x12 żeńskie"),
                  ("X201", "ZASILANIE 24 V"), ("X402", "WYZWOLENIE EPM")],
        "ADA01": [("C201", "10uF"), ("C301|C303|C401|C403|C501|C601", "100nF"), ("D5(0[1-9]|1[0-6])|D6(0[1-9]|1[0-6])", "zielona"), (r"D5(1[7-9]|2\d|3[0-2])|D6(1[7-9]|2\d|3[0-2])", "1N4148WS"),
                  ("U[34]01", "ISO808A"), ("U[56]0[1-4]", "TLP291-4"), ("U[56]05", "TCA9555PWR"), ("R[34]01", "10k"), ("J201", "2x12 męskie"),
                  ("X301", "DO01-DO08"), ("X401", "DO09-DO16"), ("X601", "DI01-DI08"), ("X602", "DI09-DI16")],
        "CORE01": [("C301|C403|C703|C801|C802|C90[1-4]", "100nF"), ("D204", "BAV21WS"), ("D901", "1N4148WS"), ("U901", "ADS1015"), ("U902", "TLP291"), ("X901", "AKUMULATOR"), ("TP901", "OK"), ("TP902", "RST"), ("TP903", "TXA"), ("TP904", "RXA"), ("C302|C404|C803", "10uF"), ("C804", "10nF"), ("U801", "SHT41"), ("U802", "INA237"), ("Q801", "BSS138"), ("Q802", "AO3401A"), ("R805", "10k"), ("D801", "SS110"), ("J801", "WENTYLATOR"), ("J802", "FRONT01 J201"),
                   ("TP801", "+24V"), ("TP802", "+5V"), ("TP803", "+3V3"), ("TP804", "GND"), ("D70[1235]", "1N4148WS"),
                   ("Q40[12]", "2N7002"), ("U401", "SC16IS752IPW"), ("U301", "24LC32"), ("K701", "G6K-2F-Y 5VDC"),
                   ("J301", "2x20 IDC"), ("J303", "5 V DO RASPBERRY"), ("J302", "ZAPIS"), ("X201", "ZASILANIE 24 V"), ("X701", "STAN CORE")],
        "FRONT01": [("C20[1-4]", "47nF"), ("C205", "100nF"), ("D20[1234679]|D21[01]", "zielona"), ("D205|D208|D212", "żółta"), ("D213", "czerwona"), ("D22[1-4]", "BAT54WS"), ("Q20[1234]", "BSS138"),
                    ("U201", "74LVC14A"), ("J201", "CORE01 J802"), ("U202", "LP5012"), ("D231", "RGB1"), ("D232", "RGB2"), ("D233", "RGB3"), ("D234", "RGB4"), ("D235", "REV 24V"), ("TP201", "5V"), ("TP202", "3V3"), ("TP203", "0V"), ("S201", "TEST / WYŁ.")]}
REST = {k: [(p, v) for p, v in l if v] for k, l in REST.items()}
DNP = {"CPU01": set(), "ADA01": set(), "CORE01": set(), "FRONT01": set()}
# typ -> (obudowa, wartość) z kart katalogowych
KAT = {"LP5012PWR": "TSSOP-24_4.4x7.8", "61-238/RSGCBKC-B02/ET": "LED_RGB_61-238", "ADS1015IDGSR": "VSSOP-10_3x3", "STM32G431CBT6": "LQFP-48_7x7", "TLP291-4(GB-TP,E)": "SOP-16_4.55x10.3", "TLP291(GB-TP,E)": "SOIC-4_4.55x2.6", "TCA9555PWR": "TSSOP-24_4.4x7.8", "ISO808A": "ISO808A_PowerSO-36",
       "AP2112K-3.3TRG1": "SOT-23-5", "LMR16006XDDCR": "SOT-23-6", "TPS54560BDDAR": "Texas_R-PDSO-G8_EP2.95x4.9", "ISO7731FDWR": "SOIC-16W_7.5x10.3", "THVD2410DR": "SOIC-8_3.9x4.9", "1206L005/60WR": "Fuse_1206_3216Metric", "F0505S-1WR3": "Mornsun_F_S-1WR3_SIP7",
       "SC16IS752IPW": "TSSOP-28_4.4x9.7", "24LC32A-I/SN": "SOIC-8_3.9x4.9", "AO3401A": "SOT-23", "2N7002": "SOT-23", "BSS138": "SOT-23", "BC847B": "SOT-23", "BC857B": "SOT-23", "NUP3105LT1G": "SOT-23",
       "G6K-2F-Y DC5": "Relay_DPDT_Omron_G6K-2F-Y", "XAL1010-822ME": "L_Coilcraft_XAL1010-XXX", "SRN6045TA-330M": "L_Bourns_SRN6045TA", "B560C-13-F": "D_SMC", "SK510C (100 V / 5 A, SMC)": "D_SMC",
       "SMCJ28CA": "D_SMC", "SMAJ30CA": "D_SMA", "SS110": "D_SMA", "1N4148WS": "D_SOD-323", "BZT52B18S": "D_SOD-323", "EEE-FT1H331GP": "CP_Elec_10x10.5", "MF-SM030-2": "Fuse_2920", "MF-MSMF014-2": "Fuse_1812",
       "0452003.MRL (NANO2 zwłoczny 3 A)": "Fuse_Littelfuse-NANO2-451_453", "SHT41-AD1B-R2": "Sensirion_DFN-4_1.5x1.5", "INA237AIDGSR": "VSSOP-10_3x3", "74LVC14APW": "TSSOP-14_4.4x5", "BAT54WS": "D_SOD-323", "DSHP08TS": "SW_DIP_SPSTx08_Slide_KingTek_DSHP08TS"}
# numery padów czytane z footprintu własnego muszą się zgadzać z kartą przetwornicy
PADY = {"F0505S-1WR3": {"1": 0.0, "2": 2.54, "5": 10.16, "7": 15.24}}


def katalog(N, r, c):
    mpn, fp = c["props"].get("Typ", ""), c["fp"].partition(":")[2]
    size = re.search(r"\b(0402|0603|0805|1206|1210|2010|3225)\b", mpn)
    if mpn in KAT:
        if not (fp + "_").startswith(KAT[mpn] + "_") and not fp.startswith(KAT[mpn] + "x") and not fp.startswith(KAT[mpn] + "mm"):
            N.err("OBUDOWA %s: %s ma %s, karta %s" % (r, mpn, fp, KAT[mpn]))
    elif size:
        if size.group(1) not in fp:
            N.err("OBUDOWA %s: typ %s, footprint %s" % (r, mpn, fp))
    elif r[0] in "UQKYL" or r[:2] == "PS":
        N.err("TYP SPOZA TABELI %s: %s" % (r, mpn))
    m = re.match(r"([\d,]+) ?(kΩ|MΩ|mΩ|Ω|µF|nF|pF)", mpn)
    if m and r[0] in "RC" and r[:2] != "RN":
        k = {"kΩ": 1e3, "MΩ": 1e6, "mΩ": 1e-3, "Ω": 1, "µF": 1e-6, "nF": 1e-9, "pF": 1e-12}[m.group(2)]
        v = re.match(r"([\d,]+)([RkMm]|uF|nF|pF)(\d*)", c["value"])
        k2 = {"R": 1, "k": 1e3, "M": 1e6, "m": 1e-3, "uF": 1e-6, "nF": 1e-9, "pF": 1e-12}[v.group(2)]
        a, b = float(m.group(1).replace(",", ".")) * k, float(v.group(1).replace(",", ".") + ("." + v.group(3) if v.group(3) and v.group(2) in "RkM" else "")) * k2
        if abs(a - b) > 0.01 * abs(b):
            N.err("TYP %s: %s przy wartości %s" % (r, mpn, c["value"]))
    if mpn in PADY:
        t_ = open(os.path.join(N.dir, "lib", "EPW.pretty", fp + ".kicad_mod"), encoding="utf-8").read()
        got = {n: float(y) for n, y in re.findall(r'\(pad "(\d+)" thru_hole \w+ \(at 0 ([-\d.]+)\)', t_)}
        if got != PADY[mpn] or {p for (q, p) in N.p2n if q == r} != set(PADY[mpn]):
            N.err("PADY %s: %s, karta %s" % (r, got, PADY[mpn]))


def ohm(v):
    m = re.fullmatch(r"(\d+)([RkM])(\d*)", v)
    return float(m.group(1) + "." + (m.group(3) or "0")) * {"R": 1, "k": 1e3, "M": 1e6}[m.group(2)] if m else None


def poziomy(N):
    """Sieć z podciągnięciem i ściąganiem jednocześnie: dzielnik musi zostawić pewny stan logiczny (VIH 0,7 / VIL 0,3)."""
    pull = {}
    for r, c in N.comps.items():
        if r[0] == "R" and r[1] != "N" and not c["dnp"]:
            a, b = N.of(r, 1), N.of(r, 2)
            for x, y in ((a, b), (b, a)):
                if x in ("+3V3", "GND") and y not in ("+3V3", "GND"):
                    pull.setdefault(y, {}).setdefault(x, []).append(ohm(c["value"]))
    for net, d in pull.items():
        if len(d) == 2 and not net.endswith(("A_5V", "A_3V3")):
            up, dn_ = [1 / sum(1 / q for q in d[k]) for k in ("+3V3", "GND")]
            k = dn_ / (up + dn_)
            if 0.2 < k < 0.8:
                N.err("POZIOM %s: dzielnik %.2f x 3,3 V" % (net, k))


# zatwierdzona lista oznaczenie -> [typ, footprint]; zmiana części wymaga świadomego odświeżenia: python3 checks.py --zatwierdz
TYPY_PLIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "typy.json")
if "--zatwierdz" in sys.argv:
    json.dump({N.prj: {r: [c["props"].get("Typ", ""), c["fp"]] for r, c in sorted(N.comps.items())} for N in (C, A, K, P)}, open(TYPY_PLIK, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
TYPY = json.load(open(TYPY_PLIK, encoding="utf-8"))

OWN = {"CPU01": ("C209", "C308", "C309", "C310", "C405", "C406", "C407"), "ADA01": (), "CORE01": ("C201", "C206", "C207", "C208", "C701", "C702"), "FRONT01": ("C201", "C202", "C203", "C204")}
for N, vals, caps in ((C, VAL_C, CAP_C), (A, VAL_A, CAP_A), (K, VAL_K, CAP_K), (P, VAL_P, CAP_P)):
    for r in set(vals) - set(N.comps):
        N.err("BRAK ELEMENTU %s" % r)
    vals = {r: v for r, v in vals.items() if r in N.comps}
    for r, v in vals.items():
        if N.comps[r]["value"] != v:
            N.err("WARTOŚĆ %s: %s, oczekiwano %s" % (r, N.comps[r]["value"], v))
    for r, (a, b) in caps.items():
        N.two(r, a, b)
    for r, c in N.comps.items():
        if r not in vals:
            hit = [v for pat, v in REST[N.prj] if re.fullmatch(pat, r)]
            if len(hit) != 1:
                N.err("BRAK OCZEKIWANEJ WARTOŚCI %s (%s)" % (r, c["value"]))
            elif c["value"] != hit[0]:
                N.err("WARTOŚĆ %s: %s, oczekiwano %s" % (r, c["value"], hit[0]))
        katalog(N, r, c)
        ok_ = TYPY[N.prj].get(r)
        if ok_ != [c["props"].get("Typ", ""), c["fp"]]:
            N.err("TYP %s: %s / %s, zatwierdzono %s" % (r, c["props"].get("Typ"), c["fp"], ok_))
    dn = {r for r, c in N.comps.items() if c["dnp"]}
    if dn != DNP[N.prj]:
        N.err("NIEMONTOWANE: %s, oczekiwano %s" % (sorted(dn), sorted(DNP[N.prj])))
    poziomy(N)
    for r in N.comps:
        if r[0] == "C" and r not in caps and r not in OWN[N.prj]:
            N.err("KONDENSATOR %s bez kontroli" % r)
for d, r, src in (("D301", "R301", "LED_RUN"), ("D302", "R302", "LED_COMM"), ("D303", "R303", "LED_ERR"), ("D203", "R201", "+5V")):
    C.on((d, 1), "GND", "katoda diody")
    C.two(r, src, C.of(d, 2))


# geometria: gniazdo od spodu (odbicie w osi X) musi trafić stykami w listwę bazy
def padpos(path):
    return {n: (float(x), float(y)) for n, x, y in re.findall(r'\(pad "?(\d+)"? \w+ \w+ \(at ([-\d.]+) ([-\d.]+)', open(path).read())}


sock = padpos("/usr/share/kicad/footprints/Connector_PinSocket_2.54mm.pretty/PinSocket_2x12_P2.54mm_Vertical.kicad_mod")
hdr = padpos("/usr/share/kicad/footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x12_P2.54mm_Vertical.kicad_mod")
bad = [n for n in hdr if abs(-sock[n][0] - hdr[n][0]) > 0.01 or abs(sock[n][1] - hdr[n][1]) > 0.01]
if bad:
    errors.append("ZŁĄCZE: styki nie pokrywają się po odbiciu: %s" % bad)

t = open(os.path.join(A.dir, "lib/EPW.pretty/ISO808A_PowerSO-36.kicad_mod")).read()
p = [(n, float(x), float(w)) for n, x, w in re.findall(r'\(pad "([^"]*)" \w+ \w+ \(at ([-\d.]+) [-\d.]+[^)]*\) \(size ([\d.]+) ', t)]
gap = min(x - w / 2 for n, x, w in p if n == "37") - max(x + w / 2 for n, x, w in p if n.isdigit() and int(n) <= 18)
print("ISO808A: odstęp pola COM od pinów logicznych %.2f mm" % gap)
if gap < 2.5:
    errors.append("ISO808A: odstęp %.2f < 2,5 mm" % gap)

if errors:
    print("BŁĘDY (%d):" % len(errors))
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("WSZYSTKIE KONTROLE ZALICZONE")
