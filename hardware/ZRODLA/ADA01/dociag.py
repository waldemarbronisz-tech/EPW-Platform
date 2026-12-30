"""Dociąganie połączeń, których nie znalazł freerouting: wyszukiwanie najkrótszej drogi po siatce 0,1 mm na dwóch warstwach zewnętrznych.
Może przestawić ścieżkę autoroutera (nie ręczną): zdejmuje ją i prowadzi od nowa. Odstępy jak w regułach projektu."""
import heapq

import numpy as np
import pcbnew

MM = pcbnew.FromMM
F, B = pcbnew.F_Cu, pcbnew.B_Cu
S, HW, CLR, VR = 0.1, 0.1, 0.205, 0.3                # siatka, pół ścieżki, odstęp, promień przelotki


class Siatka:
    def __init__(self, r, W, H, cls, strefy):
        self.r, self.cls, self.st = r, cls, strefy
        self.nx, self.ny = int(W / S) + 1, int(H / S) + 1
        self.X, self.Y = np.meshgrid(np.arange(self.nx) * S, np.arange(self.ny) * S, indexing="ij")
        self.W, self.H = W, H

    def odst(self, a, b):
        ca, cb = self.cls(a), self.cls(b) if b else "Default"
        ca, cb = ca.replace("MOC", "Default"), cb.replace("MOC", "Default")
        if ca != cb and {ca, cb} & {"BUS", "TRIP", "DO_A", "DO_B", "DI_A", "DI_B"} and "FE" not in (ca, cb) and b:
            return 2.52
        return 1.52 if ca != cb and "FE" in (ca, cb) and b else CLR

    def kapsula(self, m, x1, y1, x2, y2, d):
        i0, i1 = max(0, int((min(x1, x2) - d) / S)), min(self.nx, int((max(x1, x2) + d) / S) + 2)
        j0, j1 = max(0, int((min(y1, y2) - d) / S)), min(self.ny, int((max(y1, y2) + d) / S) + 2)
        X, Y = self.X[i0:i1, j0:j1], self.Y[i0:i1, j0:j1]
        L = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = 0 if L == 0 else np.clip(((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1)) / L, 0, 1)
        m[i0:i1, j0:j1] |= np.hypot(x1 + t * (x2 - x1) - X, y1 + t * (y2 - y1) - Y) < d

    def prost(self, m, bb, d):
        a, b, c, e = bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetRight() / 1e6, bb.GetBottom() / 1e6
        i0, i1 = max(0, int((a - d) / S) - 1), min(self.nx, int((c + d) / S) + 2)
        j0, j1 = max(0, int((b - d) / S) - 1), min(self.ny, int((e + d) / S) + 2)
        X, Y = self.X[i0:i1, j0:j1], self.Y[i0:i1, j0:j1]
        dx = np.maximum(np.maximum(a - X, X - c), 0); dy = np.maximum(np.maximum(b - Y, Y - e), 0)
        m[i0:i1, j0:j1] |= np.hypot(dx, dy) < d

    def wielokat(self, m, pts, d):
        ins = np.zeros_like(m)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if y1 != y2:
                c = (self.Y >= min(y1, y2)) & (self.Y < max(y1, y2))
                ins ^= c & (self.X < x1 + (self.Y - y1) * (x2 - x1) / (y2 - y1))
            self.kapsula(m, x1, y1, x2, y2, d)
        m |= ins

    def maski(self, net):
        """twarde[warstwa], przelotka, miękkie[warstwa] -> {sieć}"""
        tw = {F: np.zeros((self.nx, self.ny), bool), B: np.zeros((self.nx, self.ny), bool)}
        vi = np.zeros((self.nx, self.ny), bool)
        mk = {F: {}, B: {}}; mv = {}
        for m, d in ((tw[F], 0.32 + HW), (tw[B], 0.32 + HW), (vi, 0.32 + VR)):
            m |= (self.X < d + 0.2) | (self.Y < d + 0.2) | (self.X > self.W - d - 0.2) | (self.Y > self.H - d - 0.2)
        b = self.r.b
        for q in b.GetDrawings():
            if q.GetLayer() == pcbnew.Edge_Cuts:
                p, k = q.GetStart(), q.GetEnd()
                for m, d in ((tw[F], 0.4 + HW), (tw[B], 0.4 + HW), (vi, 0.4 + VR)):
                    self.kapsula(m, p.x / 1e6, p.y / 1e6, k.x / 1e6, k.y / 1e6, d)
        for p in b.GetPads():
            n = p.GetNetname()
            o = self.odst(net, n) if n != net else None
            fid = p.GetLocalClearance() > MM(0.4)
            for ly in (F, B):
                if p.IsOnLayer(ly) or p.GetDrillSize().x:
                    if n != net or not n:
                        self.prost(tw[ly], p.GetBoundingBox(), (0.55 if fid else o or CLR) + HW)
            self.prost(vi, p.GetBoundingBox(), ((0.55 if fid else o or CLR) if n != net else 0.05) + VR)
        for t in b.GetTracks():
            n = t.GetNetname()
            if n == net:
                if t.Type() == pcbnew.PCB_VIA_T:
                    self.kapsula(vi, *[v / 1e6 for v in (t.GetStart().x, t.GetStart().y) * 2], 0.3 + 0.25 + VR)
                continue
            s, e, w, o = t.GetStart(), t.GetEnd(), t.GetWidth() / 2e6, self.odst(net, n)
            xy = (s.x / 1e6, s.y / 1e6, e.x / 1e6, e.y / 1e6)
            soft = not t.IsLocked() and n not in ("GND", "+5V", "+24V") and self.cls(n) == "Default"
            via = t.Type() == pcbnew.PCB_VIA_T
            for ly in (F, B):
                if via or t.GetLayer() == ly:
                    self.kapsula(mk[ly].setdefault(n, np.zeros_like(vi)) if soft else tw[ly], *xy, w + o + HW)
            self.kapsula(mv.setdefault(n, np.zeros_like(vi)) if soft else vi, *xy, w + o + VR)
        for z in b.Zones():
            if z.GetIsRuleArea():
                o = z.Outline().Outline(0); pts = [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]
                for m, d in ((tw[F], HW + 0.02), (tw[B], HW + 0.02), (vi, VR + 0.02)):
                    self.wielokat(m, pts, d)
        for n, ly, pts in self.st:                     # wylewki prądowe, dodawane później
            if n != net:
                self.wielokat(tw[ly], pts, 0.3 + HW); self.wielokat(vi, pts, 0.3 + VR)
        return tw, vi, mk, mv

    def grupy(self, net):
        it = []
        for q in list(self.r.b.GetPads()) + list(self.r.b.GetTracks()):
            if q.GetNetname() == net:
                it.append(q)
        gr = list(range(len(it)))
        f = lambda i: i if gr[i] == i else f(gr[i])
        for i in range(len(it)):
            for j in range(i):
                if f(i) != f(j) and any(it[i].IsOnLayer(l) and it[j].IsOnLayer(l) and it[i].GetEffectiveShape(l).Collide(it[j].GetEffectiveShape(l), 0) for l in (F, B)):
                    gr[f(i)] = f(j)
        out = {}
        for i, q in enumerate(it):
            out.setdefault(f(i), []).append(q)
        return sorted(out.values(), key=len)

    def punkty(self, g):
        p = {}
        for q in g:
            if isinstance(q, pcbnew.PAD):
                for l in (F, B):
                    if q.IsOnLayer(l):
                        x, y = q.GetPosition().x / 1e6, q.GetPosition().y / 1e6; p[(round(x / S), round(y / S), l)] = (x, y)
            else:
                for v in (q.GetStart(), q.GetEnd()):
                    for l in ((F, B) if q.Type() == pcbnew.PCB_VIA_T else (q.GetLayer(),)):
                        p[(round(v.x / 1e6 / S), round(v.y / 1e6 / S), l)] = (v.x / 1e6, v.y / 1e6)
        return p

    def polacz(self, net, zakazane=()):
        """Łączy jedną parę grup sieci. Zwraca zbiór przeciętych sieci albo None."""
        g = self.grupy(net)
        if len(g) < 2:
            return set()
        tw, vi, mk, mv = self.maski(net)
        kosz = {l: np.ones((self.nx, self.ny)) for l in (F, B)}; kv = np.full((self.nx, self.ny), 8.0)
        for l in (F, B):
            for n, m in mk[l].items():
                kosz[l][m] += 1e9 if n in zakazane else 25
        for n, m in mv.items():
            kv[m] += 1e9 if n in zakazane else 120
        a = self.punkty(g[0]); c = {}
        for h in g[1:]:
            c.update(self.punkty(h))
        tx, ty = np.array([k[0] for k in c]), np.array([k[1] for k in c])
        hh = np.full((self.nx, self.ny), 1e9)
        I, J = np.meshgrid(np.arange(self.nx), np.arange(self.ny), indexing="ij")
        for x, y in set(zip(tx.tolist(), ty.tolist())):
            hh = np.minimum(hh, np.hypot(I - x, J - y))
        wolne = {k for k in a} | set(c)                 # końce mogą leżeć tuż przy polach
        D, P = {k: 0 for k in a}, {}
        Q = [(hh[k[0], k[1]], k) for k in a]; heapq.heapify(Q); zam = set()
        while Q:
            _, k = heapq.heappop(Q)
            if k in zam:
                continue
            zam.add(k)
            if k in c:
                break
            x, y, l = k
            for dx, dy, w in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.415), (1, -1, 1.415), (-1, 1, 1.415), (-1, -1, 1.415)):
                q = (x + dx, y + dy, l)
                if not (0 <= q[0] < self.nx and 0 <= q[1] < self.ny) or tw[l][q[0], q[1]] and q not in wolne:
                    continue
                d = D[k] + w * kosz[l][q[0], q[1]]
                if d < D.get(q, 1e8):
                    D[q] = d; P[q] = k; heapq.heappush(Q, (d + hh[q[0], q[1]], q))
            q = (x, y, B if l == F else F)
            if not vi[x, y]:
                d = D[k] + kv[x, y]
                if d < D.get(q, 1e8):
                    D[q] = d; P[q] = k; heapq.heappush(Q, (d + hh[x, y], q))
        else:
            return None
        tor = [k]
        while k in P:
            k = P[k]; tor.append(k)
        prz = {n for x, y, l in tor for n, m in mk[l].items() if m[x, y]}
        prz |= {n for (x, y, l), (_, _, l2) in zip(tor, tor[1:]) if l != l2 for n, m in mv.items() if m[x, y]}
        self.zdjete = {n: self.r.b for n in prz}
        for n in prz:                                  # zdejmowane są tylko ścieżki autoroutera
            for t in list(self.r.b.GetTracks()):
                if t.GetNetname() == n and not t.IsLocked():
                    self.r.b.Delete(t)
        xy = lambda q: a.get(q) or c.get(q) or (round(q[0] * S, 3), round(q[1] * S, 3))
        i = 0
        while i < len(tor) - 1:
            if tor[i][2] != tor[i + 1][2]:
                self.r.v(net, xy(tor[i]), d=0.6, h=0.3); i += 1
                continue
            j, d0 = i + 1, (tor[i + 1][0] - tor[i][0], tor[i + 1][1] - tor[i][1])
            while j < len(tor) - 1 and (tor[j + 1][0] - tor[j][0], tor[j + 1][1] - tor[j][1]) == d0 and tor[j + 1][2] == tor[j][2]:
                j += 1
            self.r.t(net, tor[i][2], 0.2, xy(tor[i]), xy(tor[j]), lock=False)
            i = j
        return prz


def dociagnij(r, W, H, cls, strefy, sieci):
    s = Siatka(r, W, H, cls, strefy)
    kol = [n for n in sieci if len(s.grupy(n)) > 1]
    hist, k = [], 0
    print("do dociągnięcia:", kol)
    while kol and k < 40:
        k += 1
        n = kol.pop(0)
        p = s.polacz(n, zakazane=set(hist[-3:]))
        if p is None:
            p = s.polacz(n)
        if p is None:
            print("  BRAK DROGI:", n)
            return False
        print("  ", n, "przestawione:", sorted(p) or "-")
        hist.append(n)
        kol += [q for q in p if q not in kol]
        if len(s.grupy(n)) > 1:
            kol.append(n)
    return not kol
