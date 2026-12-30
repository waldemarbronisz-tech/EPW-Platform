"""Ścieżki, wylewki i kontrola DRC płytki ADA01 rev. H.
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
PCB, PRO = os.path.join(D, "ADA01.kicad_pcb"), os.path.join(D, "ADA01.kicad_pro")
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
W, H = 156.2, 86.9
F, B, I1, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
STREFA = {"sterownik": "Default", "magistrala": "BUS", "ekran": "FE", "wyzwolenie": "TRIP", "wyjścia A": "DO_A", "wyjścia B": "DO_B", "wejścia A": "DI_A", "wejścia B": "DI_B"}
CIA, CIB = "/Wyjścia DO01-DO08 (grupa A)/COM_IN_A", "/Wyjścia DO09-DO16 (grupa B)/COM_IN_B"
VIN, V_F, SW = "/Zasilanie/V_IN", K.of("D201", 2), K.of("D204", 1)
MOC = {"+24V", "+5V", VIN, V_F, SW, "/Watchdog, wyzwolenie i front/F_5V"}
IZO = ["BUS", "TRIP", "DO_A", "DO_B", "DI_A", "DI_B"]
M0, DA0, DB0 = checks.SW + "M_0V", checks.DIS + "DI_0V_A", checks.DIS + "DI_0V_B"
PLANY = ("GND", "+3V3", M0, "GND_A", "GND_B", "COM_A", "COM_B", DA0, DB0)          # sieci z własną płaszczyzną

WYJSCIA = tuple(n for n in PLANY if n not in ("GND", "+3V3"))   # masę i 3,3 V logiki prowadzi router razem z sygnałami


def cls(net):
    c = STREFA.get(K.zone(net), "Default")
    return "MOC" if c == "Default" and net in MOC else c


def project():
    p = json.load(open(PRO))
    base = dict(bus_width=12, clearance=0.2, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1,
                pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", track_width=0.2, via_diameter=0.6, via_drill=0.3, wire_width=6)
    w = {"Default": 0.2, "MOC": 0.5, "BUS": 0.3, "TRIP": 0.25, "DO_A": 0.3, "DO_B": 0.3, "DI_A": 0.25, "DI_B": 0.25, "FE": 0.5}
    p["net_settings"] = {"classes": [dict(base, name=n, track_width=x) for n, x in w.items()], "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": cls(n), "pattern": n} for n in sorted(K.nets) if cls(n) != "Default"]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.15, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2,
                                                                  min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    json.dump(p, open(PRO, "w"), indent=2, ensure_ascii=False)
    r = ["(version 1)"]
    for a in IZO:
        r.append('(rule "izolacja %s"\n  (condition "A.NetClass == \'%s\' && B.NetClass != \'%s\' && B.NetClass != \'FE\' && B.NetName != \'\' && B.NetName != \'unconnected-*\'")\n  (constraint clearance (min %smm)))' % (a, a, a, "2.5"))
    r.append('(rule "odstep FE"\n  (condition "A.NetClass == \'FE\' && B.NetClass != \'FE\' && B.NetName != \'\' && B.NetName != \'unconnected-*\'")\n  (constraint clearance (min 1.5mm)))')
    open(os.path.join(D, "ADA01.kicad_dru"), "w", encoding="utf-8").write("\n".join(r) + "\n")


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
LOGIKA = [(0.6, 29.75), (104.0, 29.75), (104.0, 27.0), (139.0, 27.0), (139.0, 28.0), (155.6, 28.0), (155.6, 68.2), (147.4, 68.2), (147.4, 77.3), (132.1, 77.3), (132.1, 82.6), (107.2, 82.6), (107.2, 60.4), (112.2, 60.4), (112.2, 51.7), (100.4, 51.7), (100.4, 52.5), (57.6, 52.5), (57.6, 51.7), (47.6, 51.7), (47.6, 52.5), (0.6, 52.5)]
DOA = [(0.6, 57.1), (18.4, 57.1), (18.4, 55.1), (35.0, 55.1), (35.0, 57.1), (49.6, 57.1), (49.6, 54.4), (56.4, 54.4), (56.4, 57.4), (51.8, 58.2), (51.8, 86.3), (0.6, 86.3)]
DOB = [(59.0, 57.1), (71.2, 57.1), (71.2, 55.1), (87.8, 55.1), (87.8, 57.1), (102.4, 57.1), (102.4, 54.4), (109.4, 54.4), (109.4, 57.4), (104.6, 58.2), (104.6, 82.6), (54.3, 82.6), (54.3, 60.6), (59.0, 60.6)]
DIA = [(0.6, 0.6), (48.4, 0.6), (48.4, 26.7), (0.6, 26.7)]
DIB = [(53.4, 0.6), (101.2, 0.6), (101.2, 26.7), (53.4, 26.7)]
MAG = [(104.4, 0.6), (137.9, 0.6), (137.9, 8.0), (134.7, 8.0), (134.7, 24.3), (104.4, 24.3)]
# pasy bez ścieżek na wszystkich warstwach
BARIERY = [(0.0, 27.25, 104.0, 29.7), (48.5, 0.0, 53.3, 27.3), (101.3, 0.0, 104.3, 27.3), (104.0, 24.4, 139.0, 26.95), (139.0, 25.4, 156.2, 27.75),
           (18.6, 52.55, 36.9, 55.05), (71.4, 52.55, 89.7, 55.05), (0.0, 54.65, 18.6, 57.1), (36.9, 54.65, 49.0, 57.1), (49.0, 52.2, 58.6, 54.2), (58.6, 54.65, 71.4, 57.1), (89.7, 54.65, 101.8, 57.1),
           (101.8, 52.2, 109.5, 54.2), (109.5, 52.6, 112.0, 58.5), (51.85, 58.2, 54.25, 84.8), (56.45, 54.2, 58.95, 60.5), (104.65, 58.2, 107.15, 84.8)]


def tory(r):
    # wyjścia: krótko z klucza na dół płytki i wachlarzem do zacisków
    for g, (u, x) in enumerate((("U601", "X601"), ("U701", "X701"))):
        for k in range(8):
            net = "DO%02d" % (8 * g + k + 1)
            a, b, t_ = r.pad(u, 22 + 2 * k), r.pad(u, 21 + 2 * k), r.pad(x, k + 2)
            xm, yv = (a[0] + b[0]) / 2, 67.35
            r.t(net, F, 0.35, a, b)
            r.t(net, F, 0.8, (xm, a[1]), (xm, yv)); r.v(net, (xm, yv), d=0.8, h=0.4)
            r.t(net, B, 0.6, (xm, yv), (t_[0], t_[1] - 1.9), t_)
            d = "D%d" % (801 + 8 * g + k)
            r.t(net, F, 0.4, (d, 2), t_)
    # transile COM: masa grupy na płaszczyznę czterema przelotkami i szeroką miedzią
    for g, d in (("GND_A", "D602"), ("GND_B", "D702")):
        n = [p.GetNumber() for p in r.b.FindFootprintByReference(d).Pads() if p.GetNetname() == g][0]
        x, y = r.pad(d, n); sg = 1 if x < r.pad(d, 3 - int(n))[0] else -1
        for dy in (-2.0, -0.7, 0.7, 2.0):
            r.t(g, F, 1.2, (x, y + dy * 0.6), (x + sg * 2.1, y + dy)); r.v(g, (x + sg * 2.1, y + dy), d=0.8, h=0.4)
    # COM od zacisku do tranzystora odcinającego: dół 2,5 mm i góra 0,7 mm między śrubą a kanałem 1, do tego płaszczyzna w warstwie 3
    for net, x, d, q in ((CIA, 0.0, "D602", "Q601"), (CIB, 52.8, "D702", "Q701")):
        n = [p.GetNumber() for p in r.b.FindFootprintByReference(d).Pads() if p.GetNetname() == net][0]
        dx, dy = r.pad(d, n); qx, qy = r.pad(q, 5); X = "X601" if d == "D602" else "X701"
        r.t(net, B, 2.5, (X, 1), (x + 5.0, 78.3), (x + 7.0, 77.0), (x + 9.9, 74.0), (x + 9.9, 67.6), (x + 9.4, 65.0), (x + 9.4, 62.6))
        r.t(net, F, 0.7, (X, 1), (x + 5.0, 78.3), (x + 8.0, 76.3), (x + 8.8, 75.5), (x + 8.8, 67.0), (dx, dy))
        r.t(net, F, 2.0, (dx, dy), (dx + 0.6, qy), (qx, qy))
        r.v(net, (x + 8.6, 67.35), (x + 9.6, 67.35), (x + 8.6, 62.2), (x + 9.6, 62.2), (x + 10.6, 62.2), d=0.8, h=0.4)
        r.t(net, F, 1.0, (x + 8.6, 67.35), (x + 9.6, 67.35), (dx, dy)); r.t(net, F, 1.2, (x + 8.6, 62.2), (x + 10.6, 62.2), (x + 10.6, qy)); r.t(net, F, 1.2, (x + 9.6, 62.2), (dx, dy))
    # kwarc: obie linie tylko górą
    i5, i6, y1_, y3_ = r.pad("U301", 5), r.pad("U301", 6), r.pad("Y301", 1), r.pad("Y301", 3)
    pin = lambda c, n: [p for p in (1, 2) if K.of(c, p) == n][0]
    oi, oo = checks.ST + "OSC_IN", checks.ST + "OSC_OUT"
    c8, c9 = r.pad("C308", pin("C308", oi)), r.pad("C309", pin("C309", oo))
    r.t(oi, F, 0.2, i5, (110.5, i5[1]), (109.6, y1_[1]), y1_, c8)
    r.t(oo, F, 0.2, i6, (110.6, i6[1]), (109.8, 43.75), (109.8, 44.1), (109.45, 44.45), (c9[0] + 0.3, 44.45), (y3_[0], 44.1), y3_); r.t(oo, F, 0.2, (c9[0] + 0.3, 44.45), (c9[0], 44.75), c9)
    # masa grup wyjść do zacisków X201-6 i X201-8 wzdłuż dolnej krawędzi (A dołem, B górą)
    ya, y1 = 85.65, r.pad("X201", 6)[1]
    r.t("GND_A", B, 1.0, (50.6, ya), (135.99, ya), ("X201", 6)); r.v("GND_A", (50.4, 84.0), (50.4, 85.65)); r.t("GND_A", B, 1.0, (50.4, 84.0), (50.4, ya), (50.6, ya))
    x8 = r.pad("X201", 8)[0]
    r.t("GND_B", F, 1.0, (103.6, 81.6), (103.6, ya), (x8, ya), ("X201", 8)); r.v("GND_B", (103.6, 81.6), (103.6, 80.4)); r.t("GND_B", F, 1.0, (103.6, 80.4), (103.6, 81.6))
    # zasilanie 24 V: przelot, bezpiecznik, transil, dioda
    r.t(VIN, F, 2.4, ("X201", 1), ("X201", 2)); r.t(VIN, B, 2.4, ("X201", 1), ("X201", 2))
    r.t("GND", F, 2.4, ("X201", 3), ("X201", 4)); r.t("GND", B, 2.4, ("X201", 3), ("X201", 4))
    r.t(VIN, F, 2.0, ("X201", 1), (r.pad("F201", 1)[0], 77.0), ("F201", 1))
    r.t(V_F, F, 1.6, ("F201", 2), ("D201", 2)); r.t(V_F, F, 1.6, ("D202", 2), (r.pad("F201", 2)[0], 66.5), ("F201", 2))
    r.t("+24V", F, 1.2, ("D201", 1), ("C201", 1))
    # magistrala: przelot między zaciskami
    a_, b_ = checks.SW + "M_A", checks.SW + "M_B"
    r.t(a_, B, 0.5, ("X501", 9), (110.6, 9.0), (r.pad("X501", 6)[0], 9.0), ("X501", 6))
    r.t(b_, B, 0.5, ("X501", 8), (r.pad("X501", 8)[0], 2.3), (r.pad("X501", 5)[0], 2.3), ("X501", 5))
    r.t(M0, F, 0.5, ("R508", [p for p in (1, 2) if K.of("R508", p) == M0][0]), (133.2, 21.5), ("PS501", 5))
    # zacisk najpierw do tłumika D501
    d1, d2 = r.pad("D501", 1), r.pad("D501", 2)
    r.v(a_, (d1[0], 9.0)); r.t(a_, F, 0.5, (d1[0], 9.0), d1)
    r.t(b_, F, 0.4, ("X501", 8), (113.4, 7.93), (113.4, 13.9), (d2[0], d2[1]))


def przelotki_com(r):
    """Prąd grupy (do 4 A) schodzi ze źródeł Q601/Q701 do płaszczyzny COM: dodatkowe przelotki w miedzi obok tranzystora."""
    for ref, net in (("Q601", "COM_A"), ("Q701", "COM_B")):
        qx, qy = r.pad(ref, 2)
        gora = [z for z in r.b.Zones() if z.GetNetname() == net and z.IsOnLayer(F)]
        inne = [t for t in r.b.GetTracks() if t.GetNetname() != net]
        otw = [t for t in r.b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T] 
        pads = list(r.b.GetPads())
        kand = sorted((math.hypot(.1 * i, .1 * j), qx + .1 * i, qy + .1 * j) for i in range(-10, 40) for j in range(-30, 45))
        n = 0
        for _, x, y in kand:
            p = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
            if n == 5 or any(t.HitTest(p, pcbnew.FromMM(0.52)) for t in inne):
                continue
            if any(math.hypot(t.GetPosition().x / 1e6 - x, t.GetPosition().y / 1e6 - y) < 0.75 for t in otw):
                continue
            if any(q.GetBoundingBox().Inflate(pcbnew.FromMM(0.6 if q.GetNetname() != net else 0.32)).Contains(p) for q in pads):
                continue
            kr = [pcbnew.VECTOR2I(pcbnew.FromMM(x + .33 * a), pcbnew.FromMM(y + .33 * b)) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
            if not any(all(z.HitTestFilledArea(F, k, 0) for k in kr) for z in gora):
                continue
            r.v(net, (x, y), d=0.6, h=0.3)
            otw = [t for t in r.b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]; n += 1
        print("przelotki COM przy", ref, n)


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
        if (ref in ("U601", "U701") and p.GetNumber() == "37") or any(dseg(px, py, s_) < 0.05 and s_[5] == net for s_ in seg):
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
    for net, ly, p in (("GND", I1, LOGIKA), ("+3V3", I2, LOGIKA), ("GND_A", I1, DOA), ("COM_A", I2, DOA), ("GND_B", I1, DOB), ("COM_B", I2, DOB),
                       (DA0, I1, DIA), (DA0, I2, DIA), (DB0, I1, DIB), (DB0, I2, DIB), (M0, I1, MAG), (M0, I2, MAG)):
        z = r.zone(net, ly, p, name="P%d_%s" % (2 if ly == I1 else 3, cls(net)))
    for net, x in ((CIA, 0.0), (CIB, 52.8)):          # COM przed tranzystorem, wycięte z płaszczyzny COM
        r.zone(net, I2, [(max(x + 0.6, x + (1.6 if x else 0)), 61.0), (x + 12.4, 61.0), (x + 12.4, 86.3 if not x else 82.6), (max(x + 0.6, x + (1.6 if x else 0)), 86.3 if not x else 82.6)], prio=5, solid=True, name="P3_COM_IN")
    for z in [q for q in r.b.Zones() if not q.GetIsRuleArea()]:
        net = z.GetNetname()
        if net[:3] == "COM":
            z.SetThermalReliefSpokeWidth(MM(1.2))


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
    for i, (x, y) in enumerate(((3.0, 47.5), (153.0, 58.5), (153.0, 32.5))):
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
    """Wylewki warstw zewnętrznych: masa logiki, 0 V wejść i magistrali, COM pod kluczami (prąd i ciepło)."""
    for ly in (F, B):
        n = "F" if ly == F else "B"
        for net, p in (("GND", LOGIKA), ("COM_A", DOA), ("COM_B", DOB), (DA0, DIA), (DB0, DIB), (M0, MAG)):
            z = r.zone(net, ly, p, name="%s_%s" % (cls(net), n))
            if net[:3] == "COM":
                z.SetThermalReliefSpokeWidth(MM(1.2))
    for k, u in enumerate(("U601", "U701")):          # pełne połączenie pola klucza
        for p in r.b.FindFootprintByReference(u).Pads():
            if p.GetNumber() == "37":
                p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


ZSZYW = {"GND": (F, B, I1), M0: (F, B, I1), DA0: (F, B, I1), DB0: (F, B, I1), "COM_A": (F, B, I2), "COM_B": (F, B, I2)}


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
    for x0 in (13.9, 66.7):                           # źródło tranzystora COM: gęsta siatka przelotek do płaszczyzny COM
        for i in range(7):
            for j in range(11):
                x, y, net = x0 + 0.85 * i, 60.4 + 0.85 * j, "COM_A" if x0 < 50 else "COM_B"
                if wolne(x, y, net) and w_srodku(x, y, net):
                    r.v(net, (x, y), d=0.6, h=0.3); tr.append((x, y, x, y, 0.3, net)); ile += 1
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
    net = open(os.path.join(os.path.dirname(D), "ADA01.net"), encoding="utf-8").read()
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
    NAP = {"X901": ["%d" % c for c in range(8, 0, -1)] + ["0V"], "X902": ["%d" % c for c in range(16, 8, -1)] + ["0V"], "X501": ["EPM-", "EPM+", "EKR", "0V", "B", "A", "0V", "B", "A"],
           "X601": ["COM"] + ["%d" % c for c in range(1, 9)], "X701": ["COM"] + ["%d" % c for c in range(9, 17)], "X201": ["+24V", "+24V", "0V", "0V", "", "0V A", "", "0V B", ""]}
    for ref, names in NAP.items():
        top = ref in ("X901", "X902", "X501")
        for i, s_ in enumerate(names):
            if s_:
                x = r.pad(ref, i + 1)[0]
                txt(s_, x, 9.8 if top else 77.1, pcbnew.B_SilkS, 1.1)
    for s_, x in (("DI 1-8  +24 V = 1", 25.3), ("DI 9-16  +24 V = 1", 78.1), ("RS-485", 118.0)):
        txt(s_, x, 11.8, pcbnew.B_SilkS, 1.1)
    for s_, x in (("DO 1-8  0,5 A", 25.3), ("DO 9-16  0,5 A", 78.1), ("ZASILANIE", 118.0)):
        txt(s_, x, 74.9, pcbnew.B_SilkS, 1.1)
    stale.append(txt("ADA01", 7.8, 39.0, size=1.6)); stale.append(txt("rev. H 2026-12", 7.8, 41.6, size=0.9))
    for x_ in (50.9, 103.7):
        stale.append(txt("0R", x_, 53.2, size=1.1))
    stale.append(txt("ADRES 1-127", *OPIS_DIP, size=0.9)); stale.append(txt("SWD", *OPIS_SWD, size=0.9))
    stale.append(txt("TASMA TYP A", 78.0, 45.7, size=0.8))
    logo(r, 1.9, 33.0, 0.42)
    zaj = []                                           # prostokąty zajęte: pady, opisy, obrysy na warstwie opisowej
    for f in r.b.GetFootprints():
        for p in f.Pads():
            zaj.append(p.GetBoundingBox())
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                zaj.append(g.GetBoundingBox())
    zaj += [q.GetBoundingBox() for q in stale]
    zaj += [pcbnew.BOX2I(V(1.7, 32.8), pcbnew.VECTOR2I(MM(12.2), MM(3.8)))]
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


OPIS_DIP, OPIS_SWD = (146.0, 54.6), (130.6, 38.0)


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
    J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ada01_revH_trasy.json")
    n = siatka.trasuj(r, W, H, cls, [n for n in sorted(K.nets) if len(K.nets[n]) > 1], {"GND": LOGIKA, "+3V3": LOGIKA, "GND_A": DOA, "GND_B": DOB, "COM_A": DOA, "COM_B": DOB, DA0: DIA, DB0: DIB, M0: MAG},
                      (("DI_A",), ("DI_B",), ("DO_A",), ("DO_B",), ("BUS",), ("TRIP",), ("FE",), ("Default", "MOC")), obszary={"Default": LOGIKA, "MOC": LOGIKA, "BUS": MAG, "DO_A": DOA, "DO_B": DOB, "DI_A": DIA, "DI_B": DIB}, zapis=J, gotowe=J if "--bez-routera" in sys.argv else None)
    print("sieci z kłopotem:", n, flush=True)
    print("ścieżek i przelotek:", len(r.b.GetTracks()))
    wylewki(r)
    fill(r.b)
    przelotki_com(r)
    zszyj(r)
    for t in [t for t in r.b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() in ("COM_A", "COM_B")]:      # przelotka zszywająca za blisko obcego pola
        if any(q.GetNetname() != t.GetNetname() and q.GetEffectiveShape().Collide(t.GetPosition(), t.GetWidth() // 2 + pcbnew.FromMM(0.21)) for q in r.b.GetPads()):
            r.b.Delete(t)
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
    out = os.path.join(checks.WORK if hasattr(checks, "WORK") else "/home/claude/work/revjn", "r", "ADA01-drc.rpt")
    pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
    n = {}
    for m in re.findall(r"^\[(\w+)\]", open(out, encoding="utf-8").read(), re.M):
        n[m] = n.get(m, 0) + 1
    print("DRC:", n)


if __name__ == "__main__":
    drc() if "--drc" in sys.argv else main()
