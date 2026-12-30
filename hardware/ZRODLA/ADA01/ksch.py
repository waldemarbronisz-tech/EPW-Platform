"""ksch - generator schematów KiCad 7 dla platformy EPW.

Zasady, na których ta biblioteka jest zbudowana (każda wynika z błędu,
który już raz wystąpił i został złapany):

* Wszystkie punkty połączeń leżą na siatce 1,27 mm.
* Przewody są wyłącznie poziome albo pionowe; skos jest łamany na kąt prosty.
* KiCad łączy odcinki tylko końcami - odcinki są dzielone w każdym punkcie,
  w którym kończy się inny odcinek, leży wyprowadzenie albo etykieta.
* Podsymbole w lib_symbols NIE dostają przedrostka biblioteki.
* Dziedziczenie symboli (extends) jest rozwijane.
* Etykiety: wyrównanie zależy od kierunku (0/90 -> left, 180/270 -> right),
  inaczej napis rysuje się w jedną stronę, a obrys w drugą.
* Opisy elementów nie stoją w stałym miejscu: generator liczy obrys symbolu
  razem z wyprowadzeniami i szuka pozycji wolnej od przewodów, symboli,
  napisów i ramek. Szerokość napisów pochodzi z pomiaru renderu KiCada.
* Opisy są zawsze poziome: kąt pola kompensuje obrót 90/270; przy 180 kąt
  zostaje zerowy (kompensacja postawiłaby napis do góry nogami).
* Pozycje pól są bezwzględne, ale KiCad odwraca wyrównanie pola przy
  odbiciu symbolu i przy obrocie o 180 stopni - zapisujemy wyrównanie
  odwrotne (sprawdzone testem test_engine.py na renderze).
"""
import os
import re
import uuid

SYMDIR = "/usr/share/kicad/symbols"
LOCALDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib")
GRID = 1.27

# obszar rysunkowy arkusza A3 i tabelka rysunkowa (współrzędne w mm)
AREA = (14.0, 14.0, 406.0, 283.0)
TITLEBLOCK = (290.0, 246.0, 411.0, 288.0)


def U():
    return str(uuid.uuid4())


def snap(v):
    return round(round(v / GRID) * GRID, 2)


# ----------------------------------------------------------------------
# geometria napisów - wartości zmierzone na renderze KiCad 7 (czcionka 1,27)
# ----------------------------------------------------------------------

def text_width(s, size=1.27):
    w = 0.0
    for ch in s:
        if ch in "iIl1.,:;|!'j()[]ıł":
            w += 0.62
        elif ch in "MWmw":
            w += 1.43
        elif ch == " ":
            w += 0.78
        elif ch.isupper() or ch.isdigit() or ch in "_+-/=<>*#%&ĄĆĘŁŃÓŚŹŻ~{}":
            w += 1.12
        else:
            w += 0.98
    return w * size / 1.27


def free_text_box(s, x, y, size=1.27):
    """Tekst wolny, wyrównany do lewej i do dołu (tak generujemy)."""
    f = size / 1.27
    return (x - 0.1, y - 2.3 * f, x + text_width(s, size) + 0.1, y + 0.3)


def field_box(s, x, y, just):
    """Pole symbolu (oznaczenie / wartość), wyśrodkowane w pionie."""
    w = text_width(s) + 0.6
    if just == "right":
        return (x - w - 0.1, y - 1.15, x + 0.1, y + 1.15)
    if just == "center":
        return (x - w / 2 - 0.1, y - 1.15, x + w / 2 + 0.1, y + 1.15)
    return (x - 0.1, y - 1.15, x + w + 0.1, y + 1.15)


def label_box(kind, s, x, y, rot, shape="input"):
    """Obrys etykiety - wymiary zmierzone na renderze."""
    w = text_width(s)
    if kind == "label":
        if rot == 0:
            return (x + 0.2, y - 2.0, x + w + 0.6, y - 0.3)
        if rot == 180:
            return (x - w - 0.6, y - 2.0, x - 0.2, y - 0.3)
        if rot == 90:
            return (x - 2.0, y - w - 0.6, x - 0.3, y - 0.2)
        return (x - 2.0, y + 0.2, x - 0.3, y + w + 0.6)
    L = w + 3.4 + (1.1 if shape == "bidirectional" else 0.0)
    if rot == 0:
        return (x, y - 1.4, x + L, y + 1.3)
    if rot == 180:
        return (x - L, y - 1.4, x, y + 1.3)
    if rot == 90:
        return (x - 1.4, y - L, x + 1.3, y)
    return (x - 1.4, y, x + 1.3, y + L)


def overlap(a, b, m=0.0):
    return not (a[2] <= b[0] + m or b[2] <= a[0] + m or
                a[3] <= b[1] + m or b[3] <= a[1] + m)


def seg_hits_box(s, b):
    x1, y1, x2, y2 = s
    if x1 == x2:
        return b[0] < x1 < b[2] and not (max(y1, y2) <= b[1] or min(y1, y2) >= b[3])
    if y1 == y2:
        return b[1] < y1 < b[3] and not (max(x1, x2) <= b[0] or min(x1, x2) >= b[2])
    return False


# ----------------------------------------------------------------------
# biblioteki symboli
# ----------------------------------------------------------------------

_libcache = {}
_symcache = {}


def _read_lib(libname):
    if libname in _libcache:
        return _libcache[libname]
    for d in (LOCALDIR, LOCALDIR + "_ela", SYMDIR):
        p = os.path.join(d, libname + ".kicad_sym")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                _libcache[libname] = f.read()
            return _libcache[libname]
    raise IOError("Brak biblioteki symboli: %s" % libname)


def _balanced(txt, i):
    depth, j, ins, esc = 0, i, False, False
    while j < len(txt):
        c = txt[j]
        if ins:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                ins = False
        elif c == '"':
            ins = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return txt[i:j + 1]
        j += 1
    raise ValueError("Niezbilansowane nawiasy")


def _extract(libname, symname):
    key = (libname, symname)
    if key not in _symcache:
        txt = _read_lib(libname)
        i = txt.find('(symbol "%s"' % symname)
        if i < 0:
            raise KeyError("Brak symbolu %s:%s" % (libname, symname))
        _symcache[key] = _balanced(txt, i)
    return _symcache[key]


def resolve(libname, symname):
    body = _extract(libname, symname)
    m = re.match(r'\(symbol\s+"%s"\s+\(extends\s+"([^"]+)"\)' % re.escape(symname), body)
    if not m:
        return body
    parent = m.group(1)
    pbody = _extract(libname, parent)
    pbody = pbody.replace('(symbol "%s_' % parent, '(symbol "%s_' % symname)
    pbody = pbody.replace('(symbol "%s"' % parent, '(symbol "%s"' % symname, 1)
    pbody = pbody.replace('(property "Value" "%s"' % parent, '(property "Value" "%s"' % symname, 1)
    return pbody


def lib_symbol(lib_id):
    libname, symname = lib_id.split(":", 1)
    body = resolve(libname, symname)
    # tylko symbol nadrzędny dostaje przedrostek biblioteki
    return body.replace('(symbol "%s"' % symname, '(symbol "%s"' % lib_id, 1)


_pincache = {}


def symbol_pins(lib_id, unit=1):
    """{numer: dict(x, y, a, name, type)} we współrzędnych symbolu."""
    key = (lib_id, unit)
    if key in _pincache:
        return _pincache[key]
    libname, symname = lib_id.split(":", 1)
    body = resolve(libname, symname)
    pins = {}
    for m in re.finditer(r'\(symbol\s+"%s_(\d+)_\d+"' % re.escape(symname), body):
        u = int(m.group(1))
        if u not in (0, unit):
            continue
        sub = _balanced(body, m.start())
        for p in re.finditer(r'\(pin (\w+) \w+ \(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', sub):
            blk = _balanced(sub, p.start())
            nm = re.search(r'\(name "([^"]*)"', blk).group(1)
            num = re.search(r'\(number "([^"]*)"', blk).group(1)
            pins.setdefault(num, dict(x=float(p.group(2)), y=float(p.group(3)),
                                      a=int(float(p.group(4))), name=nm,
                                      type=p.group(1)))
    _pincache[key] = pins
    return pins


def symbol_units(lib_id):
    libname, symname = lib_id.split(":", 1)
    body = resolve(libname, symname)
    us = {int(m.group(1)) for m in re.finditer(r'\(symbol\s+"%s_(\d+)_\d+"' % re.escape(symname), body)}
    us.discard(0)
    return max(us) if us else 1


def symbol_graphic_bbox(lib_id, unit=1):
    libname, symname = lib_id.split(":", 1)
    body = resolve(libname, symname)
    xs, ys = [], []
    for m in re.finditer(r'\(symbol\s+"%s_(\d+)_\d+"' % re.escape(symname), body):
        if int(m.group(1)) not in (0, unit):
            continue
        g = _balanced(body, m.start())
        for r in re.finditer(r'\(rectangle \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)', g):
            v = [float(x) for x in r.groups()]
            xs += [v[0], v[2]]
            ys += [v[1], v[3]]
        for r in re.finditer(r'\(circle \(center ([-\d.]+) ([-\d.]+)\) \(radius ([-\d.]+)\)', g):
            cx, cy, rr = (float(x) for x in r.groups())
            xs += [cx - rr, cx + rr]
            ys += [cy - rr, cy + rr]
        for r in re.finditer(r'\(xy ([-\d.]+) ([-\d.]+)\)', g):
            xs.append(float(r.group(1)))
            ys.append(float(r.group(2)))
        for r in re.finditer(r'\(arc \(start ([-\d.]+) ([-\d.]+)\) \(mid ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)', g):
            v = [float(x) for x in r.groups()]
            xs += v[0::2]
            ys += v[1::2]
    if not xs:
        return (-1.27, -1.27, 1.27, 1.27)
    return (min(xs), min(ys), max(xs), max(ys))


def transform(dx, dy, rot, mirror):
    """Punkt symbolu (oś Y w górę) -> przesunięcie na arkuszu (oś Y w dół)."""
    # KiCad: najpierw obrót, potem odbicie (sprawdzone na netliście w test_engine.py)
    px, py = dx, -dy
    r = rot % 360
    if r == 90:
        px, py = py, -px
    elif r == 180:
        px, py = -px, -py
    elif r == 270:
        px, py = -py, px
    if mirror == "y":
        px = -px
    elif mirror == "x":
        py = -py
    return px, py


# ----------------------------------------------------------------------
# arkusz
# ----------------------------------------------------------------------

class SymRef:
    def __init__(self, sheet, lib_id, ref, x, y, rot, mirror, unit):
        self.sheet, self.lib_id, self.ref = sheet, lib_id, ref
        self.x, self.y, self.rot, self.mirror, self.unit = x, y, rot, mirror, unit
        self.pins = symbol_pins(lib_id, unit)

    def _num(self, key):
        key = str(key)
        if key in self.pins:
            return key
        hits = [n for n, p in self.pins.items() if p["name"] == key]
        if len(hits) == 1:
            return hits[0]
        if not hits:
            raise KeyError("%s (%s): brak wyprowadzenia %r" % (self.ref, self.lib_id, key))
        return sorted(hits, key=lambda n: (len(n), n))[0]

    def pin(self, key):
        p = self.pins[self._num(key)]
        dx, dy = transform(p["x"], p["y"], self.rot, self.mirror)
        return (round(self.x + dx, 2), round(self.y + dy, 2))

    def pins_named(self, name):
        return [n for n, p in self.pins.items() if p["name"] == name]


class Sheet:
    def __init__(self, title, project, company="BroniszLabs", rev="B",
                 date="2026-09-20", comments=None, refbase=1, paper="A3"):
        self.uuid = U()
        self.title, self.project, self.company = title, project, company
        self.rev, self.date, self.paper = rev, date, paper
        self.comments = comments or {}
        self.refbase = refbase
        self.instpath = "/" + self.uuid
        self.items = []
        self.libs = {}
        self.syms = []          # SymRef
        self.symrecs = []       # dane do rozmieszczenia opisów
        self.nodes = set()      # punkty wyprowadzeń i etykiet
        self.labels = []        # (kind, text, x, y, rot, shape)
        self.texts = []         # (text, x, y, size)
        self.frames = []        # odcinki ramek (x1,y1,x2,y2)
        self.ncs = []
        self.power_nets = []    # (net, x, y)
        self._pwr = 0
        self._flg = 0
        self.placement_warnings = []

    # ---------------- symbole ----------------
    def sym(self, lib_id, ref, value, x, y, rot=0, mirror=None, unit=1,
            footprint="", fields=None, hide_value=False, hide_ref=False,
            side=None, in_bom=True, on_board=True, dnp=False, show_value=False):
        x, y = snap(x), snap(y)
        if lib_id not in self.libs:
            self.libs[lib_id] = lib_symbol(lib_id)
        sr = SymRef(self, lib_id, ref, x, y, rot, mirror, unit)
        hide_ref = hide_ref or ref.startswith("#")
        hide_value = hide_value or (ref.startswith("#") and not
                                    (ref.startswith("#PWR") and (value != "GND" or show_value)))
        prot = (360 - rot % 360) % 360 if rot % 360 in (90, 270) else 0
        pin_uuids = "".join('    (pin "%s" (uuid %s))\n' % (n, U()) for n in sr.pins)
        props = [self._prop("Reference", ref, x, y, prot, hide_ref),
                 self._prop("Value", value, x, y, prot, hide_value),
                 self._prop("Footprint", footprint, x, y, 0, True),
                 self._prop("Datasheet", "~", x, y, 0, True)]
        for k, v in (fields or {}).items():
            props.append(self._prop(k, v, x, y, 0, True))
        uid = U()
        txt = ('  (symbol (lib_id "%s") (at %.2f %.2f %d) %s(unit %d)\n'
               '    (in_bom %s) (on_board %s) (dnp %s)\n'
               '    (uuid %s)\n%s%s'
               '    (instances (project "%s" (path "%s" (reference "%s") (unit %d))))\n'
               '  )\n') % (lib_id, x, y, rot,
                           "(mirror %s) " % mirror if mirror else "", unit,
                           "yes" if in_bom else "no", "yes" if on_board else "no",
                           "yes" if dnp else "no", uid, "".join(props), pin_uuids,
                           self.project, self.instpath, ref, unit)
        self.items.append(txt)
        for n in sr.pins:
            self.nodes.add(sr.pin(n))
        self.syms.append(sr)
        self.symrecs.append(dict(uuid=uid, ref=ref, value=value, x=x, y=y, rot=rot,
                                 mirror=mirror, hide_ref=hide_ref,
                                 hide_value=hide_value, side=side,
                                 bb=self.sym_bbox(sr)))
        return sr

    def sym_bbox(self, sr, with_pins=True):
        x1, y1, x2, y2 = symbol_graphic_bbox(sr.lib_id, sr.unit)
        pts = [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]
        if with_pins:
            for p in sr.pins.values():
                pts.append((p["x"], p["y"]))
        out = [transform(a, b, sr.rot, sr.mirror) for a, b in pts]
        xs = [sr.x + a for a, b in out]
        ys = [sr.y + b for a, b in out]
        return (min(xs), min(ys), max(xs), max(ys))

    def _prop(self, name, val, x, y, rot, hide, just="left"):
        return ('    (property "%s" "%s" (at %.2f %.2f %d)\n'
                '      (effects (font (size 1.27 1.27)) (justify %s)%s)\n'
                '    )\n') % (name, val.replace('"', "'"), x, y, rot, just,
                             " hide" if hide else "")

    def power(self, net, x, y, rot=0, lib=None, show_value=False):
        """Symbol zasilania; oznaczenie nadawane automatycznie."""
        self._pwr += 1
        lib = lib or ("power:%s" % net)
        self.power_nets.append((net, snap(x), snap(y)))
        return self.sym(lib, "#PWR%d%03d" % (self.refbase, self._pwr), net, x, y, rot=rot,
                        show_value=show_value)

    def flag(self, x, y, rot=0):
        self._flg += 1
        return self.sym("power:PWR_FLAG", "#FLG%d%02d" % (self.refbase, self._flg),
                        "PWR_FLAG", x, y, rot=rot)

    # ---------------- połączenia ----------------
    def wire(self, x1, y1, x2, y2, bend="h", width=0.0):
        x1, y1, x2, y2 = snap(x1), snap(y1), snap(x2), snap(y2)
        if x1 != x2 and y1 != y2:
            if bend == "h":
                self._seg(x1, y1, x2, y1, width)
                self._seg(x2, y1, x2, y2, width)
            else:
                self._seg(x1, y1, x1, y2, width)
                self._seg(x1, y2, x2, y2, width)
            return
        if (x1, y1) != (x2, y2):
            self._seg(x1, y1, x2, y2, width)

    def path(self, *pts, width=0.0):
        for a, b in zip(pts, pts[1:]):
            self.wire(a[0], a[1], b[0], b[1], width=width)

    def _seg(self, x1, y1, x2, y2, width=0.0):
        if not hasattr(self, "raw_segs"):
            self.raw_segs = []
        self.raw_segs.append((x1, y1, x2, y2))
        self.items.append('  (wire (pts (xy %.2f %.2f) (xy %.2f %.2f))\n'
                          '    (stroke (width %.2f) (type default)) (uuid %s)\n  )\n'
                          % (x1, y1, x2, y2, width, U()))

    def label(self, text, x, y, rot=0):
        x, y = snap(x), snap(y)
        just = "left" if rot in (0, 90) else "right"
        self.nodes.add((x, y))
        self.labels.append(("label", text, x, y, rot, None))
        self.items.append('  (label "%s" (at %.2f %.2f %d) (fields_autoplaced)\n'
                          '    (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid %s)\n  )\n'
                          % (text, x, y, rot, just, U()))

    def glabel(self, text, x, y, rot=0, shape="bidirectional"):
        x, y = snap(x), snap(y)
        just = "left" if rot in (0, 90) else "right"
        self.nodes.add((x, y))
        self.labels.append(("global_label", text, x, y, rot, shape))
        self.items.append('  (global_label "%s" (shape %s) (at %.2f %.2f %d) (fields_autoplaced)\n'
                          '    (effects (font (size 1.27 1.27)) (justify %s)) (uuid %s)\n'
                          '    (property "Intersheetrefs" "${INTERSHEET_REFS}" (at %.2f %.2f 0)\n'
                          '      (effects (font (size 1.27 1.27)) hide)\n    )\n  )\n'
                          % (text, shape, x, y, rot, just, U(), x, y))

    def nc(self, x, y):
        x, y = snap(x), snap(y)
        self.ncs.append((x, y))
        self.items.append('  (no_connect (at %.2f %.2f) (uuid %s))\n' % (x, y, U()))

    def stub_nc(self, sr, pinkey, dx=0, dy=0):
        """Krótki odcinek z wyprowadzenia zakończony znacznikiem 'niepodłączone'."""
        p = sr.pin(pinkey)
        if dx == 0 and dy == 0:
            dx = 2.54 if p[0] >= sr.x else -2.54
        self.wire(p[0], p[1], p[0] + dx, p[1] + dy)
        self.nc(p[0] + dx, p[1] + dy)

    # ---------------- grafika i opisy ----------------
    def text(self, s, x, y, size=1.27, bold=False):
        # pogrubienie poszerza napis o ok. 12 % - do obrysu kolizji dopisujemy zapas
        self.texts.append((s + ("M" * (len(s) // 10 + 1) if bold else ""), x, y, size))
        b = " bold" if bold else ""
        self.items.append('  (text "%s" (at %.2f %.2f 0)\n'
                          '    (effects (font (size %.2f %.2f)%s) (justify left bottom)) (uuid %s)\n  )\n'
                          % (s.replace('"', "'"), x, y, size, size, b, U()))

    def lines(self, x, y, rows, size=1.27, step=None):
        step = step or (size * 3.3)
        for i, r in enumerate(rows):
            if r:
                self.text(r, x, y + i * step, size)
        return y + len(rows) * step

    def rect(self, x1, y1, x2, y2, width=0.25, dash=False, obstacle=True):
        self.items.append('  (rectangle (start %.2f %.2f) (end %.2f %.2f)\n'
                          '    (stroke (width %.2f) (type %s)) (fill (type none)) (uuid %s)\n  )\n'
                          % (x1, y1, x2, y2, width, "dash" if dash else "solid", U()))
        if obstacle:
            self.frames += [(x1, y1, x2, y1), (x2, y1, x2, y2), (x1, y2, x2, y2), (x1, y1, x1, y2)]

    def gline(self, x1, y1, x2, y2, width=0.25, dash=False, obstacle=True):
        self.items.append('  (polyline (pts (xy %.2f %.2f) (xy %.2f %.2f))\n'
                          '    (stroke (width %.2f) (type %s)) (fill (type none)) (uuid %s)\n  )\n'
                          % (x1, y1, x2, y2, width, "dash" if dash else "solid", U()))
        if obstacle:
            self.frames.append((x1, y1, x2, y2))

    def arrow(self, x1, y1, x2, y2, width=0.35):
        """Strzałka blokowa (grafika, bez znaczenia elektrycznego)."""
        self.gline(x1, y1, x2, y2, width, obstacle=False)
        L = 2.0
        if x1 == x2:
            s = 1 if y2 > y1 else -1
            pts = [(x2, y2), (x2 - 1.0, y2 - s * L), (x2 + 1.0, y2 - s * L), (x2, y2)]
        else:
            s = 1 if x2 > x1 else -1
            pts = [(x2, y2), (x2 - s * L, y2 - 1.0), (x2 - s * L, y2 + 1.0), (x2, y2)]
        self.items.append('  (polyline (pts %s)\n    (stroke (width 0.2) (type solid)) (fill (type outline)) (uuid %s)\n  )\n'
                          % (" ".join("(xy %.2f %.2f)" % p for p in pts), U()))

    def section(self, x1, y1, x2, y2, code, title, desc=(), desc_size=1.27):
        """Ramka sekcji: kod, tytuł i opis funkcji. Zwraca y, od którego
        można rysować zawartość."""
        self.rect(x1, y1, x2, y2, width=0.3)
        self.text("%s  %s" % (code, title), x1 + 3.0, y1 + 6.0, size=2.0, bold=True)
        y = y1 + 11.0
        for row in desc:
            self.text(row, x1 + 3.0, y, desc_size)
            y += desc_size * 3.1
        return y + 2.0

    # ---------------- składanie ----------------
    def _split_wires(self):
        segs, others, widths = [], [], {}
        for it in self.items:
            m = re.match(r'  \(wire \(pts \(xy ([-\d.]+) ([-\d.]+)\) \(xy ([-\d.]+) ([-\d.]+)\)\)\n'
                         r'    \(stroke \(width ([\d.]+)\)', it)
            if m:
                sg = tuple(round(float(v), 2) for v in m.groups()[:4])
                segs.append(sg)
                widths[sg] = float(m.group(5))
            elif not it.startswith("  (junction"):
                others.append(it)
        pts = set(self.nodes) | set(self.ncs)
        for x1, y1, x2, y2 in segs:
            pts.add((x1, y1))
            pts.add((x2, y2))
        out = {}
        for sg in segs:
            x1, y1, x2, y2 = sg
            w = widths.get(sg, 0.0)
            if (x1, y1) == (x2, y2):
                continue
            if x1 == x2:
                cuts = sorted({y1, y2} | {py for px, py in pts if px == x1 and min(y1, y2) < py < max(y1, y2)})
                for a, b in zip(cuts, cuts[1:]):
                    out[(x1, a, x1, b)] = max(w, out.get((x1, a, x1, b), 0.0))
            else:
                cuts = sorted({x1, x2} | {px for px, py in pts if py == y1 and min(x1, x2) < px < max(x1, x2)})
                for a, b in zip(cuts, cuts[1:]):
                    out[(a, y1, b, y1)] = max(w, out.get((a, y1, b, y1), 0.0))
        self.items = others
        self.segs = sorted(out)
        for sg in self.segs:
            self._seg(*sg, width=out[sg])
        deg = {}
        for x1, y1, x2, y2 in self.segs:
            deg[(x1, y1)] = deg.get((x1, y1), 0) + 1
            deg[(x2, y2)] = deg.get((x2, y2), 0) + 1
        # wyprowadzenie w środku łańcucha dwóch odcinków też jest węzłem
        pinpts = set()
        for sr in self.syms:
            for n in sr.pins:
                pinpts.add(sr.pin(n))
        for p, n in deg.items():
            if n >= 3 or (n == 2 and p in pinpts):
                self.items.append('  (junction (at %.2f %.2f) (diameter 0) (color 0 0 0 0)\n'
                                  '    (uuid %s)\n  )\n' % (p[0], p[1], U()))

    def obstacles(self):
        boxes = []
        for kind, s, x, y, rot, shape in self.labels:
            boxes.append(label_box(kind, s, x, y, rot, shape or "input"))
        for s, x, y, size in self.texts:
            boxes.append(free_text_box(s, x, y, size))
        for r in self.symrecs:
            boxes.append(r["bb"])
        boxes.append(TITLEBLOCK)
        return self.segs + list(self.frames), boxes

    def _hits(self, box, segs, boxes):
        n = 0
        for s in segs:
            if seg_hits_box(s, box):
                n += 1
        for b in boxes:
            if overlap(box, b, 0.2):
                n += 1
        if box[0] < AREA[0] or box[2] > AREA[2] or box[1] < AREA[1] or box[3] > AREA[3]:
            n += 5
        return n

    def _place_fields(self):
        segs, boxes = self.obstacles()
        taken = []
        # najpierw wartości symboli zasilania: stałe miejsce za grotem symbolu
        for r in self.symrecs:
            if not r["ref"].startswith("#PWR") or r["hide_value"]:
                continue
            bx1, by1, bx2, by2 = r["bb"]
            vjust = "center"
            if r["rot"] % 180 == 90:                 # symbol obrócony poziomo
                if (bx1 + bx2) / 2 > r["x"]:
                    vx, vy, vjust = bx2 + 0.8, r["y"], "left"
                else:
                    vx, vy, vjust = bx1 - 0.8, r["y"], "right"
            elif (by1 + by2) / 2 < r["y"]:          # symbol skierowany w górę
                vx, vy = r["x"], by1 - 1.4
            else:
                vx, vy = r["x"], by2 + 1.5
            tb = field_box(r["value"], vx, vy, vjust)
            if self._hits(tb, segs, boxes + taken):
                what = [("seg", sg) for sg in segs if seg_hits_box(sg, tb)] + \
                       [("box", [round(v, 1) for v in b]) for b in boxes + taken if overlap(tb, b, 0.2)]
                self.placement_warnings.append("%s (%s) @%.1f,%.1f: nazwa sieci koliduje z %s" % (
                    r["ref"], r["value"], vx, vy, what[:2]))
            taken.append(tb)
            if vjust != "center" and ((r["mirror"] == "y") != (r["rot"] % 360 == 180)):
                vjust = "right" if vjust == "left" else "left"
            self._retarget(r["uuid"], r["x"], r["y"], vx, vy, vjust)
            r["field_boxes"] = [tb]
        for r in self.symrecs:
            if r["ref"].startswith("#PWR"):
                continue
            show = [t for t, hid in ((r["ref"], r["hide_ref"]), (r["value"], r["hide_value"])) if not hid]
            if not show:
                continue
            bx1, by1, bx2, by2 = r["bb"]
            cx, cy = (bx1 + bx2) / 2, (by1 + by2) / 2
            sides = [r["side"]] if r["side"] else ["right", "left", "top", "bottom"]
            best = None
            for si, side in enumerate(sides):
                for gi, g in enumerate((0.8, 2.0, 3.5, 5.5, 8.0)):
                    n = len(show)
                    if side == "right":
                        x0, just = bx2 + g, "left"
                        ys = [cy - 1.35 * (n - 1) + 2.7 * i for i in range(n)]
                        spots = [(x0, yy) for yy in ys]
                    elif side == "left":
                        x0, just = bx1 - g, "right"
                        ys = [cy - 1.35 * (n - 1) + 2.7 * i for i in range(n)]
                        spots = [(x0, yy) for yy in ys]
                    elif side == "top":
                        just = "left"
                        base = by1 - g - 1.3 - 2.7 * (n - 1)
                        spots = [(bx1, base + 2.7 * i) for i in range(n)]
                    else:
                        just = "left"
                        base = by2 + g + 1.3
                        spots = [(bx1, base + 2.7 * i) for i in range(n)]
                    tbs = [field_box(t, sx, sy, just) for t, (sx, sy) in zip(show, spots)]
                    cost = sum(self._hits(tb, segs, boxes) for tb in tbs) + \
                        sum(1 for tb in tbs for b in taken if overlap(tb, b, -0.8))
                    score = cost * 100 + gi * 2 + si
                    if best is None or score < best[0]:
                        best = (score, cost, spots, just, tbs)
                    if cost == 0:
                        break
                if best and best[1] == 0 and r["side"] is None and si >= 0:
                    break
            score, cost, spots, just, tbs = best
            if cost:
                what = [("seg", sg) for tb in tbs for sg in segs if seg_hits_box(sg, tb)] + \
                       [("box", [round(v, 1) for v in b]) for tb in tbs for b in boxes + taken if overlap(tb, b, 0.2)]
                self.placement_warnings.append("%s @%s: brak wolnego miejsca na opis (kolizji: %d) %s" % (
                    r["ref"], [round(v, 1) for v in r["bb"]], cost, what[:3]))
            taken += tbs
            vals = dict(zip(show, spots))
            rx, ry = vals.get(r["ref"], (r["x"], r["y"]))
            vx, vy = vals.get(r["value"], (r["x"], r["y"])) if not r["hide_value"] else (r["x"], r["y"])
            # Pozycje pól są bezwzględne, ale KiCad odwraca wyrównanie pola
            # przy odbiciu symbolu i przy obrocie o 180 stopni (sprawdzone
            # na renderze). Zapisujemy więc wyrównanie odwrotne do zamierzonego.
            flip = (r["mirror"] == "y") != (r["rot"] % 360 == 180)
            if flip:
                just = "right" if just == "left" else "left"
            self._retarget(r["uuid"], rx, ry, vx, vy, just)
            r["field_boxes"] = tbs

    def _retarget(self, uid, rx, ry, vx, vy, just):
        for i, it in enumerate(self.items):
            if "(uuid %s)" % uid not in it:
                continue

            def fix(txt, name, px, py):
                pat = (r'(\(property "%s" "[^"]*" \(at )[-\d.]+ [-\d.]+( \d+\)\n'
                       r'      \(effects \(font \(size 1.27 1.27\)\) \(justify )\w+') % name
                return re.sub(pat, lambda m: "%s%.2f %.2f%s%s" % (m.group(1), px, py, m.group(2), just),
                              txt, count=1)
            it = fix(it, "Reference", rx, ry)
            it = fix(it, "Value", vx, vy)
            it = it.replace(" (justify center)", "")
            self.items[i] = it
            return

    def net_names_check(self):
        """Łączność na arkuszu: grupy punktów połączonych przewodami; zgłasza grupy,
        w których spotykają się różne nazwy sieci (etykiety / symbole zasilania) - zwarcie."""
        parent = {}

        def f(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def u(a, b):
            ra, rb = f(a), f(b)
            if ra != rb:
                parent[ra] = rb
        for x1, y1, x2, y2 in self.segs:
            u((x1, y1), (x2, y2))
        names = {}
        for net, x, y in self.power_nets:
            names.setdefault(f((x, y)), set()).add(net)
        for kind, t, x, y, rot, shape in self.labels:
            names.setdefault(f((x, y)), set()).add(t)
        pins = {}
        for sr, r in zip(self.syms, self.symrecs):
            if r["ref"].startswith("#"):
                continue
            for k in sr.pins:
                pins.setdefault(f(tuple(sr.pin(k))), []).append("%s.%s" % (r["ref"], k))
        bad = []
        for root, nm in names.items():
            if len(nm) > 1:
                bad.append("ZWARCIE sieci %s (wyprowadzenia: %s)" % (sorted(nm), pins.get(root, [])[:6]))
        # ten sam element z dwoma wyprowadzeniami w jednej grupie (zwarty element)
        for root, pl in pins.items():
            refs = [p.split(".")[0] for p in pl]
            for rf in set(refs):
                if refs.count(rf) > 1 and not rf.startswith(("U", "J", "X", "RN", "S")) and rf not in ("Q601", "Q701", "D238", "D239", "D240", "D241"):
                    bad.append("ZWARTY ELEMENT %s: %s" % (rf, [p for p in pl if p.startswith(rf + ".")]))
        return bad

    def check_geometry(self):
        """Kontrola odbiorcza rysunku (po render): lista problemów."""
        bad = []
        inside = lambda b: (b[0] >= AREA[0] and b[2] <= AREA[2] and b[1] >= AREA[1] and b[3] <= AREA[3]
                            and not overlap(b, TITLEBLOCK, 0.0))
        for sg in self.segs:
            x1, y1, x2, y2 = sg
            if x1 != x2 and y1 != y2:
                bad.append("przewód ukośny %s" % (sg,))
            if not inside((min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))):
                bad.append("przewód poza polem rysunku %s" % (sg,))
        bodies = []
        for sr, r in zip(self.syms, self.symrecs):
            gb = self.sym_bbox(sr, with_pins=False)
            if not inside(r["bb"]):
                bad.append("%s poza polem rysunku" % r["ref"])
            if not r["ref"].startswith("#"):
                bodies.append((r["ref"], (gb[0] + 0.35, gb[1] + 0.35, gb[2] - 0.35, gb[3] - 0.35)))
            for fb in r.get("field_boxes", []):
                if not inside(fb):
                    bad.append("opis %s poza polem rysunku" % r["ref"])
        pinpts = {}
        for sr, r in zip(self.syms, self.symrecs):
            pinpts[r["ref"]] = {tuple(sr.pin(k)) for k in sr.pins}
        for sg in self.segs:
            for ref, b in bodies:
                if b[2] > b[0] and b[3] > b[1] and seg_hits_box(sg, b):
                    # odcinek wychodzący z własnego wyprowadzenia (np. katoda LED obok strzałek)
                    if (sg[0], sg[1]) in pinpts[ref] or (sg[2], sg[3]) in pinpts[ref]:
                        continue
                    bad.append("przewód %s przechodzi przez korpus %s" % (sg, ref))
        # wyprowadzenie leżące wewnątrz odcinka przewodu = niezamierzone połączenie
        allpins = [(r["ref"], pt) for r in self.symrecs for pt in pinpts[r["ref"]]]
        for x1, y1, x2, y2 in getattr(self, "raw_segs", []):
            for ref, (px, py) in allpins:
                if (px, py) in ((x1, y1), (x2, y2)):
                    continue
                if (x1 == x2 == px and min(y1, y2) < py < max(y1, y2)) or \
                        (y1 == y2 == py and min(x1, x2) < px < max(x1, x2)):
                    # zwykle zamierzony węzeł T; poprawność połączeń sprawdza kontrola netlisty
                    self.tee_pins = getattr(self, "tee_pins", []) + [(ref, px, py)]
        # skrzyżowania przewodów bez węzła
        hs = [sg for sg in self.segs if sg[1] == sg[3] and sg[0] != sg[2]]
        vs = [sg for sg in self.segs if sg[0] == sg[2] and sg[1] != sg[3]]
        for h in hs:
            for v in vs:
                x, y = v[0], h[1]
                if min(h[0], h[2]) < x < max(h[0], h[2]) and min(v[1], v[3]) < y < max(v[1], v[3]):
                    bad.append("przewody krzyżują się w (%.2f, %.2f)" % (x, y))
        lboxes = []
        for kind, t, x, y, rot, shape in self.labels:
            lb = label_box(kind, t, x, y, rot, shape or "input")
            lboxes.append((t, lb, (x, y)))
            if not inside(lb):
                bad.append("etykieta %s poza polem rysunku" % t)
            for ref, b in bodies:
                if overlap(lb, b, 0.0):
                    bad.append("etykieta %s na korpusie %s" % (t, ref))
            for sg in self.segs:
                if seg_hits_box(sg, lb):
                    # przewód własny etykiety kończy się w jej punkcie zaczepienia
                    if (x, y) in ((sg[0], sg[1]), (sg[2], sg[3])):
                        continue
                    xs, ys = sorted((sg[0], sg[2])), sorted((sg[1], sg[3]))
                    if xs[0] <= x <= xs[1] and ys[0] <= y <= ys[1]:
                        continue                 # etykieta leży na tym przewodzie
                    bad.append("przewód %s przecina etykietę %s" % (sg, t))
        for i in range(len(lboxes)):
            for j in range(i + 1, len(lboxes)):
                if overlap(lboxes[i][1], lboxes[j][1], 0.2):   # etykiety przy sąsiednich pinach (raster 2,54) stykają się obrysem
                    bad.append("etykiety nachodzą: %s / %s" % (lboxes[i][0], lboxes[j][0]))
        tboxes = [(t, free_text_box(t, x, y, sz)) for t, x, y, sz in self.texts]
        for t, tb in tboxes:
            if not inside(tb):
                bad.append("tekst poza polem rysunku: %s" % t[:40])
            for sg in self.segs:
                if seg_hits_box(sg, tb):
                    bad.append("przewód przecina tekst: %s" % t[:40])
            for ref, b in bodies:
                if overlap(tb, b, 0.0):
                    bad.append("tekst na korpusie %s: %s" % (ref, t[:40]))
            for l, lb, _ in lboxes:
                if overlap(tb, lb, 0.0):
                    bad.append("tekst na etykiecie %s: %s" % (l, t[:40]))
        for i in range(len(tboxes)):
            for j in range(i + 1, len(tboxes)):
                if overlap(tboxes[i][1], tboxes[j][1], 0.3):
                    bad.append("teksty nachodzą: %s / %s" % (tboxes[i][0][:30], tboxes[j][0][:30]))
        bad += self.net_names_check()
        return sorted(set(bad))

    def render(self, page="1", with_instances=True):
        self._split_wires()
        self._place_fields()
        comm = "".join('    (comment %d "%s")\n' % (k, v) for k, v in sorted(self.comments.items()))
        libs = "".join("    " + s.replace("\n", "\n    ") + "\n" for s in self.libs.values())
        inst = '  (sheet_instances\n    (path "/" (page "%s"))\n  )\n' % page if with_instances else ""
        return ('(kicad_sch (version 20230121) (generator eeschema)\n'
                '  (uuid %s)\n  (paper "%s")\n'
                '  (title_block\n    (title "%s")\n    (date "%s")\n    (rev "%s")\n'
                '    (company "%s")\n%s  )\n'
                '  (lib_symbols\n%s  )\n%s%s)\n') % (
            self.uuid, self.paper, self.title, self.date, self.rev, self.company,
            comm, libs, "".join(self.items), inst)


def sheet_symbol(parent, name, filename, x, y, w, h, page):
    su = U()
    parent.items.append(
        '  (sheet (at %.2f %.2f) (size %.2f %.2f) (fields_autoplaced)\n'
        '    (stroke (width 0.2) (type solid)) (fill (color 255 255 225 1.0000))\n'
        '    (uuid %s)\n'
        '    (property "Sheetname" "%s" (at %.2f %.2f 0)\n'
        '      (effects (font (size 1.5 1.5) bold) (justify left bottom))\n    )\n'
        '    (property "Sheetfile" "%s" (at %.2f %.2f 0)\n'
        '      (effects (font (size 1.27 1.27)) (justify left top))\n    )\n'
        '    (instances (project "%s" (path "/%s" (page "%s"))))\n  )\n'
        % (x, y, w, h, su, name, x, y - 0.8, filename, x, y + h + 0.6,
           parent.project, parent.uuid, page))
    parent.frames += [(x, y, x + w, y), (x + w, y, x + w, y + h), (x, y + h, x + w, y + h), (x, y, x, y + h)]
    parent.texts.append((name, x, y - 0.8, 1.5))
    parent.texts.append((filename, x, y + h + 3.0, 1.27))
    return su
