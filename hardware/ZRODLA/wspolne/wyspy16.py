"""Wyspy wylewki masy bez połączenia: dodatkowa przelotka 0,6/0,3 w miejscu, gdzie masa jest po obu stronach. wyspy16.py <pcb>"""
import sys, pcbnew
p = sys.argv[1]; b = pcbnew.LoadBoard(p); MM = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu; n = 0; gnd = b.GetNetsByName()["GND"]
Z = {z.GetFirstLayer(): z for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()}
def grupy():
    w = [(ly, pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(ly).Outline(i))) for ly, z in Z.items() for i in range(z.GetFilledPolysList(ly).OutlineCount())]; g = list(range(len(w)))
    def f(i):
        while g[i] != i: i = g[i]
        return i
    el = [q for q in list(b.GetPads()) + list(b.GetTracks()) if q.GetNetname() == "GND"]
    for q in el:
        k = [i for i, (ly, o) in enumerate(w) if q.IsOnLayer(ly) and (o.Collide(q.GetPosition(), MM(.35)) or hasattr(q, "GetEnd") and o.Collide(q.GetEnd(), MM(.35)))]
        for a in k[1:]: g[f(a)] = f(k[0])
    return w, [f(i) for i in range(len(w))]
while n < 20:
    w, g = grupy(); zr = sorted({q: sum(w[i][1].Area() for i in range(len(w)) if g[i] == q) for q in set(g)}.items(), key=lambda v: v[1])
    print("grup masy:", len(zr))
    if len(zr) < 2: break
    q = zr[0][0]; ok = False
    for i in [i for i in range(len(w)) if g[i] == q]:
        ly, o = w[i]; bb = o.BBox(); in_ = [w[k][1] for k in range(len(w)) if w[k][0] != ly and g[k] != q]
        for ix in range(int(bb.GetWidth() / 1e5)):
            for iy in range(int(bb.GetHeight() / 1e5)):
                x, y = bb.GetX() / 1e6 + .1 * ix, bb.GetY() / 1e6 + .1 * iy; ot = [V(x + .32 * a, y + .32 * c) for a in (-1, -.7, 0, .7, 1) for c in (-1, -.7, 0, .7, 1) if a * a + c * c < 1.01]
                if all(o.Contains(k) for k in ot) and any(all(m.Contains(k) for k in ot) for m in in_) and not any(k.GetBoundingBox().Inflate(MM(.32)).Contains(V(x, y)) for k in b.GetPads()):
                    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(.6)); v.SetDrill(MM(.3)); v.SetNet(gnd); b.Add(v); ok = True; n += 1; print("przelotka", x, y); break
            if ok: break
        if ok: break
    if not ok: print("BRAK MIEJSCA", [w[i][1].BBox().GetCenter() for i in range(len(w)) if g[i] == q]); break
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(p); print("dodane:", n)
