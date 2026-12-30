"""Wstępne rozmieszczenie elementów CPU01 i ADA01 (bez ścieżek): dowód, że całość mieści się w 3 TE.
Duże elementy mają pozycje zadane, małe układa program obok wyprowadzeń, do których należą.
Kontroluje: obrys płytki, nakładanie się elementów, odstęp między strefami izolacji >= 2,5 mm,
spójność każdej strefy (czy da się połączyć jej pady, nie zbliżając się do obcej strefy)
oraz odległość kondensatorów od wyprowadzeń, do których należą.
Uruchomienie: python3 place.py (po checks.py). Wynik: <projekt>.kicad_pcb w katalogach projektów."""
import math
import os
import re
import sys

import numpy as np
import pcbnew
from scipy import ndimage

import checks

MM = pcbnew.FromMM
WH, WB, WK, HK = 48.0, 98.0, 72.0, 86.9       # szerokości: głowa, baza ADA, płytka CORE
H_BASE, H_HEAD, Y_HEAD = 90.0, 62.0, 14.0        # głowa leży 14 mm od obu krawędzi bazy
HOLES_BASE = [(4.0, 45.0), (44.0, 45.0), (26.0, 33.5), (20.3, 56.8)]
HOLES_CASE = [(94.5, 45.0), (56.0, 45.0)]       # dodatkowe otwory bazy: tylko do obudowy
HOLES_CORE = [(67.0, 15.0), (67.0, 71.9), (4.0, 3.8), (4.0, 77.0)]   # dwa pierwsze: słupki D9MG, dwa kolejne: tuleje
FE = "uziemienie"                               # FE to ta sama ziemia funkcjonalna co PE szafy: odstęp 1,5 mm
GAP = 2.5
SLOTS = [[(10.4, 80.6), (10.17, 80.554), (9.976, 80.424), (9.846, 80.23), (9.8, 80.0), (9.846, 79.77), (9.976, 79.576), (10.17, 79.446), (10.4, 79.4), (11.9, 79.4), (12.055, 79.42), (12.2, 79.48), (12.324, 79.576), (12.42, 79.7), (12.48, 79.845), (12.5, 80.0), (12.5, 85.0), (12.454, 85.23), (12.324, 85.424), (12.13, 85.554), (11.9, 85.6), (11.67, 85.554), (11.476, 85.424), (11.346, 85.23), (11.3, 85.0), (11.3, 80.6)]]      # szerokość 1,2 mm, końce zaokrąglone
bad = []


GAP_FE = 1.5


def geom(fpname):
    """(courtyard, pady) footprintu w mm, bez obrotu."""
    lib, n = fpname.split(":")
    base = os.path.join(checks.K.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
    t = open(os.path.join(base, lib + ".pretty", n + ".kicad_mod"), encoding="utf-8").read()
    X, Y = [], []
    for m in re.finditer(r'\(fp_(?:line|rect|poly|circle|arc)(.*?)\(layer "?F\.CrtYd', t, re.S):
        for x, y in re.findall(r'\((?:start|end|xy|mid) ([-\d.]+) ([-\d.]+)\)', m[1].split("(fp_")[-1]):
            X.append(float(x))
            Y.append(float(y))
    for m in re.finditer(r'\(fp_circle \(center ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)[^\n]*?F\.CrtYd', t):
        cx, cy, ex, ey = map(float, m.groups())
        rr = math.hypot(ex - cx, ey - cy)
        X += [cx - rr, cx + rr]
        Y += [cy - rr, cy + rr]
    pads = []
    for m in re.finditer(r'\(pad "?([^"\s]*)"? (\w+) \w+ \(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\) \(size ([\d.]+) ([\d.]+)\)', t):
        a = float(m[5] or 0) % 180
        w, h = float(m[6]), float(m[7])
        if a == 90:
            w, h = h, w
        pads.append((m[1], m[2], float(m[3]), float(m[4]), w, h))
    return (min(X), min(Y), max(X), max(Y)), pads


def rot(x, y, a):
    a = math.radians(a)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def rbox(b, a):
    p = [rot(x, y, a) for x in (b[0], b[2]) for y in (b[1], b[3])]
    return min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)


class Place:
    def __init__(self, net, w, h, holes, fixed, anchors, bottom=(), avoid=(), first=()):
        self.w, self.first, self.luz = w, first, False
        self.n, self.h, self.holes, self.bottom, self.avoid = net, h, holes, bottom, avoid
        self.g = {r: geom(c["fp"]) for r, c in net.comps.items()}
        self.pos, self.boxes, self.pads = {}, {}, {}
        for r, (x, y, a, *org) in fixed.items():    # x, y = lewy górny róg courtyardu (albo punkt zerowy, gdy org)
            s = self.g[r][0]
            b = rbox((-s[2], s[1], -s[0], s[3]) if r in bottom else s, a)
            ox, oy = (x, y) if org else (x - b[0], y - b[1])
            why = self.test(r, ox, oy, a)
            if why:
                bad.append("%s %s: %s" % (net.prj, r, why))
            self.put(r, ox, oy, a)
        rest = [r for r in net.comps if r not in self.pos]
        rest.sort(key=lambda r: (self.first.index(r) if r in self.first else 999, r not in anchors, -self.area(r)))
        self.luz = net.prj in ("CORE01", "FRONT01")
        self.auto_ = True
        for r in rest:
            self.auto(r, anchors.get(r))
        self.regions()

    def label(self, zone, step=0.25):
        """Mapa obszarów dostępnych dla strefy: komórki dalej niż GAP od padów obcych stref (warstwa zewnętrzna)."""
        nx, ny = int(self.w / step), int(self.h / step)
        free = np.ones((ny, nx), bool)
        X, Y = (np.arange(nx) + 0.5) * step, (np.arange(ny) + 0.5) * step
        for lst in self.pads.values():
            for num, x, y, w, h, z, kind in lst:
                if z and z != zone and z != FE:
                    i0, i1 = max(int((x - w / 2 - GAP) / step) - 1, 0), int((x + w / 2 + GAP) / step) + 2
                    j0, j1 = max(int((y - h / 2 - GAP) / step) - 1, 0), int((y + h / 2 + GAP) / step) + 2
                    dx = np.maximum(np.abs(X[i0:i1] - x) - w / 2, 0)
                    dy = np.maximum(np.abs(Y[j0:j1] - y) - h / 2, 0)
                    free[j0:j1, i0:i1] &= dx[None, :] ** 2 + dy[:, None] ** 2 >= (GAP - 0.2) ** 2
        lab = ndimage.label(free)[0]
        return lambda x, y: int(lab[min(max(int(y / step), 0), ny - 1), min(max(int(x / step), 0), nx - 1)])

    def regions(self):
        zones = {p[5] for l in self.pads.values() for p in l if p[5]}
        for z in sorted(zones - {FE}):
            f = self.label(z)
            got = {}
            for r, l in self.pads.items():
                for p in l:
                    if p[5] == z:
                        got.setdefault(f(p[1], p[2]), []).append("%s-%s" % (r, p[0]))
            if len(got) > 1:
                small = sorted(got.values(), key=len)[:-1]
                bad.append("%s strefa %s niespójna: %s" % (self.n.prj, z, [s[:6] for s in small]))

    def limits(self, table):
        """table: (kondensator, układ, wyprowadzenie, maks. odległość padów na tej samej sieci)."""
        for c, u, p, lim in table:
            nm = self.n.of(u, p)
            d = min(math.hypot(max(abs(a[1] - b[1]) - (a[3] + b[3]) / 2, 0), max(abs(a[2] - b[2]) - (a[4] + b[4]) / 2, 0))
                    for a in self.pads[c] if self.n.of(c, a[0]) == nm for b in self.pads[u] if b[0] == str(p))
            self.dist = getattr(self, "dist", []) + [(c, u, p, d)]
            if d > lim:
                bad.append("%s %s za daleko od %s-%s: %.1f mm (limit %.1f)" % (self.n.prj, c, u, p, d, lim))

    def area(self, r):
        b = self.g[r][0]
        return (b[2] - b[0]) * (b[3] - b[1])

    def padlist(self, r, ox, oy, a):
        s = -1 if r in self.bottom else 1
        out = []
        for num, kind, x, y, w, h in self.g[r][1]:
            px, py = rot(s * x, y, a)
            if a % 180 == 90:
                w, h = h, w
            nm = self.n.of(r, num) if num else None
            out.append((num, ox + px, oy + py, w, h, self.n.zone(nm) if nm else None, kind))
        return out

    def test(self, r, ox, oy, a):
        s = self.g[r][0]
        if r in self.bottom:
            s = (-s[2], s[1], -s[0], s[3])
        b = rbox(s, a)
        b = (ox + b[0], oy + b[1], ox + b[2], oy + b[3])
        edge = r in ("X301", "X401") or (self.n.prj == "ADA01" and r in ("X601", "X602"))
        if b[0] < 0.3 or b[2] > self.w - 0.3 or (not edge and (b[1] < 0.3 or b[3] > self.h - 0.3)):
            return "poza płytką %s" % (b,)
        for q, c in self.boxes.items():
            if (q in self.bottom) != (r in self.bottom):      # nóżki przewlekane przebijają drugą stronę
                for u, bx, lst in ((q, b, self.pads[q]), (r, c, self.padlist(r, ox, oy, a))):
                    for _, x_, y_, w_, h_, _, k_ in lst:
                        if "thru" in k_ and bx[0] - 0.2 < x_ + w_ / 2 and x_ - w_ / 2 < bx[2] + 0.2 and bx[1] - 0.2 < y_ + h_ / 2 and y_ - h_ / 2 < bx[3] + 0.2:
                            return "nóżka %s pod elementem" % u
            if (q in self.bottom) != (r in self.bottom) or (r[0] == "X" and q[0] == "X"):   # inna strona; zaciski jednego typu stoją obok siebie na styk
                continue
            m = float(os.environ.get("LUZ", 0.32)) if self.luz else -1e-6            # CORE: luz na ścieżki i przelotki między elementami
            if b[0] < c[2] + m and c[0] < b[2] + m and b[1] < c[3] + m and c[1] < b[3] + m:
                return "nachodzi na %s" % q
        for hx, hy in self.holes:
            dx, dy = max(b[0] - hx, 0, hx - b[2]), max(b[1] - hy, 0, hy - b[3])
            if math.hypot(dx, dy) < (3.5 if self.n.prj == "CORE01" else 3.0):
                return "za blisko otworu (%.1f, %.1f)" % (hx, hy)
        for x1, y1, x2, y2, zone in () if r in self.bottom else self.avoid:
            if (zone != "auto" or getattr(self, "auto_", False)) and b[0] < x2 and x1 < b[2] and b[1] < y2 and y1 < b[3]:
                return "obszar zastrzeżony"
        for num, x, y, w, h, z, kind in self.padlist(r, ox, oy, a):
            if not z:
                continue
            for q, lst in self.pads.items():
                for num2, x2, y2, w2, h2, z2, k2 in lst:
                    if z2 and z2 != z:
                        dx, dy = abs(x - x2) - (w + w2) / 2, abs(y - y2) - (h + h2) / 2
                        if math.hypot(max(dx, 0), max(dy, 0)) < (GAP_FE if FE in (z, z2) else 2.4 if "styk stanu" in (z, z2) else GAP):
                            return "strefa %s-%s: %s-%s za blisko %s-%s" % (z, z2, r, num, q, num2)
        return None

    def put(self, r, ox, oy, a):
        s = self.g[r][0]
        if r in self.bottom:
            s = (-s[2], s[1], -s[0], s[3])
        b = rbox(s, a)
        self.pos[r] = (ox, oy, a)
        self.boxes[r] = (ox + b[0], oy + b[1], ox + b[2], oy + b[3])
        self.pads[r] = self.padlist(r, ox, oy, a)

    def where(self, ref, pin):
        return [(x, y) for num, x, y, *_ in self.pads[ref] if num == str(pin)][0]

    def auto(self, r, anchor):
        if anchor:
            tx, ty = self.where(*anchor)
        else:
            pts = []
            for (q, p), nm in self.n.p2n.items():
                if q == r:
                    nodes = [(c, d) for c, d, *_ in self.n.nets[nm] if c != r and c in self.pos]
                    if 0 < len(nodes) <= 6:
                        pts += [self.where(c, d) for c, d in nodes]
            if not pts:
                pts = [(self.w / 2, self.h / 2)]
            tx, ty = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        cand = sorted(((x * 0.25 - tx) ** 2 + (y * 0.25 - ty) ** 2, x * 0.25, y * 0.25)
                      for x in range(int(self.w * 4)) for y in range(int(self.h * 4)))
        zs = {p[5] for p in self.padlist(r, 0, 0, 0) if p[5]}
        main = {}
        main = {FE: None}
        for z in zs - {FE}:                           # główny obszar strefy = ten z największą liczbą padów
            f = self.label(z)
            cnt = {}
            for l in self.pads.values():
                for p in l:
                    if p[5] == z:
                        k = f(p[1], p[2])
                        cnt[k] = cnt.get(k, 0) + 1
            main[z] = (f, max(cnt, key=cnt.get)) if cnt else None
        for d, x, y in cand:
            for a in (0, 90, 180, 270):
                if self.test(r, x, y, a):
                    continue
                if all(not p[5] or not main[p[5]] or main[p[5]][0](p[1], p[2]) == main[p[5]][1] for p in self.padlist(r, x, y, a)):
                    self.put(r, x, y, a)
                    self.far = getattr(self, "far", []) + [(math.sqrt(d), r)]
                    return
        bad.append("%s %s: brak miejsca" % (self.n.prj, r))

    def save(self):
        b = pcbnew.CreateEmptyBoard()
        b.SetCopperLayerCount(2 if self.n.prj == "FRONT01" else 4)
        codes = {}
        for nm in self.n.nets:
            it = pcbnew.NETINFO_ITEM(b, nm)
            b.Add(it)
            codes[nm] = it
        for r, (x, y, a) in self.pos.items():
            lib, n = self.n.comps[r]["fp"].split(":")
            base = os.path.join(self.n.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
            f = pcbnew.FootprintLoad(os.path.join(base, lib + ".pretty"), n)
            f.SetFPID(pcbnew.LIB_ID(lib, n))
            f.SetReference(r)
            f.SetValue(self.n.comps[r]["value"])
            b.Add(f)
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            if r in self.bottom:
                f.Flip(f.GetPosition(), True)
            f.SetOrientationDegrees(a + 180 if r in self.bottom else a)
            if r == "X901":                               # zaciski stoją na styk: obrys bez marginesu tylko u sąsiadów
                for g in [g for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd]:
                    f.Delete(g)
            f.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
            f.Reference().SetTextThickness(MM(0.12))
            for p in f.Pads():
                nm = self.n.of(r, p.GetNumber())
                if nm:
                    p.SetNet(codes[nm])
            # pozycje padów z programu i z KiCada muszą się zgadzać
            mine = {q[0]: q for q in self.pads[r]}
            for p in f.Pads():
                if p.GetNumber() in mine and sum(q[0] == p.GetNumber() for q in self.pads[r]) == 1:
                    q = mine[p.GetNumber()]
                    if abs(pcbnew.ToMM(p.GetPosition().x) - q[1]) > 0.01 or abs(pcbnew.ToMM(p.GetPosition().y) - q[2]) > 0.01:
                        bad.append("%s %s-%s: pozycja pada inna niż w KiCadzie" % (self.n.prj, r, q[0]))
                        break
        for x, y in self.holes:
            f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3" if self.n.prj == "CORE01" else "MountingHole_2.7mm_M2.5")
            f.SetReference("H%d" % (self.holes.index((x, y)) + 1))
            f.Reference().SetVisible(False)
            b.Add(f)
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        # CORE: obrys mniejszy o luz montażowy (71,8 x 86,7 mm), układ współrzędnych bez zmian
        x0, y0, y1 = (0.2, 0.1, self.h - 0.1) if self.n.prj == "CORE01" else (0.4 if self.n.prj == "FRONT01" else 0, 0, self.h)
        x1 = self.w - (0.4 if self.n.prj == "FRONT01" else 0)      # FRONT01: 154,8 mm, wnętrze D9MG przy pokrywie ma 155,7 mm
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1])))
            s.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            b.Add(s)
        for w_ in SLOTS if self.n.prj == "CORE01" else ():      # wycięcia cieplne przy czujniku U801
            for p, q in zip(w_, w_[1:] + w_[:1]):
                s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
                s.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))); s.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
                s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
                b.Add(s)
        pcbnew.SaveBoard(os.path.join(self.n.dir, self.n.prj + ".kicad_pcb"), b)
        use = sum((c[2] - c[0]) * (c[3] - c[1]) for r, c in self.boxes.items())
        print("%s: %.0f x %.0f mm, zajęte %.0f %% powierzchni, najdalej od celu: %s" % (
            self.n.prj, self.w, self.h, 100 * use / (self.w * self.h), ", ".join("%s %.0f mm" % (r, d) for d, r in sorted(self.far, reverse=True)[:5])))


def base():
    # Wyjścia: lewa część (grupa A u góry, B u dołu = obrót o 180 stopni). Wejścia: prawa część, tak samo.
    fx = {"X301": (0.4, 0.0, 180), "X401": (WH - 37.91, H_BASE - 10.8, 0), "J201": (8.2, 41.8, 90),
          "U301": (31.0, 21.6, 90), "U401": (0.4, 52.5, 270),
          "U501": (17.6, 21.6, 270), "U502": (6.7, 21.6, 270), "U503": (19.6, 59.8, 90), "U504": (30.5, 59.8, 90),
          "D302": (40.2, 0.6, 270), "D402": (1.1, 79.6, 90), "D301": (40.6, 10.8, 180), "D401": (0.4, 75.7, 0),
          "X601": (WB - 37.91, 0.0, 180), "X602": (WB - 37.91, H_BASE - 10.8, 0),
          "U601": (80.6, 25.6, 270), "U602": (66.6, 25.6, 270), "U603": (66.6, 55.8, 90), "U604": (80.6, 55.8, 90), "U605": (74.0, 41.0, 0)}
    p0 = Place(checks.A, WB, H_BASE, HOLES_BASE, fx, {})
    fx2 = dict(fx)
    for n, tops, bots in ((500, ("X301", (10.9, 14.0, 17.4)), ("X401", (76.1, 72.8, 69.3))), (600, ("X601", (10.9, 14.0, 17.3)), ("X602", (76.1, 72.8, 68.1)))):
        for ch in range(1, 17):                       # kolumny kanałów w osi zacisków
            xt, ys = tops if ch <= 8 else bots
            x, _ = p0.where(xt, (ch - 1) % 8 + 2)
            fx2["D%d" % (n + ch)] = (x - 0.73, ys[0], 90)
            fx2["D%d" % (n + 16 + ch)] = (x - 0.95, ys[1], 90)
            fx2["R%d" % (n + ch)] = (x - (0.95 if n == 500 else 1.12), ys[2], 90)
            if n == 600:
                fx2["R%d" % (616 + ch)] = (x - 0.73, 22.0 if ch <= 8 else 65.0, 90)
    an = {"C303": ("U301", 19), "C302": ("U301", 19), "C403": ("U401", 19), "C402": ("U401", 19),
          "C301": ("U301", 2), "C401": ("U401", 2), "C501": ("U505", 24), "U505": ("U501", 9), "F301": ("U502", 8), "F401": ("U504", 8),
          "R304": ("U502", 9), "R303": ("U502", 9), "R404": ("U504", 9), "R403": ("U504", 9), "R302": ("D301", 1), "R402": ("D401", 1),
          "R301": ("U301", 14), "R401": ("U401", 14), "C201": ("J201", 5), "R201": ("J201", 12), "R202": ("J201", 11),
          "C601": ("U605", 24), "R633": ("U605", 1), "RN601": ("U601", 12), "RN602": ("U602", 12), "RN603": ("U603", 12), "RN604": ("U604", 12)}
    bad.clear()
    p = Place(checks.A, WB, H_BASE, HOLES_BASE + HOLES_CASE, fx2, an, first=("U505", "C501", "C601"))
    p.limits([("C303", "U301", 19, 4), ("C403", "U401", 19, 4), ("C302", "U301", 19, 7), ("C402", "U401", 19, 7), ("C301", "U301", 2, 3),
              ("C401", "U401", 2, 3), ("C501", "U505", 24, 3), ("C601", "U605", 24, 3), ("D302", "X301", 1, 7), ("D402", "X401", 1, 7)])
    return p


def head():
    holes = [(x, y - Y_HEAD) for x, y in HOLES_BASE]
    yj = 41.8 - Y_HEAD
    fx = {"X501": (0.4, 0.4, 180), "X402": (38.3, 0.4, 180), "J401": (8.2, yj, 90), "X201": (0.4, H_HEAD - 8.6, 0),
          "U501": (0.8, 14.0, 90), "PS501": (13.2, 9.0, 270), "S301": (30.0, H_HEAD - 9.7, 90),
          "U402": (39.5, 13.0, 270), "U301": (28.5, 35.55, 180), "D203": (25.0, 5.0, 180), "D301": (28.2, 5.0, 180), "D302": (31.4, 5.0, 180),
          "D303": (34.6, 5.0, 180), "J301": (24.4, 0.4, 90), "F201": (0.4, 34.8, 0), "D202": (9.8, 34.0, 0), "D201": (9.8, 37.6, 180),
          "C201": (18.4, 53.9, 0), "L201": (10.6, 45.4, 0), "U202": (6.0, 46.2, 180), "D204": (18.4, 46.6, 90)}
    an = {"C301": ("U301", 24), "C302": ("U301", 36), "C303": ("U301", 48), "C304": ("U301", 1), "C305": ("U301", 24), "Y301": ("U301", 5),
          "C308": ("U301", 5), "C309": ("U301", 6), "L301": ("U301", 21), "C306": ("U301", 21), "C307": ("U301", 20), "C310": ("U301", 7),
          "C501": ("PS501", 1), "C506": ("U501", 1), "C502": ("PS501", 7), "R501": ("PS501", 7), "U502": ("PS501", 7), "C503": ("U502", 1), "C504": ("U502", 5),
          "C505": ("U501", 16), "D501": ("X501", 2), "R505": ("X501", 4), "J501": ("X501", 5),
          "U203": ("J401", 5), "C204": ("U203", 1), "C205": ("U203", 5), "C207": ("U202", 5), "C208": ("U202", 5), "C209": ("U202", 1), "R202": ("U202", 3), "R203": ("U202", 3),
          "C202": ("L201", 2), "C203": ("L201", 2), "R201": ("D203", 2), "R301": ("D301", 2), "R302": ("D302", 2), "R303": ("D303", 2), "C407": ("U402", 4)}
    p = Place(checks.C, WH, H_HEAD, holes, fx, an, bottom=("J401",),
              first=("C207", "C209", "R203", "R202", "C202", "C208", "C307", "C304", "C301", "C302", "C303", "Y301", "C308", "C309", "C306", "C505", "C506", "D501",
                     "U502", "C503", "C504", "C502", "R501", "J501", "R505", "C501", "U203", "C205", "C204", "C203"))
    p.limits([("C506", "U501", 1, 4), ("C505", "U501", 16, 4), ("C504", "U502", 5, 5), ("C503", "U502", 1, 5), ("C502", "PS501", 7, 8), ("C501", "PS501", 1, 8),
              ("C204", "U203", 1, 4), ("C205", "U203", 5, 4), ("C307", "U301", 20, 3), ("C306", "U301", 21, 5), ("C301", "U301", 24, 3), ("C302", "U301", 36, 3),
              ("C303", "U301", 48, 3), ("C304", "U301", 1, 3), ("C207", "U202", 5, 3), ("C209", "U202", 1, 4), ("D204", "U202", 6, 12), ("L201", "U202", 6, 6), ("C202", "L201", 2, 6)])
    return p


def core():
    """Płytka CORE obok Raspberry Pi w obudowie D9MG: zaciski w siatce osłon (26,4 + 5,08 i; 5,65 mm od krawędzi)."""
    gx = lambda i: 26.4 + 5.08 * i
    fx = {"X201": (gx(3), 5.65, 180, 1), "X701": (gx(8), 5.65, 180, 1), "X501": (gx(0), HK - 5.65, 0, 1), "X601": (gx(5), HK - 5.65, 0, 1),
          "J301": (4.1, 13.0, 0, 1), "J303": (13.2, 5.0, 0, 1),
          "PS501": (15.0, 51.9, 0), "U501": (24.0, 55.0, 270), "PS601": (41.5, 52.5, 0), "U601": (50.5, 55.0, 270),
          "F201": (41.6, 15.6, 270, 1), "D201": (42.8, 25.4, 90, 1), "D202": (34.4, 24.0, 0, 1), "R207": (32.5, 28.9, 0, 1), "U802": (24.6, 18.6, 0, 1), "C201": (38.0, 42.0, 0, 1),
          "U201": (25.1, 30.0, 180, 1), "C206": (25.0, 34.1, 180, 1), "D203": (26.3, 38.8, 0, 1), "L201": (15.84, 33.6, 180, 1),
          "C212": (29.75, 32.2, 270, 1), "C202": (33.2, 33.0, 270, 1), "C203": (36.5, 33.0, 270, 1), "C204": (39.8, 33.0, 270, 1),
          "C209": (14.0, 25.8, 0, 1), "C210": (14.0, 22.5, 0, 1), "C211": (14.0, 19.2, 0, 1), "R508": (46.5, 81.25, 270, 1),
          "K701": (53.4, 12.4, 180), "U401": (51.0, 27.0, 0), "J802": (FFC[0], FFC[1], 90, 1), "X901": (gx(5), 5.65, 180, 1), "U801": (6.2, 83.6, 0, 1), "C801": (9.4, 83.6, 90, 1)}
    fx.update({"Y401": (48.15, 32.0, 270, 1), "C401": (47.4, 28.3, 90, 1), "C402": (47.95, 35.2, 180, 1), "C403": (50.25, 35.7, 270, 1)})
    fx.update({"R206": (23.4, 25.9, 0, 1), "R205": (20.3, 25.9, 0, 1), "C208": (23.4, 23.8, 0, 1), "R204": (20.3, 23.8, 0, 1), "C207": (20.3, 21.7, 0, 1), "R203": (27.4, 25.4, 90, 1)})
    for n, dx in ((500, 0), (600, 26.5)):          # obie magistrale podobnie; terminatory od spodu
        for k, x, y, a in (("U%d3", 32.1, 71.3, 270), ("C%d2", 22.7, 70.2, 90), ("J%d1", 27.4, 73.5, 180)):
            fx[k % (n // 10)] = (x + dx, y, a, 1)
    fx.update({"D501": (38.5, 73.6, 0, 1), "U502": (37.2, 69.3, 0, 1), "C505": (35.8, 65.5, 90, 1), "C503": (40.3, 69.4, 90, 1), "C504": (38.7, 64.2, 0, 1), "C507": (42.8, 74.35, 0, 1), "R501": (22.7, 66.2, 90, 1), "R505": (33.0, 68.6, 0, 1), "F501": (32.6, 72.4, 0, 1), "R506": (38.4, 66.1, 0, 1), "C508": (35.75, 73.6, 90, 1),
               "D601": (49.95, 73.6, 180, 1), "J601": (53.8, 73.5, 180, 1), "U603": (58.85, 71.3, 270, 1), "U602": (67.6, 66.4, 180, 1), "C602": (49.2, 70.1, 90, 1), "C604": (64.3, 62.9, 90, 1), "C603": (64.4, 66.6, 90, 1), "C605": (62.3, 65.5, 90, 1), "R606": (62.5, 70.7, 90, 1), "C608": (62.5, 73.8, 90, 1), "C607": (66.0, 62.6, 180, 1), "R601": (49.2, 66.0, 90, 1), "R605": (58.7, 68.6, 0, 1), "F601": (58.6, 72.4, 0, 1), "R608": (63.0, 77.2, 180, 1)})
    an = {"C202": ("U201", 2), "C203": ("U201", 2), "C204": ("U201", 2), "C206": ("U201", 1), "D203": ("U201", 8), "L201": ("U201", 8), "C209": ("L201", 2), "C210": ("L201", 2),
          "C211": ("L201", 2), "R204": ("U201", 6), "C208": ("U201", 6), "C207": ("U201", 6), "R203": ("U201", 4), "R205": ("U201", 5), "R206": ("U201", 5), "R201": ("U201", 3), "R202": ("U201", 3),
          "R709": ("J802", 5), "C703": ("J802", 5), "C403": ("U401", 8), "C404": ("U401", 8), "Y401": ("U401", 6), "C401": ("U401", 6), "C402": ("U401", 7), "C205": ("X201", 3), "C802": ("U802", 6), "J801": ("J302", 1), "F801": ("J801", 2), "C803": ("J801", 2), "Q802": ("J801", 2), "D801": ("J801", 2), "R805": ("Q802", 1), "Q801": ("Q802", 1), "R801": ("Q801", 1), "R802": ("J801", 3), "R803": ("J801", 3), "C804": ("J301", 36),
          "R804": ("J802", 11), "F802": ("J802", 10), "F803": ("J802", 1), "R816": ("J802", 7), "R817": ("J802", 8), "R818": ("J802", 16), "R819": ("J802", 17), "R820": ("J802", 18), "R821": ("J802", 19), "R908": ("X901", 2), "R814": ("J802", 4), "R815": ("J802", 3), "R208": ("X201", 1), "D204": ("X201", 1), "U902": ("X901", 2), "R905": ("X901", 1), "R906": ("X901", 2), "D901": ("X901", 2), "R907": ("U902", 4), "C904": ("U902", 4), "U901": ("C201", 2), "C901": ("U901", 8), "R901": ("U901", 4), "R902": ("U901", 4), "C902": ("U901", 4), "R903": ("U901", 5), "R904": ("U901", 5), "C903": ("U901", 5), "TP901": ("J802", 6), "TP902": ("U401", 5), "TP903": ("U401", 3), "TP904": ("U401", 4), "R812": ("J301", 37), "R806": ("U401", 23), "R807": ("U401", 24), "R808": ("U401", 23), "R809": ("U401", 24), "R810": ("J802", 6), "TP801": ("C204", 1), "TP802": ("J303", 1), "TP803": ("C404", 1), "TP804": ("C404", 2), "J302": ("U301", 7),
          "U301": ("J301", 27), "C301": ("U301", 8), "C302": ("J303", 1), "D704": ("D202", 2), "Q702": ("K701", 8), "D703": ("K701", 8), "R706": ("D704", 2), "R707": ("D704", 2), "D705": ("D704", 2), "Q703": ("D704", 2), "R708": ("Q703", 3)}
    an.update({"Q701": ("U601", 16), "R703": ("Q701", 1), "R702": ("Q701", 1), "C702": ("R702", 2), "D702": ("C702", 2), "D701": ("D702", 1), "C701": ("D701", 2), "R701": ("C701", 1), "R704": ("Q701", 3), "R705": ("Q701", 3)})
    lim = [("C202", "U201", 2, 4), ("C206", "U201", 1, 4), ("D203", "U201", 8, 6), ("L201", "U201", 8, 5), ("C403", "U401", 8, 3), ("C209", "L201", 2, 8)]
    first = ["Q402", "Q401", "C802", "Q701", "R703", "R702", "C702", "D702", "D701", "C701", "R701", "R704", "R705", "U901", "C901", "C902", "C903", "R902", "R904", "R901", "R903", "U301", "C301", "J302", "J801", "Q802", "R805", "D801", "Q801", "D704", "R706", "Q703", "C403", "R203", "C208", "R204", "C207", "R206", "R205", "Y401", "C401", "C402"]
    for n in (500, 600):
        s = lambda k, k0: "%s%d" % (k, n + k0)
        an.update({s("C", 1): (s("PS", 1), 1), s("C", 6): (s("U", 1), 1), s("C", 2): (s("PS", 1), 7), s("R", 1): (s("PS", 1), 7), s("U", 2): (s("U", 1), 16), s("C", 3): (s("U", 2), 1),
                   s("C", 4): (s("U", 2), 5), s("C", 5): (s("U", 1), 16), s("C", 8): (s("U", 3), 8), s("R", 6): (s("U", 3), 1),
                   s("R", 8): (s("X", 1), 4), s("C", 7): (s("X", 1), 4)})
        first += [s("C", 5), s("C", 6), s("C", 2), s("U", 2), s("C", 3), s("C", 4), s("R", 8), s("C", 7), s("R", 1), s("C", 1)]
        lim += [(s("C", 5), s("U", 1), 16, 4), (s("C", 6), s("U", 1), 1, 4), (s("C", 4), s("U", 2), 5, 5), (s("C", 3), s("U", 2), 1, 5), (s("C", 2), s("PS", 1), 7, 10), (s("C", 1), s("PS", 1), 1, 10)]
    p = Place(checks.K, WK, HK, HOLES_CORE, fx, an, bottom=("R505", "F501", "R605", "F601", "R608", "C607", "Q802", "R805", "D801", "Q801", "R801", "R802", "R803", "C804"), avoid=[(10.6, 60.6, 14.0, 78.8, "bariera"), (21.9, 60.6, 23.6, 63.0, "bariera"), (35.0, 60.6, 40.6, 63.0, "bariera"), (48.4, 60.6, 50.1, 63.0, "bariera"), (61.5, 58.8, 62.9, 61.0, "bariera"), (62.9, 58.8, 70.0, 61.0, "bariera"), (67.9, 22.1, 71.7, 25.9, "FID3"), (19.4, 7.4, 23.4, 11.4, "auto"), (17.2, 25.0, 19.6, 26.8, "auto"), (0.0, 58.6, 24.7, 86.9, "auto"), (10.4, 10.4, 20.4, 17.5, "+5V"), (7.2, 77.0, 12.8, 81.4, "wycięcie"), (16.2, 12.0, 25.4, 14.9, "ścianka"), (16.2, 72.1, 24.6, 74.9, "ścianka"), (11.2, 79.2, 12.8, 85.8, "wycięcie"), (28.7, 17.0, 29.2, 27.2, "pomiar"), (1.4, 60.8, 9.3, 65.2, "auto"), (7.7, 58.6, 9.3, 81.6, "auto"), (34.9, 27.4, 39.0, 30.6, "+24V"), (26.5, 32.9, 28.6, 35.0, "BOOT")], first=tuple(first))
    p.limits(lim + [("C801", "U801", 3, 4), ("C802", "U802", 6, 4)])
    return p


X0_CORE = 84.2                                          # lewa krawędź CORE01 w układzie płyty 156,2 mm
FX0, FY0, FW, FH = 0.3, 20.5, 155.6, 46.0             # ta sama mechanika co FRONT02 (tulejki 3,5 mm)
HOLES_FRONT = [(2.45, 3.85), (153.15, 3.85), (2.45, 42.25), (153.15, 42.25)]
FFC = (61.0, 40.5)                                     # środek J802 na CORE01
# (dioda, x w układzie płyty, y): kolumna 1 zasilanie i praca, 2 sieć i alarm, 3 magistrala A, 4 magistrala B
DIODY = {201: (33, 12), 202: (33, 19), 203: (33, 26), 213: (33, 33), 210: (48, 12), 211: (48, 19), 212: (48, 26), 204: (98, 12), 205: (98, 19), 206: (98, 26), 207: (113, 12), 208: (113, 19), 209: (113, 26)}


def front():
    """Płytka frontowa na całą szerokość obudowy. Pola między żebrami pokrywy (układ płyty): 5,8-24,4 / 28,6-61,8 / 66,0-90,0 / 94,1-127,3 / 131,5-150,4."""
    fx = {}
    for d, (x, y) in DIODY.items():
        fx["D%d" % d] = (x - FX0, y, 180, 1)
        if d != 201:
            fx["R%d" % (214 if d == 202 else d)] = (x - FX0, y + 2.0, 0, 1)
    for i, (x, y) in enumerate(((137.0, 18.2), (145.0, 18.2), (137.0, 26.2), (145.0, 26.2))):
        fx["D%d" % (231 + i)] = (x - FX0, y, 0, 1)
    fx["D235"] = (15.0 - FX0, 36.0, 0, 1)
    for i in range(3):
        fx["TP20%d" % (i + 1)] = (70.0 + 8.0 * i - FX0, 38.0, 0, 1)
    fx["S201"] = (74.8 - FX0, 20.0, 0, 1)
    fx["U202"] = (133.6 - FX0, 36.5, 0, 1)
    fx["U201"] = (106.0 - FX0, 36.0, 90, 1)
    fx["J201"] = (X0_CORE + FFC[0] - FX0, FFC[1] - FY0, FFC_ROT, 1)
    an = {"C205": ("U201", 14), "C231": ("U202", 10), "R231": ("U202", 9), "C232": ("U202", 4), "R232": ("U202", 5), "R233": ("U202", 7), "C233": ("D233", 5), "R234": ("D235", 1), "Q201": ("D213", 1), "Q202": ("D213", 1), "Q203": ("D212", 1), "Q204": ("D213", 1)}
    p = Place(checks.P, FW, FH, HOLES_FRONT, fx, an, bottom=("J201",), avoid=[(34.5, 9.0, 44.0, 36.0, "opisy"), (49.5, 9.0, 61.0, 28.0, "opisy"), (99.5, 9.0, 110.0, 28.0, "opisy"), (114.5, 9.0, 127.0, 28.0, "opisy"), (5.0, 12.0, 27.0, 40.0, "auto"), (66.0, 4.0, 90.0, 32.0, "auto")],
              first=("C205", "C232", "C231", "R231", "D221", "D222", "D223", "D224", "C201", "C202", "C203", "C204"))
    p.limits([("C205", "U201", 14, 4), ("C232", "U202", 4, 4), ("C231", "U202", 10, 4)])
    return p


FFC_ROT = 90


if __name__ == "__main__":
    k = core()
    k.save()
    f = front()
    f.save()
    dy = [(p[1] - q[1]) for p, q in ((k.where("J802", "MP"), k.where("J802", 10)), (f.where("J201", "MP"), f.where("J201", 10)))]
    dx = [(p[0] - q[0]) for p, q in ((k.where("J802", "MP"), k.where("J802", 10)), (f.where("J201", "MP"), f.where("J201", 10)))]
    if dx[0] * dx[1] <= 0:
        bad.append("taśma: złącza otwarte w przeciwne strony %s" % dx)
    for n in range(1, 21):                        # styk n na CORE01 nad tym samym miejscem co styk 21 - n frontu
        (x, y), (u, v) = k.where("J802", n), f.where("J201", 21 - n)
        if abs(y - v - FY0) > 0.05:
            bad.append("taśma: styk %d y=%.2f, front styk %d y=%.2f" % (n, y, 21 - n, v + FY0))
    if bad:
        print("BŁĘDY (%d):" % len(bad))
        for m in bad:
            print("  -", m)
        sys.exit(1)
    print("ROZMIESZCZENIE BEZ KOLIZJI")
