"""FRONT05: gotowa płytka z tras routera (6 warstw). python3 plytka_front05.py"""
import json, os, re
import pcbnew
from shapely.geometry import box
from shapely.ops import unary_union
import plac_front05 as pl
import skladaj as sk
from skladaj import F, I1, I2, I3, I4, B, MM, V
from znak import logo

P, W, H = pl.P, pl.W, pl.H; EK = [n for n in pl.P.nets if n.endswith("EKRAN_E")][0]
PCB = os.path.join(P.dir, "FRONT05.kicad_pcb"); LY = [F, I1, I2, I3, I4, B]; K = lambda n: n.split("/")[-1]
MOC = {"+5V": 1.2, "SW3": 1.0, "LED_5V": 0.8, "+3V3": 0.5, "GND": 0.5, "+3V3E": 0.4, "VDDCR": 0.4, "VDDA": 0.4}
from tras_front05 import odst


def projekt():
    pro = PCB.replace(".kicad_pcb", ".kicad_pro"); p = json.load(open(pro))
    base = dict(bus_width=12, clearance=0.19, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0, microvia_diameter=0.3, microvia_drill=0.1, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)", track_width=0.2, via_diameter=0.5, via_drill=0.3, wire_width=6)
    p["net_settings"] = {"classes": [dict(base, name="Default"), dict(base, name="EKRAN")], "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None, "netclass_patterns": [{"netclass": "EKRAN", "pattern": EK}]}
    p["board"]["design_settings"].setdefault("rules", {}).update(min_clearance=0.15, min_copper_edge_clearance=0.3, min_track_width=0.15, min_via_diameter=0.5, min_through_hole_diameter=0.2, min_hole_to_hole=0.25, min_hole_clearance=0.2, min_resolved_spokes=1)
    json.dump(p, open(pro, "w"), indent=2, ensure_ascii=False)
    open(PCB.replace(".kicad_pcb", ".kicad_dru"), "w").write("(version 1)\n(rule \"ekran RJ45\"\n  (condition \"A.NetClass == 'EKRAN' && B.NetClass != 'EKRAN' && B.NetName != ''\")\n  (constraint clearance (min 1.45mm)))\n")


def opisy(b):
    net = open(os.path.join(os.path.dirname(P.dir), "FRONT05.net"), encoding="utf-8").read(); sc = {}
    for c in net[:net.index("(libparts")].split("(comp (ref ")[1:]:
        ts = re.findall(r'\(tstamps "?([^"\)\s]+)"?\)', c)
        if len(ts) > 1: sc[c[1:c.index('"', 1)]] = "/" + (ts[0].strip("/") + "/" if ts[0].strip("/") else "") + ts[1]

    def txt(s, x, y, size=1.0, ang=0, ly=pcbnew.F_SilkS):
        q = pcbnew.PCB_TEXT(b); q.SetText(s); q.SetPosition(V(x, y)); q.SetLayer(ly); q.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); q.SetTextThickness(MM(max(0.15, 0.14 * size))); q.SetTextAngleDegrees(ang); q.SetMirrored(ly == pcbnew.B_SilkS); b.Add(q)
    pos = lambda r: (b.FindFootprintByReference(r).GetPosition().x / 1e6, b.FindFootprintByReference(r).GetPosition().y / 1e6)

    class R_: pass
    r = R_(); r.b = b; logo(r, pl.X(8.0), 13.0, 0.5); txt("EPM", pl.X(15.0), 21.0, 3.2); txt("24 V DC", pl.X(15.0), 25.4, 1.4)
    for i in range(4):
        x, y = pos("D%d" % (601 + i)); txt(str(i + 1), x, y + 3.9 if i > 1 else y - 3.9, 1.4)
        x, y = pos("D%d" % (605 + i)); txt(("W1", "W2", "W3", "POMIAR")[i] if False else str(i + 5), x, y - 4.0, 1.4)
    for q, s in pl_stan(b):
        x, y = pos(q); txt(s, x + 5.6, y, 1.3)
    for i, s in enumerate(("5V", "3V3", "0V")):
        x, y = pos("TP20%d" % (i + 1)); txt(s, x, y + 1.7, 0.8)
    txt("LAN", pl.X(140.0), 40.6, 1.4); txt("microSD", pl.X(106.3), 23.6, 1.2); txt("FRONT05 rev. D.1 2026-12", 32.0, 24.0, 1.2, 0, pcbnew.B_SilkS)
    for f in b.GetFootprints():
        if f.GetReference() in sc: f.SetPath(pcbnew.KIID_PATH(sc[f.GetReference()]))
        fab = pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab; f.Reference().SetLayer(fab); f.Value().SetLayer(fab)


def pl_stan(b):
    return [(r, b.FindFootprintByReference(r).GetValue().split()[0][:9]) for r in ("D611", "D612", "D613", "D614", "D615")]


def main():
    projekt()                                          # reguły muszą istnieć przed wczytaniem płytki: wypełnianie wylewek je czyta
    b = pcbnew.LoadBoard(PCB)
    for x in list(b.GetTracks()) + list(b.Zones()) + [q for q in b.GetDrawings() if q.GetLayer() != pcbnew.Edge_Cuts] + [f for f in b.GetFootprints() if f.GetReference()[:3] == "FID"]:
        b.Delete(x)
    b.SetCopperLayerCount(6); sk.tory(b, [q for q in json.load(open("front05_revD_trasy.json"))]); sk.poszerz(b, LY, lambda n: MOC.get(K(n)), odst)
    ek = unary_union([e[2] for e in sk.miedz(b, LY, False) if e[1] == EK]).buffer(2.02)
    o = box(0.9, 0.5, W - 0.9, H - 0.5).difference(ek)
    for ly in (F, I1, I2, I3, B): sk.strefa(b, "GND", ly, o, name="GND")
    sk.strefa(b, "+3V3", I4, o, name="3V3")
    sk.znaczniki(b, LY, ((26.5, 5.0), (127.0, 5.0), (27.0, 41.0)), W, H)
    sk.fill(b); sk.zszyj(b, LY, W, H, {"GND": o}, [(q[0], q[1]) for q in pl.OTW], odst)
    n = sk.zwarcia(b, LY, lambda n: None, odst, lambda a, c: 0); opisy(b); b.Save(PCB); projekt(); print("naruszeń", n)


if __name__ == "__main__":
    main()
