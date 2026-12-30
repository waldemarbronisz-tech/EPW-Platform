"""Ścieżki po wymianie diod RGB. trasy16.py <katalog projektu>
   FRONT01-FRONT04: cała płytka od nowa (2 warstwy). FRONT05: tylko sieci diod i te, które kolidują z nowymi polami."""
import os, sys
d = sys.argv[1].rstrip("/"); n = os.path.basename(d); pcb = f"{d}/{n}.kicad_pcb"
sys.path.insert(0, "/home/claude/revq/gen" if n == "FRONT05" else "/home/claude/revsn/gen")
import pcbnew
MM = pcbnew.FromMM; F, B = pcbnew.F_Cu, pcbnew.B_Cu; b = pcbnew.LoadBoard(pcb); nb = b.GetNetsByName()
e = b.GetBoardEdgesBoundingBox(); W, H = (e.GetRight() - MM(.05)) / 1e6, (e.GetBottom() - MM(.05)) / 1e6
rgb = [p for f in b.GetFootprints() if "19-337" in f.GetFPIDAsString() for p in f.Pads()]; ile = {}
for p in b.GetPads(): ile[p.GetNetname()] = ile.get(p.GetNetname(), 0) + 1
wiele = sorted(q for q in ile if q and ile[q] > 1)

class R:
    def __init__(s): s.b = b
    def v(s, net, p, d=.6, h=.3, lock=False):
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(nb[net]); b.Add(v)
    def t(s, net, ly, w, p, q, lock=False):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))); t.SetWidth(MM(w)); t.SetLayer(ly); t.SetNet(nb[net]); b.Add(t)

pola = [p for f in b.GetFootprints() for p in f.Pads()]
def blisko(t, zb, o=.2):
    return any(p.GetNetCode() != t.GetNetCode() and p.IsOnLayer(t.GetLayer() if t.Type() != pcbnew.PCB_VIA_T else F) and p.GetEffectiveShape().Collide(t.GetEffectiveShape(), MM(o)) for p in zb)
if n == "FRONT05":
    import tras_front05 as tf; from trasa import trasuj
    zdj = {p.GetNetname() for p in rgb} | {t.GetNetname() for t in b.GetTracks() if t.GetNetname() != "GND" and blisko(t, rgb)}
    print("zdejmowane:", sorted(q.split("/")[-1] for q in zdj))
    for t in list(b.GetTracks()):
        if t.GetNetname() in zdj or t.GetNetname() == "GND" and blisko(t, rgb): b.Delete(t)
    P3 = [q for q in sorted(zdj) if ile[q] > 1]
    w, zle = trasuj(b, W, H, [F, pcbnew.In2_Cu, pcbnew.In3_Cu, B], [("front", P3 + ["GND"], [tf.OBR], {"GND": [tf.OBR], "+3V3": [tf.OBR]})], tf.szer, tf.odst, iters=150)
else:
    import siatka
    for t in list(b.GetTracks()):                                        # zostają tylko przelotki masy, które nie wchodzą na pola
        if not (t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND" and not blisko(t, rgb + ([p for p in pola if n == "FRONT03" and p.GetParent().GetReference()[:3] == "D23"]), .25) and not any(p.GetNetname() == "GND" and not p.GetDrillSize().x and p.GetEffectiveShape().Collide(t.GetEffectiveShape(), 0) for p in rgb)): b.Delete(t)
    zas = lambda q: "ZAS" if q.split("/")[-1] in ("+3V3", "+5V", "F_5V", "HB_5V", "LED_5V") else "Default"
    zle = siatka.trasuj(R(), W, H, zas, wiele, {}, (("Default", "ZAS"),), iters=200)
print("kłopoty:", zle); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(pcb)
