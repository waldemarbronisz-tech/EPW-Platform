"""Kontrola odbiorcza SEC01 rev. B i FRONT04 rev. A oraz zgodności taśmy między nimi.
Uruchomienie: python3 checks.py (po sec01.py i front04.py). Kod wyjścia != 0 przy błędach."""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sec01 import FREE, PINMAP  # noqa: E402
from ksch import symbol_pins  # noqa: E402

WORK = "/home/claude/work/revsn"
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
    for k, net in ((2, fe), (3, g), (4, b), (5, a), (6, g), (7, b), (8, a)):      # styk 1 = prawy skrajny; 1 i 2 wolne
        N.on(("X%d" % (n + 1), k + 1), net, "zacisk RS-485")
    vals = {R(1): "270R", R(3): "10k", R(4): "10k", R(5): "100R 2W", "F%d" % (n + 1): "PTC 50mA 60V", u: "ISO7731F", tr: "THVD2410", ld: "AP2112K-3.3", ps: "F0505S-1WR3", "D%d" % (n + 1): "NUP3105L",
            "C%d" % (n + 1): "4,7uF", "C%d" % (n + 2): "10uF", "C%d" % (n + 3): "1uF", "C%d" % (n + 4): "10uF"}
    caps = {"C%d" % (n + k): nn for k, nn in {1: ("+5V", "GND"), 2: (v5, g), 3: (v5, g), 4: (v3, g), 5: (v3, g), 6: ("+3V3", "GND"), 8: (v3, g)}.items()}
    vals.update({R(6): "10k", "C%d" % (n + 8): "100nF", "C%d" % (n + 5): "100nF", "C%d" % (n + 6): "100nF", "J%d" % (n + 1): "TERMINATOR", "X%d" % (n + 1): "RS-485"})
    vals[R(2)] = "10k"
    if fe:
        N.two(R(8), g, fe)
        caps["C%d" % (n + 7)] = (g, fe)
        vals.update({R(8): "1M", "C%d" % (n + 7): "1nF/2kV"})
    return vals, caps


A = Net("SEC01")
pinno = {p["name"]: n for n, p in symbol_pins("MCU_ST_STM32G4:STM32G431CBTx").items()}
WY_ = lambda n: n             # wyjścia muszą mieć nazwę globalną, bo zaciski są na innym arkuszu
SW, ST, Z12, PO, WY, MA = "/Komunikacja RS-485/", "/Sterownik/", "/Zasilanie 12 V/", "/Pomiary i ekspander/", "/Wyjścia/", "/Magistrala alarmowa i zaciski/"
A.common(nc_ok={("U301", pinno[n]) for n in FREE} | {("U203", "4"), ("U502", "4"), ("U501", "6"), ("U501", "11"), ("U202", "4"), ("X501", "1"), ("X501", "2"), ("U1103", "11")}
         | {(u, p) for u in ("U1101", "U1102") for p in ("2", "19", "24")} | {(k, p) for k in ("K1101", "K1102") for p in ("2", "5", "6", "7")},
         flagged={"+24V", "+3V3", "GND", "+5V", "V_IN", ST + "VDDA", SW + "M_0V", "+24VP", "V_CZ", "V_SYG"},
         barrier=dict(list(rs_barrier(500).items()) + [("X501", [{"4", "5", "6", "7", "8", "9"}, {"3"}])] + [(r, [{"1"}, {"2"}]) for r in ("R508", "C507")]),
         seeds={"sterownik": "GND", "magistrala": SW + "M_0V", "ekran": SW + "EKRAN"})
# ============================== sterownik i zasilanie ==============================
pinno = {p["name"]: n for n, p in symbol_pins("MCU_ST_STM32G4:STM32G431CBTx").items()}
SW = "/Komunikacja RS-485/"
ST = "/Sterownik/"
for sig, (pn, shp, fn) in PINMAP.items():
    if len(A.nets.get(A.of("U301", pinno[pn]), [])) < 2 or A.of("U301", pinno[pn]) != sig:
        A.err("MCU %s: oczekiwano %s, jest %s" % (pn, sig, A.of("U301", pinno[pn])))
ex = [int(v[0][2:]) for v in PINMAP.values() if v[2].startswith("EXTI")]
if len(set(ex)) != len(ex):
    A.err("EXTI: kolizja linii %s" % ex)
for n in ("1", "24", "36", "48"):
    A.on(("U301", n), "+3V3", "zasilanie MCU")
for n in ("19", "23", "35", "47"):
    A.on(("U301", n), "GND", "masa MCU")
for n in ("20", "21"):
    A.on(("U301", n), ST + "VDDA", "VDDA/VREF+")
A.two("L301", "+3V3", ST + "VDDA")
A.same(("Y301", 1), ("U301", 5), "OSC_IN")
A.same(("Y301", 3), ("U301", 6), "OSC_OUT")
A.two("C308", ST + "OSC_IN", "GND")
A.two("C309", ST + "OSC_OUT", "GND")
A.two("C310", ST + "NRST", "GND")
A.two("R304", "LED_TX", "GND")
for n, t in ((1, "+3V3"), (5, "GND")):
    A.on(("J301", n), t, "SWD")
A.same(("J301", 2), ("U301", 37), "SWDIO")
A.same(("J301", 3), ("U301", 38), "SWCLK")
A.same(("J301", 4), ("U301", 7), "NRST")
for i in range(8):
    A.on(("S301", i + 1), "ADDR%d" % i if i < 7 else "CFG", "adres")
    A.on(("S301", 16 - i), "GND", "adres")
# zasilanie
A.two("R204", "+24V", "F_24V")
for r, net in (("TP201", "+24V"), ("TP202", "+5V"), ("TP203", "+3V3"), ("TP204", "GND")):
    A.on((r, 1), net, "punkt pomiarowy")
A.on(("D201", 1), "+24V", "katoda D201")
A.two("F201", "V_IN", A.of("D201", 2))
A.two("D202", A.of("D201", 2), "GND")
A.on(("C201", 1), "+24V", "plus C201")
PW = "/Zasilanie/"
for n, net in ((2, "GND"), (3, PW + "FB_5V"), (5, "+24V")):
    A.on(("U202", n), net, "LMR16006")
A.two("C209", A.of("U202", 1), A.of("U202", 6))
A.on(("D204", 1), A.of("U202", 6), "katoda D204")
A.on(("D204", 2), "GND", "anoda D204")
A.two("L201", A.of("U202", 6), "+5V")
A.two("R202", "+5V", PW + "FB_5V")
A.two("R203", PW + "FB_5V", "GND")
for n, net in ((1, "+5V"), (2, "GND"), (3, "+5V"), (5, "+3V3")):
    A.on(("U203", n), net, "U203")
# watchdog
A.two("R411", "WD_KICK", [n for n in (A.of("C405", 1), A.of("C405", 2)) if n != A.of("D405", 2)][0])
A.same(("D405", 2), ("D406", 1), "węzeł pompy")
A.on(("D405", 1), "+3V3", "katoda D405")
A.two("C406", "+3V3", A.of("D406", 2))
A.two("R408", A.of("D406", 2), A.of("Q401", 1))
A.two("R409", "+3V3", A.of("Q401", 1))
A.on(("Q401", 2), "+3V3", "emiter Q401 (BC857: 1 B, 2 E, 3 C)")
A.on(("Q401", 3), "WD_EN", "kolektor Q401")
A.two("R410", "WD_EN", "GND")
# RS-485
RSV, RSC = check_rs(A, 500, SW, "M_", "U_TXD", "U_RXD", "U_DE", 9, SW + "EKRAN")
for r, a, b in (("R509", "+3V3", "I2C_SCL"), ("R510", "+3V3", "I2C_SDA")):
    A.two(r, a, b)

# ---- zaciski wpisane ręcznie: styk 1 górnej listwy leży z prawej, styk 1 dolnej z lewej (patrząc od przodu)
S1, S2, S3 = "/Linie 1-8/", "/Linie 9-16/", "/Linie 17-24/"
for x, sieci in (("X701", [S1 + "L%d" % i for i in (8, 7, 6, 5, 4, 3, 2, 1)] + ["GND"]), ("X801", [S2 + "L%d" % i for i in (16, 15, 14, 13, 12, 11, 10, 9)] + ["GND"]),
                 ("X901", ["GND"] + [S3 + "L%d" % i for i in (17, 18, 19, 20, 21, 22, 23, 24)]),
                 ("X1101", ["U1", "U2", "U3", "U4", "GND", "DZW", "SWI", "WEW", "GND"]), ("X1201", ["V_IN", "GND", MA + "K12", MA + "KA", MA + "KB", "R1C", "R1N", "R2C", "R2N"])):
    for k, net in enumerate(sieci):
        A.on((x, k + 1), net if x != "X1101" or net == "GND" else WY_(net), "zacisk")
# ---- linie: opornik zasilający, transil, dzielnik, filtr, przełącznik (tabela: linia grupy -> wejście Y)
YP = {0: 13, 1: 14, 2: 15, 3: 12, 4: 1, 5: 5, 6: 2, 7: 4}            # karta SN74HC4851
for n in range(1, 25):
    g_ = (n - 1) // 8; sh = (S1, S2, S3)[g_]; k = (n - 1) % 8
    L_, M_ = sh + "L%d" % n, sh + "LM%d" % n
    A.two("R%d" % (1300 + n), "V_LIN", L_); A.on(("D%d" % (1300 + n), 1), L_, "katoda transila linii"); A.on(("D%d" % (1300 + n), 2), "GND", "anoda transila linii")
    A.two("R%d" % (1400 + n), L_, M_); A.two("R%d" % (1500 + n), M_, "GND"); A.two("C%d" % (1300 + n), M_, "GND")
    y = ((6, 4, 2, 1, 0, 3, 5, 7), (6, 4, 2, 1, 0, 3, 5, 7), (7, 5, 3, 0, 1, 2, 4, 6))[g_][k]
    A.on(("U%d01" % (7 + g_), YP[y]), M_, "wejście przełącznika Y%d" % y)
for u, wy in (("U701", "MUX1"), ("U801", "MUX2"), ("U901", "MUX3"), ("U1001", "MUX4")):
    for p, net in ((3, wy), (11, "MUX_A"), (10, "MUX_B"), (9, "MUX_C"), (6, "GND"), (7, "GND"), (8, "GND"), (16, "+3V3")):
        A.on((u, p), net, "74HC4851")
for y, net in enumerate(("M_24V", PO + "M_LIN", PO + "M_CZ", PO + "M_SYG", "O_DZW", "O_SWI", "O_WEW", "M_5V")):
    A.on(("U1001", YP[y]), net, "pomiar pomocniczy Y%d" % y)
for hi, lo, src, m in (("R1001", "R1002", "V_LIN", "M_LIN"), ("R1003", "R1004", "V_CZ", "M_CZ"), ("R1005", "R1006", "V_SYG", "M_SYG")):
    A.two(hi, src, PO + m); A.two(lo, PO + m, "GND")
# ---- ekspander TCA9555 (karta: 4-11 P00-P07, 13-20 P10-P17)
for p, net in list(enumerate(["ADDR%d" % i for i in range(7)] + ["CFG"], 4)) + list(enumerate(("CZ1_ZAL", "CZ2_ZAL", "CZ3_ZAL", "CZ4_ZAL", "SEL", "SEH", "P1_ZAL", "P2_ZAL"), 13)) + [(1, "EXP_INT"), (22, "I2C_SCL"), (23, "I2C_SDA"), (24, "+3V3"), (12, "GND"), (21, "GND"), (2, "GND"), (3, "GND")]:
    A.on(("U1002", p), net, "TCA9555 (adres 0x20)")
A.two("R1009", "+3V3", "EXP_INT"); A.two("R1007", "P1_ZAL", "GND"); A.two("R1008", "P2_ZAL", "GND")
for k in range(4):
    A.on(("RN1001", 8 - k), "+3V3", "domyślnie włączone zasilanie czujek"); A.on(("RN1001", k + 1), "CZ%d_ZAL" % (k + 1), "domyślnie włączone zasilanie czujek")
    A.on(("RN1101", k + 1), "GND", "syreny domyślnie wyłączone"); A.on(("RN1101", 8 - k), ("S_DZW", "S_SWI", "S_WEW", "GND")[k], "syreny domyślnie wyłączone")
# ---- klucze TPS4H160B (karta TI SLVSCV8E, wersja B)
for u, vs, cl, is_, flt, wej, wyj in (("U1101", "V_CZ", WY + "CL_CZ", WY + "IS_CZ", "FLT_CZ", ("CZ4_ZAL", "CZ3_ZAL", "CZ2_ZAL", "CZ1_ZAL"), ("U4", "U3", "U2", "U1")),
                                       ("U1102", "V_SYG", WY + "CL_SYG", WY + "IS_SYG", "FLT_SYG", ("GND", WY + "ZW", WY + "ZS", WY + "ZD"), (None, "WEW", "SWI", "DZW"))):
    for p, net in [(p, vs) for p in (20, 21, 22, 23)] + [(p, "GND") for p in (1, 12, 13, 29)] + [(14, "+3V3"), (7, "SEH"), (8, "SEL"), (9, flt), (10, is_), (11, cl)] + list(zip((3, 4, 5, 6), wej)):
        A.on((u, p), net, "TPS4H160B")
    for w, (p, q) in zip(wyj, ((28, 27), (26, 25), (18, 17), (16, 15))):
        if w:
            A.on((u, p), WY_(w), "wyjście"); A.on((u, q), WY_(w), "wyjście")
for d, w in ((1101, "U1"), (1102, "U2"), (1103, "U3"), (1104, "U4"), (1105, "DZW"), (1106, "SWI"), (1107, "WEW")):
    A.on(("D%d" % d, 1), WY_(w), "katoda transila wyjścia"); A.on(("D%d" % d, 2), "GND", "anoda transila wyjścia")
A.two("R1101", WY + "CL_CZ", "GND"); A.two("R1102", WY + "IS_CZ", "GND"); A.two("R1103", WY + "IS_CZ", "CS_CZ"); A.two("R1104", "CS_CZ", "GND"); A.two("R1105", "+3V3", "FLT_CZ")
A.two("R1106", WY + "CL_SYG", "GND"); A.two("R1107", WY + "IS_SYG", "GND"); A.two("R1108", WY + "IS_SYG", "CS_SYG"); A.two("R1109", "CS_SYG", "GND"); A.two("R1110", "+3V3", "FLT_SYG")
for i, w in enumerate(("DZW", "SWI", "WEW")):
    A.two("R%d" % (1111 + i), "V_SYG", WY_(w)); A.two("R%d" % (1114 + i), WY_(w), "O_" + w); A.two("R%d" % (1117 + i), "O_" + w, "GND")
for p, net in ((1, "S_DZW"), (2, "WD_EN"), (3, WY + "ZD"), (4, "S_SWI"), (5, "WD_EN"), (6, WY + "ZS"), (9, "S_WEW"), (10, "WD_EN"), (8, WY + "ZW"), (12, "GND"), (13, "GND"), (7, "GND"), (14, "+3V3")):
    A.on(("U1103", p), net, "74LVC08 (syrena tylko przy żywym programie)")
for i in (1, 2):
    k = "K110%d" % i; kc = WY + "KC%d" % i
    for p, net in ((1, "+5V"), (8, kc), (3, "R%dC" % i), (4, "R%dN" % i)):
        A.on((k, p), net, "przekaźnik (1, 8 cewka; 3 wspólny, 4 zwierny)")
    for p, net in ((1, "P%d_ZAL" % i), (2, WY + "K_MASA"), (3, kc)):
        A.on(("Q110%d" % i, p), net, "AO3400A (1 G, 2 S, 3 D)")
    A.on(("D%d" % (1107 + i), 1), "+5V", "dioda cewki, katoda"); A.on(("D%d" % (1107 + i), 2), kc, "dioda cewki, anoda")
    A.two("D%d" % (1203 + i), "R%dC" % i, "R%dN" % i)
for p, net in ((1, "WD_EN"), (2, "GND"), (3, WY + "K_MASA")):
    A.on(("Q1103", p), net, "watchdog odcina cewki")
# ---- tor 24 V i przetwornica 12 V (karta TPS54560B: 1 BOOT, 2 VIN, 3 EN, 4 RT, 5 FB, 6 COMP, 7 GND, 8 SW, 9 pole)
VF_ = A.of("D602", 2)
A.two("F601", "V_IN", VF_); A.two("D601", VF_, "GND"); A.on(("D602", 1), "+24VP", "katoda blokady polaryzacji")
sw_ = A.of("U601", 8)
for p, net in ((2, "+24VP"), (3, Z12 + "EN_12V"), (4, Z12 + "RT"), (5, Z12 + "FB_12V"), (6, Z12 + "COMP"), (7, "GND"), (9, "GND")):
    A.on(("U601", p), net, "TPS54560B")
A.two("C606", A.of("U601", 1), sw_); A.on(("D603", 1), sw_, "katoda"); A.on(("D603", 2), "GND", "anoda"); A.two("L601", sw_, "+12V")
A.two("R601", "+24VP", Z12 + "EN_12V"); A.two("R602", Z12 + "EN_12V", "GND"); A.two("R603", Z12 + "RT", "GND"); A.two("R605", "+12V", Z12 + "FB_12V"); A.two("R606", Z12 + "FB_12V", "GND")
A.two("R604", Z12 + "COMP", A.of("C604", 1)); A.on(("C604", 2), "GND", "kompensacja"); A.two("C605", Z12 + "COMP", "GND")
for j, net in (("J601", "V_CZ"), ("J602", "V_SYG")):
    for p, q in ((1, "+12V"), (2, net), (3, "+24VP")):
        A.on((j, p), q, "zworka napięcia")
A.on(("D604", 2), "+12V", "anoda diody linii"); A.on(("D604", 1), "V_LIN", "katoda diody linii"); A.on(("TP601", 1), "+12V", "punkt")
A.on(("C601", 1), "+24VP", "plus C601")
# ---- magistrala alarmowa (THVD2410: 1 R, 2 /RE, 3 DE, 4 D, 5 GND, 6 A, 7 B, 8 VCC)
for p, net in ((1, "K_RXD"), (2, "K_DE"), (3, "K_DE"), (4, "K_TXD"), (5, "GND"), (6, MA + "KA"), (7, MA + "KB"), (8, "+3V3")):
    A.on(("U1201", p), net, "THVD2410")
A.two("R1201", "K_DE", "GND"); A.two("R1202", "+3V3", "K_TXD"); A.two("R1203", "+3V3", "K_RXD"); A.two("D1201", MA + "KA", "GND"); A.two("D1202", MA + "KB", "GND")
A.two("F1202", MA + "KA", A.of("J1201", 1)); A.two("R1204", A.of("J1201", 2), MA + "KB"); A.two("F1201", "+12V", MA + "K12F"); A.on(("D1206", 2), MA + "K12F", "anoda blokady 24 V"); A.on(("D1206", 1), MA + "K12", "katoda blokady 24 V"); A.two("R1120", WY + "WOLNE", "GND"); A.on(("U1102", 27), WY + "WOLNE", "wolne wyjście"); A.on(("U1102", 28), WY + "WOLNE", "wolne wyjście"); A.on(("D1203", 1), MA + "K12", "katoda"); A.on(("D1203", 2), "GND", "anoda")
WF_ = "/Watchdog i front/"
for r, a, b in (("R401", "F_SCK", "FF_SCK"), ("R402", "F_SDI", "FF_SDI"), ("R406", "WD_EN", "FF_OK"), ("F401", "+3V3", "F_3V3"), ("F402", "+5V", "F_5V"), ("R421", "LED_RUN", "FF_RUN"), ("R422", "LED_TX", "FF_TX"), ("R423", "LED_RX", "FF_RX"), ("R424", "LED_ERR", "FF_ERR")):
    A.two(r, a, WF_ + b)
A.two("R425", "WD_EN", "WD_OK")
A.two("R206", "+24V", "M_24V"); A.two("R207", "M_24V", "GND"); A.two("R208", "+5V", "M_5V"); A.two("R209", "M_5V", "GND")
A.on(("D205", 1), "V_IN", "katoda diody złej polaryzacji")
A.two("R205", "REV_K", A.of("D205", 2))
for r_, net_ in (("TP205", "U_TXD"), ("TP206", "U_RXD"), ("TP207", ST + "NRST"), ("TP401", "WD_EN"), ("TP501", SW + "M_5V"), ("TP502", SW + "M_0V")):
    A.on((r_, 1), net_, "punkt pomiarowy")

# ============================== FRONT04 ==============================
P = Net("FRONT04")
W, X_, XO = "/Taśma i diody stanu/", "", "/Diody ogólne i zasilanie diod/"
P.common(nc_ok={("U207", "11"), ("U207", "12")}, flagged={"+3V3", "GND", "+5V", "LED_5V"}, barrier={}, seeds={"sterownik": "GND"})
# taśma wpisana ręcznie: styk n na SEC01 = styk 21 - n na froncie (złącze frontu od spodu, taśma typu A)
for n, a, b in ((1, WF_ + "F_3V3", "+3V3"), (2, "GND", "GND"), (3, WF_ + "FF_SCK", "F_SCK"), (4, "GND", "GND"), (5, WF_ + "FF_SDI", "F_SDI"), (6, "GND", "GND"),
                (7, WF_ + "FF_OK", "F_OK"), (8, WF_ + "FF_RUN", W + "LED_RUN"), (9, "GND", "GND"), (10, WF_ + "F_5V", "+5V"), (11, WF_ + "F_5V", "+5V"), (12, "GND", "GND"),
                (13, WF_ + "FF_TX", W + "LED_TX"), (14, WF_ + "FF_RX", W + "LED_RX"), (15, WF_ + "FF_ERR", W + "LED_ERR"), (16, "F_24V", W + "F_24V"), (17, "GND", "GND"),
                (18, "REV_K", "REV_K"), (19, "GND", "GND"), (20, WF_ + "F_3V3", "+3V3")):
    A.on(("J401", n), a, "taśma frontu")
    P.on(("J201", 21 - n), b, "taśma frontu")
A.on(("J401", "MP"), "GND", "taśma frontu")
P.on(("J201", "MP"), "GND", "taśma frontu")
for d, r, a, k in ((233, None, W + "F_24V", "GND"), (234, 201, W + "LED_RUN", W + "K_OK"), (235, 202, W + "LED_TX", W + "K_OK"), (236, 203, W + "LED_RX", W + "K_OK"), (237, 204, "+3V3", W + "K_ERR")):
    P.on(("D%d" % d, 1), k, "katoda diody stanu")
    P.two("R%d" % r, a, P.of("D%d" % d, 2)) if r else P.on(("D%d" % d, 2), a, "anoda")
for q, g_, d in (("Q201", "F_OK", "OE_N"), ("Q202", "F_OK", "K_OK"), ("Q203", "OE_N", "K_ERR"), ("Q204", "LED_ERR", "K_ERR")):
    P.on((q, 1), g_ if g_ == "F_OK" else W + g_, "bramka")
    P.on((q, 2), "GND", "źródło")
    P.on((q, 3), W + d, "dren")
P.two("R205", "+3V3", W + "OE_N")
P.two("R206", "F_OK", "GND")
P.two("R207", W + "LED_ERR", "GND")
# diody RGB (piny z kart TI SBVS181A i Everlight DSE-0008393)
P.on(("U201", 9), "F_SDI", "początek łańcucha")
P.on(("U201", 10), "F_SCK", "zegar")
for m in range(1, 7):
    P.same(("U20%d" % m, 11), ("U20%d" % (m + 1), 10), "zegar"); P.same(("U20%d" % m, 12), ("U20%d" % (m + 1), 9), "łańcuch danych")
for m in range(7):
    u = "U%d" % (201 + m)
    for p, net in ((19, "+3V3"), (20, "+3V3"), (2, "GND"), (21, "GND")):
        P.on((u, p), net, "TLC59711")
    P.two("R%d" % (211 + m), P.of(u, 1), "GND")
    for i, b_ in enumerate((3, 6, 13, 16)):
        d = "D%d" % (201 + 4 * m + i)
        for k, (anoda, katoda) in enumerate(((5, 2), (4, 1), (6, 3))):          # R, G, B
            P.on((d, anoda), X_ + "LED_5V", "anoda RGB")
            P.same((d, katoda), (u, b_ + k), "katoda RGB -> wyjście")
for q, net in ((1, XO + "LED_G"), (2, "+5V"), (3, X_ + "LED_5V")):
    P.on(("Q205", q), net, "AO3401A (1 G, 2 S, 3 D)")
for q, net in ((1, "F_OK"), (2, "GND"), (3, XO + "LED_G")):
    P.on(("Q206", q), net, "BSS138")
P.two("R209", "+5V", XO + "LED_G")
P.on(("D241", 2), "GND", "anoda diody złej polaryzacji zasilania"); P.on(("D241", 1), "REV_K", "katoda")
P.two("R210", "GND", "REV_K")
for r_, net_ in (("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND")):
    P.on((r_, 1), net_, "punkt serwisowy")

# ============================== kontrole niezależne od generatora ==============================
# Funkcje wyprowadzeń STM32G431CB LQFP48 wpisane ręcznie; dodatkowo porównane z biblioteką KiCada.
MCU = {"8": ("MUX1", "ADC1_IN1"), "9": ("MUX2", "ADC1_IN2"), "10": ("LED_ERR", None), "11": ("LED_RX", None), "12": ("MUX3", "ADC2_IN17"), "13": ("F_SCK", "SPI1_SCK"), "14": ("MUX4", "ADC2_IN3"), "15": ("F_SDI", "SPI1_MOSI"),
       "16": ("CS_CZ", "ADC1_IN15"), "17": ("CS_SYG", "ADC1_IN12"), "18": ("WD_KICK", None), "22": ("K_TXD", "USART3_TX"), "25": ("K_RXD", "USART3_RX"), "26": ("MUX_A", None), "27": ("MUX_B", None), "28": ("K_DE", "USART3_DE"), "29": ("MUX_C", None),
       "30": ("LED_RUN", None), "31": ("U_TXD", "USART1_TX"), "32": ("U_RXD", "USART1_RX"), "33": ("EXP_INT", None), "34": ("U_DE", "USART1_DE"), "39": ("I2C_SCL", "I2C1_SCL"), "40": ("S_DZW", None), "41": ("S_WEW", None), "42": ("S_SWI", None),
       "44": ("I2C_SDA", "I2C1_SDA"), "45": ("LED_TX", None), "46": ("FLT_CZ", None), "2": ("WD_OK", None), "3": ("FLT_SYG", None)}
lib = open("/usr/share/kicad/symbols/MCU_ST_STM32G4.kicad_sym", encoding="utf-8").read()
sym = lib[lib.index('(symbol "STM32G431CBTx"'):]
sym = sym[:sym.index('\n  (symbol "', 10)]
ext = re.search(r'\(extends "([^"]+)"', sym)
if ext:
    sym = lib[lib.index('(symbol "%s"' % ext.group(1)):]
    sym = sym[:sym.index('\n  (symbol "', 10)]
for pin, (net, af) in MCU.items():
    A.on(("U301", pin), net, "MCU wyprowadzenie %s" % pin)
    if af:
        blk = [b for b in sym.split("(pin ")[1:] if re.search(r'\(number "%s"' % pin, b)][0]
        if af not in blk:
            A.err("MCU: wyprowadzenie %s nie ma funkcji %s w bibliotece" % (pin, af))

VAL_A = {"R411": "1k", "R408": "47k", "R409": "220k", "R410": "10k", "C405": "100nF", "C406": "1uF", "R401": "220R", "R402": "220R", "R406": "100k", "R421": "330R", "R422": "330R", "R423": "330R", "R424": "330R", "R425": "47k", "F401": "PTC 0,35A",
         "R509": "4k7", "R510": "4k7", "R304": "10k", "R205": "4k7", "R206": "150k", "R207": "10k", "R208": "10k", "R209": "10k", "C402": "10uF", "F402": "PTC 0,35A", "C401": "10uF",
         "R201": "1k5", "R202": "54k9", "R203": "10k", "R204": "10k", "C201": "47uF/50V", "C202": "22uF", "C203": "22uF",
         "C204": "1uF", "C205": "10uF", "C207": "2,2uF/100V", "C208": "2,2uF/100V", "C209": "100nF", "C308": "12pF", "C309": "12pF", "L201": "33uH",
         "Q401": "BC857B", "U203": "AP2112K-3.3", "U202": "LMR16006X", "D204": "SS110", "D201": "SS110", "D202": "SMAJ30CA", "F201": "MF-SM030", "L301": "600R@100MHz"}
VAL_A.update(RSV)
VAL_A.update({"R601": "887k", "R602": "76k8", "R603": "243k", "R604": "10k", "R605": "143k", "R606": "10k2", "C601": "330uF/50V", "C602": "4,7uF", "C603": "4,7uF", "C604": "10nF", "C605": "47pF", "C606": "100nF", "C610": "1uF", "L601": "22uH", "U601": "TPS54560B",
              "D601": "SMCJ28CA", "D602": "SK510", "D603": "B560C", "D604": "SS110 FL", "F601": "T3A", "R1001": "100k", "R1002": "33k", "R1003": "100k", "R1004": "10k", "R1005": "100k", "R1006": "10k", "R1007": "10k", "R1008": "10k", "R1009": "10k",
              "RN1001": "4x10k", "RN1101": "4x10k", "U1002": "TCA9555PWR", "U1101": "TPS4H160B", "U1102": "TPS4H160B", "U1103": "74LVC08A", "R1101": "3k3", "R1106": "1k5", "R1102": "1k", "R1107": "820R", "R1120": "10k", "D1206": "SS110 FL", "U1201": "THVD2410", "R1204": "100R 2W", "F1202": "PTC 50mA 60V", "F1201": "MF-MSMF030",
              "C1101": "4,7uF", "C1104": "4,7uF", "C1103": "10nF", "C1106": "10nF", "K1101": "G6K-2F-Y 5VDC", "K1102": "G6K-2F-Y 5VDC", "J601": "CZUJKI 12/24 V", "J602": "SYRENY 12/24 V", "J1201": "TERMINATOR"})
CAP_A = {"C201": ("+24V", "GND"), "C207": ("+24V", "GND"), "C208": ("+24V", "GND"), "C202": ("+5V", "GND"), "C203": ("+5V", "GND"),
         "C204": ("+5V", "GND"), "C205": ("+3V3", "GND"), "C206": ("+3V3", "GND"), "C306": (ST + "VDDA", "GND"), "C307": (ST + "VDDA", "GND"), "C401": (WF_ + "F_3V3", "GND"), "C402": (WF_ + "F_5V", "GND"), "C210": ("M_24V", "GND"), "C211": ("M_5V", "GND")}
CAP_A.update({c: ("+3V3", "GND") for c in ("C301", "C302", "C303", "C304", "C305", "C701", "C801", "C901", "C1001", "C1005", "C1110", "C1201")})
CAP_A.update({"C602": ("+24VP", "GND"), "C603": ("+24VP", "GND"), "C601": ("+24VP", "GND"), "C607": ("+12V", "GND"), "C608": ("+12V", "GND"), "C609": ("+12V", "GND"), "C610": ("V_LIN", "GND"), "C1002": (PO + "M_LIN", "GND"), "C1003": (PO + "M_CZ", "GND"), "C1004": (PO + "M_SYG", "GND"),
              "C1101": ("V_CZ", "GND"), "C1102": ("V_CZ", "GND"), "C1104": ("V_SYG", "GND"), "C1105": ("V_SYG", "GND"), "C1103": ("CS_CZ", "GND"), "C1106": ("CS_SYG", "GND"), "C1107": ("O_DZW", "GND"), "C1108": ("O_SWI", "GND"), "C1109": ("O_WEW", "GND"),
              **{"C%d" % (1300 + n): (((S1, S2, S3)[(n - 1) // 8]) + "LM%d" % n, "GND") for n in range(1, 25)}})
CAP_A.update(RSC)
A.on(("D203", 1), "GND", "katoda diody")
A.two("R201", "+5V", A.of("D203", 2))
VAL_P = {"R201": "680R", "R202": "680R", "R203": "680R", "R204": "1k", "R205": "10k", "R206": "1M", "R207": "100k", "C205": "10uF", "R209": "100k", "R210": "100k", "C207": "10uF", "C208": "10uF", "C209": "10uF", **{"R%d" % (210 + i): "20k" for i in range(1, 8)}, **{"C%d" % (210 + i): "1uF" for i in range(1, 8)}}
CAP_P = {c: ("+3V3", "GND") for c in ["C205"] + ["C%d" % (210 + i) for i in range(1, 8)]}
CAP_P.update({"C207": (X_ + "LED_5V", "GND"), "C209": (X_ + "LED_5V", "GND"), "C208": ("+5V", "GND")})

# wartości pozostałych elementów, wpisane ręcznie
REST = {"SEC01": [("C30[1-4]|C307|C310|C206|C21[01]|C[789]01|C1001|C100[2-5]|C110[25789]|C1110|C1201|C13[012]\\d", "100nF"), ("C305", "10uF"), ("C306", "1uF"), ("C60[789]", "22uF/25V"), ("D203", "zielona"), ("D40[56]|D110[89]", "1N4148WS"), ("D205", "BAV21WS"), ("TP205", "TXD"), ("TP206", "RXD"), ("TP207", "NRST"), ("TP401", "WD_EN"),
                    ("TP501", "5V BUS"), ("TP502", "0V BUS"), ("TP601", "+12V"), ("U301", "STM32G431CBT6"), ("Y301", "8 MHz"), ("S301", "ADRES"), ("J301", "SWD"), ("J401", "FRONT04 J201"), ("TP201", "+24V"), ("TP202", "+5V"), ("TP203", "+3V3"), ("TP204", "GND"),
                    ("R13[012]\\d", "2k2"), ("R14[012]\\d", "100k"), ("R15[012]\\d", "33k"), ("D13[012]\\d|D110[1-7]|D1203", "SMF30A"), ("D120[1245]", "SMAJ30CA"), ("U[789]01|U1001", "74HC4851"), ("R110[34589]|R111[0123789]|R120[123]", "10k"), ("R111[456]", "100k"),
                    ("Q110[123]", "AO3400A"), ("X701", "LINIE 1-8"), ("X801", "LINIE 9-16"), ("X901", "LINIE 17-24"), ("X1101", "CZUJKI I SYRENY"), ("X1201", "ZASILANIE, MAGISTRALA, PRZEKAŹNIKI")],
        "FRONT04": [("D20[1-9]|D21\\d|D22[0-4]", None), ("D225", "RGB1"), ("D226", "RGB2"), ("D227", "RGB3"), ("D228", "RGB4"), ("D233|D234|D236", "zielona"), ("D235", "żółta"), ("D237", "czerwona"), ("Q20[12346]", "BSS138"), ("Q205", "AO3401A"), ("U20[1-7]", "TLC59711"), ("D241", "REV 24V"),
                    ("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"), ("J201", "SEC01 J401")]}
DNP = {"SEC01": set(), "FRONT04": set()}
for i in range(1, 25):
    if P.comps["D%d" % (200 + i)]["value"] != "L%d" % i:
        P.err("opis diody linii %d" % i)
# typ -> (obudowa, wartość) z kart katalogowych
KAT = {"MF-MSMF030-2": "Fuse_1812", "XAL7070-223MEC": "L_Coilcraft_XAL7070-XXX", "SMF30A": "D_SOD-123F", "SN74HC4851PWR": "TSSOP-16_4.4x5", "TPS4H160BQPWPRQ1": "HTSSOP-28-1EP_4.4x9.7", "74LVC08APW": "TSSOP-14_4.4x5", "AO3400A": "SOT-23", "THVD2410DR": "SOIC-8_3.9x4.9", "TCA9555PWR": "TSSOP-24_4.4x7.8", "DMN6068SE-13": "SOT-223-3_TabPin2", "ADS1115IDGSR": "VSSOP-10_3x3", "74HCT595PW": "TSSOP-16_4.4x5", "SMAJ30A": "D_SMA", "DMP6023LFGQ-7": "Diodes_PowerDI3333-8", "BZT52C12S": "D_SOD-323", "SS110 (SOD-123FL)": "D_SOD-123F", "TLC59711PWPR": "HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.75x3.43", "LP5012PWR": "TSSOP-24_4.4x7.8", "61-238/RSGCBKC-B02/ET": "LED_RGB_61-238", "ADS1015IDGSR": "VSSOP-10_3x3", "74HC595PW": "TSSOP-16_4.4x5", "STM32G431CBT6": "LQFP-48_7x7", "TLP291-4(GB-TP,E)": "SOP-16_4.55x10.3", "TLP291(GB-TP,E)": "SOIC-4_4.55x2.6", "TCA9555PWR": "TSSOP-24_4.4x7.8", "ISO808A": "ISO808A_PowerSO-36",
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
        v = re.match(r"([\d,]+)([RkMm]|uF|nF|pF)(\d*)", c["value"].split(" ")[0])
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
    m = re.fullmatch(r"(\d+)([RkM])(\d*)", v.split(" ")[0])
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
        if len(d) == 2:
            up, dn_ = [1 / sum(1 / q for q in d[k]) for k in ("+3V3", "GND")]
            k = dn_ / (up + dn_)
            if 0.2 < k < 0.8:
                N.err("POZIOM %s: dzielnik %.2f x 3,3 V" % (net, k))


# zatwierdzona lista oznaczenie -> [typ, footprint]; zmiana części wymaga świadomego odświeżenia: python3 checks.py --zatwierdz
TYPY_PLIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "typy.json")
if "--zatwierdz" in sys.argv:
    json.dump({N.prj: {r: [c["props"].get("Typ", ""), c["fp"]] for r, c in sorted(N.comps.items())} for N in (A, P)}, open(TYPY_PLIK, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
TYPY = json.load(open(TYPY_PLIK, encoding="utf-8"))

OWN = {"SEC01": ("C209", "C308", "C309", "C310", "C405", "C406", "C604", "C605", "C606"), "FRONT04": ()}
for N, vals, caps in ((A, VAL_A, CAP_A), (P, VAL_P, CAP_P)):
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
            elif hit[0] is not None and c["value"] != hit[0]:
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

if errors:
    print("BŁĘDY (%d):" % len(errors))
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("WSZYSTKIE KONTROLE ZALICZONE")
