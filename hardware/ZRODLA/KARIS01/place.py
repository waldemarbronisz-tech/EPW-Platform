"""Rozmieszczenie elementów KARIS01 rev. B (jedna płytka do D6MG) i FRONT03 rev. A.
Duże elementy i kolumny kanałów mają pozycje zadane, resztę układa program obok wyprowadzeń, do których należą.
Kontroluje: obrys, nakładanie, ścianki obudowy, otwory, odstęp między strefami izolacji >= 2,5 mm, spójność stref, odległość kondensatorów
oraz to, czy styki obu złączy taśmy leżą nad sobą. Uruchomienie: python3 place.py (po checks.py)."""
import math
import os
import re
import sys

import numpy as np
import pcbnew
from scipy import ndimage

import checks

MM = pcbnew.FromMM
WB, HB = 102.8, 86.9                              # układ współrzędnych płytki; obrys mniejszy o 0,05 mm z każdej strony
HOLES_ADA = [(5.0, 15.0), (97.8, 15.0), (5.0, 71.9), (97.8, 71.9)]
FX0, FY0, FW, FH = 0.7, 20.5, 101.4, 46.0         # położenie frontu nad płytką główną i jego wymiar
HOLES_FRONT = [(2.05, 3.85), (99.35, 3.85), (2.05, 42.25), (99.35, 42.25)]
POLA = [4.68, 57.48]                              # pierwszy zacisk każdej grupy, dalej co 5,08
FE = "ekran"
GAP = 2.5
GAP_FE = 1.5
bad = []


def geom(fpname):
    """(courtyard, pady) footprintu w mm, bez obrotu."""
    lib, n = fpname.split(":")
    base = os.path.join(checks.A.dir, "lib") if lib == "EPW" else "/usr/share/kicad/footprints"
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
        self.w, self.first, self.kot, self.auto_ = w, first, anchors, False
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
        if b[0] < 0.3 or b[2] > self.w - 0.3 or b[1] < 0.3 or b[3] > self.h - 0.3:
            return "poza płytką %s" % (b,)
        for q, c in self.boxes.items():
            if (q in self.bottom) != (r in self.bottom):      # nóżki przewlekane przebijają drugą stronę
                for u, bx, lst in ((q, b, self.pads[q]), (r, c, self.padlist(r, ox, oy, a))):
                    for _, x_, y_, w_, h_, _, k_ in lst:
                        if "thru" in k_ and bx[0] - 0.2 < x_ + w_ / 2 and x_ - w_ / 2 < bx[2] + 0.2 and bx[1] - 0.2 < y_ + h_ / 2 and y_ - h_ / 2 < bx[3] + 0.2:
                            return "nóżka %s pod elementem" % u
            if (q in self.bottom) != (r in self.bottom):
                continue
            m = LUZY.get(self.kot.get(r, ("",))[0], 0.3) if self.auto_ else -1e-6            # luz na ścieżki i przelotki między elementami
            if b[0] < c[2] + m and c[0] < b[2] + m and b[1] < c[3] + m and c[1] < b[3] + m:
                return "nachodzi na %s" % q
        for hx, hy in self.holes:
            dx, dy = max(b[0] - hx, 0, hx - b[2]), max(b[1] - hy, 0, hy - b[3])
            if math.hypot(dx, dy) < (3.4 if self.n.prj == "KARIS01" else 2.7):
                return "za blisko otworu (%.1f, %.1f)" % (hx, hy)
        for x1, y1, x2, y2, zone in () if r in self.bottom else self.avoid:
            if (zone != "auto" or self.auto_) and b[0] < x2 and x1 < b[2] and b[1] < y2 and y1 < b[3]:
                return "obszar zastrzeżony"
        for num, x, y, w, h, z, kind in self.padlist(r, ox, oy, a):
            if not z:
                continue
            for q, lst in self.pads.items():
                for num2, x2, y2, w2, h2, z2, k2 in lst:
                    if z2 and z2 != z:
                        dx, dy = abs(x - x2) - (w + w2) / 2, abs(y - y2) - (h + h2) / 2
                        if math.hypot(max(dx, 0), max(dy, 0)) < (GAP_FE if FE in (z, z2) else GAP):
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
        gx, gy = np.meshgrid(np.arange(int(self.w * 4)) * 0.25, np.arange(int(self.h * 4)) * 0.25, indexing="ij")
        dd = ((gx - tx) ** 2 + (gy - ty) ** 2).ravel()
        cand = ((dd[q], float(gx.flat[q]), float(gy.flat[q])) for q in np.argsort(dd, kind="stable"))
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
        b.SetCopperLayerCount(2 if self.n.prj == "FRONT03" else 4)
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
            f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3" if self.n.prj == "KARIS01" else "MountingHole_2.7mm_M2.5")
            f.SetReference("H%d" % (self.holes.index((x, y)) + 1))
            f.Reference().SetVisible(False)
            b.Add(f)
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        # obrys mniejszy o luz montażowy
        dx, dy = (0.05, 0.05) if self.n.prj == "KARIS01" else (0, 0)
        x0, y0, x1, y1 = dx, dy, self.w - dx, self.h - dy
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1])))
            s.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            b.Add(s)
        pcbnew.SaveBoard(os.path.join(self.n.dir, self.n.prj + ".kicad_pcb"), b)
        use = sum((c[2] - c[0]) * (c[3] - c[1]) for r, c in self.boxes.items())
        print("%s: %.0f x %.0f mm, zajęte %.0f %% powierzchni, najdalej od celu: %s" % (
            self.n.prj, self.w, self.h, 100 * use / (self.w * self.h), ", ".join("%s %.0f mm" % (r, d) for d, r in sorted(self.far, reverse=True)[:5])))


def pion(N, ref, gora):
    """Obrót elementu dwukońcówkowego (90 albo 270), przy którym koniec na sieci `gora` leży u góry."""
    return 270 if N.of(ref, 1) == gora else 90       # styk 1 leży z lewej; obrót 270 (w prawo) przenosi go na górę


def karis():
    A = checks.A
    fx = {"X701": (POLA[0] + 40.64, 5.65, 180, 1), "X801": (POLA[1] + 40.64, 5.65, 180, 1), "X601": (POLA[0], HB - 5.65, 0, 1), "X501": (POLA[1], HB - 5.65, 0, 1)}
    for ch in range(1, 9):
        n = 1000 + 100 * ch
        L = [2.14, 17.38, 32.62, 54.94, 70.18, 85.42, 2.14, 17.38][ch - 1]        # lewy brzeg kolumny kanału (3 zaciski = 15,24 mm)
        Y = (lambda y: y) if ch < 7 else (lambda y: HB - y)
        N_ = A.of("F%d" % (n + 1), 1) if A.of("F%d" % (n + 1), 1) != "AI%d" % ch else A.of("F%d" % (n + 1), 2)
        ku = lambda r, net: (pion(A, r, net) + (0 if ch < 7 else 180)) % 360     # koniec na sieci `net` od strony zacisków
        dr = A.of("Q%d" % (n + 1), 2)
        fb, db = {1: (8.3, 12.7), 7: (8.3, 12.7), 6: (6.9, 2.3)}.get(ch, (7.62, 12.2))
        fx["F%d" % (n + 1)] = (L + fb, Y(15.4), ku("F%d" % (n + 1), "AI%d" % ch), 1)
        fx["D%d" % (n + 1)] = (L + db, Y(15.95), (ku("D%d" % (n + 1), N_) + 180) % 360, 1)
        if ch not in (1, 6, 7):
            fx["F%d" % (600 + ch)] = (L + 2.54, Y(15.4), ku("F%d" % (600 + ch), checks.ZC + "S%d_24V" % ch), 1)
        fx["R%d" % (n + 1)] = (L + 1.7, Y(22.3), ku("R%d" % (n + 1), N_), 1)
        fx["R%d" % (n + 2)] = (L + 4.45, Y(22.3), ku("R%d" % (n + 2), dr), 1)
        fx["Q%d" % (n + 1)] = (L + 10.45, Y(23.4), 180, 1)
        fx["R%d" % (n + 3)] = (L + 12.2, Y(28.6), 0 if A.of("R%d" % (n + 3), 2) == A.of("Q%d" % (n + 1), 3) else 180, 1)
        fx["Q%d" % (n + 2)] = (L + 7.6, Y(29.2), 0, 1)
        KOTWICE.update({"R%d" % (n + 4): ("Q%d" % (n + 2), 1), "R%d" % (n + 5): ("R%d" % (n + 1), 1), "R%d" % (n + 6): ("R%d" % (n + 5), 2), "C%d" % (n + 1): ("R%d" % (n + 6), 1)})
    KOTWICE.update({"F601": ("R1101", 1), "F606": ("R1603", 1), "F607": ("R1701", 1)})
    fx.update(RECZNE)
    p = Place(A, WB, HB, HOLES_ADA, fx, KOTWICE, avoid=ZAKAZ, first=KOLEJ, bottom=("R505", "F501", "R501", "C504", "C508", "C503"))
    p.limits(LIMITY)
    return p


def front():
    """Płytka z diodami. Wolne pola pod pokrywą (układ płytki głównej, z rysunku +-0,5): 5-36 / 41,5-48 / 66-97; kołki i żebra pomiędzy."""
    N = checks.P
    fx = {}
    for i in range(8):                            # AI1-AI4 u góry, AI5-AI8 na dole
        fx["D%d" % (201 + i)] = (9.0 + 7.7 * (i % 4) - FX0, (11.5, 35.5)[i // 4], (0, 180)[i // 4], 1)
    for i in range(2):
        fx["U%d" % (201 + i)] = ((13.0, 28.2)[i] - FX0, 23.5, 90, 1)
    xs = 45.2 - FX0
    for i in range(5):
        fx["D%d" % (233 + i)] = (xs, 9.5 + 5.2 * i, 180, 1)
        if i:
            fx["R%d" % (200 + i)] = (xs - 0.2, 9.5 + 5.2 * i + 1.9, 180, 1)
    fx["J201"] = (FFCX - FX0, 24.0, 0, 1)
    for i, (x, y) in enumerate(((78.0, 18.2), (86.0, 18.2), (78.0, 26.2), (86.0, 26.2))):
        fx["D%d" % (209 + i)] = (x - FX0, y, 0, 1)
    fx["U203"] = (82.0 - FX0, 36.0, 90, 1)
    fx["D221"] = (69.5 - FX0, 36.0, 0, 1)
    for i in range(3):
        fx["TP20%d" % (i + 1)] = (94.5 - FX0, 12.0 + 4.6 * i, 0, 1)
    an = {"C20%d" % i: ("U20%d" % i, 20) for i in range(1, 4)}
    p = Place(N, FW, FH, HOLES_FRONT, fx, dict(an, R211=("U201", 1), R212=("U202", 1), R213=("U203", 1), Q205=("U202", 19), C207=("D208", 5), R210=("D221", 1), C208=("Q205", 2)), bottom=("J201",), avoid=ZAKAZ_F, first=tuple(an) + ("R211", "R212", "R213"))
    p.limits([(c, u, n, 4) for c, (u, n) in an.items()])
    return p


FFCX = 51.4
LUZY = {"U301": 0.8, "J401": 0.8, "U901": 0.6, "U902": 0.6, "U903": 0.6}      # więcej miejsca na ścieżki przy gęstych układach
ZAKAZ_F = [(46.8, 0.0, 59.5, 46.0, "opisy")]
# ścianki między polami zacisków schodzą prawie do płytki
ZAKAZ = [(47.1, 12.0, 55.5, 14.9, "ścianka"), (47.1, 72.0, 55.5, 74.9, "ścianka"), (47.1, 72.0, 55.5, 86.9, "auto"), (47.1, 0.0, 55.5, 14.9, "auto"), (55.5, 59.9, 102.8, 62.6, "auto"), (53.2, 59.9, 55.8, 86.9, "auto"), (43.0, 64.7, 53.2, 68.0, "auto")]      # ostatni: pas między strefami
_C = checks
RECZNE = {"J401": (FFCX, 40.5, 0, 1), "U901": (21.0, 38.5, 0, 1), "U902": (21.0, 47.5, 0, 1), "U903": (31.8, 45.5, 0, 1),
          "U501": (64.0, 62.4, 270, 1), "PS501": (79.9, 53.9, 0, 1), "U301": (78.0, 41.5, 0, 1), "Y301": (68.8, 40.7, 180, 1), "C308": (69.1, 37.8, 180 if _C.A.of("C308", 1) == _C.ST + "OSC_IN" else 0, 1), "C309": (68.8, 44.2, 0 if _C.A.of("C309", 1) == _C.ST + "OSC_OUT" else 180, 1),
          "C507": (82.1, 73.7, 0 if _C.A.of("C507", 1) == _C.SW + "M_0V" else 180, 1), "R508": (87.1, 67.7, pion(_C.A, "R508", _C.SW + "M_0V"), 1), "S301": (96.6, 45.545, 0, 1), "J301": (88.5, 36.5, 0, 1),
          "F201": (36.5, 69.8, (pion(_C.A, "F201", "V_IN") + 180) % 360, 1), "D206": (41.7, 70.6, (pion(_C.A, "D206", "V_IN") + 180) % 360, 1), "D207": (45.3, 70.6, (pion(_C.A, "D207", "V_IN") + 180) % 360, 1), "D208": (49.6, 68.35, 270, 1), "C212": (9.5, 50.6, 0, 1), "D501": (60.0, 73.4, 90, 1), "J501": (72.2, 70.9, 0, 1), "U503": (66.0, 72.6, 0, 1), "R505": (64.5, 72.4, 0, 1), "F501": (62.0, 67.9, 0, 1), "U502": (72.1, 66.7, 0, 1), "R501": (77.2, 73.6, 0, 1), "C503": (72.7, 68.65, 0, 1), "C504": (72.3, 66.3, 0, 1), "R506": (60.0, 70.4, 0, 1), "C508": (69.1, 69.2, 0, 1), "C505": (71.6, 63.8, 0, 1), "TP502": (57.2, 67.4, 0, 1),
          "D202": (37.3, 63.2, 180 if _C.A.of("D202", 2) != "GND" else 0, 1), "D201": (37.3, 59.4, 180, 1), "C201": (46.6, 60.95, 0, 1), "U202": (41.0, 52.9, 0, 1), "L201": (50.5, 53.0, 0, 1), "D204": (40.6, 49.25, 0 if _C.A.of("D204", 1) == "GND" else 180, 1), "C207": (45.0, 54.55, pion(_C.A, "C207", "+24V"), 1)}
KOTWICE = {"C210": ("U301", 16), "R206": ("U301", 16), "R207": ("U301", 16), "C211": ("U301", 9), "R208": ("U301", 9), "R209": ("U301", 9), "C213": ("U301", 12), "R210": ("U301", 12), "R211": ("U301", 12), "R205": ("F201", 1), "D205": ("F201", 1), "F402": ("J401", 10), "C402": ("J401", 10),
           "C212": ("D208", 1), "C901": ("U901", 8), "C902": ("U902", 8), "C903": ("U903", 16), "R901": ("U901", 2), "R902": ("U902", 2), "R903": ("U903", 13), "Q901": ("U903", 13), "RN901": ("U903", 1), "RN902": ("U903", 5), "RN903": ("RN901", 6), "RN904": ("RN902", 6),
           "TP205": ("U501", 6), "TP206": ("U501", 3), "TP207": ("J301", 4), "TP401": ("Q401", 3), "TP501": ("PS501", 7), "TP502": ("PS501", 5)}
KOTWICE.update({"C301": ("U301", 24), "C302": ("U301", 36), "C303": ("U301", 48), "C304": ("U301", 1), "C305": ("U301", 24), "L301": ("U301", 21), "C306": ("U301", 21), "C307": ("U301", 20), "C310": ("U301", 7), "R304": ("U301", 45),
                "C501": ("PS501", 1), "C506": ("U501", 1), "C502": ("PS501", 7), "R501": ("PS501", 7), "U502": ("U501", 16), "C503": ("U502", 1), "C504": ("U502", 5), "C505": ("U501", 16),
                "D501": ("X501", 2), "R506": ("U503", 1), "C508": ("U503", 8), "R502": ("U501", 5), "R503": ("U501", 6), "R504": ("U501", 3), "R509": ("U901", 10), "R510": ("U901", 9), "R414": ("U301", 26),
                "U203": ("L201", 2), "C204": ("U203", 1), "C205": ("U203", 5), "C206": ("U203", 5), "C207": ("U202", 5), "C208": ("U202", 5), "C209": ("U202", 1), "R202": ("U202", 3), "R203": ("U202", 3),
                "D204": ("U202", 6), "C202": ("L201", 2), "C203": ("L201", 2), "D203": ("U203", 1), "R201": ("U203", 1), "R204": ("D201", 1),
                "R401": ("J401", 3), "R402": ("J401", 5), "R406": ("J401", 7), "R421": ("J401", 8), "R422": ("J401", 13), "R423": ("J401", 14), "R424": ("J401", 15), "R425": ("U301", 2), "F401": ("J401", 20), "C401": ("J401", 20),
                "R411": ("U301", 22), "C405": ("U301", 22), "D405": ("U301", 22), "D406": ("U301", 22), "C406": ("U301", 22), "R408": ("U301", 22), "R409": ("U301", 22), "Q401": ("U301", 22), "R410": ("U301", 22),
                "TP201": ("C201", 1), "TP202": ("C203", 1), "TP203": ("C205", 1), "TP204": ("C201", 2)})
KOLEJ = ("C508", "R506") + tuple("%s%d" % (a, 1000 + 100 * c + k) for c in range(1, 9) for a, k in (("R", 4), ("R", 5), ("R", 6), ("C", 1))) + ("F601", "F606", "F607", "C901", "C902", "C903", "RN901", "RN902", "RN903", "RN904", "C207", "C209", "D204", "R203", "R202", "C202", "C208", "C301", "C307", "C306", "L301", "C304", "C210", "C211", "C213", "C301", "C302", "C303", "C306",
         "C505", "C506", "D501", "U502", "C503", "C504", "C502", "R501", "C501", "U203", "C204", "C205", "C206", "C203", "Q401", "D405", "D406", "C405", "R411")
LIMITY = [("C901", "U901", 8, 3), ("C902", "U902", 8, 3), ("C903", "U903", 16, 3),
          ("C508", "U503", 8, 4), ("C506", "U501", 1, 4), ("C505", "U501", 16, 4), ("C504", "U502", 5, 5), ("C503", "U502", 1, 5), ("C502", "PS501", 7, 10), ("C501", "PS501", 1, 8),
          ("C204", "U203", 1, 5), ("C205", "U203", 5, 5), ("C307", "U301", 20, 3), ("C306", "U301", 21, 5.5), ("C301", "U301", 24, 3), ("C302", "U301", 36, 3),
          ("C210", "U301", 16, 5), ("C211", "U301", 9, 8), ("C213", "U301", 12, 6), ("C303", "U301", 48, 3), ("C304", "U301", 1, 3.5), ("C207", "U202", 5, 3), ("C209", "U202", 1, 4), ("D204", "U202", 6, 6), ("L201", "U202", 6, 7), ("C202", "L201", 2, 6)]

if __name__ == "__main__":
    k, f = karis(), front()
    k.save()
    f.save()
    for n in range(1, 21):                        # styk n na KARIS01 pod stykiem 21 - n na froncie
        x, u = k.where("J401", n)[0], f.where("J201", 21 - n)[0] + FX0
        if abs(x - u) > 0.05:
            bad.append("taśma: styk %d x=%.2f, front styk %d x=%.2f" % (n, x, 21 - n, u))
    if bad:
        print("BŁĘDY (%d):" % len(bad))
        for m in bad:
            print("  -", m)
        sys.exit(1)
    print("ROZMIESZCZENIE BEZ KOLIZJI")
