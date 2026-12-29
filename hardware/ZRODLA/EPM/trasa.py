"""Prowadzenie ścieżek siatką 0,1 mm na NL warstwach sygnałowych (silnik siatkaN.c). Strefy izolacji prowadzone osobno."""
import ctypes, json, os, subprocess
import numpy as np
import pcbnew
from dociag import S, Siatka
from siatka import wielokat

VR = 0.25
WASKO = "WASKO" in os.environ
BH = 0.075 if WASKO else 0.1
PCH = lambda a: a.ctypes.data_as(ctypes.c_void_p)


def silnik(nl):
    h = os.path.dirname(os.path.abspath(__file__)); so = "/tmp/siatka%d_%d.so" % (nl, os.getpid())
    subprocess.run(["gcc", "-O3", "-march=native", "-DNL=%d" % nl, *(["-DBH=0.075", "-DCLR0=0.148"] if WASKO else []), "-shared", "-fPIC", "-o", so, os.path.join(h, "siatkaN.c"), "-lm"], check=True)
    return ctypes.CDLL(so)


def trasuj(b, W, H, LY, grupy, szer, odst, iters=60):
    """grupy: [(nazwa, sieci, [wielokąty obszaru], {sieć: [wielokąty płaszczyzny]})]. Zwraca listę [sieć, warstwa|-1, szer, x1, y1, x2, y2] i liczbę kłopotów."""
    NL = len(LY); lib = silnik(NL); st = Siatka(None, W, H, lambda n: "Default", []); wynik, zle = [], []
    PELNE = (1 << NL) - 1

    def dodaj(q):
        if q[1] < 0:
            v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(q[3]), pcbnew.FromMM(q[4]))); v.SetWidth(500000); v.SetDrill(300000); v.SetNet(b.GetNetsByName()[q[0]]); b.Add(v)
        else:
            t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(q[3]), pcbnew.FromMM(q[4]))); t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(q[5]), pcbnew.FromMM(q[6]))); t.SetWidth(pcbnew.FromMM(q[2])); t.SetLayer(q[1]); t.SetNet(b.GetNetsByName()[q[0]]); b.Add(t)
    for nazwa, nety, obszar, plany in grupy:
        idx = {n: i for i, n in enumerate(nety)}
        hT = [np.zeros((st.nx, st.ny), bool) for _ in LY]; hV = np.zeros((st.nx, st.ny), bool); wz = nety[0]
        pn, pr, sn, sr = [], [], [], []
        otwm = {(f.GetPosition().x, f.GetPosition().y) for f in b.GetFootprints() if "MountingHole" in f.GetFPIDAsString()}
        for p in b.GetPads():
            n = p.GetNetname(); bb = p.GetBoundingBox(); w = p.GetDrillSize().x > 0
            lay = PELNE if w else sum(1 << i for i, l in enumerate(LY) if p.IsOnLayer(l))
            if not lay:
                continue
            if not w:
                st.prost(hV, bb, 0.05 + VR)
            elif n in idx:
                st.prost(hV, bb, 0.1)
            if n in idx:
                pn += [idx[n], lay]; pr += [bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetRight() / 1e6, bb.GetBottom() / 1e6]
            else:
                o = odst(wz, n)
                if not n and (p.GetPosition().x, p.GetPosition().y) in otwm:
                    o = 1.7                       # łeb śruby
                for i in range(NL):
                    if lay >> i & 1 or o > 2.4:       # izolacja liczona w rzucie wszystkich warstw
                        st.prost(hT[i], bb, o + BH)
                st.prost(hV, bb, o + VR)
        for t in b.GetTracks():
            n = t.GetNetname(); s, e = t.GetStart(), t.GetEnd(); xy = (s.x / 1e6, s.y / 1e6, e.x / 1e6, e.y / 1e6); via = t.Type() == pcbnew.PCB_VIA_T; hw = t.GetWidth() / 2e6
            if n in idx:
                sn += [idx[n], 9 if via else LY.index(t.GetLayer())]; sr += [*xy, hw]
                if via:
                    st.kapsula(hV, *xy, 0.51)
            else:
                o = odst(wz, n)
                for i, l in enumerate(LY):
                    if via or t.GetLayer() == l or o > 2.4:
                        st.kapsula(hT[i], *xy, hw + o + BH)
                st.kapsula(hV, *xy, hw + o + VR)
        for z in list(b.Zones()) + [q for f in b.GetFootprints() for q in f.Zones()]:
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
                o = z.Outline().Outline(0); pts = [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]
                for m, d in [(m, 0.12) for m in hT] + [(hV, VR + 0.02)]:
                    st.wielokat(m, pts, d)
        if obszar:
            def suma(d):
                return np.any([wielokat(st.X, st.Y, p, d) for p in obszar], 0)
            ok = suma(0.12)
            for a in range(len(obszar)):               # styki wielokątów składowych nie są granicą
                pass
            for k in range(len(pn) // 2):
                x0, y0, x1, y1 = pr[4 * k:4 * k + 4]; ok[max(0, int((x0 - .4) / S)):int((x1 + .4) / S) + 2, max(0, int((y0 - .4) / S)):int((y1 + .4) / S) + 2] = True
            for m in hT:
                m |= ~ok
            hV |= ~suma(0.32)
        for q in b.GetDrawings():
            if q.GetLayer() == pcbnew.Edge_Cuts:
                a, c = q.GetStart(), q.GetEnd()
                for m, d in [(m, 0.5) for m in hT] + [(hV, 0.7)]:
                    st.kapsula(m, a.x / 1e6, a.y / 1e6, c.x / 1e6, c.y / 1e6, d)
        pm = np.zeros((st.nx, st.ny), np.uint8); pl = np.zeros(len(nety), np.int32)
        for k, n in enumerate([n for n in nety if n in plany]):
            pl[idx[n]] = 1 << k; pm |= (np.any([wielokat(st.X, st.Y, p, 0.6) for p in plany[n]], 0) * (1 << k)).astype(np.uint8)
        hw = np.array([szer(n) / 2 for n in nety], float)
        T = np.ascontiguousarray(np.stack(hT).astype(np.uint8)); Vv = np.ascontiguousarray(hV.astype(np.uint8)); pm = np.ascontiguousarray(pm)
        pn, sn = np.array(pn, np.int32), np.array(sn + [0], np.int32); pr, sr = np.array(pr, float), np.array(sr + [0.0], float)
        out = np.zeros(6000000, np.int32); fail = np.zeros(len(nety) + 1, np.int32)
        print("grupa", nazwa, "sieci:", len(nety), flush=True)
        m = lib.run(st.nx, st.ny, PCH(T), PCH(Vv), len(nety), PCH(hw), PCH(pl), PCH(pm), len(pn) // 2, PCH(pn), PCH(pr), (len(sn) - 1) // 2, PCH(sn), PCH(sr), iters, PCH(out), len(out), PCH(fail))
        if "DBG" in os.environ:                       # końcówki, z których siatka nie ma wyjścia
            from scipy import ndimage
            lb = [ndimage.label(~m)[0] for m in hT]
            for i in range(len(pn) // 2):
                if not fail[pn[2 * i]] & 1:
                    continue
                x0, y0, x1, y1 = pr[4 * i:4 * i + 4]; mx = 0
                for l in range(NL):
                    if pn[2 * i + 1] >> l & 1:
                        q = lb[l][int(x0 / S) - 2:int(x1 / S) + 4, int(y0 / S) - 2:int(y1 / S) + 4]; mx = max(mx, max([int((lb[l] == v).sum()) for v in np.unique(q) if v] or [0]))
                if mx < 3000:
                    print("   uwięziona:", nety[pn[2 * i]], round((x0 + x1) / 2, 2), round((y0 + y1) / 2, 2), "komórek", mx)
        if "DBG" in os.environ and any(fail[i] & 1 for i in range(len(nety))):   # spójność końcówek przez wszystkie warstwy
            from scipy import ndimage
            lb = []; off = 0
            for m_ in hT:
                q, c = ndimage.label(~m_); lb.append(np.where(q > 0, q + off, 0)); off += c
            par = list(range(off + 1))
            def zn(a):
                while par[a] != a:
                    par[a] = par[par[a]]; a = par[a]
                return a
            vo = ~hV
            for l in range(1, NL):
                ma = vo & (lb[0] > 0) & (lb[l] > 0)
                for a, c in np.unique(np.stack([lb[0][ma], lb[l][ma]], 1), axis=0):
                    par[zn(int(a))] = zn(int(c))
            for i in range(len(nety)):
                if fail[i] & 1:
                    gg = {}
                    for k_ in range(len(pn) // 2):
                        if pn[2 * k_] == i:
                            x0, y0, x1, y1 = pr[4 * k_:4 * k_ + 4]; s_ = set()
                            for l in range(NL):
                                if pn[2 * k_ + 1] >> l & 1:
                                    q = lb[l][int(x0 / S):int(x1 / S) + 2, int(y0 / S):int(y1 / S) + 2]; s_ |= {zn(int(v)) for v in np.unique(q) if v}
                            gg.setdefault(tuple(sorted(s_)), []).append((round((x0 + x1) / 2, 1), round((y0 + y1) / 2, 1)))
                    print("   SPÓJNOŚĆ", nety[i], sorted(((len(v), v[:4]) for v in gg.values())))
        for i, n in enumerate(nety):
            if fail[i]:
                print("  BRAK DROGI:" if fail[i] & 1 else "  KOLIZJA:", n); zle.append(n)
        konce = {}
        for i in range(len(pn) // 2):
            x0, y0, x1, y1 = pr[4 * i:4 * i + 4]; x, y = (x0 + x1) / 2, (y0 + y1) / 2
            for l in range(NL):
                if pn[2 * i + 1] >> l & 1:
                    konce[(int(pn[2 * i]), l, round(x / S), round(y / S))] = (float(x), float(y))
        n, odc, nowe = None, [], []
        for v in out[:m].tolist() + [-10]:
            if v <= -10 or v == -1:
                if odc and n is not None:
                    nowe += dekoduj(odc, nety[n], n, float(2 * hw[n]), st.ny, konce, LY)
                odc = []
                if v <= -10:
                    n = -10 - v
            else:
                odc.append(v)
        vs = [q for q in nowe if q[1] < 0]; usun = set()   # dwie przelotki jednej sieci bliżej niż 0,56 mm: jedna znika
        for a in range(len(vs)):
            for c in range(a):
                if c not in usun and vs[a][0] == vs[c][0] and np.hypot(vs[a][3] - vs[c][3], vs[a][4] - vs[c][4]) < 0.51:
                    usun.add(a)
                    if np.hypot(vs[a][3] - vs[c][3], vs[a][4] - vs[c][4]) > 1e-6:
                        nowe += [[vs[a][0], l, 0.2, vs[a][3], vs[a][4], vs[c][3], vs[c][4]] for l in LY]
                    break
        zb = {id(vs[a]) for a in usun}; nowe = [q for q in nowe if id(q) not in zb]
        for q in nowe:
            dodaj(q)
        wynik += nowe
    return wynik, zle


def dekoduj(o, nazwa, n, w, ny, konce, LY):
    NL = len(LY); pt = [((v // NL) // ny, (v // NL) % ny, v % NL) for v in o]; res = []
    xy = lambda q: (round(q[0] * S, 3), round(q[1] * S, 3))
    for q in (pt[0], pt[-1]):
        c = konce.get((n, q[2], q[0], q[1]))
        if c and (abs(c[0] - q[0] * S) > 1e-4 or abs(c[1] - q[1] * S) > 1e-4):
            res.append([nazwa, LY[q[2]], w, *xy(q), round(c[0], 4), round(c[1], 4)])
    i = 0
    while i < len(pt) - 1:
        if pt[i][2] != pt[i + 1][2]:
            res.append([nazwa, -1, w, *xy(pt[i]), *xy(pt[i])]); i += 1
            continue
        d = (pt[i + 1][0] - pt[i][0], pt[i + 1][1] - pt[i][1]); j = i + 1
        while j < len(pt) - 1 and pt[j + 1][2] == pt[j][2] and (pt[j + 1][0] - pt[j][0], pt[j + 1][1] - pt[j][1]) == d:
            j += 1
        res.append([nazwa, LY[pt[i][2]], w, *xy(pt[i]), *xy(pt[j])]); i = j
    return res
