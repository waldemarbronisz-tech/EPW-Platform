"""Ścieżki, wylewka masy, opisy i DRC płytki FRONT02 rev. C (2 warstwy, sam sygnał i 3,3 V). Uruchomienie: python3 route_front.py [--bez-routera]"""
import json
import os
import re
import shutil
import subprocess
import sys

import pcbnew

import front02
import place
import route
from route import F, B, MM, V

G = os.path.dirname(os.path.abspath(__file__))
D = os.path.join("/home/claude/work/revjn", "FRONT02")
PCB, PRO = os.path.join(D, "FRONT02.kicad_pcb"), os.path.join(D, "FRONT02.kicad_pro")
FW, FH = place.FW, place.FH
route.PCB, route.SW = PCB, "-"


def project():
    p = json.load(open(PRO))
    base = dict(bus_width=12, clearance=0.2, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1,
                pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", via_diameter=0.7, via_drill=0.3, wire_width=6)
    p["net_settings"] = {"classes": [dict(base, name="Default", track_width=0.25), dict(base, name="ZAS", track_width=0.4)], "meta": {"version": 3}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": [{"netclass": "ZAS", "pattern": "+3V3"}, {"netclass": "ZAS", "pattern": "+5V"}, {"netclass": "ZAS", "pattern": "*HB_5V"}]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.15, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2,
                                                                  min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    json.dump(p, open(PRO, "w"), indent=2, ensure_ascii=False)


def opisy(r):
    net = open(os.path.join(os.path.dirname(D), "FRONT02.net"), encoding="utf-8").read()
    sc = {}
    for c in net[:net.index("(libparts")].split("(comp (ref ")[1:]:
        ts = re.findall(r'\(tstamps "?([^"\)\s]+)"?\)', c)
        if len(ts) < 2:
            continue
        sc[c[1:c.index('"', 1)]] = "/" + (ts[0].strip("/") + "/" if ts[0].strip("/") else "") + ts[1]

    def txt(s_, x, y, size=1.0, ang=0, ly=pcbnew.F_SilkS):
        q = pcbnew.PCB_TEXT(r.b)
        q.SetText(s_); q.SetPosition(V(x, y)); q.SetLayer(ly); q.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); q.SetTextThickness(MM(max(0.15, 0.13 * size))); q.SetTextAngleDegrees(ang)
        q.SetMirrored(ly == pcbnew.B_SilkS)
        r.b.Add(q)
    for i in range(32):                               # numery kanałów przy diodach
        x = r.pad("D%d" % (201 + i), 1)[0]
        txt(str(i % 16 + 1), x, 8.9 if i // 8 % 2 == 0 else 37.1, 1.4)
    for s_, x, y in (("DI  1-8", 45.2, 5.6), ("DI  9-16", 45.2, 40.6), ("DO  1-8", 110.7, 5.6), ("DO  9-16", 110.7, 40.6)):
        txt(s_, x - place.FX0, y, 1.8)
    for nazwa, ref, *_ in front02.STAN:
        txt(nazwa, 78.6, r.pad(ref, 1)[1], 1.6)
    route.logo(r, 15.0 - 7.0 - place.FX0, 14.0, 0.5)
    txt("ADA", 15.0 - place.FX0, 22.5, 3.2); txt("16 DI / 16 DO", 15.0 - place.FX0, 27.0, 1.3)
    txt("24 V DC", 141.0 - place.FX0, 7.6, 1.8); txt("0,5 A / DO", 141.0 - place.FX0, 10.8, 1.3)
    txt("ZŁA POLARYZACJA", 14.2 - place.FX0, 33.0, 1.3); txt("24 V", 9.0 - place.FX0, 38.4, 1.2); txt("COM", 17.0 - place.FX0, 38.4, 1.2)
    for i, s_ in enumerate(("5V", "3V3", "0V")):
        txt(s_, 87.5 - place.FX0, 11.75 + 4.6 * i, 0.8)
    txt("FRONT02 rev. C 2026-12", 30.0, 23.0, 1.2, 0, pcbnew.B_SilkS); txt("TASMA DO ADA01 J401, TYP A", 77.7, 18.0, 1.0, 0, pcbnew.B_SilkS)
    for f in r.b.GetFootprints():
        if f.GetReference() in sc:
            f.SetPath(pcbnew.KIID_PATH(sc[f.GetReference()]))
        if f.GetReference()[0] != "J":                # od strony czytelnej zostają same nazwy diod; oznaczenia na warstwie montażowej
            f.Reference().SetLayer(pcbnew.F_Fab); f.Value().SetLayer(pcbnew.F_Fab)


def main():
    project()
    r = route.R()
    for x in list(r.b.GetTracks()) + list(r.b.Zones()) + [q for q in r.b.GetDrawings() if q.GetLayer() != pcbnew.Edge_Cuts]:
        r.b.Delete(x)
    class Jedna:                                      # na tej płytce jest jedna strefa: bez izolacji między sieciami
        zone = staticmethod(lambda n: "sterownik")
    k0, h0 = route.K, place.HOLES_ADA
    route.K, place.HOLES_ADA, route.W, route.H = Jedna, place.HOLES_FRONT, FW, FH
    pl, route.WYJSCIA = route.WYJSCIA, ("GND",)
    route.wyjscia(r)                                  # każdy pad SMD masy ma własną przelotkę
    route.K, place.HOLES_ADA, route.WYJSCIA = k0, h0, pl
    pcbnew.SaveBoard(PCB, r.b)
    import siatka
    J = os.path.join(G, "front02_revC_trasy.json")
    n = siatka.trasuj(r, FW, FH, lambda q: "ZAS" if q in ("+3V3", "+5V") or q.endswith("HB_5V") else "Default", [q for q in sorted(place.checks.P.nets) if len(place.checks.P.nets[q]) > 1], {}, (("Default", "ZAS"),), zapis=J, gotowe=J if "--bez-routera" in sys.argv else None)
    print("sieci z kłopotem:", n, flush=True)
    for ly in (F, B):
        r.zone("GND", ly, [(1.0, 0.6), (FW - 1.0, 0.6), (FW - 1.0, FH - 0.6), (1.0, FH - 0.6)], name="GND_" + ("F" if ly == F else "B"))
    route.fill(r.b)
    # przelotki łączące obie wylewki masy tam, gdzie po obu stronach jest pełna miedź
    n = 0
    for i in range(31):
        for j in range(9):
            x, y = 1.6 + 5.0 * i, 1.6 + 5.0 * j
            if all(z.HitTestFilledArea(z.GetFirstLayer(), V(x + a, y + b), 0) for z in r.b.Zones() for a, b in ((0, 0), (.6, 0), (-.6, 0), (0, .6), (0, -.6), (.45, .45), (-.45, .45), (.45, -.45), (-.45, -.45))) \
                    and all(((p.GetPosition().x / 1e6 - x) ** 2 + (p.GetPosition().y / 1e6 - y) ** 2) ** .5 > p.GetBoundingRadius() / 1e6 + 0.5 for p in r.b.GetPads()):
                r.v("GND", (x, y), d=0.7, h=0.3); n += 1
    route.fill(r.b)
    # wyspy wylewki bez połączenia z drugą stroną: dodatkowa przelotka w wolnym miejscu wyspy
    for z in list(r.b.Zones()):
        ly = z.GetFirstLayer(); ps = z.GetFilledPolysList(ly); dr = B if ly == F else F
        inna = [q for q in r.b.Zones() if q.GetFirstLayer() == dr][0]
        th = [q.GetPosition() for q in list(r.b.GetPads()) + list(r.b.GetTracks()) if q.GetNetname() == "GND" and q.IsOnLayer(F) and q.IsOnLayer(B)]
        for i in range(ps.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(ps.Outline(i))
            if any(one.Contains(q) for q in th):
                continue
            bb, ok = one.BBox(), False
            for ix in range(int(bb.GetWidth() / 1e5)):
                for iy in range(int(bb.GetHeight() / 1e5)):
                    x, y = bb.GetX() / 1e6 + .1 * ix, bb.GetY() / 1e6 + .1 * iy
                    ot = [(x + .5 * a, y + .5 * c) for a in (-1, -.7, 0, .7, 1) for c in (-1, -.7, 0, .7, 1) if a * a + c * c < 1.01]
                    if one.Contains(V(x, y)) and all(inna.HitTestFilledArea(dr, V(*o), 0) for o in ot) and all(p_.GetNetname() == "GND" and p_.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p_.GetBoundingBox().Inflate(MM(.4)).Contains(V(x, y)) for p_ in r.b.GetPads()) \
                            and all(k.GetNetname() == "GND" or not k.HitTest(V(x, y), MM(.58)) for k in r.b.GetTracks()):
                        r.v("GND", (x, y), d=0.7, h=0.3); n += 1; ok = True
                        break
                if ok:
                    break
            print("wyspa masy", r.b.GetLayerName(ly), round(bb.GetX() / 1e6, 1), round(bb.GetY() / 1e6, 1), "połączona" if ok else "BRAK MIEJSCA")
    route.fill(r.b)
    print("przelotki masy:", n, "ścieżek:", len(r.b.GetTracks()))
    zle = 0
    try:
        route.zwarcia(r.b)
    except SystemExit:
        zle = 1
    opisy(r)
    pcbnew.SaveBoard(PCB, r.b)
    b = pcbnew.LoadBoard(PCB)
    route.fill(b)
    out = "/home/claude/work/revjn/r/FRONT02-drc.rpt"
    pcbnew.WriteDRCReport(b, out, pcbnew.EDA_UNITS_MILLIMETRES, True)
    c = {}
    for m in re.findall(r"^\[(\w+)\]", open(out, encoding="utf-8").read(), re.M):
        c[m] = c.get(m, 0) + 1
    print("DRC FRONT02:", c)
    sys.exit(zle)


if __name__ == "__main__":
    main()
