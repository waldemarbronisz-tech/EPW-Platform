"""Ścieżki, wylewki i kontrola DRC płytki CORE01 rev. C.
1) klasy sieci i reguły odstępów (izolacja), 2) ręcznie zadane tory prądowe i pasek FE, 3) autorouter freerouting (sygnały),
4) wylewki i przelotki, 5) DRC KiCada. Uruchomienie: python3 route.py [--bez-routera]"""
import json
import math
import os
import re
import subprocess
import sys

import pcbnew

import checks

K = checks.K
D = K.dir
PCB, PRO = os.path.join(D, "CORE01.kicad_pcb"), os.path.join(D, "CORE01.kicad_pro")
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
W, H = 72.0, 86.9
JAR = "/home/claude/fr/freerouting-1.9.0.jar"
F, B, I1, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
STREFA = {"sterownik": "Default", "magistrala A": "BUS_A", "magistrala B": "BUS_B", "styk stanu": "STAN", "uziemienie": "FE"}
MOC = {"/Pomiary, wentylator i front/F_5V", "+24V", "V24_F", "V24_P", "+5V", "/Zasilanie 24 V na 5 V/V_IN", "Net-(D203-K)"}
IZO = ["BUS_A", "BUS_B", "STAN"]


def cls(net):
    z = K.zone(net)
    c = STREFA.get(z, "Default")
    if net == "+3V3":
        return "V33"
    return "MOC" if c == "Default" and net in MOC else c


def project():
    p = json.load(open(PRO))
    base = dict(bus_width=12, clearance=0.2, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1,
                pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", track_width=0.2, via_diameter=0.6, via_drill=0.3, wire_width=6)
    w = {"Default": 0.2, "MOC": 0.5, "BUS_A": 0.3, "BUS_B": 0.3, "STAN": 0.8, "FE": 1.0, "V33": 0.3}
    p["net_settings"] = {"classes": [dict(base, name=n, track_width=x) for n, x in w.items()], "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": cls(n), "pattern": n} for n in sorted(K.nets) if cls(n) != "Default"]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.15, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2,
                                                                  min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    json.dump(p, open(PRO, "w"), indent=2, ensure_ascii=False)
    r = ["(version 1)"]
    for a in IZO:
        r.append('(rule "izolacja %s"\n  (condition "A.NetClass == \'%s\' && B.NetClass != \'%s\' && B.NetClass != \'FE\' && B.NetName != \'\'")\n  (constraint clearance (min %smm)))' % (a, a, a, "2.4" if a == "STAN" else "2.5"))   # STAN: rozstaw padów przekaźnika G6K
    r.append('(rule "odstep FE"\n  (condition "A.NetClass == \'FE\' && B.NetClass != \'FE\' && B.NetName != \'\'")\n  (constraint clearance (min 1.5mm)))')
    open(os.path.join(D, "CORE01.kicad_dru"), "w", encoding="utf-8").write("\n".join(r) + "\n")


class R:
    def __init__(self):
        self.b = pcbnew.LoadBoard(PCB)
        self.nets = self.b.GetNetsByName()

    def pad(self, ref, n):
        for p in self.b.FindFootprintByReference(ref).Pads():
            if p.GetNumber() == str(n):
                return p.GetPosition().x / 1e6, p.GetPosition().y / 1e6
        raise KeyError((ref, n))

    def t(self, net, layer, w, *pts, lock=True):
        pts = [self.pad(*p) if isinstance(p[0], str) else p for p in pts]
        for a, b in zip(pts, pts[1:]):
            s = pcbnew.PCB_TRACK(self.b)
            s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetWidth(MM(w)); s.SetLayer(layer)
            s.SetNet(self.nets[net]); s.SetLocked(lock)
            self.b.Add(s)

    def v(self, net, *pts, d=0.8, h=0.4, lock=True):
        for p in pts:
            s = pcbnew.PCB_VIA(self.b)
            s.SetPosition(V(*p)); s.SetWidth(MM(d)); s.SetDrill(MM(h)); s.SetNet(self.nets[net]); s.SetLocked(lock)
            self.b.Add(s)

    def zone(self, net, layer, pts, prio=0, clr=0.25, solid=False, name="", minw=0.25):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer); z.SetNet(self.nets[net]); z.SetAssignedPriority(prio); z.SetLocalClearance(MM(clr)); z.SetMinThickness(MM(minw)); z.SetZoneName(name)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in pts:
            o.Append(MM(x), MM(y))
        self.b.Add(z)
        return z


BA, BB = checks.BA, checks.BB
SW, VIN = "Net-(D203-K)", "/Zasilanie 24 V na 5 V/V_IN"
# obrysy płaszczyzn (granice stref izolacji)
LOGIKA = [(0.6, 0.6), (22.3, 0.6), (22.3, 3.0), (33.2, 3.0), (53.6, 3.0), (53.6, 12.0), (57.5, 12.0), (57.5, 20.9), (68.6, 20.9), (68.6, 58.0), (10.4, 58.0), (10.4, 73.0), (0.6, 73.0)]


def tory(r):
    # wejście 24 V
    r.t(VIN, F, 2.4, ("X201", 1), ("F201", 1))
    r.t("V24_F", F, 2.4, ("F201", 2), ("D201", 2), (41.0, 22.6), ("D202", 2))
    r.t("V24_P", F, 2.0, ("D202", 1), ("R207", 1))
    r.t("+24V", F, 1.8, ("R207", 2), (33.96, 31.0)); r.t("+24V", F, 2.0, ("R207", 2), (38.0, 28.9))
    # pomiar czteroprzewodowy bocznika R207: osobne ścieżki od krawędzi padów do U802
    p10, p9, p8 = r.pad("U802", 10), r.pad("U802", 9), r.pad("U802", 8)
    r.t("V24_P", F, 0.2, ("R207", 1), (30.3, 28.4), (29.55, 28.4), (29.05, 27.9), (29.05, p10[1] + 0.5), (28.55, p10[1]), p10)
    xv = p8[0] + 1.2
    p7 = r.pad("U802", 7)
    r.t("GND", F, 0.2, p7, (p7[0] + 0.95, p7[1]), (28.2, p7[1] + 0.45), (28.2, p7[1] + 0.8)); r.v("GND", (28.2, p7[1] + 0.8), d=0.6, h=0.3)
    r.t("GND", F, 0.2, ("U802", 1), ("U802", 2))
    r.t("+24V", F, 0.2, p9, (xv - 0.3, p9[1]), (xv, p8[1] - 0.35)); r.t("+24V", F, 0.2, p8, (xv - 0.3, p8[1]), (xv, p8[1] - 0.3)); r.v("+24V", (xv, p8[1] - 0.35), d=0.6, h=0.3)
    r.t("+24V", F, 0.2, ("R207", 2), (33.55, 28.1), (33.55, 27.4)); r.v("+24V", (33.55, 27.1), d=0.6, h=0.3); r.t("+24V", F, 0.2, (33.55, 27.4), (33.55, 27.1))
    r.t("+24V", B, 0.2, (33.55, 27.1), (30.0, 23.5), (30.0, p8[1] + 1.2), (xv + 0.5, p8[1] - 0.35), (xv, p8[1] - 0.35))
    r.t("+24V", F, 2.0, ("C202", 1), ("C204", 1))
    p6, pr = r.pad("U802", 6), r.pad("R201", 1)
    r.t("+3V3", F, 0.2, p6, (p6[0], p6[1] + 0.47))
    yr = pr[1] + (0.75 if pr[1] > r.pad("R201", 2)[1] else -0.85)       # przelotka po stronie przeciwnej do styku 2
    r.t("+24V", F, 0.3, pr, (pr[0], yr)); r.v("+24V", (pr[0], yr), d=0.6, h=0.3)

    r.t("+24V", B, 0.3, (pr[0], yr), (26.3, 21.9), (33.3, 28.9), (36.0, 28.9))
    # czujnik U801: wąskie dojście między śrubą a wycięciem, zasilanie i dane na górze, masa dołem
    r.t("I2C_SDA", F, 0.2, ("U801", 1), (5.5, 82.2), (8.42, 79.28), (8.42, 64.62), (6.5, 62.7), (3.9, 62.7), (2.6, 61.4), (2.6, 17.05), ("J301", 3))
    r.t("I2C_SCL", F, 0.2, ("U801", 2), (4.8, 84.0), (4.8, 82.3), (8.0, 79.1), (8.0, 65.0), (6.2, 63.2), (3.75, 63.2), (1.8, 61.25), (1.8, 18.08))
    r.v("I2C_SCL", (1.8, 18.08), d=0.6, h=0.3); r.t("I2C_SCL", B, 0.2, (1.8, 18.08), ("J301", 5))
    r.t("+3V3", F, 0.2, ("U801", 3), (7.7, 84.0), (8.4, 83.3), (8.4, 81.6), (8.85, 81.15), (8.85, 58.83)); r.t("+3V3", F, 0.2, (7.7, 84.0), (8.1, 84.4), ("C801", 1))
    r.t("GND", F, 0.2, ("U801", 4), (7.4, 82.7), (7.4, 81.8)); r.t("GND", F, 0.2, ("C801", 2), (9.4, 81.6), (9.6, 81.4)); r.v("GND", (7.4, 81.8), (9.6, 81.4), d=0.6, h=0.3)
    r.t("GND", B, 0.2, (9.6, 81.4), (7.8, 81.4), (7.4, 81.8)); r.t("GND", B, 0.2, (8.0, 81.4), (8.0, 72.0))
    r.t("+24V", F, 0.6, ("U201", 2), (29.0, 30.64), ("C212", 1), (31.0, 31.5), ("C202", 1))
    c = r.pad("C201", 1)
    r.v("+24V", (36.0, 28.9), (37.0, 28.9), (38.0, 28.9), (c[0] - 1, 44.2), (c[0], 44.2), (c[0] + 1, 44.2))
    r.t("+24V", F, 1.6, c, (c[0], 44.2)); r.t("+24V", F, 0.9, (c[0] - 1, 44.2), (c[0] + 1, 44.2))
    r.t("+24V", B, 2.2, (36.4, 28.9), (c[0], 31.6), (c[0], 44.2)); r.t("+24V", B, 0.9, (36.0, 28.9), (38.0, 28.9)); r.t("+24V", B, 0.9, (c[0] - 1, 44.2), (c[0] + 1, 44.2))
    # kompensacja przetwornicy: krótko, tylko na górze
    co = "/Zasilanie 24 V na 5 V/COMP"
    r.t(co, F, 0.2, ("U201", 6), (22.2774, 29.365), (20.3333, 27.4209), (20.3333, 24.6643), ("R204", 1)); r.t(co, F, 0.2, (20.3333, 24.6643), (21.7607, 24.6643), ("C208", 1))
    # węzeł SW
    r.t(SW, F, 0.6, ("U201", 8), (19.4, 32.5)); r.t(SW, F, 2.4, (19.4, 32.5), (19.4, 36.8)); r.t(SW, F, 2.2, (19.8, 37.0), ("D203", 1))
    r.t(SW, F, 0.4, ("C206", 2), (22.6, 34.1), ("D203", 1))
    r.t("Net-(U201-BOOT)", F, 0.4, ("C206", 1), (27.0, 33.4), ("U201", 1))
    # +5 V
    r.t("+5V", F, 2.4, ("L201", 2), (12.5, 27.0)); r.t("+5V", F, 1.8, (12.5, 27.0), ("C211", 1)); r.t("+5V", F, 2.4, ("C211", 1), ("J303", 1))
    r.v("+5V", (12.0, 10.2), (13.1, 10.2), (14.2, 10.2), (12.0, 11.4), (13.1, 11.4), (14.2, 11.4))
    r.t("+5V", F, 1.0, (12.0, 10.8), (14.2, 10.8))
    for n in (501, 601):
        r.t("+5V", F, 1.0, ("C%d" % n, 1), ("PS%d" % n, 1))
    r.t("+5V", F, 0.8, ("C302", 1), ("J303", 1))
    for ref, x, y in (("K701", 60.0, 21.8), ("R205", 18.0, 25.9)):
        r.t("+5V", F, 0.4, (ref, 1), (x, y)); r.v("+5V", (x, y), d=0.6, h=0.3)
    # 0 V magistrali A do R508 (dołem, pod przyłączem FE)
    r.t(BA + "BUS_0V", F, 0.4, ("C507", 1), (39.7, 75.4)); r.v(BA + "BUS_0V", (39.7, 75.4), (46.2, 77.2), d=0.6, h=0.3)
    r.t(BA + "BUS_0V", B, 0.4, (39.7, 75.4), (46.2, 77.2)); r.t(BA + "BUS_0V", F, 0.4, (46.2, 77.2), ("R508", 1))
    # kwarc: krótko i bez przelotek
    x1, x2 = checks.UA + "X1", checks.UA + "X2"
    r.t(x1, F, 0.2, ("C401", 1), (47.35, 29.6), (50.0, 29.6), (50.6, 30.2), (50.6, 30.9), (50.8, r.pad("U401", 6)[1]), ("U401", 6)); r.t(x1, F, 0.2, (47.35, 29.6), (47.05, 29.9), ("Y401", 1))
    r.t(x2, F, 0.2, ("Y401", 3), (50.0, r.pad("U401", 7)[1]), ("U401", 7)); r.t(x2, F, 0.2, ("Y401", 3), ("C402", 1))
    r.t("+3V3", F, 0.3, ("C403", 1), (50.25, 33.2), (51.0, r.pad("U401", 8)[1]), ("U401", 8))
    # RS-485: zacisk najpierw do tłumika D501/D601, dopiero od niego do U503/U603
    a_, b_ = BA + "BUS_A", BA + "BUS_B"; V = lambda n, *q: r.v(n, *q, d=0.6, h=0.3)
    r.t(a_, B, 0.3, ("X501", 1), (26.4, 78.0), (27.4, 77.0), (36.7, 77.0), (37.2, 76.5), (37.2, 71.7)); V(a_, (37.2, 71.7)); r.t(a_, F, 0.3, (37.2, 71.7), ("D501", 1))
    r.t(a_, F, 0.25, (37.2, 71.7), (32.4, 71.7), (31.47, 72.6), ("U503", 6))
    r.t(b_, F, 0.3, ("X501", 2), (31.48, 78.2), (33.6, 76.1), (36.2, 76.1), ("D501", 2)); r.t(b_, F, 0.25, ("D501", 2), (36.95, 75.3), (33.4, 75.3), ("U503", 7))
    a_, b_ = BB + "BUS_A", BB + "BUS_B"
    r.t(a_, F, 0.3, ("X601", 1), (51.8, 78.0), (50.9, 77.1), ("D601", 1)); r.t(b_, F, 0.3, ("X601", 2), (56.88, 76.8), (56.1, 76.0), (52.6, 76.0), (52.2, 75.6), (52.2, 73.0), (51.85, 72.65), ("D601", 2))
    V(a_, (50.0, 75.6), (58.22, 75.4)); r.t(a_, F, 0.25, ("D601", 1), (50.0, 75.45), (50.0, 75.6)); r.t(a_, B, 0.25, (50.0, 75.6), (50.2, 75.4), (54.9, 75.4), (55.3, 75.0), (57.5, 75.0), (57.9, 75.4), (58.22, 75.4)); r.t(BB + "BUS_0V", F, 0.3, ("U603", 5), (56.95, 75.85)); V(BB + "BUS_0V", (56.95, 75.85)); r.t(a_, F, 0.25, (58.22, 75.4), ("U603", 6))
    V(b_, (51.2, 71.85), (59.48, 75.25)); r.t(b_, F, 0.25, ("D601", 2), (51.2, 72.35), (51.2, 71.85)); r.t(b_, B, 0.25, (51.2, 71.85), (51.58, 72.23), (54.9, 72.23), (55.6, 72.93), (55.6, 73.9), (55.85, 74.15), (58.8, 74.15), (59.48, 74.83), (59.48, 75.25)); r.t(b_, F, 0.25, (59.48, 75.25), ("U603", 7))
    r.t(BB + "BUS_0V", F, 0.3, ("U602", 2), (67.35, 66.4)); V(BB + "BUS_0V", (67.35, 66.4))      # masa stabilizatora pod układ, z dala od FE
    r.t(BA + "BUS_0V", F, 0.4, ("C504", 2), (40.8, 64.3)); V(BA + "BUS_0V", (40.8, 64.3))
    # styk stanu 1 A
    st = checks.NA + "ST_"
    r.t(st + "NO", F, 0.8, ("K701", 4), ("X701", 2))
    r.t(st + "COM", F, 0.8, ("K701", 3), (63.05, 16.05), (63.05, 11.0), (66.6, 7.4), ("X701", 1))
    r.t(st + "NC", F, 0.8, ("K701", 2), (58.9, 18.25), (58.9, 9.0), (56.88, 7.0), ("X701", 3))
    # masa przetwornicy
    r.t("GND", F, 2.0, ("D203", 2), ("C202", 2)); r.t("GND", F, 2.0, ("C202", 2), ("C204", 2))
    r.v("GND", *[(x, 36.4) for x in (31.0, 31.9, 35.8, 36.7, 37.6, 38.5)], *[(x, 41.1) for x in (28.4, 29.2, 30.0, 30.8)], *[(x, 42.0) for x in (28.0, 28.8, 29.6, 30.4)], *[(x, 36.55) for x in (28.0, 28.8, 29.6)], *[(28.0, y) for y in (37.4, 38.4, 39.4, 40.3)], d=0.6, h=0.3)
    r.t("GND", F, 1.0, (31.0, 36.1), (38.5, 36.1)); r.t("GND", F, 1.0, ("D203", 2), (29.7, 41.5)); r.t("GND", F, 0.8, ("C212", 2), ("C202", 2))
    # FE: pas dookoła płytki, warstwa dolna, z dala od logiki
    r.t("FE", B, 1.2, ("X201", 4), ("X201", 3), (31.48, 1.6), (70.9, 1.6), (70.9, 85.3), (41.64, 85.3), ("X501", 4))
    r.t("FE", B, 1.2, ("X601", 4), (67.04, 85.3))
    r.t("FE", F, 1.0, ("X201", 3), ("C205", 1))
    r.t("FE", F, 0.6, ("X501", 4), (42.9, 79.9), (42.9, 77.2), (44.1, 75.9), ("C507", 2))
    r.t("FE", F, 1.0, ("R508", 2), (46.5, 85.3)); r.v("FE", (46.5, 85.3))
    x, y = r.pad("R608", 2)
    r.t("FE", B, 1.0, (x, y), ("X601", 4)); r.t("FE", B, 1.0, ("C607", 2), (70.9, r.pad("C607", 2)[1]))


def wyjscia(r):
    """Każdy pad SMD masy i +5 V dostaje własną przelotkę do płaszczyzny, zanim ruszy router."""
    zn = lambda n: K.zone(n) if n else None
    pads = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetBoundingBox(), p.GetNetname(), p, f.GetReference()) for f in r.b.GetFootprints() for p in f.Pads()]
    seg = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 2e6, t.GetNetname()) for t in r.b.GetTracks()]
    HO = __import__("place").HOLES_CORE

    def dseg(x, y, s):
        L = (s[2] - s[0]) ** 2 + (s[3] - s[1]) ** 2
        k = 0 if L == 0 else max(0, min(1, ((x - s[0]) * (s[2] - s[0]) + (y - s[1]) * (s[3] - s[1])) / L))
        return math.hypot(s[0] + k * (s[2] - s[0]) - x, s[1] + k * (s[3] - s[1]) - y) - s[4]

    def odst(n, m):
        a, c = zn(n), zn(m)
        return 0.22 if a == c or c is None else (1.55 if "uziemienie" in (a, c) else 2.55)

    def ok(x, y, rr, net):
        for px, py, bb, n, p, _ in pads:
            dx = max(bb.GetLeft() / 1e6 - x, x - bb.GetRight() / 1e6, 0); dy = max(bb.GetTop() / 1e6 - y, y - bb.GetBottom() / 1e6, 0)
            if n != net and math.hypot(dx, dy) < rr + odst(net, n):
                return False
            if n == net and rr > 0.25 and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and math.hypot(dx, dy) < rr + 0.05:
                return False                       # przelotka nie w polu lutowniczym
        for s_ in seg:
            if s_[5] != net and dseg(x, y, s_) < rr + odst(net, s_[5]):
                return False
            if s_[5] == net and rr > 0.25 and s_[0] == s_[2] and s_[1] == s_[3] and dseg(x, y, s_) < rr + 0.25:
                return False
        return all(math.hypot(x - hx, y - hy) > 3.4 for hx, hy in HO) and 0.8 < x < W - 0.8 and 0.8 < y < H - 0.8

    brak, n_ = [], 0
    for px, py, bb, net, p, ref in pads:
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or net not in ("GND", "+5V", BA + "BUS_0V", BB + "BUS_0V") or not p.GetNumber():
            continue
        if ref == "U201" or (net == "+5V" and ref in ("C209", "C210", "C211", "L201", "C302", "J303", "C501", "C601", "K701", "R205")) or any(dseg(px, py, s_) < 0.05 and s_[5] == net for s_ in seg):
            continue
        hw, hh = (bb.GetRight() - bb.GetLeft()) / 2e6, (bb.GetBottom() - bb.GetTop()) / 2e6
        cand = sorted((math.hypot(max(abs(i * .1) - hw, 0), max(abs(j * .1) - hh, 0)) + 0.02 * math.hypot(i * .1, j * .1), px + i * .1, py + j * .1) for i in range(-35, 36) for j in range(-35, 36))
        for d, x, y in cand:
            if d > 2.2:
                brak.append("%s-%s" % (ref, p.GetNumber()))
                break
            if d < 0.3 or not ok(x, y, 0.3, net) or (W > 70 and net in ("GND", "+5V") and x > 57.0 and y < 21.4):
                continue
            if all(ok(px + (x - px) * k / 12, py + (y - py) * k / 12, 0.15, net) for k in range(13)):
                r.t(net, F, 0.3, (px, py), (x, y)); r.v(net, (x, y), d=0.6, h=0.3)
                seg += [(px, py, x, y, 0.15, net), (x, y, x, y, 0.3, net)]
                n_ += 1
                break
    print("wyjścia do płaszczyzn:", n_, "bez miejsca:", brak)


def plany(r, priority=0):
    r.zone("GND", I1, LOGIKA, name="GND_L2")
    r.zone("+5V", I2, LOGIKA, name="5V_L3")
    for bus, x0, x1 in ((BA, 16.4, 41.3), (BB, 45.6, 65.0)):
        for ly in (I1, I2):
            r.zone(bus + "BUS_0V", ly, [(x0, 63.3), (x1, 63.3), (x1, 82.8 if bus == BB else 78.6), (38.6, 78.6), (38.6, 83.0), (x0, 83.0)] if bus == BA else [(x0, 63.3), (61.3, 63.3), (61.3, 61.5), (67.8, 61.5), (67.8, 68.6), (65.0, 69.0), (65.0, 73.0), (63.3, 83.0), (50.4, 83.0), (50.4, 77.0), (x0, 73.0)], name="0V_" + ("A" if bus == BA else "B"))


ASCII = {c: "qz%02d" % i for i, c in enumerate("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")}


def zakazy(r):
    """Bez miedzi pod łbami śrub M3 (promień 3,25 mm), wszystkie warstwy."""
    z = pcbnew.ZONE(r.b)                              # bariera magistral: żadnej ścieżki ani przelotki na żadnej warstwie
    z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    s_ = pcbnew.LSET()
    for ly in (F, I1, I2, B):
        s_.addLayer(ly)
    z.SetLayerSet(s_); z.SetZoneName("bariera")
    o = z.Outline(); o.NewOutline()
    for x, y in ((10.6, 60.85), (61.3, 60.85), (61.3, 59.05), (68.6, 59.05), (68.6, 61.45), (61.25, 61.45), (61.25, 63.25), (16.35, 63.25), (16.35, 83.1), (13.75, 83.1), (13.75, 63.25), (10.6, 63.25)):
        o.Append(MM(x), MM(y))
    r.b.Add(z)
    for hx, hy in __import__("place").HOLES_CORE:
        z = pcbnew.ZONE(r.b)
        z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        s_ = pcbnew.LSET()
        for ly in (F, I1, I2, B):
            s_.addLayer(ly)
        z.SetLayerSet(s_); z.SetZoneName("sruba")
        o = z.Outline(); o.NewOutline()
        for k in range(32):
            o.Append(MM(hx + 3.25 * math.cos(k * math.pi / 16)), MM(hy + 3.25 * math.sin(k * math.pi / 16)))
        r.b.Add(z)


def termika(r):
    """Pole pod U201: wiercenie 0,3 mm i pełne połączenie z masą."""
    for p in r.b.FindFootprintByReference("U201").Pads():
        if p.GetNetname() == "GND" and p.GetNumber() not in ("7",):
            p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                p.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3))); p.SetSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6)))


def znaczniki(r):
    for i, (x, y) in enumerate(((2.5, 70.5), (21.4, 9.4), (69.8, 24.0))):
        f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Fiducial.pretty", "Fiducial_1mm_Mask2mm")
        f.SetReference("FID%d" % (i + 1)); f.Reference().SetVisible(False); f.Value().SetVisible(False)
        r.b.Add(f); f.SetPosition(V(x, y))


def zwarcia(b):
    """Kontrola niezależna od DRC: miedź różnych sieci nie może się stykać (DRC potrafi przepisać sieć ścieżki położonej na innej)."""
    zle = 0
    for ly in (F, I1, I2, B):
        it = [p for p in b.GetPads() if p.IsOnLayer(ly)] + [t for t in b.GetTracks() if t.IsOnLayer(ly)]
        it = [(q, q.GetBoundingBox(), q.GetNetname(), q.GetEffectiveShape(ly)) for q in it]
        it.sort(key=lambda q: q[1].GetLeft())
        for i, (q, bb, n, sh) in enumerate(it):
            for q2, b2, n2, s2 in it[i + 1:]:
                if b2.GetLeft() > bb.GetRight() + MM(0.15):
                    break
                if n != n2 and bb.GetTop() < b2.GetBottom() + MM(0.15) and b2.GetTop() < bb.GetBottom() + MM(0.15) and sh.Collide(s2, MM(0.15)):
                    zle += 1
                    print("ZWARCIE/ODSTĘP", b.GetLayerName(ly), n, n2, q.GetPosition(), q2.GetPosition())
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(ly):
                continue
            ps = z.GetFilledPolysList(ly)
            for q, bb, n, sh in it:
                if n != z.GetNetname() and ps.Collide(sh, MM(0.15)):
                    zle += 1
                    print("ZWARCIE/ODSTĘP wylewka", b.GetLayerName(ly), z.GetNetname(), n, q.GetPosition())
        zs = [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(ly)]
        for i, z in enumerate(zs):
            for z2 in zs[i + 1:]:
                if z.GetNetname() != z2.GetNetname() and z.GetFilledPolysList(ly).Collide(z2.GetFilledPolysList(ly), MM(0.15)):
                    zle += 1
                    print("ZWARCIE/ODSTĘP dwie wylewki", b.GetLayerName(ly), z.GetNetname(), z2.GetNetname())
    # rzut między warstwami: pod magistralą i nad nią nie może leżeć logika (DRC liczy odstępy tylko w jednej warstwie)
    if b.FindFootprintByReference("U501"):
        el = []
        for ly in (F, I1, I2, B):
            for q in [p for p in b.GetPads() if p.IsOnLayer(ly)] + [x for x in b.GetTracks() if x.IsOnLayer(ly)] + [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(ly)]:
                if q.GetNetname():
                    zo = isinstance(q, pcbnew.ZONE)
                    el.append((cls(q.GetNetname()), ly, q.GetFilledPolysList(ly) if zo else q.GetEffectiveShape(ly), q.GetBoundingBox(), q.GetNetname(), zo))
        d = MM(2.38)
        for a, la, sa, ba, na, za_ in el:
            if a not in ("BUS_A", "BUS_B"):
                continue
            for c, lc, sc_, bc, nc, zc in el:
                if la == lc or c in (a, "FE") or (c == "BUS_A" and a == "BUS_B"):
                    continue
                if ba.GetLeft() > bc.GetRight() + d or bc.GetLeft() > ba.GetRight() + d or ba.GetTop() > bc.GetBottom() + d or bc.GetTop() > ba.GetBottom() + d:
                    continue
                if (sc_.Collide(sa, d) if zc and not za_ else sa.Collide(sc_, d)):
                    zle += 1
                    print("RZUT MIĘDZY WARSTWAMI", na, b.GetLayerName(la), nc, b.GetLayerName(lc), bc.Centre())
    print("kontrola zwarć własna:", "BRAK" if not zle else zle)
    if zle:
        sys.exit(1)


def dsn(r, path):
    pcbnew.ExportSpecctraDSN(r.b, path)
    t = open(path, encoding="utf-8").read()
    # odstępy między klasami: izolacja 2,5 mm, FE 1,5 mm (KiCad nie eksportuje reguł własnych)
    names = re.findall(r'\(class (\S+)', t)
    m = {}
    for n in names:
        m[n.split("_")[0] if n == "kicad_default" else n] = n
    cc = []
    ks = [n for n in names]
    for i, a in enumerate(ks):
        for c in ks[i + 1:]:
            k = 1500 if "FE" in (a, c) else (2500 if a in IZO or c in IZO else None)
            if k:
                cc.append("    (class_class (classes %s %s) (rule (clearance %d)))" % (a, c, k + 20))
    i = t.index("  (wiring")
    j = t.rindex("  )", 0, i)
    t = t[:j] + "\n".join(cc) + "\n" + t[j:]
    # warstwy wewnętrzne tylko na płaszczyzny
    t = re.sub(r"(\(layer In[12]\.Cu\s+\(type )signal", r"\1power", t)
    for c, s in ASCII.items():
        t = t.replace(c, s)
    open(path, "w", encoding="utf-8").write(t)
    print("klasy w DSN:", names, "par:", len(cc))


def wylewki(r):
    """Wylewki warstw zewnętrznych: GND w strefie logiki, 0 V w strefach magistral, wzmocnienie torów prądowych."""
    for ly in (F, B):
        r.zone("GND", ly, LOGIKA, name="GND_" + ("F" if ly == F else "B"))
        for bus, z in ((BA, "A"), (BB, "B")):
            p = [(16.4, 63.3), (41.3, 63.3), (41.3, 78.6), (38.6, 78.6), (38.6, 83.0), (16.4, 83.0)] if z == "A" else [(45.6, 63.3), (61.3, 63.3), (61.3, 61.5), (67.8, 61.5), (67.8, 68.6), (65.0, 69.0), (65.0, 73.0), (63.3, 83.0), (50.4, 83.0), (50.4, 77.0), (45.6, 73.0)]
            r.zone(bus + "BUS_0V", ly, p, name="0V_%s_%s" % (z, "F" if ly == F else "B"))
    r.zone("+5V", F, [(10.9, 26.8), (13.8, 26.8), (13.8, 38.3), (11.2, 38.3)], 5, 0.3, True, "5V_L201")
    r.zone("+5V", F, [(10.9, 2.8), (15.2, 2.8), (15.2, 12.3), (13.9, 13.5), (13.9, 28.0), (10.9, 28.0)], 5, 0.3, True, "5V_J303")
    r.zone(SW, F, [(18.3, 30.0), (20.4, 30.0), (20.9, 31.55), (23.6, 31.55), (23.6, 32.3), (21.6, 32.9), (21.6, 36.9), (24.2, 36.9), (24.2, 40.6), (21.0, 40.6), (18.3, 38.0)], 7, 0.3, True, "SW")
    r.zone("+24V", F, [(33.0, 28.0), (39.0, 28.0), (39.0, 30.2), (41.5, 30.2), (41.5, 32.8), (31.3, 32.8), (31.3, 31.9), (29.3, 31.9), (28.4, 31.0), (28.4, 30.35), (33.0, 30.35)], 5, 0.3, True, "24V")
    r.zone("V24_P", F, [(29.7, 22.2), (32.4, 22.2), (32.4, 28.0), (32.0, 30.0), (30.0, 30.0), (30.0, 28.8), (29.7, 28.0)], 5, 0.3, True, "24V_P")
    r.zone("V24_F", F, [(36.6, 22.2), (39.5, 22.2), (39.5, 16.9), (44.9, 16.9), (44.9, 23.9), (41.0, 23.9), (39.5, 25.8), (36.6, 25.8)], 5, 0.3, True, "24V_F")
    r.zone("GND", F, [(27.5, 36.1), (29.2, 36.1), (29.2, 32.6), (30.4, 32.6), (30.4, 33.4), (41.5, 33.4), (41.5, 35.6), (31.0, 35.6), (31.0, 40.7), (31.3, 40.7), (31.3, 42.5), (27.5, 42.5)], 6, 0.3, True, "GND_przetwornica")


def zszyj(r, step=2.5):
    """Przelotki łączące wylewki GND i 0 V z płaszczyznami; tylko tam, gdzie jest wolne miejsce."""
    ob = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetBoundingRadius() / 1e6, p.GetNetname()) for p in r.b.GetPads()]
    tr = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 2e6, t.GetNetname()) for t in r.b.GetTracks()]
    ile = 0
    zn = lambda n: checks.K.zone(n) if n else None

    def wolne(x, y, net):
        for px, py, pr, pn in ob:
            if math.hypot(px - x, py - y) < pr + 0.3 + (0.25 if zn(pn) in (zn(net), None) else 2.5):
                return False
        for x1, y1, x2, y2, w, tn in tr:
            L = (x2 - x1) ** 2 + (y2 - y1) ** 2
            k = 0 if L == 0 else max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L))
            z = zn(tn)
            if math.hypot(x1 + k * (x2 - x1) - x, y1 + k * (y2 - y1) - y) < w + 0.3 + (0.25 if z == zn(net) else 2.5):
                return False
        return all(math.hypot(x - hx, y - hy) > 3.6 for hx, hy in __import__("place").HOLES_CORE)

    def w_srodku(x, y, net):
        return all(any(z.GetNetname() == net and z.IsOnLayer(ly) and z.HitTestFilledArea(ly, V(x, y), 0) and all(z.HitTestFilledArea(ly, V(x + a, y + b), 0) for a, b in ((.3, 0), (-.3, 0), (0, .3), (0, -.3)))
                       for z in r.b.Zones()) for ly in (F, B, I1))
    pts = {"GND": [(30.0, 37.4), (30.0, 38.8), (30.0, 40.2), (33.2, 35.9), (36.6, 35.9)]}
    for net in ("GND", BA + "BUS_0V", BB + "BUS_0V"):
        for i in range(int(W / step)):
            for j in range(int(H / step)):
                x, y = 1.2 + i * step, 1.2 + j * step
                if x < W and y < H and wolne(x, y, net) and w_srodku(x, y, net):
                    r.v(net, (x, y), d=0.6, h=0.3)
                    tr.append((x, y, x, y, 0.3, net))
                    ile += 1
    fill(r.b)
    dod = 0
    for z in list(r.b.Zones()):                       # każda wyspa wylewki dostaje przelotkę do płaszczyzny
        net, ly = z.GetNetname(), z.GetFirstLayer()
        if ly not in (F, B) or net not in ("GND", BA + "BUS_0V", BB + "BUS_0V"):
            continue
        ps = z.GetFilledPolysList(ly)
        th = [(p.GetPosition(), p.GetNetname()) for p in r.b.GetPads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH] + [(v.GetPosition(), v.GetNetname()) for v in r.b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
        for i in range(ps.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(ps.Outline(i))
            if any(n == net and one.Contains(q) for q, n in th):
                continue
            bb = one.BBox()
            xs, ys = [bb.GetX() / 1e6 + 0.2 * k for k in range(int(bb.GetWidth() / 2e5) + 1)], [bb.GetY() / 1e6 + 0.2 * k for k in range(int(bb.GetHeight() / 2e5) + 1)]
            for x, y in ((x, y) for x in xs for y in ys):
                if one.Contains(V(x, y)) and wolne(x, y, net) and any(q.GetNetname() == net and q.IsOnLayer(I1) and q.HitTestFilledArea(I1, V(x, y), 0) for q in r.b.Zones()):
                    r.v(net, (x, y), d=0.6, h=0.3)
                    tr.append((x, y, x, y, 0.3, net))
                    dod += 1
                    break
    print("przelotki zszywające:", ile, "+", dod)


def ses(r, t):
    """Wczytanie wyniku routera (pcbnew bez okna nie umie importu SES). Tory zadane ręcznie zostają, dochodzą ścieżki routera."""
    k = float(re.search(r"\(resolution um (\d+)\)", t[t.index("(routes"):])[1]) * 1000
    lay = {"F.Cu": F, "B.Cu": B, "In1.Cu": I1, "In2.Cu": I2}
    seen = {(x.GetNetname(), x.GetLayer(), x.GetStart().x // 1000, x.GetStart().y // 1000, x.GetEnd().x // 1000, x.GetEnd().y // 1000) for x in r.b.GetTracks()}
    for blk in re.split(r"\n\s*\(net ", t[t.index("(network_out"):])[1:]:
        net = re.match(r'"([^"]*)"|(\S+)', blk)
        net = net[1] or net[2]
        for m in re.finditer(r"\(path (\S+) ([\d.]+)([-\d.\s]+)\)", blk):
            q = [float(v) / k for v in m[3].split()]
            q = list(zip(q[::2], [-v for v in q[1::2]]))
            r.t(net, lay[m[1]], float(m[2]) / k, *q, lock=False)
        for m in re.finditer(r'\(via "?Via\[\d-\d\]_(\d+):(\d+)_um"? ([-\d.]+) ([-\d.]+)', blk):
            r.v(net, (float(m[3]) / k, -float(m[4]) / k), d=int(m[1]) / 1000, h=int(m[2]) / 1000)
    for x in list(r.b.GetTracks()):                   # węzeł SW w całości z torów i wylewki
        if x.GetNetname() == SW and not x.IsLocked():
            r.b.Delete(x)
    have = {}
    for x in list(r.b.GetTracks()):                   # usunięcie powtórzeń torów, które router przepisał
        e = sorted([(round(x.GetStart().x / 5000), round(x.GetStart().y / 5000)), (round(x.GetEnd().x / 5000), round(x.GetEnd().y / 5000))])
        key = (x.GetNetname(), x.GetLayer(), x.Type(), round(x.GetWidth() / 1000), str(e))
        if key in have:
            r.b.Delete(x)
        have[key] = 1


def opisy(r):
    """Oznaczenia: referencje bez kolizji (te, na które brak miejsca, idą na warstwę montażową), opisy zacisków i diod, nazwa płytki,
    powiązanie elementów ze schematem."""
    net = open(os.path.join(os.path.dirname(D), "CORE01.net"), encoding="utf-8").read()
    sc = {}
    for c in net.split("(comp (ref ")[1:]:
        ref = c[1:c.index('"', 1)]
        ts = re.findall(r'\(tstamps "?([^"\)\s]+)"?\)', c)
        sc[ref] = "/" + (ts[0].strip("/") + "/" if ts[0].strip("/") else "") + ts[1]

    def txt(s_, x, y, layer=pcbnew.F_SilkS, size=0.9, ang=0, bold=False):
        q = pcbnew.PCB_TEXT(r.b)
        q.SetText(s_); q.SetPosition(V(x, y)); q.SetLayer(layer); q.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); q.SetTextThickness(MM(0.15 * max(size, 0.9)))
        q.SetTextAngleDegrees(ang); q.SetMirrored(layer == pcbnew.B_SilkS)
        r.b.Add(q)
        return q
    stale = []
    for ref, names, y in (("X201", ("+24V", "0V", "FE", "FE"), 9.6), ("X901", ("AKU", "AKU"), 9.6), ("X701", ("WSP", "NO", "NC"), 9.6), ("X501", ("A", "B", "0V", "FE"), 77.2), ("X601", ("A", "B", "0V", "FE"), 77.2)):
        for i, s_ in enumerate(names):
            txt(s_, r.pad(ref, i + 1)[0], y, pcbnew.B_SilkS, 1.2)
    for ref, names, y in (("X201", ("+24V", "0V", "FE", "FE"), 11.6), ("X901", ("AKU", "AKU"), 11.6), ("X701", ("WSP", "NO", "NC"), 11.6), ("X501", ("A", "B", "0V", "FE"), 75.2), ("X601", ("A", "B", "0V", "FE"), 75.2)):
        for i, s_ in enumerate(names):
            if (ref, s_) not in (("X501", "FE"),):
                stale.append(txt(s_, r.pad(ref, i + 1)[0] + (1.8 if s_ == "B" else 0), y, size=0.8))
    stale.append(txt("FE", 45.6, 79.4 + 5.6, size=0.8))
    stale.append(txt("+5V", 12.4, 12.7, size=1.2)); stale.append(txt("0V", 17.4, 11.7, size=1.2)); stale.append(txt("1", 1.2, 7.0, size=0.9))
    stale.append(txt("EPW CORE01", 40.6, 59.4, size=0.8)); stale.append(txt("rev. E 2026-12", 40.6, 60.9, size=0.8))
    stale.append(txt("5V DO PI", 15.2, 14.2, size=0.8))
    j, k_ = r.pad("J801", 1), r.pad("J802", 1)
    stale.append(txt("WENTYLATOR 5V", j[0] - 4.9, j[1] + 3.8, size=0.8, ang=90))
    stale.append(txt("FRONT, TASMA TYP A", 66.6, 40.5, size=0.8, ang=90))
    zaj = []                                           # prostokąty zajęte: pady, opisy, obrysy na warstwie opisowej
    for f in r.b.GetFootprints():
        for p in f.Pads():
            zaj.append(p.GetBoundingBox())
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                zaj.append(g.GetBoundingBox())
    zaj += [q.GetBoundingBox() for q in stale]
    zaj += [pcbnew.BOX2I(V(9.6, 79.2), pcbnew.VECTOR2I(MM(3.1), MM(6.6)))]
    zaj += [v.GetBoundingBox() for v in r.b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T and v.GetWidth() > MM(0.7)]
    ukryte = []
    for f in sorted(r.b.GetFootprints(), key=lambda f: (f.GetReference()[:2] != "TP", -f.GetArea())):
        ref = f.GetReference()
        if ref in sc:
            f.SetPath(pcbnew.KIID_PATH(sc[ref]))
        if ref[0] == "H" or ref[:3] == "FID":
            continue
        q = f.Reference()
        if ref[:2] == "TP":                            # punkt serwisowy: na płytce nazwa sieci zamiast numeru
            q.SetPosition(f.GetPosition()); q.SetLayer(pcbnew.F_Fab); q = f.Value(); q.SetLayer(pcbnew.F_SilkS); q.SetVisible(True)
        q.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); q.SetTextThickness(MM(0.13)); q.SetKeepUpright(True)
        bb = f.GetBoundingBox(False, False)
        cx, cy, hw, hh = bb.Centre().x / 1e6, bb.Centre().y / 1e6, bb.GetWidth() / 2e6, bb.GetHeight() / 2e6
        L = 0.72 * len(q.GetText())
        best = None
        for d in (0.55, 0.8, 1.1, 1.5):
            for a, x, y in ([(0, cx, cy + k) for k in (0, 2.6, -2.6)] if ref[0] == 'X' else []) + [(0, cx + k, cy + sg * (hh + d)) for sg in (-1, 1) for k in (0, -0.8, 0.8, -1.6, 1.6)] + [(90, cx + sg * (hw + d), cy + k) for sg in (-1, 1) for k in (0, -0.8, 0.8)] + [(0, cx + sg * (hw + L / 2 + d - 0.3), cy) for sg in (1, -1)] + ([(0, cx, cy)] if hw > 2.5 and d < 0.6 else []):
                q.SetPosition(V(x, y)); q.SetTextAngleDegrees(a)
                b = q.GetBoundingBox(); b.Inflate(MM(-0.02))
                if b.GetLeft() < MM(0.4) or b.GetTop() < MM(0.4) or b.GetRight() > MM(W - 0.4) or b.GetBottom() > MM(H - 0.4) or any(b.Intersects(z) for z in zaj):
                    continue
                best = b
                break
            if best:
                break
        if best:
            zaj.append(best)
        else:
            q.SetPosition(V(cx, cy)); q.SetTextAngleDegrees(0); q.SetLayer(pcbnew.F_Fab); ukryte.append(ref)
        if ref[0] in "XKL" or ref[:2] == "PS" or ref in ("J301", "C201", "J303"):
            zaj.append(pcbnew.BOX2I(V(cx - hw, cy - hh), pcbnew.VECTOR2I(MM(2 * hw), MM(2 * hh))))                             # cudzy opis nie trafia pod duży element
    print("referencje tylko na warstwie montażowej:", len(ukryte), ukryte)


def logo(r, x, y, k, ly=pcbnew.F_SilkS):
    """Znak EPW z pikseli (wariant A: dioda w E = wejścia, w W = wyjścia); siatka 28 x 8."""
    M = "M1 0h6v1h-6zM0 1h7v1h-7zM0 2h2v1h-2zM0 3h6v2h-6zM0 5h2v1h-2zM0 6h7v1h-7zM1 7h6v1h-6zM9 0h6v1h-6zM9 1h7v1h-7zM9 2h2v2h-2zM14 2h2v2h-2zM9 4h7v1h-7zM9 5h6v1h-6zM9 6h2v2h-2zM18 0h2v6h-2zM26 0h2v6h-2zM22 3h2v2h-2zM21 5h4v1h-4zM18 6h10v1h-10zM19 7h3v1h-3zM24 7h3v1h-3z"
    for a, b_, w, h in re.findall(r"M(\d+) (\d+)h(\d+)v(\d+)h-\d+z", M):
        a, b_, w, h = map(int, (a, b_, w, h))
        s = pcbnew.PCB_SHAPE(r.b, pcbnew.SHAPE_T_RECT)
        s.SetStart(V(x + a * k, y + b_ * k)); s.SetEnd(V(x + (a + w) * k, y + (b_ + h) * k)); s.SetFilled(True); s.SetWidth(0); s.SetLayer(ly)
        r.b.Add(s)


def fill(b):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())


def main():
    project()
    r = R()
    for x in list(r.b.GetTracks()) + list(r.b.Zones()) + [f for f in r.b.GetFootprints() if f.GetReference()[:3] == "FID"] + [q for q in r.b.GetDrawings() if isinstance(q, pcbnew.PCB_TEXT)]:
        r.b.Delete(x)
    for z in r.b.FindFootprintByReference("U801").Zones():      # pod czujnikiem bez wylewek i przelotek; ścieżki dochodzą do padów
        z.SetDoNotAllowTracks(False)
    termika(r)
    znaczniki(r)
    zakazy(r)
    tory(r)
    r.t(K.of("D702", 2), F, 0.2, ("D702", 2), (r.pad("D702", 2)[0], 49.9), (69.4, 50.55), ("C702", 2))      # pad za granicą pola routera
    wyjscia(r)
    plany(r)
    pcbnew.SaveBoard(PCB, r.b)
    import siatka
    siatka.SZER.update({"BUS_A": 0.3, "BUS_B": 0.3, "STAN": 0.8, "FE": 1.0, "V33": 0.2})
    J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "core01_revE_trasy.json")
    BUSP = {q.GetNetname(): [(q.Outline().Outline(0).CPoint(i).x / 1e6, q.Outline().Outline(0).CPoint(i).y / 1e6) for i in range(q.Outline().Outline(0).PointCount())] for q in r.b.Zones() if not q.GetIsRuleArea() and q.GetNetname() in (BA + "BUS_0V", BB + "BUS_0V")}
    n = siatka.trasuj(r, W, H, cls, [n for n in sorted(K.nets) if len(K.nets[n]) > 1], dict(BUSP, **{"GND": LOGIKA, "+5V": LOGIKA}),
                      (("BUS_A",), ("BUS_B",), ("STAN",), ("FE",), ("V33", "Default", "MOC")), obszary={"Default": LOGIKA, "V33": LOGIKA, "MOC": LOGIKA}, zapis=J, gotowe=J if "--bez-routera" in sys.argv else None)
    print("sieci z kłopotem:", n, flush=True)
    print("ścieżek i przelotek:", len(r.b.GetTracks()))
    wylewki(r)
    fill(r.b)
    zszyj(r)
    fill(r.b)
    zle = 0
    try:
        zwarcia(r.b)
    except SystemExit:
        zle = 1
    opisy(r)
    pcbnew.SaveBoard(PCB, r.b)
    drc()
    if zle:
        sys.exit(1)


def drc():
    b = pcbnew.LoadBoard(PCB)
    fill(b)
    out = os.path.join(checks.WORK if hasattr(checks, "WORK") else "/home/claude/work/revkn", "r", "CORE01-drc.rpt")
    pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
    n = {}
    for m in re.findall(r"^\[(\w+)\]", open(out, encoding="utf-8").read(), re.M):
        n[m] = n.get(m, 0) + 1
    print("DRC:", n)


if __name__ == "__main__":
    drc() if "--drc" in sys.argv else main()
