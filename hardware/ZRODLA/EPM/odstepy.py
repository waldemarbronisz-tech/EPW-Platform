"""Pomiar odstępów na gotowej płytce EPM01: także przez pływający metal (wolne zaciski) i do łbów śrub 6 mm. odstepy.py <plik pcb>"""
import sys, pcbnew
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from siec import Plyta
P = Plyta("EPM01"); b = pcbnew.LoadBoard(sys.argv[1]); LY = [l for l in b.GetEnabledLayers().CuStack()]
def poly(it, ly):
    s = pcbnew.SHAPE_POLY_SET(); it.TransformShapeToPolygon(s, ly, 0, 2000, getattr(pcbnew, "ERROR_OUTSIDE", 1)); return zb(s)
def zb(s):
    return unary_union([Polygon([(s.Outline(i).CPoint(k).x / 1e6, s.Outline(i).CPoint(k).y / 1e6) for k in range(s.Outline(i).PointCount())]).buffer(0) for i in range(s.OutlineCount())])
import skladaj as sk
G, W = {}, {}
for e in sk.miedz(b, LY, True):
    q, n = e[2], e[1] or ""; z = P.zone(n)
    if z: G.setdefault((z, 0), []).append(q)
    elif e[3][:2] in ("X1", "X2"): W.setdefault(tuple(e[3].split("-")[:2]), {})[0] = q
Z = sorted({k[0] for k in G}); U = {z: unary_union([q for k, v in G.items() if k[0] == z for q in v]) for z in Z}
print("rzut wszystkich warstw, mm:")
for i, a in enumerate(Z):
    for c in Z[:i]: print("  %s-%s %.2f" % (c, a, U[a].distance(U[c])), end="")
print("\nprzez wolny zacisk (suma obu stron), poniżej 8 mm:")
for k, d in sorted(W.items()):
    if k[0][0] != "X": continue
    q = unary_union(list(d.values())); e = {z: q.distance(U[z]) for z in Z}
    o = sorted((e[a] + e[c], a, c) for i, a in enumerate(Z) for c in Z[:i] if e[a] + e[c] < 8)
    print("  %s.%s" % k, ["%s-%s %.2f" % (a, c, s) for s, a, c in o[:4]])
print("łby śrub 6 mm:")
for f in b.GetFootprints():
    if "MountingHole" in f.GetFPIDAsString():
        p = f.GetPosition(); c = Point(p.x / 1e6, p.y / 1e6).buffer(3); print("  (%.1f, %.1f)" % (p.x / 1e6, p.y / 1e6), {z: round(c.distance(U[z]), 2) for z in Z if c.distance(U[z]) < 8})
