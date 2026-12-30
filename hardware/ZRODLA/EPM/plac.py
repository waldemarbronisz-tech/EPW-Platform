"""Rozmieszczenie dwustronne na siatce 0,25 mm: mapy zajętości obu stron, obszary stref izolacji, koszt = długość połączeń.
Elementy z listy `stale` mają pozycje zadane; reszta jest układana po kolei i potem kilka razy przestawiana."""
import math, os, re, sys
import numpy as np
import pcbnew

S = 0.25
MM = pcbnew.FromMM


def geom(plyta, fp):
    lib, n = fp.split(":"); base = os.path.join(plyta.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
    f = pcbnew.FootprintLoad(os.path.join(base, lib + ".pretty"), n); X, Y = [], []
    for g in f.GraphicalItems():
        if g.GetLayer() == pcbnew.F_CrtYd:
            b = g.GetBoundingBox(); w = g.GetWidth() / 2 if hasattr(g, "GetWidth") else 0
            X += [(b.GetLeft() + w) / 1e6, (b.GetRight() - w) / 1e6]; Y += [(b.GetTop() + w) / 1e6, (b.GetBottom() - w) / 1e6]
    pads = []
    for p in f.Pads():
        b = p.GetBoundingBox(); q = p.GetPosition()
        pads.append((p.GetNumber(), q.x / 1e6, q.y / 1e6, b.GetLeft() / 1e6, b.GetTop() / 1e6, b.GetRight() / 1e6, b.GetBottom() / 1e6, p.GetDrillSize().x > 0))
    if not X:
        X = [q[3] for q in pads] + [q[5] for q in pads]; Y = [q[4] for q in pads] + [q[6] for q in pads]
    return (min(X), min(Y), max(X), max(Y)), pads


def obr(x, y, a, dol):
    """Położenie po obrocie a (KiCad: przeciwnie do zegara na ekranie); dół = odbicie względem osi pionowej."""
    if dol:
        x = -x
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a % 360]
    return x * c + y * s, -x * s + y * c


class Uklad:
    def __init__(self, P, w, h, strefy, odst, otwory, luz=0.25, zakaz=(), rh=3.4, waga=None, kotw=None, strona=None, dod=None):
        self.dod = dod or {}
        self.P, self.w, self.h, self.odst, self.luz, self.waga, self.kotw, self.strona = P, w, h, odst, luz, waga or {}, kotw or {}, strona or {}
        self.nx, self.ny = int(w / S) + 1, int(h / S) + 1
        self.X, self.Y = np.meshgrid(np.arange(self.nx) * S, np.arange(self.ny) * S, indexing="ij")
        self.G = {}; self.geo = {r: self.G.setdefault(c["fp"], None) or self._g(c["fp"]) for r, c in P.comps.items()}
        self.zaj = [np.zeros((self.nx, self.ny), np.int16) for _ in (0, 1)]
        for hx, hy in otwory:
            for m in self.zaj:
                m += (np.hypot(self.X - hx, self.Y - hy) < rh).astype(np.int16)
        for x0, y0, x1, y1, st in zakaz:
            for k in (0, 1):
                if st in (k, 2):
                    self.zaj[k] += ((self.X > x0) & (self.X < x1) & (self.Y > y0) & (self.Y < y1)).astype(np.int16)
        self.obsz = {z: self._wiel(p) for z, p in strefy.items()}
        self.bliz = {z: np.zeros((self.nx, self.ny), np.int16) for z in list(strefy) + [k for q in odst for k in q]}
        self.pos, self.pp, self.bad, self.kesz = {}, {}, [], {}
        self.sas = {}
        for n, nd in P.nets.items():
            if "unconnected" not in n:
                for r, p in nd:
                    self.sas.setdefault(r, {}).setdefault(p, n)

    def _g(self, fp):
        self.G[fp] = geom(self.P, fp); return self.G[fp]

    def _wiel(self, pp):
        m = np.zeros((self.nx, self.ny), bool)
        for pts in pp:
            ins = np.zeros_like(m)
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if y1 != y2:
                    ins ^= (self.Y >= min(y1, y2)) & (self.Y < max(y1, y2)) & (self.X < x1 + (self.Y - y1) * (x2 - x1) / (y2 - y1))
            m |= ins
        return m

    def ksz(self, r, a, dol):
        b, pads = self.geo[r]
        q = [obr(x, y, a, dol) for x in (b[0], b[2]) for y in (b[1], b[3])]
        bb = (min(u[0] for u in q), min(u[1] for u in q), max(u[0] for u in q), max(u[1] for u in q)); pl = []
        for n, x, y, x0, y0, x1, y1, th in pads:
            q = [obr(u, v, a, dol) for u in (x0, x1) for v in (y0, y1)]; c = obr(x, y, a, dol); net = self.P.of(r, n) if n else None
            pl.append((n, c[0], c[1], min(u[0] for u in q), min(u[1] for u in q), max(u[0] for u in q), max(u[1] for u in q), th, net, self.P.zone(net) if net else None))
        return bb, pl

    def _rect(self, m, x0, y0, x1, y1, d, v, kol=False):
        i0, i1, j0, j1 = max(0, math.ceil((x0 - d) / S)), min(self.nx - 1, math.floor((x1 + d) / S)), max(0, math.ceil((y0 - d) / S)), min(self.ny - 1, math.floor((y1 + d) / S))
        if i1 < i0 or j1 < j0:
            return
        if not kol:
            m[i0:i1 + 1, j0:j1 + 1] += v; return
        dx = np.maximum(np.maximum(x0 - self.X[i0:i1 + 1, j0:j1 + 1], self.X[i0:i1 + 1, j0:j1 + 1] - x1), 0); dy = np.maximum(np.maximum(y0 - self.Y[i0:i1 + 1, j0:j1 + 1], self.Y[i0:i1 + 1, j0:j1 + 1] - y1), 0)
        m[i0:i1 + 1, j0:j1 + 1] += (np.hypot(dx, dy) < d).astype(np.int16) * v

    def _mapy(self, r, v):
        self.kesz = {}
        x, y, a, dol = self.pos[r]; bb, pl = self.ksz(r, a, dol)
        self._rect(self.zaj[dol], x + bb[0], y + bb[1], x + bb[2], y + bb[3], 0.12 + self.dod.get(r, 0), v)
        for n, cx, cy, x0, y0, x1, y1, th, net, z in pl:
            if th:
                self._rect(self.zaj[1 - dol], x + x0, y + y0, x + x1, y + y1, 0.35, v)
            if z:
                for (p, q), d in self.odst.items():
                    if z in (p, q) and p != q:
                        o = q if z == p else p
                        self._rect(self.bliz[o], x + x0, y + y0, x + x1, y + y1, d, v, True)

    def poloz(self, r, x, y, a, dol):
        self.pos[r] = (x, y, a, dol); self._mapy(r, 1)
        _, pl = self.ksz(r, a, dol); self.pp[r] = {}
        for q in pl:
            self.pp[r].setdefault(q[0], []).append((x + q[1], y + q[2]))

    def zdejmij(self, r):
        self._mapy(r, -1); del self.pos[r]; del self.pp[r]

    @staticmethod
    def _suma(m):
        c = np.zeros((m.shape[0] + 1, m.shape[1] + 1), np.int32); np.cumsum(np.cumsum(m, 0, dtype=np.int32), 1, out=c[1:, 1:]); return c

    def _wolne(self, sm, x0, y0, x1, y1, I, J):
        """Dla środków (I, J) w siatce: suma w prostokącie przesuniętym."""
        a0, a1, b0, b1 = I + math.ceil(x0 / S - 1e-6), I + math.floor(x1 / S + 1e-6) + 1, J + math.ceil(y0 / S - 1e-6), J + math.floor(y1 / S + 1e-6) + 1
        ok = (a0 >= 0) & (b0 >= 0) & (a1 <= self.nx) & (b1 <= self.ny); a0, a1, b0, b1 = [np.clip(q, 0, k) for q, k in ((a0, self.nx), (a1, self.nx), (b0, self.ny), (b1, self.ny))]
        return ok & (sm[a1, b1] - sm[a0, b1] - sm[a1, b0] + sm[a0, b0] == 0)

    def cele(self, r):
        """[(nóżka, waga, [(x, y)...])]: najbliższe ułożone końcówki tych samych sieci."""
        o = []
        for p, n in self.sas.get(r, {}).items():
            k = [q for q in self.P.nets[n] if q[0] != r and q[0] in self.pp]
            if not k:
                continue
            w = self.waga.get(n, 1.0 if len(self.P.nets[n]) <= 8 else 0.35)
            kt = self.kotw.get(r)
            if kt and any((q[0], q[1]) in kt for q in k):
                k = [q for q in k if (q[0], q[1]) in kt]; w = max(w, 2.5)
            if w:
                o.append((p, w, [xy for q in k for xy in self.pp[q[0]].get(q[1], [])]))
        return o

    def koszt(self, r):
        return sum(w * min(math.hypot(a - x, b - y) for x, y in pts for a, b in self.pp[r].get(p, [])) for p, w, pts in self.cele(r))

    def auto(self, r, okno=None, tylko=None):
        ce = self.cele(r); szer = okno or 1e9
        if ce:
            sw = sum(w for _, w, _ in ce); tx = sum(w * sum(q[0] for q in pt) / len(pt) for _, w, pt in ce) / sw; ty = sum(w * sum(q[1] for q in pt) / len(pt) for _, w, pt in ce) / sw
        else:
            tx, ty = self.w / 2, self.h / 2
        best = None
        for R in ([22, 45, 200] if not okno else [okno]):
            i0, i1, j0, j1 = max(0, int((tx - R) / S)), min(self.nx, int((tx + R) / S) + 1), max(0, int((ty - R) / S)), min(self.ny, int((ty + R) / S) + 1)
            I, J = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1), indexing="ij")
            sz = self._sz()
            for dol in self.strona.get(r, (0, 1)):
                for a in (0, 90, 180, 270):
                    bb, pl = self.ksz(r, a, dol); L = self.luz / 2 if min(bb[2] - bb[0], bb[3] - bb[1]) < 4 else self.luz
                    ok = self._wolne(sz[dol], bb[0] - L, bb[1] - L, bb[2] + L, bb[3] + L, I, J)
                    ok &= (I * S + bb[0] > 0.4) & (I * S + bb[2] < self.w - 0.4) & (J * S + bb[1] > 0.4) & (J * S + bb[3] < self.h - 0.4)
                    if not ok.any():
                        continue
                    for q in pl:
                        if q[7]:
                            ok &= self._wolne(sz[1 - dol], q[3] - .35, q[4] - .35, q[5] + .35, q[6] + .35, I, J)
                        if q[9]:
                            z = q[9]
                            ok &= self._wolne(self._sb(z), q[3], q[4], q[5], q[6], I, J)
                    if not ok.any():
                        continue
                    ii, jj = I[ok], J[ok]; c = np.zeros(len(ii))
                    pz = {}
                    for q in pl:
                        pz.setdefault(q[0], []).append(q)
                    for p, w, pts in ce:
                        c += w * np.min([np.hypot(ii * S + q[1] - x, jj * S + q[2] - y) for q in pz[p] for x, y in pts], 0)
                    c += 0.4 * (dol == 1) + 1e-3 * np.hypot(ii * S - tx, jj * S - ty)
                    k = int(np.argmin(c))
                    if best is None or c[k] < best[0]:
                        best = (c[k], ii[k] * S, jj[k] * S, a, dol)
            if best:
                break
        if not best:
            return False
        self.poloz(r, float(best[1]), float(best[2]), best[3], best[4]); return True

    def _sz(self):
        if "sz" not in self.kesz:
            self.kesz["sz"] = [self._suma(m) for m in self.zaj]
        return self.kesz["sz"]

    def _sb(self, z):
        if z not in self.kesz:
            self.kesz[z] = self._sb0(z)
        return self.kesz[z]

    def _sb0(self, z):
        return self._suma(self.bliz[z] + (~self.obsz[z]).astype(np.int16) if z in self.obsz else self.bliz[z])

    def rob(self, stale, kolej=(), przebiegi=4):
        for r, q in stale.items():
            self.poloz(r, *q)
        reszta = [r for r in self.P.comps if r not in self.pos]
        pole = lambda r: (self.geo[r][0][2] - self.geo[r][0][0]) * (self.geo[r][0][3] - self.geo[r][0][1])
        kol = [r for r in kolej if r in reszta]; kol += sorted([r for r in reszta if r not in kol and pole(r) > 25], key=lambda r: -pole(r)); reszta = [r for r in reszta if r not in kol]
        while reszta or kol:                              # najpierw duże, potem te, które mają najwięcej ułożonych sąsiadów
            r = kol.pop(0) if kol else max(reszta, key=lambda r: (r in self.kotw and all(k[0] in self.pp for k in self.kotw[r]), len(self.cele(r)) / max(1, len(self.sas.get(r, {}))), pole(r)))
            if r in reszta:
                reszta.remove(r)
            if not self.auto(r):
                self.bad.append(r)
        print("  po układaniu: bez miejsca %d, długość %.0f mm" % (len(self.bad), self.dlug()), flush=True)
        ruch = [r for r in self.P.comps if r not in stale]
        for k in range(przebiegi):
            zm = 0
            for r in list(self.bad):
                if self.auto(r):
                    self.bad.remove(r)
            for r in sorted([r for r in ruch if r in self.pos], key=lambda r: -self.koszt(r)):
                st, c0 = self.pos[r], self.koszt(r); self.zdejmij(r)
                if not self.auto(r) or self.koszt(r) > c0 + 1e-6:
                    if r in self.pos:
                        self.zdejmij(r)
                    self.poloz(r, *st)
                else:
                    zm += self.pos[r] != st
            print("  przebieg %d: przestawione %d, bez miejsca %d, długość %.0f mm" % (k + 1, zm, len(self.bad), self.dlug()), flush=True)
            if not zm:
                break

    def dlug(self):
        """Suma półobwodów sieci poza szynami."""
        s = 0
        for n, nd in self.P.nets.items():
            if 1 < len(nd) <= 12:
                q = [xy for r, p in nd if r in self.pp for xy in self.pp[r].get(p, [])]
                if q:
                    s += max(a for a, _ in q) - min(a for a, _ in q) + max(b for _, b in q) - min(b for _, b in q)
        return s

    def zapisz(self, warstw, otwory, hf, obrys):
        b = pcbnew.CreateEmptyBoard(); b.SetCopperLayerCount(warstw); codes = {}
        for nm in self.P.nets:
            it = pcbnew.NETINFO_ITEM(b, nm); b.Add(it); codes[nm] = it
        for r, (x, y, a, dol) in self.pos.items():
            lib, n = self.P.comps[r]["fp"].split(":"); base = os.path.join(self.P.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
            f = pcbnew.FootprintLoad(os.path.join(base, lib + ".pretty"), n); f.SetFPID(pcbnew.LIB_ID(lib, n)); f.SetReference(r); f.SetValue(self.P.comps[r]["value"]); b.Add(f)
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            if dol:
                f.Flip(f.GetPosition(), True)
            f.SetOrientationDegrees(a + 180 if dol else a)
            f.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); f.Reference().SetTextThickness(MM(0.12))
            for p in f.Pads():
                nm = self.P.of(r, p.GetNumber())
                if nm:
                    p.SetNet(codes[nm])
                q = self.pp[r].get(p.GetNumber()); c = p.GetPosition()
                if q and min(math.hypot(c.x / 1e6 - u, c.y / 1e6 - v) for u, v in q) > 0.02:
                    print("POZYCJA PADA INNA NIŻ W KICADZIE", r, p.GetNumber(), (c.x / 1e6, c.y / 1e6), q); sys.exit(1)
        for i, (x, y) in enumerate(otwory):
            f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", hf); f.SetReference("H%d" % (i + 1)); f.Reference().SetVisible(False); b.Add(f); f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        x0, y0, x1, y1 = obrys
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); s.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
        pcbnew.SaveBoard(os.path.join(self.P.dir, self.P.prj + ".kicad_pcb"), b)
