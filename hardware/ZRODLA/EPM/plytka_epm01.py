"""EPM01: gotowa płytka z tras routera. python3 plytka_epm01.py"""
import json, math, os, re, sys
import pcbnew
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import plac_epm01 as pl
import skladaj as sk
from skladaj import F, I1, I2, I3, I4, B, MM, V
from tras_epm01 import P, PCB, W, H, dociagnij, reczne, odst, G, GM, V5M, V3L, K
from znak import logo

LY = [F, I1, I2, I3, I4, B]
M0 = [n for n in P.nets if K(n) == "M_0V"][0]
MOC = {"V_IN": 1.6, "V_F": 1.6, "+24V": 1.2, "+5V": 1.0, "SW": 2.0, "TRIP_IN": 3.0, "TRIP_V": 3.0, "W1": 1.6, "W2": 1.6, "W3": 1.6, "V5_M": 0.6, "F_5V": 0.8, "+3V3_M": 0.4, "+3V3": 0.4, "GND_M": 0.4, "GND": 0.4, "M_0V": 0.5}
KLASY = {"L": "Default", "M": "POMIAR", "R": "MAGISTRALA", "HV": "HV230", "HV2": "DZIELNIK", "N": "NEUTRALNY", "K1A": "STYK1A", "K1B": "STYK1B", "K2A": "STYK2A", "K2B": "STYK2B"}


def rzut(a, c):
    if {a, c} <= {"HV", "HV2", "N"}:
        return {frozenset(("HV", "N")): 5.5}.get(frozenset((a, c)), 0)
    if {a, c} == {"L", "R"}: return 2.35              # funkcjonalna: magistrala 24 V; zaciski sąsiednie dają 2,48 mm
    return 0 if {a, c} in ({"HV2", "M"}, {"N", "M"}) else pl.ODST.get((a, c), pl.ODST.get((c, a), 0))   # to ostatnie tylko w jednej warstwie


def projekt():
    pro = PCB.replace(".kicad_pcb", ".kicad_pro"); p = json.load(open(pro))
    base = dict(bus_width=12, clearance=0.19, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", track_width=0.2, via_diameter=0.5, via_drill=0.3, wire_width=6)
    p["net_settings"] = {"classes": [dict(base, name=k, clearance=0.12) for k in KLASY.values()], "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": KLASY[P.zone(n)], "pattern": n} for n in sorted(P.nets) if P.zone(n) and P.zone(n) != "L"]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.12, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2, min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    p["board"]["design_settings"].setdefault("rule_severities", {}).update(courtyards_overlap="warning")
    json.dump(p, open(pro, "w"), indent=2, ensure_ascii=False)
    r = ["(version 1)"]; z = list(KLASY)
    for i, a in enumerate(z):
        for c in z[:i]:
            d = rzut(a, c) or pl.ODST.get((a, c), pl.ODST.get((c, a), 0))
            if d:
                q = lambda x, k: "%s.NetClass == '%s' && %s.NetName != '' && %s.NetName != 'unconnected-*'" % (x, KLASY[k], x, x)
                r.append('(rule "izolacja %s-%s"\n  (condition "%s && %s")\n  (constraint clearance (min %.2fmm)))' % (KLASY[a], KLASY[c], q("A", a), q("B", c), 2.99 if {a, c} == {"N", "M"} else d - 0.05 if {a, c} == {"HV2", "M"} else d))
    open(PCB.replace(".kicad_pcb", ".kicad_dru"), "w").write("\n".join(r) + "\n")


WOLNE = (("X1102", "1"), ("X1201", "7"), ("X1202", "3"))     # wolne zaciski w barierze: pływający metal, odstęp liczony jako suma obu stron


def obszary(b):
    """Płaszczyzny przycięte tak, żeby bariera była zachowana także między warstwami."""
    el = sk.miedz(b, LY, False); s = lambda z: unary_union([e[2] for e in el if P.zone(e[1]) == z])
    u = lambda q: unary_union([Polygon(x) for x in q]); e = box(0.5, 0.5, W - 0.5, H - 0.5)
    m = u(pl.M_TR).intersection(e)
    for z in ("L", "HV", "HV2", "N", "R") + pl.STYKI:
        m = m.difference(s(z).buffer((rzut("M", z) or 1.5) + 0.03))
    m = m.intersection(unary_union([box(0, 0, 95.4, H), box(0, 59.3, W, H)])).difference(box(36, 64, 68, H)).buffer(-0.3).buffer(0.3).simplify(0.02)
    l = u(pl.L_TR).intersection(e)
    for z in ("HV", "HV2", "N", "R") + pl.STYKI:
        l = l.difference(s(z).buffer(rzut("L", z) + 0.03))
    l = l.difference(unary_union([m, s("M")]).buffer(5.53)).buffer(-0.3).buffer(0.3).simplify(0.02)
    r = u([pl.R_OB]).intersection(e).difference(unary_union([l, s("L")]).buffer(2.53)).buffer(-0.3).buffer(0.3).simplify(0.02)
    wz = unary_union([box(q.x / 1e6 - 1.0, q.y / 1e6 - 1.5, q.x / 1e6 + 1.0, q.y / 1e6 + 1.5).buffer(2.55) for x, p in WOLNE for q in [[g for g in b.FindFootprintByReference(x).Pads() if g.GetNumber() == p][0].GetPosition()]])
    l, m = [z.difference(wz).buffer(-0.3).buffer(0.3).simplify(0.02) for z in (l, m)]
    return l, m, r


def opisy(b):
    net = open(os.path.join(os.path.dirname(P.dir), "EPM01.net"), encoding="utf-8").read(); sc = {}
    for c in net[:net.index("(libparts")].split("(comp (ref ")[1:]:
        ts = re.findall(r'\(tstamps "?([^"\)\s]+)"?\)', c)
        if len(ts) > 1:
            sc[c[1:c.index('"', 1)]] = "/" + (ts[0].strip("/") + "/" if ts[0].strip("/") else "") + ts[1]

    def txt(s, x, y, size=1.0, ang=0, ly=pcbnew.F_SilkS):
        q = pcbnew.PCB_TEXT(b); q.SetText(s); q.SetPosition(V(x, y)); q.SetLayer(ly); q.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); q.SetTextThickness(MM(max(0.15, 0.14 * size))); q.SetTextAngleDegrees(ang); q.SetMirrored(ly == pcbnew.B_SilkS); b.Add(q)
    px = lambda k, i: pl.POLA[k] + 5.08 * i
    for ly in (F, B):
        s = pcbnew.F_SilkS if ly == F else pcbnew.B_SilkS
        for k, t in ((0, ("", "U1 L1", "", "U1 L2", "", "U1 L3", "", "N", "PE")), (1, ("U2 L1", "", "U2 L2", "", "U2 L3", "", "N", "PE", "")), (2, ("24V", "0V", "TR+", "W1", "W2", "W3", "A", "B", "0V"))):
            for i, n in enumerate(t):
                txt(n or "NC", px(k, i), 12.3 if ly == F else 9.6, 1.1 if n else 0.8, 0, s)
        for k, t in enumerate((("S1", "S2") * 3 + ("", "K1", "K1"), ("K2", "K2", "") + ("S1", "S2") * 3, ("S1", "S2") * 3 + ("EKR",) * 3)):
            for i, n in enumerate(t):
                txt(n or "NC", px(k, i), 75.8 if ly == F else 77.4, 0.9, 0, s)
    for k, t in enumerate(("SZYNY", "MH", "WF")):
        for w in range(3):
            txt("%s L%d" % (t, w + 1), px(k, 2 * w + 0.5 + 3 * (k == 1)), 77.4, 0.9)
    for k, i in ((0, 7.5), (1, 0.5)): txt("STYK", px(k, i), 77.4, 0.9)
    txt("DO 250 V~", 54.0, 62.0, 1.0, 90); txt("NIEBEZPIECZNE NAPIĘCIE", 52.2, 62.0, 0.8, 90)
    for x in (25.3, 35.5, 62.9, 73.1):                  # między łańcuchami dzielników
        txt("230/400 V", x - 1.2, 25.5, 1.8, 90); txt("NIEBEZPIECZNE NAPIĘCIE", x + 1.4, 25.5, 0.9, 90)
    txt("EPM01 rev. D.1 2026-12", 12.0, 46.5, 1.0); txt("PROTOTYP DO PRZEGLĄDU", 12.0, 48.4, 0.8); txt("NOT APPROVED FOR MANUFACTURE", 12.0, 50.0, 0.8)

    class R_: pass
    r = R_(); r.b = b; logo(r, 4.0, 56.5, 0.38)
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref in sc: f.SetPath(pcbnew.KIID_PATH(sc[ref]))
        fab = pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab; f.Value().SetLayer(fab)
        if ref[0] not in "JKTUFL" or ref[:2] == "TP": f.Reference().SetLayer(fab)
        f.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); f.Reference().SetTextThickness(MM(0.13))
        if ref[0] in "UTFL" and ref[:2] != "TP": f.Reference().SetPosition(f.GetPosition()); f.Reference().SetLayer(pcbnew.B_SilkS if f.IsFlipped() else pcbnew.F_SilkS)


def main():
    projekt()                                          # reguły muszą istnieć przed wczytaniem płytki: wypełnianie wylewek je czyta
    b = pcbnew.LoadBoard(PCB)
    for x in list(b.GetTracks()) + list(b.Zones()) + [q for q in b.GetDrawings() if q.GetLayer() != pcbnew.Edge_Cuts] + [f for f in b.GetFootprints() if f.GetReference()[:3] == "FID"]:
        b.Delete(x)
    b.SetCopperLayerCount(6); dociagnij(b); reczne(b)
    for j in ("logika", "pomiar"):
        sk.tory(b, json.load(open("epm01_revD_%s.json" % j)))
    for v in b.GetTracks():                            # dwa otwory tej samej sieci za blisko siebie
        if v.Type() == pcbnew.PCB_VIA_T and False and abs(v.GetPosition().x - 106300000) < 1000 and abs(v.GetPosition().y - 17400000) < 1000: v.SetPosition(V(106.32, 17.37))
    for x_, y_ in pl.OTW:                              # bez wylewki pod łbem śruby
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetLayerSet(pcbnew.LSET.AllCuMask(6)); o_ = z.Outline(); o_.NewOutline()
        for k_ in range(32): o_.Append(MM(x_ + 4.0 * math.cos(k_ * math.pi / 16)), MM(y_ + 4.0 * math.sin(k_ * math.pi / 16)))
        b.Add(z)
    prad = lambda n: re.fullmatch(r"C[1-3][123][PN]", K(n))
    od2 = lambda a, c: 0.3 if a and c and a != c and {K(a), K(c)} & {"SW", "BOOT"} and {K(a), K(c)} & {"FB_5V", "COMP", "CC", "RT", "EN_5V", "OC1", "OC2", "OC3", "OC4", "OF1", "OF2", "OF3", "OF4"} else 0.2 if a and c and P.zone(a) == P.zone(c) == "L" and {K(a), K(c)} & {"TRIP_IN", "TRIP_V", "W1", "W2", "W3", "V_IN", "V_F", "+24V"} else odst(a, c)
    sk.poszerz(b, LY, lambda n: 1.2 if prad(n) else MOC.get(K(n)), od2)
    sk.wzmocnij(b, LY, lambda n: K(n) in ("TRIP_IN", "TRIP_V", "V_IN", "V_F", "+24V", "+5V", "SW", "W1", "W2", "W3", "V5_M"), odst)
    otw = [(x.GetPosition(), x.GetDrillSize().x / 2, x.GetNetname()) for x in b.GetPads() if x.GetDrillSize().x]
    vs = []
    for v in [v for v in b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]:   # otwory tej samej sieci bliżej niż 0,25 mm: jeden znika
        c = v.GetPosition(); blisko = [o for o in otw if o[2] == v.GetNetname() and math.hypot(c.x - o[0].x, c.y - o[0].y) - o[1] - 150000 < 252000]
        bl2 = [o for o in vs if o[1] == v.GetNetname() and 0 < math.hypot(c.x - o[0].x, c.y - o[0].y) - 300000 < 252000]
        if blisko: b.Delete(v)
        elif bl2 and math.hypot(c.x - bl2[0][0].x, c.y - bl2[0][0].y) < 560000:
            for ly in LY:
                t = pcbnew.PCB_TRACK(b); t.SetStart(c); t.SetEnd(bl2[0][0]); t.SetWidth(MM(0.2)); t.SetLayer(ly); t.SetNet(v.GetNet()); b.Add(t)
            b.Delete(v)
        else: vs.append((pcbnew.VECTOR2I(c.x, c.y), v.GetNetname()))
    l, m, r = obszary(b)
    for ly in (I2, I3):
        b.SetLayerName(ly, "In%d.Cu" % (2 if ly == I2 else 3))
    for ly in (F, I1, I2, I3, B):
        sk.strefa(b, G, ly, l, name="GND"); sk.strefa(b, GM, ly, m, name="GND_M"); sk.strefa(b, M0, ly, r, name="M_0V")
    sk.strefa(b, V3L, I4, l, name="3V3"); sk.strefa(b, V5M, I4, m, name="3V3_M"); sk.strefa(b, M0, I4, r, name="M_0V")
    sk.znaczniki(b, LY, ((4.0, 34.0), (98.0, 20.0), (150.0, 66.0)), W, H)
    sk.fill(b); sk.zszyj(b, LY, W, H, {G: l, GM: m, M0: r}, pl.OTW, odst)
    n = sk.zwarcia(b, LY, P.zone, odst, rzut)
    opisy(b); b.Save(PCB); projekt(); print("naruszeń", n)


if __name__ == "__main__":
    main()
