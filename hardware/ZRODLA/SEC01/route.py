"""Ścieżki, wylewki i kontrola DRC płytki SEC01 rev. B.
1) klasy sieci i reguły odstępów (izolacja), 2) ręcznie zadane tory prądowe i pasek FE, 3) router siatkowy siatka.py (sygnały),
4) wylewki i przelotki, 5) DRC KiCada. Uruchomienie: python3 route.py [--bez-routera]"""
import json
import math
import os
import re
import subprocess
import sys

import pcbnew

import checks

K = checks.A
D = K.dir
PCB, PRO = os.path.join(D, "SEC01.kicad_pcb"), os.path.join(D, "SEC01.kicad_pro")
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
W, H = 156.2, 86.9
F, B, I1, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
STREFA = {"sterownik": "Default", "magistrala": "BUS", "ekran": "FE"}
VIN, V_F, SW = "V_IN", K.of("D201", 2), K.of("D204", 1)
VFP, SWP = K.of("D602", 2), K.of("D603", 1)
MOC = {"+24V", "+5V", VIN, V_F, SW, VFP, SWP, "+24VP", "+12V", "V_CZ", "V_SYG", "U1", "U2", "U3", "U4", "DZW", "SWI", "WEW", "R1C", "R1N", "R2C", "R2N", checks.MA + "K12", checks.MA + "K12F", "/Watchdog i front/F_5V"}
IZO = ["BUS"]
M0 = checks.SW + "M_0V"
PLANY = ("GND", "+3V3", M0)          # sieci z własną płaszczyzną

WYJSCIA = (M0,)   # masę i 3,3 V logiki prowadzi router razem z sygnałami


def cls(net):
    c = STREFA.get(K.zone(net), "Default")
    return "MOC" if c == "Default" and net in MOC else c


def project():
    p = json.load(open(PRO))
    base = dict(bus_width=12, clearance=0.2, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1,
                pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", track_width=0.2, via_diameter=0.6, via_drill=0.3, wire_width=6)
    w = {"Default": 0.2, "MOC": 0.5, "BUS": 0.3, "FE": 0.5}
    p["net_settings"] = {"classes": [dict(base, name=n, track_width=x) for n, x in w.items()], "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": cls(n), "pattern": n} for n in sorted(K.nets) if cls(n) != "Default"]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.15, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2,
                                                                  min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    json.dump(p, open(PRO, "w"), indent=2, ensure_ascii=False)
    r = ["(version 1)"]
    for a in IZO:
        r.append('(rule "izolacja %s"\n  (condition "A.NetClass == \'%s\' && B.NetClass != \'%s\' && B.NetClass != \'FE\' && B.NetName != \'\' && B.NetName != \'unconnected-*\'")\n  (constraint clearance (min %smm)))' % (a, a, a, "2.5"))
    r.append('(rule "odstep FE"\n  (condition "A.NetClass == \'FE\' && B.NetClass != \'FE\' && B.NetName != \'\' && B.NetName != \'unconnected-*\'")\n  (constraint clearance (min 1.5mm)))')
    open(os.path.join(D, "SEC01.kicad_dru"), "w", encoding="utf-8").write("\n".join(r) + "\n")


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


# obrysy płaszczyzn (granice stref izolacji)
LOGIKA = [(0.6, 0.6), (101.0, 0.6), (101.0, 27.1), (139.0, 27.1), (139.0, 28.0), (155.6, 28.0), (155.6, 86.3), (0.6, 86.3)]
MAG = [(104.4, 0.6), (137.9, 0.6), (137.9, 8.0), (134.7, 8.0), (134.7, 24.3), (104.4, 24.3)]
# warstwa 3: +3,3 V logiki, a w środku płytki +12 V i +24VP
P33 = [(0.6, 0.6), (101.0, 0.6), (101.0, 27.1), (139.0, 27.1), (139.0, 28.0), (155.6, 28.0), (155.6, 86.3), (109.2, 86.3), (109.2, 45.8), (46.2, 45.8), (46.2, 86.3), (0.6, 86.3)]
P12 = [(46.6, 46.2), (57.6, 46.2), (57.6, 57.3), (81.0, 57.3), (81.0, 62.4), (46.6, 62.4)]
P24 = [(58.0, 46.2), (108.8, 46.2), (108.8, 59.4), (84.6, 59.4), (84.6, 67.6), (72.0, 67.6), (72.0, 64.9), (81.4, 64.9), (81.4, 56.9), (58.0, 56.9)]
PG3 = [(46.6, 68.0), (108.8, 68.0), (108.8, 86.3), (46.6, 86.3)]
# pasy bez ścieżek na wszystkich warstwach
BARIERY = [(101.2, 0.0, 104.3, 27.3), (104.0, 24.4, 139.0, 26.95), (139.0, 25.4, 156.2, 27.75)]


def tory(r):
    pin = lambda e, net: [k for k in range(1, 10) if K.of(e, k) == net][0]
    P = lambda e, net: r.pad(e, pin(e, net))
    # linie: zacisk -> transil krótko; masa transila własną przelotką
    for n in range(1, 25):
        g = (n - 1) // 8; x_, sh = ("X701", "X801", "X901")[g], (checks.S1, checks.S2, checks.S3)[g]
        L, d = sh + "L%d" % n, "D%d" % (1300 + n)
        r.t(L, F, 0.6, P(x_, L), P(d, L))
    # wyjścia: górą z klucza, przelotka, dołem do zacisku; transil przy zacisku
    for u, tab in (("U1101", (("U1", 15, 16, "D1101"), ("U2", 17, 18, "D1102"), ("U3", 25, 26, "D1103"), ("U4", 27, 28, "D1104"))), ("U1102", (("DZW", 15, 16, "D1105"), ("SWI", 17, 18, "D1106"), ("WEW", 25, 26, "D1107")))):
        for net, a, b, d in tab:
            pa, pb, z = r.pad(u, a), r.pad(u, b), P("X1101", net)
            xm = (pa[0] + pb[0]) / 2; xo = xm + (0.25 if a in (25,) else -0.25 if a == 17 else -0.2 if a == 15 else 0.2)
            r.t(net, F, 0.35, pa, pb); r.t(net, F, 0.7, (xm, pa[1] + 0.3), (xm, 68.0), (xo, 68.3), (xo, 70.1)); r.v(net, (xo, 69.2), (xo, 70.1), d=0.7, h=0.35)
            r.t(net, B, 0.8, (xo, 69.2), (xo, 70.1), (xo + 0.35 * (z[0] - xo), 72.5), (z[0], z[1] - 3.5)); r.t(net, B, 1.4, (z[0], z[1] - 3.5), z); r.t(net, F, 0.8, P(d, net), z)
        vs, cap, j = ("V_CZ", "C1101", "J601") if u == "U1101" else ("V_SYG", "C1104", "J602")
        xc = (r.pad(u, 20)[0] + r.pad(u, 23)[0]) / 2; yp = r.pad(u, 20)[1]; pj = r.pad(j, 2); pc = P(cap, vs)
        r.t(vs, F, 0.4, r.pad(u, 20), r.pad(u, 23)); r.t(vs, F, 1.3, (xc, yp + 0.5), (xc, 67.7)); r.t(vs, F, 1.0, (xc, 67.7), (pc[0], 68.4), pc)
        r.v(vs, (xc - 0.9, 67.5), (xc - 0.3, 67.5), (xc + 0.3, 67.5), d=0.6, h=0.3)
        bx = 71.0 if u == "U1101" else 82.4
        r.t(vs, B, 1.8, pj, (bx, pj[1])); r.t(vs, B, 1.4, (bx, pj[1]), (bx, 67.4), (bx - 0.3 if u == "U1101" else bx + 0.3, 67.7), (xc, 67.7))
    # kwarc: obie linie tylko górą
    i5, i6, y1_, y3_ = r.pad("U301", 5), r.pad("U301", 6), r.pad("Y301", 1), r.pad("Y301", 3)
    oi, oo = checks.ST + "OSC_IN", checks.ST + "OSC_OUT"
    c8, c9 = P("C308", oi), P("C309", oo)
    r.t(oi, F, 0.2, i5, (110.5, i5[1]), (109.6, y1_[1]), y1_, c8)
    r.t(oo, F, 0.2, i6, (110.6, i6[1]), (109.8, 43.75), (109.8, 44.1), (109.45, 44.45), (c9[0] + 0.3, 44.45), (y3_[0], 44.1), y3_); r.t(oo, F, 0.2, (c9[0] + 0.3, 44.45), (c9[0], 44.75), c9)
    # zasilanie 24 V: jedna szeroka ścieżka z zacisku, rozgałęzienie na elektronikę (F201) i tor czujek (F601)
    z, fe_, fp_ = r.pad("X1201", 1), P("F201", VIN), P("F601", VIN)
    r.t(VIN, F, 2.4, z, (109.5, 77.0), (109.5, 71.0)); r.t(VIN, F, 2.0, (109.5, 71.0), fp_); r.t(VIN, F, 2.0, (109.5, 71.0), fe_)
    f2, d2, d1 = P("F201", V_F), P("D202", V_F), P("D201", V_F)
    r.t(V_F, F, 1.6, f2, (f2[0], 67.4), d1); r.t(V_F, F, 1.6, d2, (d1[0] - 1.0, d1[1]), d1)
    c1, c7 = P("C201", "+24V"), P("C207", "+24V")
    r.t("+24V", F, 1.2, P("D201", "+24V"), c1); r.t("+24V", F, 0.8, (c1[0], c1[1]), (c7[0], 61.3), c7); r.t("+24V", F, 0.5, ("U202", 5), (c7[0] - 1.6, r.pad("U202", 5)[1]), c7)
    # tor czujek: bezpiecznik, transil, dioda, warstwa 3
    r.t(VFP, F, 2.4, P("F601", VFP), (99.6, 67.6), P("D601", VFP), P("D602", VFP))
    dk = P("D602", "+24VP"); cp = P("C601", "+24VP")
    r.t("+24VP", F, 2.4, dk, (dk[0], 54.4)); r.v("+24VP", *[(dk[0] + a, b) for a in (-0.9, 0.0, 0.9) for b in (53.7, 54.6)])
    r.v("+24VP", *[(cp[0] + 3.4, cp[1] + b) for b in (-1.2, 0.0, 1.2)]); r.t("+24VP", F, 2.4, cp, (cp[0] + 3.4, cp[1]))
    c2, c3, vi = P("C602", "+24VP"), P("C603", "+24VP"), r.pad("U601", 2)
    ym = (c2[1] + c3[1]) / 2
    r.t("+24VP", F, 1.6, c2, c3); r.v("+24VP", (c2[0] - 0.9, ym), (c2[0], ym), (c2[0] + 0.9, ym)); r.t("+24VP", F, 1.0, (c2[0] - 0.9, ym), (c2[0] + 0.9, ym)); r.t("+24VP", F, 0.6, vi, (c2[0], vi[1]), c2)
    s8, k3, l1 = r.pad("U601", 8), P("D603", SWP), P("L601", SWP)
    r.t(SWP, F, 0.6, s8, (s8[0] - 1.6, s8[1])); r.t(SWP, F, 2.0, (s8[0] - 2.0, s8[1] + 0.6), k3, (l1[0] + 1.4, k3[1]), (l1[0], l1[1] + 2.5), l1)
    l2 = P("L601", "+12V")
    r.t("+12V", F, 2.4, (l2[0], l2[1] - 2.4), (l2[0], l2[1] + 4.2))
    for c in ("C607", "C608", "C609"):
        q = P(c, "+12V"); r.t("+12V", F, 1.6, q, (l2[0], q[1])); g = P(c, "GND"); r.v("GND", (g[0] - 1.5, g[1] - 0.6), (g[0] - 1.5, g[1] + 0.6)); r.t("GND", F, 1.0, g, (g[0] - 1.5, g[1]), (g[0] - 1.5, g[1] - 0.6)); r.t("GND", F, 1.0, (g[0] - 1.5, g[1]), (g[0] - 1.5, g[1] + 0.6))
    r.v("+12V", *[(l2[0] + a, l2[1] + b) for a in (-0.7, 0.7) for b in (4.5, 5.5)]); r.t("+12V", F, 2.4, (l2[0], l2[1] + 4.2), (l2[0], l2[1] + 5.4))
    a = P("D603", "GND"); r.v("GND", *[(a[0] + q, a[1] - 2.3) for q in (-1.5, -0.5, 0.5, 1.5)] if False else [(a[0] + q, a[1] + 2.0) for q in (-1.5, -0.5, 0.5, 1.5)]); r.t("GND", F, 2.0, a, (a[0], a[1] + 1.6)); r.t("GND", F, 0.8, (a[0] - 1.5, a[1] + 2.0), (a[0] + 1.5, a[1] + 2.0))
    # magistrala: przelot między zaciskami
    a_, b_ = checks.SW + "M_A", checks.SW + "M_B"
    r.t(a_, B, 0.5, ("X501", 9), (110.6, 9.0), (r.pad("X501", 6)[0], 9.0), ("X501", 6))
    r.t(b_, B, 0.5, ("X501", 8), (r.pad("X501", 8)[0], 2.3), (r.pad("X501", 5)[0], 2.3), ("X501", 5))
    r.t(M0, F, 0.5, ("R508", [p for p in (1, 2) if K.of("R508", p) == M0][0]), (133.2, 21.5), ("PS501", 5))
    # zacisk najpierw do tłumika D501
    d1, d2 = r.pad("D501", 1), r.pad("D501", 2)
    r.v(a_, (d1[0], 9.0)); r.t(a_, F, 0.5, (d1[0], 9.0), d1)
    r.t(b_, F, 0.4, ("X501", 8), (113.4, 7.93), (113.4, 13.9), (d2[0], d2[1]))


def wyjscia(r):
    """Każdy pad SMD masy i +5 V dostaje własną przelotkę do płaszczyzny, zanim ruszy router."""
    zn = lambda n: K.zone(n) if n else None
    pads = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetBoundingBox(), p.GetNetname(), p, f.GetReference()) for f in r.b.GetFootprints() for p in f.Pads()]
    seg = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 2e6, t.GetNetname()) for t in r.b.GetTracks()]
    HO = __import__("place").HOLES_ADA

    def dseg(x, y, s):
        L = (s[2] - s[0]) ** 2 + (s[3] - s[1]) ** 2
        k = 0 if L == 0 else max(0, min(1, ((x - s[0]) * (s[2] - s[0]) + (y - s[1]) * (s[3] - s[1])) / L))
        return math.hypot(s[0] + k * (s[2] - s[0]) - x, s[1] + k * (s[3] - s[1]) - y) - s[4]

    def odst(n, m):
        a, c = zn(n), zn(m)
        return 0.22 if a == c or c is None else (1.55 if "uziemienie" in (a, c) else 2.55)

    def ok(x, y, rr, net):
        if any(a - rr < x < c + rr and b_ - rr < y < d + rr for a, b_, c, d in (BARIERY if W > 150 and H > 80 else ())):
            return False
        for px, py, bb, n, p, _ in bl_p:
            dx = max(bb.GetLeft() / 1e6 - x, x - bb.GetRight() / 1e6, 0); dy = max(bb.GetTop() / 1e6 - y, y - bb.GetBottom() / 1e6, 0)
            if n != net and math.hypot(dx, dy) < rr + odst(net, n):
                return False
            if n == net and rr > 0.25 and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and math.hypot(dx, dy) < rr + 0.05:
                return False                       # przelotka nie w polu lutowniczym
        for s_ in bl_s:
            if s_[5] != net and dseg(x, y, s_) < rr + odst(net, s_[5]):
                return False
            if s_[5] == net and rr > 0.25 and s_[0] == s_[2] and s_[1] == s_[3] and dseg(x, y, s_) < rr + 0.25:
                return False
        return all(math.hypot(x - hx, y - hy) > 3.4 for hx, hy in HO) and 0.8 < x < W - 0.8 and 0.8 < y < H - 0.8

    brak, n_ = [], 0
    for px, py, bb, net, p, ref in pads:
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or net not in WYJSCIA or not p.GetNumber():
            continue
        if any(dseg(px, py, s_) < 0.05 and s_[5] == net for s_ in seg):
            continue
        bl_p = [q for q in pads if abs(q[0] - px) < 14 and abs(q[1] - py) < 14]
        bl_s = [q for q in seg if min(q[0], q[2]) - 8 < px < max(q[0], q[2]) + 8 and min(q[1], q[3]) - 8 < py < max(q[1], q[3]) + 8]
        hw, hh = (bb.GetRight() - bb.GetLeft()) / 2e6, (bb.GetBottom() - bb.GetTop()) / 2e6
        cand = sorted((math.hypot(max(abs(i * .1) - hw, 0), max(abs(j * .1) - hh, 0)) + 0.02 * math.hypot(i * .1, j * .1), px + i * .1, py + j * .1) for i in range(-35, 36) for j in range(-35, 36))
        for d, x, y in cand:
            if d > 2.2:
                brak.append("%s-%s" % (ref, p.GetNumber()))
                break
            if d < 0.3 or not ok(x, y, 0.3, net):
                continue
            if all(ok(px + (x - px) * k / 12, py + (y - py) * k / 12, 0.15, net) for k in range(13)):
                r.t(net, F, 0.3, (px, py), (x, y)); r.v(net, (x, y), d=0.6, h=0.3)
                seg += [(px, py, x, y, 0.15, net), (x, y, x, y, 0.3, net)]
                n_ += 1
                break
    print("wyjścia do płaszczyzn:", n_, "bez miejsca:", brak)


def plany(r, priority=0):
    for net, ly, p in (("GND", I1, LOGIKA), ("+3V3", I2, P33), ("+12V", I2, P12), ("+24VP", I2, P24), ("GND", I2, PG3), (M0, I1, MAG), (M0, I2, MAG)):
        r.zone(net, ly, p, name="P%d_%s_%s" % (2 if ly == I1 else 3, cls(net), net.strip("+/")[-4:]))


def zakazy(r):
    """Bez miedzi pod łbami śrub M3 (promień 3,25 mm), wszystkie warstwy."""
    for x1, y1, x2, y2 in BARIERY:                    # bariery stref: żadnej ścieżki ani przelotki na żadnej warstwie
        z = pcbnew.ZONE(r.b)
        z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        s_ = pcbnew.LSET()
        for ly in (F, I1, I2, B):
            s_.addLayer(ly)
        z.SetLayerSet(s_); z.SetZoneName("bariera")
        o = z.Outline(); o.NewOutline()
        for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
            o.Append(MM(x), MM(y))
        r.b.Add(z)
    for hx, hy in __import__("place").HOLES_ADA:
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


def znaczniki(r):
    for i, (x, y) in enumerate(((3.0, 47.5), (50.5, 66.0), (153.0, 32.5))):
        f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Fiducial.pretty", "Fiducial_1mm_Mask2mm")
        f.SetReference("FID%d" % (i + 1)); f.Reference().SetVisible(False); f.Value().SetVisible(False)
        r.b.Add(f); f.SetPosition(V(x, y))


def zwarcia(b):
    """Kontrola niezależna od DRC (shapely): miedź różnych sieci w warstwie nie bliżej niż 0,15 mm, a miedź różnych stref izolacji
    nie bliżej niż 2,38 mm w rzucie wszystkich warstw naraz (DRC liczy odstępy tylko w jednej warstwie)."""
    from shapely.geometry import LineString, Polygon
    from shapely.strtree import STRtree
    zle, el = 0, []                                   # (warstwy, sieć, kształt, opis, wylewka)
    LY = (F, I1, I2, B)
    pol = lambda c: Polygon([(c.CPoint(k).x / 1e6, c.CPoint(k).y / 1e6) for k in range(c.PointCount())]).buffer(0)
    for f in b.GetFootprints():
        for q in f.Pads():
            w = frozenset(l for l in LY if q.IsOnLayer(l))
            if w:
                p_ = pcbnew.SHAPE_POLY_SET(); q.TransformShapeToPolygon(p_, F if F in w else B, 0, MM(0.005))
                el.append((w, q.GetNetname(), pol(p_.Outline(0)), "%s-%s" % (f.GetReference(), q.GetNumber()), False))
    for t in b.GetTracks():
        s_, e_ = t.GetStart(), t.GetEnd(); via = t.Type() == pcbnew.PCB_VIA_T
        el.append((frozenset(LY if via else (t.GetLayer(),)), t.GetNetname(), LineString([(s_.x / 1e6, s_.y / 1e6), (e_.x / 1e6 + 1e-6, e_.y / 1e6)]).buffer(t.GetWidth() / 2e6), "przelotka" if via else "ścieżka", False))
    for z in b.Zones():
        if not z.GetIsRuleArea():
            ps = z.GetFilledPolysList(z.GetFirstLayer())
            el += [(frozenset((z.GetFirstLayer(),)), z.GetNetname(), pol(ps.Outline(k)), "wylewka", True) for k in range(ps.OutlineCount())]
    tr = STRtree([q[2] for q in el])
    pary = lambda d: ((int(i), int(k)) for i, k in zip(*tr.query([q[2] for q in el], predicate="dwithin", distance=d)) if i < k)
    for i, k in pary(0.149):
        p, q = el[i], el[k]
        if p[1] != q[1] and p[0] & q[0]:
            zle += 1; c = q[2].centroid
            print("ZWARCIE/ODSTĘP", p[1], p[3], "/", q[1], q[3], round(c.x, 2), round(c.y, 2), "%.3f" % p[2].distance(q[2]))
    if b.FindFootprintByReference("U501"):
        st = lambda n: None if not n or n.startswith("unconnected") else cls(n).replace("MOC", "Default")
        for i, k in pary(2.38):
            p, q = el[i], el[k]; a, c = st(p[1]), st(q[1])
            if not a or not c or a == c or "FE" in (a, c):
                continue
            if {p[1], q[1]} & {"GND_A", "GND_B"} and max(p[2].bounds[3], q[2].bounds[3]) > 79.5 and not (p[0] & q[0]):
                continue                               # zamierzone: pasy mas przy dolnej krawędzi po przeciwnych stronach laminatu
            zle += 1
            from shapely.ops import nearest_points
            print("STREFY ZA BLISKO", p[1], p[3], [b.GetLayerName(l) for l in p[0]], "/", q[1], q[3], [b.GetLayerName(l) for l in q[0]], [tuple(round(v, 1) for v in w.coords[0]) for w in nearest_points(p[2], q[2])], "%.2f" % p[2].distance(q[2]))
    print("kontrola zwarć własna:", "BRAK" if not zle else zle)
    if zle:
        sys.exit(1)


def wylewki(r):
    """Wylewki warstw zewnętrznych: masa logiki, 0 V magistrali, miedź chłodząca tranzystorów."""
    for ly in (F, B):
        for net, p in (("GND", LOGIKA), (M0, MAG)):
            r.zone(net, ly, p, name="%s_%s" % (cls(net), "F" if ly == F else "B"))
    # miedź chłodząca diod mocy D602 i D603
    dk, da, k3 = [r.pad(e, n) for e, n in (("D602", 1), ("D602", 2), ("D603", 1))]
    for ly in (F, B):
        r.zone("+24VP", ly, [(102.6, 52.0), (108.6, 52.0), (108.6, 60.2), (102.6, 60.2)], prio=6, solid=True, name="chlodzenie_D602_%s" % ("F" if ly == F else "B"))
    r.zone(VFP, F, [(95.2, 53.4), (101.6, 53.4), (101.6, 71.6), (95.2, 71.6)], prio=6, solid=True, name="chlodzenie_D602_A")
    r.zone(SWP, F, [(57.4, 52.6), (70.0, 52.6), (70.0, 57.2), (57.4, 57.2)], prio=6, solid=True, name="chlodzenie_D603")


ZSZYW = {"GND": (F, B, I1), M0: (F, B, I1)}


def zszyj(r, step=2.5):
    """Przelotki łączące wylewki GND i 0 V z płaszczyznami; tylko tam, gdzie jest wolne miejsce."""
    ob = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetBoundingRadius() / 1e6, p.GetNetname()) for p in r.b.GetPads()]
    tr = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 2e6, t.GetNetname()) for t in r.b.GetTracks()]
    ile = 0
    zn = lambda n: K.zone(n) if n else None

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
        return all(math.hypot(x - hx, y - hy) > 3.6 for hx, hy in __import__("place").HOLES_ADA)

    def w_srodku(x, y, net):
        return all(any(z.GetNetname() == net and z.IsOnLayer(ly) and z.HitTestFilledArea(ly, V(x, y), 0) and all(z.HitTestFilledArea(ly, V(x + a, y + b), 0) for a, b in ((.3, 0), (-.3, 0), (0, .3), (0, -.3)))
                       for z in r.b.Zones()) for ly in ZSZYW[net])
    for net in ZSZYW:
        for i in range(int(W / step)):
            for j in range(int(H / step)):
                x, y = 1.2 + i * step, 1.2 + j * step
                if x < W and y < H and wolne(x, y, net) and w_srodku(x, y, net):
                    r.v(net, (x, y), d=0.6, h=0.3)
                    tr.append((x, y, x, y, 0.3, net))
                    ile += 1
    for i in range(28):                               # przetwornica U202: gęsta siatka przelotek masy
        for j in range(20):
            x, y = 116.0 + 0.85 * i, 53.0 + 0.85 * j
            if wolne(x, y, "GND") and w_srodku(x, y, "GND"):
                r.v("GND", (x, y), d=0.6, h=0.3); tr.append((x, y, x, y, 0.3, "GND")); ile += 1
    fill(r.b)
    dod = 0
    for z in list(r.b.Zones()):                       # każda wyspa wylewki dostaje przelotkę do płaszczyzny
        net, ly = z.GetNetname(), z.GetFirstLayer()
        if ly not in (F, B) or net not in ZSZYW:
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
                if one.Contains(V(x, y)) and wolne(x, y, net) and any(q.GetNetname() == net and q.IsOnLayer(ZSZYW[net][2]) and q.HitTestFilledArea(ZSZYW[net][2], V(x, y), 0) for q in r.b.Zones()):
                    r.v(net, (x, y), d=0.6, h=0.3)
                    tr.append((x, y, x, y, 0.3, net))
                    dod += 1
                    break
    print("przelotki zszywające:", ile, "+", dod)


def opisy(r):
    """Oznaczenia: referencje bez kolizji (te, na które brak miejsca, idą na warstwę montażową), opisy zacisków i diod, nazwa płytki,
    powiązanie elementów ze schematem."""
    net = open(os.path.join(os.path.dirname(D), "SEC01.net"), encoding="utf-8").read()
    sc = {}
    for c in net[:net.index("(libparts")].split("(comp (ref ")[1:]:
        ref = c[1:c.index('"', 1)]
        ts = re.findall(r'\(tstamps "?([^"\)\s]+)"?\)', c)
        if len(ts) < 2:
            continue
        sc[ref] = "/" + (ts[0].strip("/") + "/" if ts[0].strip("/") else "") + ts[1]

    def txt(s_, x, y, layer=pcbnew.F_SilkS, size=0.9, ang=0, bold=False):
        q = pcbnew.PCB_TEXT(r.b)
        q.SetText(s_); q.SetPosition(V(x, y)); q.SetLayer(layer); q.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); q.SetTextThickness(MM(0.15 * max(size, 0.9)))
        q.SetTextAngleDegrees(ang); q.SetMirrored(layer == pcbnew.B_SilkS)
        r.b.Add(q)
        return q
    stale = []
    NAP = {"X701": ["%d" % c for c in range(8, 0, -1)] + ["0V"], "X801": ["%d" % c for c in range(16, 8, -1)] + ["0V"], "X501": ["", "", "EKR", "0V", "B", "A", "0V", "B", "A"],
           "X901": ["0V"] + ["%d" % c for c in range(17, 25)], "X1101": ["+1", "+2", "+3", "+4", "0V", "DZW", "SWI", "WEW", "0V"], "X1201": ["+24V", "0V", "+12V", "A", "B", "P1", "P1", "P2", "P2"]}
    for ref, names in NAP.items():
        for i, s_ in enumerate(names):
            if s_:
                txt(s_, r.pad(ref, i + 1)[0], 9.8 if ref in ("X701", "X801", "X501") else 77.1, pcbnew.B_SilkS, 1.1)
    for s_, x, y in (("LINIE 1-8", 25.3, 11.8), ("LINIE 9-16", 78.1, 11.8), ("RS-485 CORE", 118.0, 11.8), ("LINIE 17-24", 25.3, 74.9), ("CZUJKI", 65.4, 74.9), ("SYRENY", 88.3, 74.9), ("ZASILANIE  MAG. ALARMOWA  PRZEKAZNIKI", 130.9, 74.9)):
        txt(s_, x, y, pcbnew.B_SilkS, 1.1)
    stale.append(txt("SEC01", 7.8, 40.0, size=1.6)); stale.append(txt("rev. B 2026-12", 7.8, 42.6, size=0.9))
    for j_, x_ in (("CZUJKI", 73.6), ("SYRENY", 79.6)):
        stale.append(txt("12", x_ - 2.4, 61.0, size=0.8)); stale.append(txt("24", x_ - 2.4, 66.1, size=0.8))
    stale.append(txt("ADRES 1-127", *OPIS_DIP, size=0.9)); txt("SWD 1 = 3V3", 137.0, 36.2, pcbnew.B_SilkS, 0.9)
    stale.append(txt("TASMA TYP A", 62.4, 41.5, size=0.8, ang=90))
    logo(r, 1.9, 34.0, 0.42)
    zaj = []                                           # prostokąty zajęte: pady, opisy, obrysy na warstwie opisowej
    for f in r.b.GetFootprints():
        for p in f.Pads():
            zaj.append(p.GetBoundingBox())
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                zaj.append(g.GetBoundingBox())
    zaj += [q.GetBoundingBox() for q in stale]
    zaj += [pcbnew.BOX2I(V(1.7, 33.8), pcbnew.VECTOR2I(MM(12.2), MM(3.8)))]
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
        obce = [g.GetBoundingBox(False, False) for g in r.b.GetFootprints() if g is not f and g.GetReference() != ref and g.GetReference() in sc]
        best = None
        for d in (0.55, 0.8, 1.1, 1.5):
            for a, x, y in ([(0, cx, cy + k) for k in (0, 2.6, -2.6)] if ref[0] == 'X' else []) + [(0, cx + k, cy + sg * (hh + d)) for sg in (-1, 1) for k in (0, -0.8, 0.8, -1.6, 1.6)] + [(90, cx + sg * (hw + d), cy + k) for sg in (-1, 1) for k in (0, -0.8, 0.8)] + [(0, cx + sg * (hw + L / 2 + d - 0.3), cy) for sg in (1, -1)] + ([(0, cx, cy)] if hw > 2.5 and d < 0.6 else []):
                q.SetPosition(V(x, y)); q.SetTextAngleDegrees(a)
                b = q.GetBoundingBox(); b.Inflate(MM(-0.02))
                if b.GetLeft() < MM(0.4) or b.GetTop() < MM(0.4) or b.GetRight() > MM(W - 0.4) or b.GetBottom() > MM(H - 0.4) or any(b.Intersects(z) for z in zaj):
                    continue
                odl = lambda q_, m_: math.hypot(max(q_.GetLeft() - m_.GetRight(), m_.GetLeft() - q_.GetRight(), 0), max(q_.GetTop() - m_.GetBottom(), m_.GetTop() - q_.GetBottom(), 0))
                sr = lambda m_: math.hypot(b.Centre().x - m_.Centre().x, b.Centre().y - m_.Centre().y)
                if min(odl(b, g_) for g_ in obce) < odl(b, bb) + MM(0.05) and min(map(sr, obce)) < sr(bb) + MM(0.3):
                    continue                           # napis przy cudzym elemencie myli montera
                best = b
                break
            if best:
                break
        if best:
            zaj.append(best)
        else:
            q.SetPosition(V(cx, cy)); q.SetTextAngleDegrees(0); q.SetLayer(pcbnew.F_Fab); ukryte.append(ref)
        if ref[0] in "XKL" or ref[:2] == "PS" or ref in ("J301", "C201", "J401"):
            zaj.append(pcbnew.BOX2I(V(cx - hw, cy - hh), pcbnew.VECTOR2I(MM(2 * hw), MM(2 * hh))))                             # cudzy opis nie trafia pod duży element
    print("referencje tylko na warstwie montażowej:", len(ukryte), ukryte)


OPIS_DIP, OPIS_SWD = (146.0, 54.2), (133.6, 51.9)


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


def sprzataj(r):
    """Usuwa kikuty krótsze niż 0,6 mm: koniec ścieżki, który nie leży na polu, przelotce ani innej ścieżce tej sieci."""
    n = 0
    for _ in range(3):
        el = list(r.b.GetTracks()) + list(r.b.GetPads())
        for t in [t for t in r.b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetLength() < MM(0.6)]:
            for e in (t.GetStart(), t.GetEnd()):
                if not any(q.GetNetCode() == t.GetNetCode() and q.IsOnLayer(t.GetLayer()) and q.m_Uuid.AsString() != t.m_Uuid.AsString() and q.HitTest(e) for q in el):
                    r.b.Delete(t); n += 1; el = list(r.b.GetTracks()) + list(r.b.GetPads())
                    break
    r.b.BuildConnectivity(); cn = r.b.GetConnectivity()
    for t in [t for t in r.b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetLength() < MM(0.6) and cn.TestTrackEndpointDangling(t, False)]:
        r.b.Delete(t); n += 1
    # siatka 0,1 mm bywa o kilka mikrometrów za ciasna przy skosach: taka ścieżka jest zwężana o 0,012 mm
    z = 0; el = [q for q in list(r.b.GetTracks()) + list(r.b.GetPads())]
    bb = [(q, q.GetBoundingBox()) for q in el]
    for t in [t for t in r.b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and not t.IsLocked()]:
        b0 = t.GetBoundingBox(); b0.Inflate(MM(0.21)); s0 = t.GetEffectiveShape(t.GetLayer())
        for q, b1 in bb:
            if q.GetNetCode() != t.GetNetCode() and b0.Intersects(b1) and q.IsOnLayer(t.GetLayer()) and s0.Collide(q.GetEffectiveShape(t.GetLayer()), MM(0.2) - 10):
                t.SetWidth(t.GetWidth() - MM(0.012)); z += 1
                break
    print("usunięte kikuty:", n, "zwężone:", z)


def main():
    project()
    r = R()
    for x in list(r.b.GetTracks()) + list(r.b.Zones()) + [f for f in r.b.GetFootprints() if f.GetReference()[:3] == "FID"] + [q for q in r.b.GetDrawings() if q.GetLayer() != pcbnew.Edge_Cuts]:
        r.b.Delete(x)
    znaczniki(r)
    zakazy(r)
    tory(r)
    wyjscia(r)
    plany(r)
    pcbnew.SaveBoard(PCB, r.b)
    import siatka
    J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sec01_revB_trasy.json")
    n = siatka.trasuj(r, W, H, cls, [n for n in sorted(K.nets) if len(K.nets[n]) > 1], {"GND": LOGIKA, "+3V3": P33, "+12V": P12, "+24VP": P24, M0: MAG},
                      (("BUS",), ("FE",), ("Default", "MOC")), obszary={"Default": LOGIKA, "MOC": LOGIKA, "BUS": MAG}, zapis=J, gotowe=J if "--bez-routera" in sys.argv else None)
    print("sieci z kłopotem:", n, flush=True)
    print("ścieżek i przelotek:", len(r.b.GetTracks()))
    sprzataj(r)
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
    out = os.path.join(checks.WORK if hasattr(checks, "WORK") else "/home/claude/work/revsn", "r", "SEC01-drc.rpt")
    pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
    n = {}
    for m in re.findall(r"^\[(\w+)\]", open(out, encoding="utf-8").read(), re.M):
        n[m] = n.get(m, 0) + 1
    print("DRC:", n)


if __name__ == "__main__":
    drc() if "--drc" in sys.argv else main()
