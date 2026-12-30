"""Odcięta wyspa masy: droga do reszty masy kosztem sygnałów, które potem prowadzę od nowa. masa16.py <pcb>"""
import sys; sys.path.insert(0, "/home/claude/revsn/gen"); sys.path.insert(0, "/home/claude/fin2/gen")
import pcbnew, dociag
from dociag import Siatka, F, B
p = sys.argv[1]; b = pcbnew.LoadBoard(p); MM = pcbnew.FromMM; nb = b.GetNetsByName(); e = b.GetBoardEdgesBoundingBox(); W, H = (e.GetRight() - MM(.05)) / 1e6, (e.GetBottom() - MM(.05)) / 1e6
class R:
    def __init__(s): s.b = b
    def v(s, net, q, d=.6, h=.3, lock=False):
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(nb[net]); b.Add(v)
    def t(s, net, ly, w, a, c, lock=False):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(c[0]), MM(c[1]))); t.SetWidth(MM(w)); t.SetLayer(ly); t.SetNet(nb[net]); b.Add(t)
Z = {z.GetFirstLayer(): z for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()}
w = [(ly, pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(ly).Outline(i))) for ly, z in Z.items() for i in range(z.GetFilledPolysList(ly).OutlineCount())]; g = list(range(len(w)))
def f(i):
    while g[i] != i: i = g[i]
    return i
el = [q for q in list(b.GetPads()) + list(b.GetTracks()) if q.GetNetname() == "GND"]; prz = {}
for n, q in enumerate(el):
    k = [i for i, (ly, o) in enumerate(w) if q.IsOnLayer(ly) and (o.Collide(q.GetPosition(), MM(.35)) or hasattr(q, "GetEnd") and o.Collide(q.GetEnd(), MM(.35)))]
    for a in k[1:]: g[f(a)] = f(k[0])
    prz[n] = k
pole = {}
for i in range(len(w)): pole[f(i)] = pole.get(f(i), 0) + w[i][1].Area()
glowna = max(pole, key=pole.get); wys = [q for n, q in enumerate(el) if prz[n] and f(prz[n][0]) != glowna]; gl = [q for n, q in enumerate(el) if prz[n] and f(prz[n][0]) == glowna]
print("elementy wyspy:", [(q.GetParent().GetReference() + "." + q.GetNumber()) if isinstance(q, pcbnew.PAD) else "przelotka/ścieżka" for q in wys])
cls = lambda q: "ZAS" if q.split("/")[-1] in ("+3V3", "+5V", "F_5V", "HB_5V", "LED_5V") else "Default"
s = Siatka(R(), W, H, cls, []); old = s.grupy
s.grupy = lambda net: [wys, gl] if net == "GND" else old(net)
r = s.polacz("GND"); print("przecięte:", r); s.grupy = old
if r: print("odtworzone:", dociag.dociagnij(R(), W, H, cls, [], sorted(r)))
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(p)
