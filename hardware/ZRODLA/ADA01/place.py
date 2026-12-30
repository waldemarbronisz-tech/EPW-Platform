"""Rozmieszczenie elementów ADA01 rev. H (jedna płytka do D9MG) i FRONT02 rev. C.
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
WB, HB = 156.2, 86.9                              # układ współrzędnych płytki; obrys mniejszy o 0,05 mm z każdej strony
HOLES_ADA = [(5.0, 15.0), (151.2, 15.0), (5.0, 71.9), (151.2, 71.9)]
FX0, FY0, FW, FH = 0.3, 20.5, 155.6, 46.0         # położenie frontu nad płytką główną i jego wymiar
HOLES_FRONT = [(2.45, 3.85), (153.15, 3.85), (2.45, 42.25), (153.15, 42.25)]
POLA = [5.0, 57.8, 110.6]                         # pierwszy zacisk każdej grupy, dalej co 5,08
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
            if (q in self.bottom) != (r in self.bottom):
                continue
            m = 0.3 if r in ("C603", "C703") else LUZY.get(self.kot.get(r, ("",))[0], 0.3) if self.auto_ else -1e-6            # luz na ścieżki i przelotki między elementami
            if b[0] < c[2] + m and c[0] < b[2] + m and b[1] < c[3] + m and c[1] < b[3] + m:
                return "nachodzi na %s" % q
        for hx, hy in self.holes:
            dx, dy = max(b[0] - hx, 0, hx - b[2]), max(b[1] - hy, 0, hy - b[3])
            if math.hypot(dx, dy) < (3.4 if self.n.prj == "ADA01" else 2.7):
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
        b.SetCopperLayerCount(2 if self.n.prj == "FRONT02" else 4)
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
            f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3" if self.n.prj == "ADA01" else "MountingHole_2.7mm_M2.5")
            f.SetReference("H%d" % (self.holes.index((x, y)) + 1))
            f.Reference().SetVisible(False)
            b.Add(f)
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        # obrys mniejszy o luz montażowy
        dx, dy = (0.05, 0.05) if self.n.prj == "ADA01" else (0.4, 0)      # wnętrze D9MG przy pokrywie ma 155,7 mm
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


def ada():
    A = checks.A
    D = checks.DIS
    kan = lambda ch: POLA[(ch - 1) // 8] + 5.08 * ((ch - 1) % 8 + 1)
    fx = {"X901": (POLA[0] + 40.64, 5.65, 180, 1), "X902": (POLA[1] + 40.64, 5.65, 180, 1), "X501": (POLA[2] + 40.64, 5.65, 180, 1),
          "X601": (POLA[0], HB - 5.65, 0, 1), "X701": (POLA[1], HB - 5.65, 0, 1), "X201": (POLA[2], HB - 5.65, 0, 1)}
    for ch in range(1, 17):
        x = kan(ch)
        d, r, s = "D%d" % (900 + ch), "R%d" % (900 + ch), "R%d" % (916 + ch)
        fx[d] = (x, 13.8, pion(A, d, D + "DI%02d" % ch), 1)
        fx[r] = (x, 18.4, pion(A, r, A.of(d, 1)), 1)
        fx[s] = (x, 22.7, pion(A, s, A.of("U%d" % (901 + (ch - 1) // 4), 7 - 2 * ((ch - 1) % 4))), 1)
        d, r = "D%d" % (800 + ch), "R%d" % (800 + ch)
        fx[d] = (x, 73.6, pion(A, d, A.of(d, 1)), 1)
        fx[r] = (x, 70.05, pion(A, r, A.of("U%d" % (801 + (ch - 1) // 4), 1 + 2 * ((ch - 1) % 4))), 1)
    for i in range(4):
        fx["U%d" % (901 + i)] = ((kan(4 * i + 1) + kan(4 * i + 4)) / 2, 28.6, 270, 1)
        fx["U%d" % (801 + i)] = ((11.0, 42.3, 63.8, 95.1)[i], 56.75, 90, 1)
    for g, u in enumerate(("U601", "U701")):
        fx[u] = ((kan(8 * g + 1) + kan(8 * g + 8)) / 2, 58.4, 270, 1)
        sh = "/Wyjścia DO01-DO08 (grupa A)/COM_IN_A" if g == 0 else "/Wyjścia DO09-DO16 (grupa B)/COM_IN_B"
        fx["D%d02" % (6 + g)] = (POLA[g] + 0.8, 64.75, 0 if A.of("D%d02" % (6 + g), 2) == sh else 180, 1)
        fx["Q%d01" % (6 + g)] = (POLA[g] + 7.9, 63.5, 180, 1)            # dren (pole) w lewo, do transila i zacisku COM
        fx["D%d01" % (6 + g)] = (POLA[g] + 7.9, 66.9, 0, 1)
        fx["C%d02" % (6 + g)] = (POLA[g] + 11.9, 64.3, 90, 1)
        fx["R%d02" % (6 + g)] = (POLA[g] + 36.6, 64.3, 0, 1)
        fx["R%d05" % (6 + g)] = (POLA[g] + 40.7, 63.9, 90, 1)
        fx["D%d04" % (6 + g)] = (POLA[g] + 32.7, 63.9, 90, 1)
    fx.update(RECZNE)
    p = Place(A, WB, HB, HOLES_ADA, fx, KOTWICE, avoid=ZAKAZ, first=KOLEJ)
    p.limits(LIMITY)
    return p


def front():
    """Płytka z diodami. Pola między żebrami pokrywy (w układzie płytki głównej): 5,8-24,4 / 28,6-61,8 / 66,0-90,0 / 94,1-127,3 / 131,5-150,4."""
    N = checks.P
    fx = {}
    for i in range(4):
        x0 = (45.2, 110.7)[i // 2] - FX0
        yl = (12.0, 34.0)[i % 2]
        for k in range(8):
            fx["D%d" % (201 + 8 * i + k)] = (x0 + 3.8 * (k - 3.5), yl, 90, 1)
        for h in range(2):
            fx["RN%d" % (201 + 2 * i + h)] = (x0 + 3.8 * (4 * h - 2), yl + (3.6 if i % 2 == 0 else -3.6), RN_ROT[i % 2], 1)
        fx["U%d" % (201 + i)] = (x0 + (-8.0, 8.0)[i % 2], 23.0, 90 if i % 2 == 0 else 270, 1)
    xs = 72.0 - FX0
    for i in range(5):
        fx["D%d" % (233 + i)] = (xs, 11.0 + 5.2 * i, 180, 1)
        if i:
            fx["R%d" % (200 + i)] = (xs - 0.2, 11.0 + 5.2 * i + 1.9, 180, 1)
    fx["J201"] = (FFCX - FX0, 24.0, 0, 1)
    for i, (x, y) in enumerate(((137.0, 18.2), (145.0, 18.2), (137.0, 26.2), (145.0, 26.2))):      # znak EPW: kwadrat 2 x 2
        fx["D%d" % (238 + i)] = (x - FX0, y, 0, 1)
    fx["U205"] = (141.0 - FX0, 36.0, 90, 1)
    fx["D242"], fx["D243"] = (9.0 - FX0, 36.0, 0, 1), (17.0 - FX0, 36.0, 0, 1)
    for i in range(3):
        fx["TP20%d" % (i + 1)] = (87.5 - FX0, 10.0 + 4.6 * i, 0, 1)
    an = {"C20%d" % i: ("U20%d" % i, 16) for i in range(1, 5)}
    p = Place(N, FW, FH, HOLES_FRONT, fx, dict(an, C206=("U205", 20), R208=("U205", 1), Q205=("U205", 19), C207=("D241", 5), R210=("D242", 1), R211=("D243", 2), C208=("Q205", 2)), bottom=("J201",), avoid=ZAKAZ_F, first=tuple(an))
    p.limits([(c, u, n, 4) for c, (u, n) in an.items()])
    return p


FFCX = 78.0
LUZY = {**{"U%d0%d" % (q, i): 1.1 for q in (8, 9) for i in (1, 2, 3, 4)}, "U301": 0.8, "U601": 1.0, "U701": 1.0, "J401": 0.8, "U805": 0.6, "U905": 0.6}      # więcej miejsca na ścieżki przy gęstych układach
RN_ROT = (270, 90)
ZAKAZ_F = [(73.5, 9.0, 82.0, 36.0, "opisy")]
# ścianki między polami zacisków schodzą prawie do płytki
ZAKAZ = [(47.4, 12.0, 55.8, 14.9, "ścianka"), (100.4, 12.0, 109.6, 14.9, "ścianka"), (47.4, 72.0, 55.8, 74.9, "ścianka"), (100.4, 72.0, 108.8, 74.9, "ścianka"),
         (112.7, 12.0, 114.1, 14.9, "auto"), (109.6, 72.2, 112.3, 77.5, "auto"), (104.0, 24.3, 139.0, 27.0, "auto"), (0.0, 26.9, 104.0, 30.4, "auto"), (47.6, 51.8, 57.6, 54.6, "auto"), (100.4, 51.8, 112.3, 60.4, "auto")]      # pasy między strefami
U6_ROT = 90                                        # strona diody (styki 1, 2) na dole, w strefie wyjść
RECZNE = {"D501": (116.25, 13.5, 0, 1), "R501": (111.3, 14.9, 90, 1), "TP501": (110.1, 23.1, 0, 1), "TP502": (107.3, 23.1, 0, 1), "C508": (125.0, 16.7, 0, 1), "C504": (106.75, 16.25, 0, 1), "U502": (107.75, 19.75, 90, 1), "C505": (110.5, 19.8, 90, 1), "C503": (104.75, 21.0, 90, 1), "C502": (131.6, 13.6, 90, 1), "R505": (122.5, 13.4, 0, 1), "J501": (128.4, 13.5, 0, 1), "F501": (121.0, 16.85, 0, 1), "U503": (126.9, 20.9, 0, 1),
          "J401": (FFCX, 40.5, 0, 1), "U905": (49.5, 37.4, 90, 1), "U805": (41.0, 46.0, 90, 1),
          "U501": (117.0, 24.5, 90, 1), "PS501": (133.0, 33.0, 180, 1), "U301": (116.2, 43.2, 0, 1), "Y301": (107.0, 42.4, 180, 1), "C308": (107.3, 39.5, 180 if checks.A.of("C308", 1) == checks.ST + "OSC_IN" else 0, 1), "C309": (107.0, 45.9, 0 if checks.A.of("C309", 1) == checks.ST + "OSC_OUT" else 180, 1),
          "C507": (135.2, 13.2, 0 if checks.A.of("C507", 1) == checks.SW + "M_0V" else 180, 1), "R508": (140.2, 19.2, pion(checks.A, "R508", checks.SW + "EKRAN"), 1), "S301": (146.05, 47.0, 0, 1), "J301": (133.6, 38.0, 0, 1),
          "U402": (146.0, 26.6, 270, 1), "D404": (144.8, 19.8, 90, 1), "R416": (147.4, 19.8, 90, 1),
          "F201": (114.2, 70.0, 0, 1), "D202": (113.0, 63.6, 0, 1), "D201": (124.2, 70.6, 180, 1), "C201": (133.6, 69.6, 0, 1),
          "U202": (124.0, 60.0, 0, 1), "L201": (133.5, 59.5, 0, 1),
          "R604": (50.9, 53.2, 90, 1), "U602": (54.9, 53.2, U6_ROT, 1), "F601": (49.6, 64.3, 90, 1),
          "R704": (103.7, 53.2, 90, 1), "U702": (107.7, 53.2, U6_ROT, 1), "F701": (102.4, 64.3, 90, 1)}
KOTWICE = {"C603": ("U601", 19), "C602": ("U601", 19), "C703": ("U701", 19), "C702": ("U701", 19), "C601": ("U601", 2), "C701": ("U701", 2), "R601": ("U601", 14), "R701": ("U701", 14),
           "D601": ("U601", 19), "D701": ("U701", 19), "R602": ("D601", 1), "R702": ("D701", 1),
           "C801": ("U805", 24), "C901": ("U905", 24), "R833": ("U805", 1), "R933": ("U905", 1)}
KOTWICE.update({"RN%d%02d" % (q, i): ("U%d%02d" % (q, i), 12) for q in (8, 9) for i in range(1, 5)})
KOTWICE.update({"R%d05" % g: ("U%d02" % g, 1) for g in (6, 7)}); KOTWICE.update({"D%d04" % g: ("U%d02" % g, 2) for g in (6, 7)})
KOTWICE.update({"D%d03" % g: ("Q%d01" % g, 4) for g in (6, 7)}); KOTWICE.update({"R%d03" % g: ("Q%d01" % g, 4) for g in (6, 7)})
KOTWICE.update({"C210": ("U301", 16), "R206": ("U301", 16), "R207": ("U301", 16), "C211": ("U301", 9), "R208": ("U301", 9), "R209": ("U301", 9), "R205": ("F201", 1), "D205": ("F201", 1), "F402": ("J401", 10), "C402": ("J401", 10), "R426": ("J401", 17), "R427": ("U301", 4),
                "TP205": ("U501", 6), "TP206": ("U501", 3), "TP207": ("J301", 4), "TP401": ("Q401", 3), "TP501": ("PS501", 7), "TP502": ("PS501", 5)})
KOTWICE.update({"C301": ("U301", 24), "C302": ("U301", 36), "C303": ("U301", 48), "C304": ("U301", 1), "C305": ("U301", 24), "Y301": ("U301", 5), "C308": ("U301", 5), "C309": ("U301", 6),
                "L301": ("U301", 21), "C306": ("U301", 21), "C307": ("U301", 20), "C310": ("U301", 7), "R304": ("U301", 45),
                "C501": ("PS501", 1), "C506": ("U501", 1), "C502": ("PS501", 7), "R501": ("PS501", 7), "U502": ("U501", 16), "C503": ("U502", 1), "C504": ("U502", 5), "C505": ("U501", 16),
                "D501": ("X501", 8), "R506": ("U503", 1), "C508": ("U503", 8), "R508": ("X501", 3), "C507": ("X501", 3), "R502": ("U501", 5), "R503": ("U501", 6), "R504": ("U501", 3),
                "R509": ("U905", 22), "R510": ("U905", 23), "R414": ("X501", 2), "R405": ("U402", 4), "C407": ("U402", 4),
                "U203": ("L201", 2), "C204": ("U203", 1), "C205": ("U203", 5), "C206": ("U203", 5), "C207": ("U202", 5), "C208": ("U202", 5), "C209": ("U202", 1), "R202": ("U202", 3), "R203": ("U202", 3),
                "D204": ("U202", 6), "C202": ("L201", 2), "C203": ("L201", 2), "D203": ("U203", 1), "R201": ("U203", 1), "R204": ("D201", 1),
                "R401": ("J401", 3), "R402": ("J401", 5), "R403": ("J401", 6), "R406": ("J401", 7), "R421": ("J401", 8), "R422": ("J401", 13), "R423": ("J401", 14), "R424": ("J401", 15), "R425": ("U301", 2), "F401": ("J401", 20), "C401": ("J401", 20), "R407": ("U301", 26),
                "R411": ("U301", 22), "C405": ("U301", 22), "D405": ("U301", 22), "D406": ("U301", 22), "C406": ("U301", 22), "R408": ("U301", 22), "R409": ("U301", 22), "Q401": ("U301", 22), "R410": ("U301", 22),
                "TP201": ("C201", 1), "TP202": ("C203", 1), "TP203": ("C205", 1), "TP204": ("C201", 2)})
KOLEJ = ("C508", "R506", "D603", "R603", "D703", "R703", "C603", "C703", "C602", "C702", "D601", "D701", "C601", "C701", "C801", "C901", "C207", "C209", "D204", "R203", "R202", "C202", "C208", "C307", "C304", "C210", "C211", "C301", "C302", "C303", "Y301", "C308", "C309", "C306",
         "C505", "C506", "D501", "U502", "C503", "C504", "C502", "R508", "C507", "R501", "C501", "U203", "C205", "C204", "C206", "C203", "Q401", "D405", "D406", "C405", "R411")
LIMITY = [("C603", "U601", 19, 4), ("C703", "U701", 19, 4), ("C602", "U601", 19, 8), ("C702", "U701", 19, 8), ("C601", "U601", 2, 4), ("C701", "U701", 2, 4), ("C801", "U805", 24, 3), ("C901", "U905", 24, 3),
          ("C508", "U503", 8, 4.2), ("C506", "U501", 1, 4), ("C505", "U501", 16, 4), ("C504", "U502", 5, 5), ("C503", "U502", 1, 5), ("C502", "PS501", 7, 10), ("C501", "PS501", 1, 8),
          ("C204", "U203", 1, 5), ("C205", "U203", 5, 5), ("C307", "U301", 20, 3), ("C306", "U301", 21, 5), ("C301", "U301", 24, 3), ("C302", "U301", 36, 3),
          ("C210", "U301", 16, 5), ("C211", "U301", 9, 8), ("C303", "U301", 48, 3), ("C304", "U301", 1, 3.5), ("C207", "U202", 5, 3), ("C209", "U202", 1, 4), ("D204", "U202", 6, 6), ("L201", "U202", 6, 7), ("C202", "L201", 2, 6)]

if __name__ == "__main__":
    k, f = ada(), front()
    k.save()
    f.save()
    for n in range(1, 21):                        # styk n na ADA01 pod stykiem 21 - n na froncie
        x, u = k.where("J401", n)[0], f.where("J201", 21 - n)[0] + FX0
        if abs(x - u) > 0.05:
            bad.append("taśma: styk %d x=%.2f, front styk %d x=%.2f" % (n, x, 21 - n, u))
    if bad:
        print("BŁĘDY (%d):" % len(bad))
        for m in bad:
            print("  -", m)
        sys.exit(1)
    print("ROZMIESZCZENIE BEZ KOLIZJI")
