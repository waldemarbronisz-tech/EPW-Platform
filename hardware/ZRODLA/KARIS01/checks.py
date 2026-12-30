"""Kontrola odbiorcza KARIS01 rev. B i FRONT03 rev. A oraz zgodności taśmy między nimi.
Uruchomienie: python3 checks.py (po karis01.py i front03.py). Kod wyjścia != 0 przy błędach."""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from karis01 import FREE, PINMAP  # noqa: E402
from ksch import symbol_pins  # noqa: E402

WORK = "/home/claude/work/revln"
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
    for k, net in enumerate((a, b, g, a, b, g, fe)):      # styk 1 = lewy skrajny, 8 i 9 wolne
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


A = Net("KARIS01")
pinno = {p["name"]: n for n, p in symbol_pins("MCU_ST_STM32G4:STM32G431CBTx").items()}
SW, ST, ZC, PT = "/Komunikacja RS-485/", "/Sterownik/", "/Zaciski i zasilanie czujników/", "/Przetworniki i wybór trybu/"
A.common(nc_ok={("U301", pinno[n]) for n in FREE} | {("U203", "4"), ("U502", "4"), ("U501", "6"), ("U501", "11"), ("U202", "4"), ("U903", "9"), ("X601", "7"), ("X501", "8"), ("X501", "9")},
         flagged={"+24V", "+3V3", "GND", "+5V", "V_IN", ST + "VDDA", SW + "M_0V"},
         barrier=dict(list(rs_barrier(500).items()) + [("X501", [{"1", "2", "3", "4", "5", "6"}, {"7"}])] + [(r, [{"1"}, {"2"}]) for r in ("R508", "C507")]),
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
for q, net in ((1, "WD_EN"), (2, "MODE_OE_N"), (3, PT + "OE5")):
    A.on(("Q901", q), net, "zezwolenie boczników: BSS138 (1 G, 2 S, 3 D)")
for r, a, b in (("R509", "+3V3", "I2C_SCL"), ("R510", "+3V3", "I2C_SDA"), ("R901", "+3V3", "ADC_RDY1"), ("R902", "+3V3", "ADC_RDY2"), ("R903", "+5V", PT + "OE5")):
    A.two(r, a, b)

# zaciski wpisane ręcznie: styk 1 górnej listwy leży z prawej, styk 1 dolnej z lewej (patrząc od przodu)
for x, sieci in (("X701", ("GND", "AI3", ZC + "S3_24V", "GND", "AI2", ZC + "S2_24V", "GND", "AI1", ZC + "S1_24V")),
                 ("X801", ("GND", "AI6", ZC + "S6_24V", "GND", "AI5", ZC + "S5_24V", "GND", "AI4", ZC + "S4_24V")),
                 ("X601", (ZC + "S7_24V", "AI7", "GND", ZC + "S8_24V", "AI8", "GND", None, "V_IN", "GND"))):
    for k, net in enumerate(sieci):
        if net:
            A.on((x, k + 1), net, "zacisk")
A.on(("D206", 2), "V_IN", "anoda diody czujników"); A.on(("D206", 1), ZC + "+24VS", "katoda diody czujników")
A.two("D207", "V_IN", "GND")
A.on(("D208", 1), ZC + "+24VS", "katoda transila"); A.on(("D208", 2), "GND", "anoda transila")
A.two("R210", ZC + "+24VS", "M_24VS_ADC"); A.two("R211", "M_24VS_ADC", "GND")
for ch in range(1, 9):
    n, sh = 1000 + 100 * ch, "/Kanały AI1-AI4/" if ch < 5 else "/Kanały AI5-AI8/"
    N_, SR = sh + "N%d" % ch, sh + "SR%d" % ch
    A.two("F%d" % (600 + ch), ZC + "+24VS", ZC + "S%d_24V" % ch)
    A.two("F%d" % (n + 1), "AI%d" % ch, N_)
    A.on(("D%d" % (n + 1), 1), N_, "katoda transila wejścia"); A.on(("D%d" % (n + 1), 2), "GND", "anoda transila wejścia")
    q, t = "Q%d" % (n + 1), "Q%d" % (n + 2)
    mid = [v for v in (A.of("R%d" % (n + 1), 1), A.of("R%d" % (n + 1), 2)) if v != N_][0]
    A.two("R%d" % (n + 1), N_, mid); A.two("R%d" % (n + 2), mid, A.of(q, 2))
    A.on((q, 1), "BR%d" % ch, "bramka (SOT-223: 1 G, 2 D, 3 S)"); A.on((q, 3), SR, "źródło")
    A.two("R%d" % (n + 3), SR, "GND")
    A.on((t, 3), "BR%d" % ch, "kolektor ogranicznika (BC847: 1 B, 2 E, 3 C)"); A.on((t, 2), "GND", "emiter ogranicznika")
    A.two("R%d" % (n + 4), SR, A.of(t, 1))
    A.two("R%d" % (n + 5), N_, "AM%d" % ch); A.two("R%d" % (n + 6), "AM%d" % ch, "GND"); A.two("C%d" % (n + 1), "AM%d" % ch, "GND")
    u, k = ("U901", ch - 1) if ch < 5 else ("U902", ch - 5)
    A.on((u, 4 + k), "AM%d" % ch, "wejście ADS1115 (4-7 = AIN0-3)")
    rg, rd = ("RN901", "RN903") if ch < 5 else ("RN902", "RN904")
    A.same(("U903", ("15", "1", "2", "3", "4", "5", "6", "7")[ch - 1]), (rg, 8 - k), "bit trybu -> opornik bramki")
    A.on((rg, k + 1), "BR%d" % ch, "opornik bramki -> bramka")
    A.same((rg, 8 - k), (rd, 8 - k), "bit trybu -> ściąganie"); A.on((rd, k + 1), "GND", "ściąganie")
for u, adr, rdy in (("U901", "GND", "ADC_RDY1"), ("U902", "+3V3", "ADC_RDY2")):
    for p, net in ((1, adr), (2, rdy), (3, "GND"), (8, "+3V3"), (9, "I2C_SDA"), (10, "I2C_SCL")):
        A.on((u, p), net, "ADS1115")
for p, net in ((16, "+5V"), (8, "GND"), (10, "+5V"), (13, PT + "OE5"), (14, "MODE_SDI"), (11, "MODE_CLK"), (12, "MODE_LATCH")):
    A.on(("U903", p), net, "74HCT595")
WF_ = "/Watchdog i front/"
for r, a, b in (("R401", "F_SCK", "FF_SCK"), ("R402", "F_SDI", "FF_SDI"), ("R406", "WD_EN", "FF_OK"), ("F401", "+3V3", "F_3V3"), ("F402", "+5V", "F_5V"), ("R421", "LED_RUN", "FF_RUN"), ("R422", "LED_TX", "FF_TX"), ("R423", "LED_RX", "FF_RX"), ("R424", "LED_ERR", "FF_ERR")):
    A.two(r, a, WF_ + b)
A.two("R425", "WD_EN", "WD_OK")
A.two("R206", "+24V", "M_24V_ADC"); A.two("R207", "M_24V_ADC", "GND"); A.two("R208", "+5V", "M_5V_ADC"); A.two("R209", "M_5V_ADC", "GND")
A.on(("D205", 1), "V_IN", "katoda diody złej polaryzacji")
A.two("R205", "REV_K", A.of("D205", 2))
for r_, net_ in (("TP205", "U_TXD"), ("TP206", "U_RXD"), ("TP207", ST + "NRST"), ("TP401", "WD_EN"), ("TP501", SW + "M_5V"), ("TP502", SW + "M_0V")):
    A.on((r_, 1), net_, "punkt pomiarowy")

# ============================== FRONT03 ==============================
P = Net("FRONT03")
W, X_ = "/Taśma i diody stanu/", "/Diody RGB/"
P.common(nc_ok={("U203", "11"), ("U203", "12")}, flagged={"+3V3", "GND", "+5V"}, barrier={}, seeds={"sterownik": "GND"})
# taśma wpisana ręcznie: styk n na KARIS01 = styk 21 - n na froncie (złącze frontu od spodu, taśma typu A)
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
P.on(("U201", 10), "F_SCK", "zegar"); P.same(("U201", 11), ("U202", 10), "zegar"); P.same(("U202", 11), ("U203", 10), "zegar"); P.same(("U201", 12), ("U202", 9), "łańcuch"); P.same(("U202", 12), ("U203", 9), "łańcuch")
for m in range(3):
    u = "U%d" % (201 + m)
    for p, net in ((19, "+3V3"), (20, "+3V3"), (2, "GND"), (21, "GND")):
        P.on((u, p), net, "TLC59711")
    P.two("R%d" % (211 + m), P.of(u, 1), "GND")
    for i, b_ in enumerate((3, 6, 13, 16)):
        d = "D%d" % (201 + 4 * m + i)
        for k, (anoda, katoda) in enumerate(((5, 2), (4, 1), (6, 3))):          # R, G, B
            P.on((d, anoda), X_ + "LED_5V", "anoda RGB")
            P.same((d, katoda), (u, b_ + k), "katoda RGB -> wyjście")
for q, net in ((1, X_ + "LED_G"), (2, "+5V"), (3, X_ + "LED_5V")):
    P.on(("Q205", q), net, "AO3401A (1 G, 2 S, 3 D)")
for q, net in ((1, "F_OK"), (2, "GND"), (3, X_ + "LED_G")):
    P.on(("Q206", q), net, "BSS138")
P.two("R209", "+5V", X_ + "LED_G")
P.on(("D221", 2), "GND", "anoda diody złej polaryzacji zasilania"); P.on(("D221", 1), "REV_K", "katoda")
P.two("R210", "GND", "REV_K")
for r_, net_ in (("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND")):
    P.on((r_, 1), net_, "punkt serwisowy")

# ============================== kontrole niezależne od generatora ==============================
# Funkcje wyprowadzeń STM32G431CB LQFP48 wpisane ręcznie; dodatkowo porównane z biblioteką KiCada.
MCU = {"31": ("U_TXD", "USART1_TX"), "32": ("U_RXD", "USART1_RX"), "34": ("U_DE", "USART1_DE"), "27": ("MODE_CLK", "SPI2_SCK"), "29": ("MODE_SDI", "SPI2_MOSI"), "39": ("I2C_SCL", "I2C1_SCL"), "44": ("I2C_SDA", "I2C1_SDA"),
       "13": ("F_SCK", "SPI1_SCK"), "15": ("F_SDI", "SPI1_MOSI"), "26": ("MODE_LATCH", None), "25": ("MODE_OE_N", None), "22": ("WD_KICK", None), "16": ("M_24V_ADC", "ADC1_IN15"), "12": ("M_24VS_ADC", "ADC2_IN17"),
       "45": ("LED_TX", None), "17": ("ADC_RDY1", None), "18": ("ADC_RDY2", None),
       "30": ("ADDR0", None), "33": ("ADDR1", None), "40": ("ADDR2", None), "42": ("ADDR3", None), "46": ("ADDR4", None), "41": ("ADDR5", None), "43": ("ADDR6", None), "3": ("CFG", None), "2": ("WD_OK", None),
       "8": ("LED_RUN", None), "9": ("M_5V_ADC", "ADC1_IN2"), "10": ("LED_ERR", None), "11": ("LED_RX", None)}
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
VAL_A.update({"R210": "150k", "R211": "10k", "C212": "2,2uF/100V", "D206": "SS110", "D207": "SMAJ30CA", "D208": "SMAJ30A", "R901": "10k", "R902": "10k", "R903": "10k", "Q901": "BSS138", "U901": "ADS1115", "U902": "ADS1115", "U903": "74HCT595",
              **{"RN90%d" % i: "4x10k" for i in range(1, 5)}})
CAP_A = {"C201": ("+24V", "GND"), "C207": ("+24V", "GND"), "C208": ("+24V", "GND"), "C202": ("+5V", "GND"), "C203": ("+5V", "GND"),
         "C204": ("+5V", "GND"), "C205": ("+3V3", "GND"), "C206": ("+3V3", "GND"), "C306": (ST + "VDDA", "GND"), "C307": (ST + "VDDA", "GND"), "C401": (WF_ + "F_3V3", "GND"), "C402": (WF_ + "F_5V", "GND"), "C210": ("M_24V_ADC", "GND"), "C211": ("M_5V_ADC", "GND")}
CAP_A.update({c: ("+3V3", "GND") for c in ("C301", "C302", "C303", "C304", "C305", "C901", "C902")})
CAP_A.update({"C903": ("+5V", "GND"), "C212": (ZC + "+24VS", "GND"), "C213": ("M_24VS_ADC", "GND"), **{"C%d" % (1001 + 100 * c): ("AM%d" % c, "GND") for c in range(1, 9)}})
CAP_A.update(RSC)
A.on(("D203", 1), "GND", "katoda diody")
A.two("R201", "+5V", A.of("D203", 2))
VAL_P = {"R201": "680R", "R202": "680R", "R203": "680R", "R204": "1k", "R205": "10k", "R206": "1M", "R207": "100k", "C205": "10uF", "R209": "100k", "R210": "100k", "R211": "10k", "R212": "10k", "R213": "10k", "C201": "1uF", "C202": "1uF", "C203": "1uF", "C207": "10uF", "C208": "10uF"}
CAP_P = {c: ("+3V3", "GND") for c in ("C201", "C202", "C203", "C205")}
CAP_P.update({"C207": (X_ + "LED_5V", "GND"), "C208": ("+5V", "GND")})

# wartości pozostałych elementów, wpisane ręcznie
REST = {"KARIS01": [("C30[1-4]|C307|C310|C206|C21[013]|C90[123]", "100nF"), ("C1[1-8]01", "470nF"), ("C305", "10uF"), ("C306", "1uF"), ("D203", "zielona"), ("D40[56]", "1N4148WS"), ("D205", "BAV21WS"), ("TP205", "TXD"), ("TP206", "RXD"), ("TP207", "NRST"), ("TP401", "WD_EN"), ("TP501", "5V BUS"), ("TP502", "0V BUS"), ("U301", "STM32G431CBT6"), ("Y301", "8 MHz"),
                    ("S301", "ADRES"), ("J301", "SWD"), ("J401", "FRONT03 J201"), ("TP201", "+24V"), ("TP202", "+5V"), ("TP203", "+3V3"), ("TP204", "GND"),
                    ("F60[1-8]|F1[1-8]01", "MF-MSMF014"), ("D1[1-8]01", "SMAJ30A"), ("R1[1-8]0[12]", "100R 0,1%"), ("R1[1-8]03", "15R 0,1%"), ("R1[1-8]04", "1k"), ("R1[1-8]05", "20k 0,1%"), ("R1[1-8]06", "8k06 0,1%"),
                    ("Q1[1-8]01", "DMN6068SE"), ("Q1[1-8]02", "BC847B"), ("X701", "AI1-AI3"), ("X801", "AI4-AI6"), ("X601", "AI7, AI8, ZASILANIE")],
        "FRONT03": [("D20[1-8]", None), ("D209", "RGB1"), ("D210", "RGB2"), ("D211", "RGB3"), ("D212", "RGB4"), ("D233|D234|D236", "zielona"), ("D235", "żółta"), ("D237", "czerwona"), ("Q20[12346]", "BSS138"), ("Q205", "AO3401A"), ("U20[123]", "TLC59711"), ("D221", "REV 24V"),
                    ("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"), ("J201", "KARIS01 J401")]}
DNP = {"KARIS01": set(), "FRONT03": set()}
for i in range(1, 9):
    if P.comps["D%d" % (200 + i)]["value"] != "AI%d" % i:
        P.err("opis diody kanału %d" % i)
# typ -> (obudowa, wartość) z kart katalogowych
KAT = {"DMN6068SE-13": "SOT-223-3_TabPin2", "ADS1115IDGSR": "VSSOP-10_3x3", "74HCT595PW": "TSSOP-16_4.4x5", "SMAJ30A": "D_SMA", "DMP6023LFGQ-7": "Diodes_PowerDI3333-8", "BZT52C12S": "D_SOD-323", "SS110 (SOD-123FL)": "D_SOD-123F", "TLC59711PWPR": "HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.75x3.43", "LP5012PWR": "TSSOP-24_4.4x7.8", "61-238/RSGCBKC-B02/ET": "LED_RGB_61-238", "ADS1015IDGSR": "VSSOP-10_3x3", "74HC595PW": "TSSOP-16_4.4x5", "STM32G431CBT6": "LQFP-48_7x7", "TLP291-4(GB-TP,E)": "SOP-16_4.55x10.3", "TLP291(GB-TP,E)": "SOIC-4_4.55x2.6", "TCA9555PWR": "TSSOP-24_4.4x7.8", "ISO808A": "ISO808A_PowerSO-36",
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

OWN = {"KARIS01": ("C209", "C308", "C309", "C310", "C405", "C406"), "FRONT03": ()}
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
