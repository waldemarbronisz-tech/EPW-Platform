"""Trasowanie: siatka 0,1 mm, dwie warstwy zewnętrzne, negocjowanie kolizji (silnik w siatka.c). Każda strefa izolacji osobno,
pozostałe strefy, krawędzie, otwory i bariery są dla niej przeszkodą z właściwym odstępem."""
import ctypes
import json
import os
import subprocess

import numpy as np
import pcbnew

import dociag
from dociag import B, F, S, Siatka

VR = 0.3
SZER = {"Default": 0.2, "MOC": 0.5, "BUS": 0.3, "TRIP": 0.3, "DO_A": 0.3, "DO_B": 0.3, "DI_A": 0.3, "DI_B": 0.3, "FE": 0.5, "ZAS": 0.36}


def silnik():
    h = os.path.dirname(os.path.abspath(__file__))
    subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", "/tmp/siatka.so", os.path.join(h, "siatka.c"), "-lm"], check=True)
    return ctypes.CDLL("/tmp/siatka.so")


def wielokat(X, Y, pts, d):
    """Punkty wewnątrz wielokąta i dalej niż d od jego brzegu."""
    ins = np.zeros(X.shape, bool); bl = np.zeros(X.shape, bool)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if y1 != y2:
            c = (Y >= min(y1, y2)) & (Y < max(y1, y2)); ins ^= c & (X < x1 + (Y - y1) * (x2 - x1) / (y2 - y1))
        L = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = np.clip(((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1)) / L, 0, 1)
        bl |= np.hypot(x1 + t * (x2 - x1) - X, y1 + t * (y2 - y1) - Y) < d
    return ins & ~bl


def trasuj(r, W, H, cls, sieci, plany, kolejnosc, iters=80, obszary={}, zapis=None, gotowe=None):
    """plany: {sieć: obrys płaszczyzny}; kolejnosc: grupy klas trasowane razem."""
    if gotowe:
        for n, ly, w, x1, y1, x2, y2 in json.load(open(gotowe)):
            r.v(n, (x1, y1), d=0.6, h=0.3, lock=False) if ly < 0 else r.t(n, ly, w, (x1, y1), (x2, y2), lock=False)
        return 0
    lib = silnik(); st = Siatka(r, W, H, cls, []); b = r.b; wynik, zle = [], 0
    for grupa in kolejnosc:
        nety = [n for n in sieci if cls(n) in grupa]
        idx = {n: i for i, n in enumerate(nety)}
        if not nety:
            continue
        hT = {l: np.zeros((st.nx, st.ny), bool) for l in (F, B)}; hV = np.zeros((st.nx, st.ny), bool)
        for m, d in ((hT[F], 0.32 + 0.1), (hT[B], 0.32 + 0.1), (hV, 0.32 + VR)):
            m |= (st.X < d + 0.15) | (st.Y < d + 0.15) | (st.X > W - d - 0.15) | (st.Y > H - d - 0.15)
        pn, pr, sn, sr = [], [], [], []
        wz = nety[0]
        for p in b.GetPads():
            n = p.GetNetname(); bb = p.GetBoundingBox(); w = 2 if p.GetDrillSize().x else 0
            lay = 3 if w else (1 if p.IsOnLayer(F) else 0) | (2 if p.IsOnLayer(B) else 0)
            if not lay:
                continue
            if not w:
                st.prost(hV, bb, 0.05 + VR)                 # przelotka nie w polu lutowniczym
            elif n in idx:
                st.prost(hV, bb, 0.1)                       # odstęp otworów
            if n in idx:
                if min(bb.GetWidth(), bb.GetHeight()) > pcbnew.FromMM(3) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    pass
                pn += [idx[n], lay]; pr += [bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetRight() / 1e6, bb.GetBottom() / 1e6]
            else:
                o = 0.55 if p.GetLocalClearance() > pcbnew.FromMM(0.4) else st.odst(wz, n) if n and not n.startswith("unconnected") else 0.1999
                for l, bit in ((F, 1), (B, 2)):
                    if lay & bit:
                        st.prost(hT[l], bb, o + 0.1)
                st.prost(hV, bb, o + VR)
        for t in b.GetTracks():
            n = t.GetNetname(); s, e = t.GetStart(), t.GetEnd(); xy = (s.x / 1e6, s.y / 1e6, e.x / 1e6, e.y / 1e6); via = t.Type() == pcbnew.PCB_VIA_T; hw = t.GetWidth() / 2e6
            if n in idx:
                sn += [idx[n], 2 if via else 0 if t.GetLayer() == F else 1]; sr += [*xy, hw]
                if via:
                    st.kapsula(hV, *xy, 0.56)
            else:
                o = st.odst(wz, n)
                for l in (F, B):
                    if via or t.GetLayer() == l:
                        st.kapsula(hT[l], *xy, hw + o + 0.1)
                st.kapsula(hV, *xy, hw + o + VR)
        for z in b.Zones():
            if z.GetIsRuleArea():
                o = z.Outline().Outline(0); pts = [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]
                for m, d in ((hT[F], 0.12), (hT[B], 0.12), (hV, VR + 0.02)):
                    st.wielokat(m, pts, d)
        if cls(wz) in obszary:                              # sieci strefy nie wychodzą poza jej obrys (poza polami, które wystają)
            ok = wielokat(st.X, st.Y, obszary[cls(wz)], 0.15)
            for k in range(len(pn) // 2):
                x0, y0, x1, y1 = pr[4 * k:4 * k + 4]
                ok[max(0, int((x0 - .45) / S)):int((x1 + .45) / S) + 2, max(0, int((y0 - .45) / S)):int((y1 + .45) / S) + 2] = True
            for l in (F, B):
                hT[l] |= ~ok
            hV |= ~wielokat(st.X, st.Y, obszary[cls(wz)], 0.35)
        for q in b.GetDrawings():
            if q.GetLayer() == pcbnew.Edge_Cuts:
                a, c = q.GetStart(), q.GetEnd()
                for m, d in ((hT[F], 0.45), (hT[B], 0.45), (hV, 0.65)):
                    st.kapsula(m, a.x / 1e6, a.y / 1e6, c.x / 1e6, c.y / 1e6, d)
        pm = np.zeros((st.nx, st.ny), np.uint8); pl = np.zeros(len(nety), np.int32)
        for k, n in enumerate([n for n in nety if n in plany]):
            pl[idx[n]] = 1 << k; pm |= (wielokat(st.X, st.Y, plany[n], 0.6) * (1 << k)).astype(np.uint8)
        hw = np.array([SZER[cls(n)] / 2 if n not in plany or cls(n) != "Default" else 0.1 for n in nety], float)
        c8 = lambda m: np.ascontiguousarray(m.astype(np.uint8)); A = [c8(hT[F]), c8(hT[B]), c8(hV), c8(pm)]
        pn, sn = np.array(pn, np.int32), np.array(sn + [0], np.int32); pr, sr = np.array(pr, float), np.array(sr + [0.0], float)
        out = np.zeros(4000000, np.int32); fail = np.zeros(len(nety) + 1, np.int32); P = lambda a: a.ctypes.data_as(ctypes.c_void_p)
        print("grupa", grupa, "sieci:", len(nety), flush=True)
        m = lib.run(st.nx, st.ny, P(A[0]), P(A[1]), P(A[2]), len(nety), P(hw), P(pl), P(A[3]), len(pn) // 2, P(pn), P(pr), (len(sn) - 1) // 2, P(sn), P(sr), iters, P(out), len(out), P(fail))
        for i, n in enumerate(nety):
            if fail[i]:
                print("  BRAK DROGI:" if fail[i] & 1 else "  KOLIZJA:", n); zle += 1
        konce = {}
        for i in range(len(pn) // 2):
            x0, y0, x1, y1 = pr[4 * i:4 * i + 4]; x, y = (x0 + x1) / 2, (y0 + y1) / 2
            for l in (0, 1):
                if pn[2 * i + 1] >> l & 1:
                    konce[(int(pn[2 * i]), l, round(x / S), round(y / S))] = (float(x), float(y))
        n = None; odc = []
        for v in out[:m].tolist() + [-10]:
            if v <= -10 or v == -1:
                if odc and n is not None:
                    wynik += dekoduj(odc, nety[n], n, float(2 * hw[n]), st.ny, konce)
                odc = []
                if v <= -10:
                    n = -10 - v
            else:
                odc.append(v)
        # dwie przelotki jednej sieci bliżej niż 0,56 mm: druga zamienia się w krótkie ścieżki do pierwszej (mieszczą się w obrysie obu)
        vs = [q for q in wynik if q[0] in idx and q[1] < 0]; usun = set()
        for a in range(len(vs)):
            for c in range(a):
                if a in usun or c in usun or vs[a][0] != vs[c][0]:
                    continue
                d = np.hypot(vs[a][3] - vs[c][3], vs[a][4] - vs[c][4])
                if d < 0.56:
                    usun.add(a)
                    if d > 1e-6:
                        wynik += [[vs[a][0], l, 0.2, vs[a][3], vs[a][4], vs[c][3], vs[c][4]] for l in (F, B)]
        for a in usun:
            wynik.remove(vs[a])
        for q in [q for q in wynik if len(q) == 7 and q[0] in idx]:
            r.v(q[0], (q[3], q[4]), d=0.6, h=0.3, lock=False) if q[1] < 0 else r.t(q[0], q[1], q[2], (q[3], q[4]), (q[5], q[6]), lock=False)
    if zapis:
        json.dump(wynik, open(zapis, "w"))
    return zle


def dekoduj(o, nazwa, n, w, ny, konce):
    pt = [((v // 2) // ny, (v // 2) % ny, v & 1) for v in o]; res = []
    xy = lambda q: (round(q[0] * S, 3), round(q[1] * S, 3)); LY = (F, B)
    for q in (pt[0], pt[-1]):                                       # dojście z siatki do środka pola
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
