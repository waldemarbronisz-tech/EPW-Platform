"""Składanie płytek EPM: ścieżki z routera, poszerzenia, płaszczyzny i wylewki z zachowaniem barier w rzucie wszystkich warstw, przelotki, kontrola własna."""
import json, math, os, re, sys
import numpy as np
import pcbnew
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(float(x)), MM(float(y)))
F, I1, I2, I3, I4, B = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu


def poly(c):
    return Polygon([(c.CPoint(k).x / 1e6, c.CPoint(k).y / 1e6) for k in range(c.PointCount())]).buffer(0)


def miedz(b, LY, wyl=True):
    """[(warstwy, sieć, kształt, opis)]"""
    el = []
    for f in b.GetFootprints():
        for q in f.Pads():
            w = frozenset(l for l in LY if q.IsOnLayer(l))
            if w:
                p_ = pcbnew.SHAPE_POLY_SET(); q.TransformShapeToPolygon(p_, F if F in w else B, 0, MM(0.005))
                el.append((w, q.GetNetname(), poly(p_.Outline(0)), "%s-%s" % (f.GetReference(), q.GetNumber())))
    for t in b.GetTracks():
        s_, e_ = t.GetStart(), t.GetEnd(); via = t.Type() == pcbnew.PCB_VIA_T
        el.append((frozenset(LY if via else (t.GetLayer(),)), t.GetNetname(), LineString([(s_.x / 1e6, s_.y / 1e6), (e_.x / 1e6 + 1e-6, e_.y / 1e6)]).buffer(t.GetWidth() / 2e6), "przelotka" if via else "ścieżka"))
    if wyl:
        for z in b.Zones():
            if not z.GetIsRuleArea():
                for l in LY:
                    if z.IsOnLayer(l):
                        ps = z.GetFilledPolysList(l); el += [(frozenset((l,)), z.GetNetname(), poly(ps.Outline(k)), "wylewka") for k in range(ps.OutlineCount())]
    return el


def tory(b, w):
    net = b.GetNetsByName()
    for n, l, sz, x1, y1, x2, y2 in w:
        if l < 0:
            v = pcbnew.PCB_VIA(b); v.SetPosition(V(x1, y1)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(net[n]); b.Add(v)
        else:
            t = pcbnew.PCB_TRACK(b); t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2)); t.SetWidth(MM(sz)); t.SetLayer(l); t.SetNet(net[n]); b.Add(t)


def poszerz(b, LY, cel, odst):
    """Ścieżki zasilań szersze tam, gdzie jest miejsce (skok 0,05 mm)."""
    el = miedz(b, LY, False); tr = STRtree([e[2] for e in el]); n = 0
    nr = len(el) - len(list(b.GetTracks())) - 1
    for t in b.GetTracks():
        nr += 1
        c = cel(t.GetNetname())
        if t.Type() == pcbnew.PCB_VIA_T or not c or t.GetWidth() / 1e6 >= c:
            continue
        l, nm = t.GetLayer(), t.GetNetname(); s, e = t.GetStart(), t.GetEnd(); ln = LineString([(s.x / 1e6, s.y / 1e6), (e.x / 1e6 + 1e-6, e.y / 1e6)]); m = c
        for i in tr.query(ln.buffer(c / 2 + 5.6)):
            q = el[int(i)]
            if q[1] != nm and (l in q[0] or odst(nm, q[1]) > 2.4):
                m = min(m, 2 * (ln.distance(q[2]) - odst(nm, q[1]) - 0.005))
        m = math.floor(m * 20) / 20
        if m > t.GetWidth() / 1e6 + 1e-6:
            t.SetWidth(MM(m)); n += 1
            el[nr] = (el[nr][0], nm, ln.buffer(m / 2), "ścieżka")
    print("poszerzone odcinki:", n)


def strefa(b, net, l, ksz, prio=0, clr=0.2, solid=False, name="", minw=0.2):
    for g in (ksz.geoms if hasattr(ksz, "geoms") else [ksz]):
        if g.area < 1.0:
            continue
        while not hasattr(g, "geoms") and g.interiors:       # otwór w obrysie strefy psuje zapis pliku: wąskie nacięcie do brzegu
            q = max(g.interiors, key=lambda r: r.bounds[2]); y = (q.bounds[1] + q.bounds[3]) / 2; x = q.centroid.x
            g = g.difference(box(x, y - 0.01, g.bounds[2] + 1, y + 0.01)); g = max(g.geoms, key=lambda r: r.area) if hasattr(g, "geoms") else g
        z = pcbnew.ZONE(b); z.SetLayer(l); z.SetNet(b.GetNetsByName()[net]); z.SetAssignedPriority(prio); z.SetLocalClearance(MM(clr)); z.SetMinThickness(MM(minw)); z.SetZoneName(name)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.3)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in list(g.exterior.coords)[:-1]:
            o.Append(MM(x), MM(y))
        for h in g.interiors:
            o.NewHole()
            for x, y in list(h.coords)[:-1]:
                o.Append(MM(x), MM(y))
        b.Add(z)


def fill(b):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())


def zszyj(b, LY, W, H, sieci, otw, odst, krok=2.2):
    """sieci: {sieć: obszar}; przelotki masy tam, gdzie wolno na wszystkich warstwach i masa jest na co najmniej 2 warstwach."""
    el = miedz(b, LY, False); tr = STRtree([e[2] for e in el]); n = 0; nowe = []
    zon = [(z.GetNetname(), [l for l in LY if z.IsOnLayer(l)][0], z) for z in b.Zones() if not z.GetIsRuleArea()]

    def wolne(x, y, net):
        p = Point(x, y)
        if any(q.contains(p) for q in zak):
            return False
        if any(math.hypot(x - a, y - c) < 3.6 for a, c in otw) or any(math.hypot(x - a, y - c) < 0.9 for a, c in nowe):
            return False
        for i in tr.query(p.buffer(6)):
            q = el[int(i)]
            if p.distance(q[2]) < (0.3 if q[1] == net else 0.9 if q[3].startswith('FID') else 0.26 + odst(net, q[1])):
                return False
        return True
    zak = [poly(z.Outline().Outline(0)).buffer(0.27) for z in list(b.Zones()) + [q for f in b.GetFootprints() for q in f.Zones()] if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
    wars = lambda x, y, net: sum(any(z.HitTestFilledArea(l, V(x, y), 0) for m, k, z in zon if m == net and k == l) for l in LY)

    def via(x, y, net):
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(b.GetNetsByName()[net]); b.Add(v); nowe.append((x, y))
    for net, ob in sieci.items():
        for i in range(int(W / krok)):
            for j in range(int(H / krok)):
                x, y = 1.1 + i * krok, 1.1 + j * krok
                if ob.contains(Point(x, y).buffer(0.26)) and wolne(x, y, net) and wars(x, y, net) >= 2:
                    via(x, y, net); n += 1
    fill(b); d = 0
    for m, l, z in zon:                                # wyspy bez połączenia
        if m not in sieci:
            continue
        ps = z.GetFilledPolysList(l); th = [p.GetPosition() for p in list(b.GetPads()) + [v for v in b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T] if p.GetNetname() == m and p.IsOnLayer(F) and p.IsOnLayer(B)]
        for i in range(ps.OutlineCount()):
            g = poly(ps.Outline(i)); one = pcbnew.SHAPE_POLY_SET(ps.Outline(i))
            if any(one.Contains(q) for q in th):
                continue
            x0, y0, x1, y1 = g.bounds; ok = False
            for x in np.arange(x0 + .15, x1, .15):
                for y in np.arange(y0 + .15, y1, .15):
                    if g.contains(Point(x, y)) and sieci[m].contains(Point(x, y).buffer(0.26)) and wolne(x, y, m) and wars(x, y, m) >= 2:
                        via(float(x), float(y), m); d += 1; ok = True; break
                if ok: break
    fill(b); print("przelotki masy:", n, "+", d)


def zwarcia(b, LY, strefa_, odst, rzut):
    """Własna kontrola: różne sieci w warstwie >= 0,18 mm; różne strefy izolacji >= odst() w rzucie wszystkich warstw."""
    el = miedz(b, LY); tr = STRtree([e[2] for e in el]); zle = 0; mn = {}
    for i, k in zip(*tr.query([e[2] for e in el], predicate="dwithin", distance=5.49)):
        i, k = int(i), int(k)
        if i >= k: continue
        p, q = el[i], el[k]
        if p[1] == q[1] or not p[1] or not q[1]: continue
        a, c = strefa_(p[1]), strefa_(q[1]); d = p[2].distance(q[2])
        if a and c and a != c and rzut(a, c):
            kl = tuple(sorted((a, c)))
            if d < mn.get(kl, (99,))[0]: mn[kl] = (round(d, 2), p[1], p[3], q[1], q[3], [round(v, 1) for v in q[2].centroid.coords[0]])
            if d < rzut(a, c) - 0.01:
                zle += 1
                if zle < 40: print("  STREFY", "%.2f" % d, p[1].split("/")[-1], p[3], [b.GetLayerName(l) for l in p[0]][:2], "/", q[1].split("/")[-1], q[3], [b.GetLayerName(l) for l in q[0]][:2], [round(v, 1) for v in p[2].centroid.coords[0]])
        elif p[0] & q[0] and d < 0.119 or p[0] & q[0] and a and c and a != c and frozenset((a, c)) in (frozenset(("HV2", "M")), frozenset(("N", "M"))) and d < (2.99 if {a, c} == {"N", "M"} else odst(p[1], q[1]) - 0.06):
            zle += 1; print("  ODSTĘP %.3f" % d, p[1], p[3], "/", q[1], q[3], [round(v, 2) for v in q[2].centroid.coords[0]])
    print("najmniejsze odstępy stref (rzut):", mn); print("kontrola własna, naruszeń:", zle)
    return zle


def znaczniki(b, LY, gdzie, W, H):
    """Znaczniki dla automatu w najbliższym wolnym miejscu (bez pól, ścieżek i przelotek w promieniu 1,3 mm)."""
    el = [e[2] for e in miedz(b, LY, False) if F in e[0]]; tr = STRtree(el)
    for i, (x0, y0) in enumerate(gdzie):
        kand = sorted((math.hypot(dx, dy), x0 + dx, y0 + dy) for dx in np.arange(-25, 25, .5) for dy in np.arange(-25, 25, .5))
        x, y = next((x, y) for _, x, y in kand if 3 < x < W - 3 and 3 < y < H - 3 and not len(tr.query(Point(x, y).buffer(1.3), predicate="intersects")))
        f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Fiducial.pretty", "Fiducial_1mm_Mask2mm"); f.SetReference("FID%d" % (i + 1)); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); f.SetPosition(V(x, y)); print("FID", i + 1, round(float(x), 1), round(float(y), 1))


def wzmocnij(b, LY, czy, odst, ile=5):
    """Pojedyncze przelotki torów mocy dostają sąsiadki połączone krótkim odcinkiem na każdej warstwie, na której dochodzi miedź tej sieci."""
    el = miedz(b, LY, False); tr = STRtree([e[2] for e in el]); nowe = []; n = z = 0; net = b.GetNetsByName()
    P = lambda t: (t.GetPosition().x / 1e6, t.GetPosition().y / 1e6)
    vs = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and czy(t.GetNetname()) and t.GetDrillValue() <= MM(0.31)]

    def wolno(g, nm, lay, otw):
        for i in tr.query(g.buffer(6)):
            q = el[int(i)]
            if q[1] == nm: 
                if otw and "przelotka" in q[3] and g.distance(q[2]) < 0.06: return False
                if otw and q[3][0] in "RCDULQFXTJ" and g.distance(q[2]) < 0.05: return False
                continue
            if (lay is None or lay in q[0] or odst(nm, q[1]) > 2.4) and g.distance(q[2]) < odst(nm, q[1]) + 0.005: return False
        return all(g.distance(q[2]) >= (odst(nm, q[1]) + 0.005 if q[1] != nm else (0.06 if otw and q[3] == "przelotka" else 0)) for q in nowe if lay is None or lay in q[0])
    for v in vs:
        x, y = P(v); nm = v.GetNetname(); p = Point(x, y); wl = {l for i in tr.query(p.buffer(0.05)) for l in el[int(i)][0] if el[int(i)][1] == nm and el[int(i)][3] != "przelotka" and p.distance(el[int(i)][2]) < 0.05}; d = 0
        for r in (0.6, 0.8, 1.15):
            for a in range(0, 360, 20):
                if d >= ile: break
                x2, y2 = x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)); g = Point(x2, y2).buffer(0.25); o = LineString([(x, y), (x2, y2)]).buffer(0.25)
                if 0.8 < x2 < 155.3 and 0.8 < y2 < 86 and wolno(g, nm, None, True) and all(wolno(o, nm, l, False) for l in wl):
                    q = pcbnew.PCB_VIA(b); q.SetPosition(V(x2, y2)); q.SetWidth(MM(0.5)); q.SetDrill(MM(0.3)); q.SetNet(net[nm]); b.Add(q); nowe.append((frozenset(LY), nm, g, "przelotka")); d += 1
                    for l in wl:
                        t = pcbnew.PCB_TRACK(b); t.SetStart(V(x, y)); t.SetEnd(V(x2, y2)); t.SetWidth(MM(0.5)); t.SetLayer(l); t.SetNet(net[nm]); b.Add(t); nowe.append((frozenset((l,)), nm, o, "ścieżka"))
        n += d; z += d == 0
    print("tory mocy: przelotek", len(vs), "dołożonych", n, "bez miejsca przy", z)
