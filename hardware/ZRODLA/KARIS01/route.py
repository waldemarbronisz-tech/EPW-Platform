"""Ścieżki, wylewki i kontrola DRC płytki KARIS01 rev. B.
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
PCB, PRO = os.path.join(D, "KARIS01.kicad_pcb"), os.path.join(D, "KARIS01.kicad_pro")
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
W, H = 102.8, 86.9
F, B, I1, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
STREFA = {"sterownik": "Default", "magistrala": "BUS", "ekran": "FE"}
VIN, V_F, SW = "V_IN", K.of("D201", 2), K.of("D204", 1)
VS = checks.ZC + "+24VS"
MOC = {"+24V", "+5V", VIN, V_F, SW, VS, "/Watchdog i front/F_5V"} | {n for n in K.nets if re.search(r"(^AI|/S\d_24V$|/N)\d?", n) and re.fullmatch(r"AI\d|.*/S\d_24V|.*/N\d", n)}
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
    open(os.path.join(D, "KARIS01.kicad_dru"), "w", encoding="utf-8").write("\n".join(r) + "\n")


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
LOGIKA = [(0.6, 0.6), (102.2, 0.6), (102.2, 59.9), (53.2, 59.9), (53.2, 86.3), (0.6, 86.3)]
MAG = [(55.8, 62.6), (88.9, 62.6), (88.9, 67.2), (83.9, 67.2), (83.9, 69.3), (81.0, 71.0), (81.0, 76.3), (85.1, 76.3), (85.1, 86.3), (55.8, 86.3)]
# pasy bez ścieżek na wszystkich warstwach
BARIERY = [(53.25, 59.95, 102.8, 62.55), (53.25, 62.55, 55.75, 86.9)]


def tory(r):
    # kanały: zacisk -> bezpiecznik -> transil szeroko i krótko, masa transila od razu na płaszczyznę
    for ch in range(1, 9):
        n, x_ = 1000 + 100 * ch, "X701" if ch < 4 else "X801" if ch < 7 else "X601"
        zac = lambda net: [r.pad(x_, k) for k in range(1, 10) if K.of(x_, k) == net][0]
        pin = lambda e, net: [r.pad(e, k) for k in (1, 2) if K.of(e, k) == net][0]
        f, d, ai, N_ = "F%d" % (n + 1), "D%d" % (n + 1), "AI%d" % ch, K.of("D%d" % (n + 1), 1)
        r.t(ai, F, 1.0, zac(ai), pin(f, ai))
        a, b = pin(f, N_), pin(d, N_)
        r.t(N_, F, 1.2, a, (b[0], a[1]), b)
        g = pin(d, "GND"); y = 11.75 if ch < 7 else H - 11.75
        for q in (-0.6, 0.6):
            r.t("GND", F, 0.8, g, (g[0] + q, y)); r.v("GND", (g[0] + q, y))
        if ch not in (1, 6, 7):
            S_ = checks.ZC + "S%d_24V" % ch
            r.t(S_, F, 0.8, zac(S_), pin("F%d" % (600 + ch), S_))
        # tranzystor bocznika: oporniki do dużego pola krótko i szeroko
        dr, sr = K.of("Q%d" % (n + 1), 2), K.of("Q%d" % (n + 1), 3)
        q2 = [p.GetPosition() for p in r.b.FindFootprintByReference("Q%d" % (n + 1)).Pads() if p.GetNumber() == "2"]
        tab = min(q2, key=lambda p: p.x); tx, ty = tab.x / 1e6, tab.y / 1e6
        rd = pin("R%d" % (n + 2), dr)
        r.t(dr, F, 0.8, rd, (tx, rd[1] + (0.6 if rd[1] < ty else -0.6)), (tx, ty))
        for dy in (-1.4, 0.0, 1.4):                     # przelotki miedzi chłodzącej
            r.v(dr, (tx + 2.0, ty + dy), d=0.6, h=0.3); r.t(dr, F, 0.6, (tx, ty + dy), (tx + 2.0, ty + dy))
            r.t(dr, B, 0.6, (tx + 2.0, ty + dy), (tx - 1.0, ty + dy))
        m1 = K.of("R%d" % (n + 1), 2) if K.of("R%d" % (n + 1), 1) == N_ else K.of("R%d" % (n + 1), 1)
        r.t(m1, F, 0.8, pin("R%d" % (n + 1), m1), pin("R%d" % (n + 2), m1))
    # kwarc: obie linie tylko górą
    i5, i6, y1_, y3_ = r.pad("U301", 5), r.pad("U301", 6), r.pad("Y301", 1), r.pad("Y301", 3)
    pin = lambda c, n: [p for p in (1, 2) if K.of(c, p) == n][0]
    oi, oo = checks.ST + "OSC_IN", checks.ST + "OSC_OUT"
    c8, c9 = r.pad("C308", pin("C308", oi)), r.pad("C309", pin("C309", oo))
    r.t(oi, F, 0.2, i5, (72.3, i5[1]), (71.4, y1_[1]), y1_, c8)
    r.t(oo, F, 0.2, i6, (72.4, i6[1]), (71.6, 42.05), (71.6, 42.4), (71.25, 42.75), (c9[0] + 0.3, 42.75), (y3_[0], 42.4), y3_); r.t(oo, F, 0.2, (c9[0] + 0.3, 42.75), (c9[0], 43.05), c9)
    # zasilanie 24 V: bezpiecznik, transil, dioda; osobno tor czujników
    P = lambda e, net: r.pad(e, pin(e, net))
    z = r.pad("X601", 8)
    r.t(VIN, F, 2.0, z, (z[0], 77.2), (38.0, 75.4), P("F201", VIN)); r.t(VIN, F, 1.6, (z[0], 77.2), P("D206", VIN)); r.t(VIN, F, 1.4, (z[0], 77.2), (44.2, 74.6), P("D207", VIN))
    f2, d2, d1 = P("F201", V_F), P("D202", V_F), P("D201", V_F)
    r.t(V_F, F, 1.6, f2, d2); r.t(V_F, F, 1.6, d2, d1)
    r.t("+24V", F, 1.2, P("D201", "+24V"), P("C201", "+24V"))
    a, b = P("D206", VS), P("D208", VS)
    r.t(VS, F, 1.2, a, (a[0], 66.35), (b[0], 66.35), b)
    # przetwornica: dioda i kondensator wejściowy wprost przy układzie
    r.t(SW, F, 0.6, ("U202", 6), P("D204", SW)); r.t("+24V", F, 0.6, ("U202", 5), P("C207", "+24V"))
    # 74HCT595: wejście kasujące na stałe do zasilania, pod układem
    p10, p16 = r.pad("U903", 10), r.pad("U903", 16)
    r.t("+5V", F, 0.25, p10, (32.6, p10[1]), (32.6, p16[1]), p16)
    # magistrala: przelot między zaciskami
    a_, b_ = checks.SW + "M_A", checks.SW + "M_B"
    r.t(a_, B, 0.5, ("X501", 1), (57.48, 77.9), (r.pad("X501", 4)[0], 77.9), ("X501", 4))
    r.t(b_, B, 0.5, ("X501", 2), (r.pad("X501", 2)[0], 84.6), (r.pad("X501", 5)[0], 84.6), ("X501", 5))
    y5 = r.pad("PS501", 5)[1]
    r.t(M0, F, 0.5, ("R508", pin("R508", M0)), (r.pad("R508", 1)[0] - 1.2, y5), ("PS501", 5))
    # zacisk najpierw do tłumika D501
    d1, d2 = r.pad("D501", 1), r.pad("D501", 2)
    r.v(a_, (d1[0], 77.9)); r.t(a_, F, 0.5, (d1[0], 77.9), d1)
    r.t(b_, F, 0.4, ("X501", 2), (d2[0], 79.4), d2)


def pola_tranzystorow(r):
    """Miedź chłodząca pod Q1x01 (sieć drenu): góra i dół, trzy przelotki. Awaria 24 V na wejściu prądowym daje do 0,88 W."""
    for ch in range(1, 9):
        q, net = "Q%d" % (1001 + 100 * ch), K.of("Q%d" % (1001 + 100 * ch), 2)
        x, y = [v / 1e6 for v in r.b.FindFootprintByReference(q).GetPosition()]
        pr = [(x - 5.0, y - 4.0), (x + 1.2, y - 4.0), (x + 1.2, y + 4.0), (x - 5.0, y + 4.0)]
        for ly in (F, B):
            r.zone(net, ly, pr, prio=6, solid=True, name="chlodzenie_%s_%s" % (q, "F" if ly == F else "B"))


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
    for net, ly, p in (("GND", I1, LOGIKA), ("+3V3", I2, LOGIKA), (M0, I1, MAG), (M0, I2, MAG)):
        r.zone(net, ly, p, name="P%d_%s" % (2 if ly == I1 else 3, cls(net)))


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
    for i, (x, y) in enumerate(((3.0, 49.0), (100.3, 57.0), (100.3, 36.4))):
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
    pola_tranzystorow(r)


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
            x, y = 33.5 + 0.85 * i, 45.0 + 0.85 * j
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
    net = open(os.path.join(os.path.dirname(D), "KARIS01.net"), encoding="utf-8").read()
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
    NAP = {"X701": ["0V", "AI3", "+24V", "0V", "AI2", "+24V", "0V", "AI1", "+24V"], "X801": ["0V", "AI6", "+24V", "0V", "AI5", "+24V", "0V", "AI4", "+24V"],
           "X601": ["+24V", "AI7", "0V", "+24V", "AI8", "0V", "", "ZAS", "0V"], "X501": ["A", "B", "0V", "A", "B", "0V", "EKR", "", ""]}
    for ref, names in NAP.items():
        for i, s_ in enumerate(names):
            if s_:
                txt(s_, r.pad(ref, i + 1)[0], 9.8 if ref in ("X701", "X801") else 77.1, pcbnew.B_SilkS, 1.0)
    for s_, x, y in (("AI1-AI3  0-10 V / 4-20 mA", 25.0, 11.8), ("AI4-AI6  0-10 V / 4-20 mA", 77.8, 11.8), ("AI7 AI8", 17.4, 74.9), ("ZASILANIE 24 V", 40.2, 74.9), ("RS-485", 70.0, 74.9)):
        txt(s_, x, y, pcbnew.B_SilkS, 1.1)
    stale.append(txt("KARIS01", 8.6, 42.0, size=1.6)); stale.append(txt("rev. B 2026-12", 8.6, 44.6, size=0.9))
    stale.append(txt("ADRES 1-127", *OPIS_DIP, size=0.9)); stale.append(txt("SWD", *OPIS_SWD, size=0.8))
    stale.append(txt("TASMA TYP A", 51.4, 42.3, size=0.8))
    logo(r, 2.7, 35.5, 0.42)
    zaj = []                                           # prostokąty zajęte: pady, opisy, obrysy na warstwie opisowej
    for f in r.b.GetFootprints():
        for p in f.Pads():
            zaj.append(p.GetBoundingBox())
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                zaj.append(g.GetBoundingBox())
    zaj += [q.GetBoundingBox() for q in stale]
    zaj += [pcbnew.BOX2I(V(2.5, 35.3), pcbnew.VECTOR2I(MM(12.2), MM(3.8)))]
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


OPIS_DIP, OPIS_SWD = (97.2, 53.2), (88.5, 48.85)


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
    for x in list(r.b.GetTracks()) + list(r.b.Zones()) + [f for f in r.b.GetFootprints() if f.GetReference()[:3] == "FID"] + [q for q in r.b.GetDrawings() if q.GetLayer() != pcbnew.Edge_Cuts]:
        r.b.Delete(x)
    znaczniki(r)
    zakazy(r)
    tory(r)
    wyjscia(r)
    plany(r)
    pcbnew.SaveBoard(PCB, r.b)
    import siatka
    J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "karis01_revB_trasy.json")
    n = siatka.trasuj(r, W, H, cls, [n for n in sorted(K.nets) if len(K.nets[n]) > 1], {"GND": LOGIKA, "+3V3": LOGIKA, M0: MAG},
                      (("BUS",), ("FE",), ("Default", "MOC")), obszary={"Default": LOGIKA, "MOC": LOGIKA, "BUS": MAG}, zapis=J, gotowe=J if "--bez-routera" in sys.argv else None)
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
    out = os.path.join(checks.WORK if hasattr(checks, "WORK") else "/home/claude/work/revln", "r", "KARIS01-drc.rpt")
    pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
    n = {}
    for m in re.findall(r"^\[(\w+)\]", open(out, encoding="utf-8").read(), re.M):
        n[m] = n.get(m, 0) + 1
    print("DRC:", n)


if __name__ == "__main__":
    drc() if "--drc" in sys.argv else main()
