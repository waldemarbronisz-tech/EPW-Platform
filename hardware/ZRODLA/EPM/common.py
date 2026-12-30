"""Wspólne funkcje generatora płytek EPW: EPM01 (pomiar i wyłączanie) i FRONT05 (procesor, Ethernet, diody)."""
import json
import os
import re
import shutil

from ksch import Sheet, sheet_symbol
from parts import PARTS, SYM  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = "/home/claude/work/revq"
DATE = "2026-12-30"
LOCAL = ("GND_ISO", "+3V3_RS", "COM_A", "COM_B", "GND_A", "GND_B")


class Board:
    def __init__(self, proj, rev, title, sheets):
        self.proj, self.rev, self.title, self.sheets = proj, rev, title, sheets
        self.out = os.path.join(WORK, proj)

    def comments(self, page, name):
        return {1: "EPW Platform / %s - %s" % (self.proj, self.title),
                2: "Arkusz %d/%d - %s" % (page, len(self.sheets) + 1, name),
                3: "Rewizja %s (%s) - projekt do przeglądu przed wykonaniem PCB" % (self.rev, DATE),
                4: "Opis sekcji na arkuszu; połączenia z innymi arkuszami w tabeli"}

    def sheet(self, name, page):
        return Sheet("%s - %s" % (self.proj, name), self.proj, rev=self.rev, date=DATE,
                     comments=self.comments(page, name), refbase=page)

    def build(self, root_fn, builders):
        if os.path.isdir(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        uuids = []
        root = root_fn(uuids)
        built = []
        for (fn, name, page), b in zip(self.sheets, builders):
            sh, box = b(page)
            built.append((fn, name, page, sh, box))
        where = {}
        for fn, name, page, sh, box in built:
            for kind, t, lx, ly, rot, shape in sh.labels:
                if kind == "global_label":
                    where.setdefault(t, {})[page] = shape
        for fn, name, page, sh, box in built:
            conn_table(sh, box, page, where)
        for i, (fn, name, page, sh, box) in enumerate(built):
            old = '(path "/%s"' % sh.uuid
            new = '(path "/%s/%s"' % (root.uuid, uuids[i])
            sh.items = [it.replace(old, new) for it in sh.items]
            sh.instpath = "/%s/%s" % (root.uuid, uuids[i])
            with open(os.path.join(self.out, fn + ".kicad_sch"), "w", encoding="utf-8") as f:
                f.write(sh.render(page=str(page), with_instances=False))
        with open(os.path.join(self.out, self.proj + ".kicad_sch"), "w", encoding="utf-8") as f:
            f.write(root.render(page="1"))
        with open(os.path.join(self.out, self.proj + ".kicad_pro"), "w") as f:
            f.write(json.dumps({
                "board": {"design_settings": {}}, "boards": [],
                "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
                "meta": {"filename": self.proj + ".kicad_pro", "version": 1},
                "net_settings": {"classes": [
                    {"name": "Default", "clearance": 0.2, "track_width": 0.2},
                    ], "net_colors": None},
                "schematic": {"drawing": {"default_line_thickness": 6.0, "default_text_size": 50.0,
                                          "intersheets_ref_show": False},
                              "meta": {"version": 1}, "subpart_first_id": 65, "subpart_id_separator": 0},
                "sheets": [], "text_variables": {}}, indent=2))
        for tab, kind, uri in (("sym-lib-table", "sym_lib_table", "EPW.kicad_sym"), ("fp-lib-table", "fp_lib_table", "EPW.pretty")):
            open(os.path.join(self.out, tab), "w").write(
                '(%s\n  (lib (name "EPW")(type "KiCad")(uri "${KIPRJMOD}/lib/%s")(options "")(descr "Biblioteka EPW"))\n)\n' % (kind, uri))
        shutil.copytree(os.path.join(HERE, "lib"), os.path.join(self.out, "lib"))
        warn = []
        for fn, name, page, sh, box in built + [("root", "", 1, root, None)]:
            warn += ["%s: %s" % (fn, w) for w in sh.placement_warnings]
            warn += ["%s: RYSUNEK %s" % (fn, w) for w in sh.check_geometry()]
        print("Wygenerowano %d arkuszy w %s" % (len(built) + 1, self.out))
        warn = [w for w in warn if "['Y301.2', 'Y301.4']" not in w and "['Y401.2', 'Y401.4']" not in w]   # obie masy kwarcu
        for w in warn:
            print("  UWAGA rozmieszczenie:", w)
        return warn


def part(s, key, ref, x, y, value=None, **kw):
    d = PARTS[key]
    fields = {"Producent": d["mfr"], "Typ": d["mpn"], "Opis": d["desc"]}
    return s.sym(SYM[key], ref, value or d["value"], x, y, footprint=d["footprint"],
                 fields=fields, **kw)


def pwr(s, net, x, y, rot=0, show=False):
    return s.power(net, x, y, rot=rot, lib="EPW:%s" % net if net in LOCAL else None, show_value=show)


# zacisk X501 w górnym rzędzie: styk 1 z prawej; styki 1 i 2 wolne
TB9_ORDER = ("", "", "EKRAN", "0V", "B", "A", "0V", "B", "A")
RAILS = ("+5V", "+3V3", "+24V", "GND")
UP, DOWN, LEFT, RIGHT = 90, 270, 180, 0


def net_at(s, net, x, y, rot, glob=None):
    """Koniec przewodu: symbol zasilania, etykieta globalna (gdy w słowniku glob: sieć -> kierunek) albo lokalna."""
    if net in RAILS and not (rot == DOWN and net != "GND") and not (rot == UP and net == "GND"):
        pwr(s, net, x, y)
    elif glob and net in glob:
        s.glabel(net, x, y, rot=rot, shape=glob[net])
    else:
        s.label(net, x, y, rot=rot)


def pin_net(s, p, net, rot, glob=None, d=5.08):
    """Odcinek od wyprowadzenia do etykiety; zasilanie z boku dostaje zagięcie."""
    dx, dy = {UP: (0, -d), DOWN: (0, d), LEFT: (-d, 0), RIGHT: (d, 0)}[rot]
    e = (p[0] + dx, p[1] + dy)
    s.wire(*p, *e)
    if net in RAILS and rot in (LEFT, RIGHT):
        e2 = (e[0], e[1] + (2.54 if net == "GND" else -2.54))
        s.wire(*e, *e2)
        e = e2
    net_at(s, net, *e, rot, glob)


def vpart(s, key, ref, x, y, top, bot, glob=None, side="right", **kw):
    """Element dwukońcówkowy pionowo: koniec 1 u góry."""
    c = part(s, key, ref, x, y, side=side, **kw)
    a, b = sorted((c.pin(1), c.pin(2)), key=lambda q: q[1])
    pin_net(s, a, top, UP, glob, 2.54)
    pin_net(s, b, bot, DOWN, glob, 2.54)
    return c


def vcap(s, key, ref, x, ytop, top_net, bot_net):
    """Kondensator pionowy między dwiema szynami zasilania (symbole nad i pod)."""
    c = part(s, key, ref, x, ytop + 3.81 + 2.54)
    s.wire(*c.pin(1), c.pin(1)[0], ytop)
    pwr(s, top_net, x, ytop)
    yb = c.pin(2)[1] + 2.54
    s.wire(*c.pin(2), x, yb)
    pwr(s, bot_net, x, yb)
    return c


def rs485(s, n, pre, x0, y0, tx, rx, de, **kw):
    import common, rs485b
    rs485b.rs485(common, s, n, pre, x0, y0, tx, rx, de, **kw)


def conn_table(s, box, page, where):
    """where: {nazwa: {strona: 'kierunek'}}"""
    if not box:
        return
    x, y, w, h, cols = box
    mine = {}
    for kind, t, lx, ly, rot, shape in s.labels:
        if kind == "global_label" and mine.get(t) != "output":
            mine[t] = shape          # źródło na arkuszu decyduje o kierunku
    szyny = [n for n in ("+5V_M", "-5V_M", "+3V3_M", "GND_M") if n in mine]
    for n in szyny:
        mine.pop(n)          # szyny części pomiarowej idą na prawie każdy arkusz
    if szyny:
        s.text("Szyny części pomiarowej z arkusza 5: %s" % ", ".join(szyny), x + 100.0, y + 9.8, size=1.1)
    if not mine:
        return
    # grupowanie sygnałów numerowanych (COIL_S01..S08 -> COIL_S01...08)
    groups = {}
    for t in sorted(mine):
        m = re.match(r"(.*?)(\d+)$", t)
        key = (m.group(1), mine[t], tuple(sorted(p for p in where[t] if p != page))) if m else (t, mine[t], tuple(sorted(p for p in where[t] if p != page)))
        groups.setdefault(key, []).append(t)
    rows = []
    for (pre, shape, pages), names in sorted(groups.items(), key=lambda kv: kv[1][0]):
        if len(names) > 1:
            nm = "%s ... %s" % (names[0], names[-1][len(pre):])
        else:
            nm = names[0]
        d = {"input": "<-", "output": "->", "bidirectional": "<->"}.get(shape, "<->")
        if not pages:
            continue          # sygnał nie wychodzi poza arkusz
        rows.append((nm, d, ", ".join(str(p) for p in pages)))
    s.rect(x, y, x + w, y + h, width=0.3)
    s.text("POŁĄCZENIA Z INNYMI ARKUSZAMI", x + 3.0, y + 5.5, size=1.5, bold=True)
    s.text("->  do arkusza     <-  z arkusza     <->  w obie strony", x + 3.0, y + 9.8, size=1.1)
    per = max(1, (len(rows) + cols - 1) // cols)
    cw = (w - 6.0) / cols
    for i, (nm, d, pages) in enumerate(rows):
        c, r = divmod(i, per)
        tx = x + 3.0 + c * cw
        ty = y + 15.0 + r * 3.8
        s.text(nm, tx, ty, size=1.27)
        s.text("%s ark. %s" % (d, pages), tx + min(cw * 0.55, 34.0), ty, size=1.27)




def uklad(s, u, mapa, d=7.62):
    """Wyprowadzenia układu do etykiet lokalnych; mapa: numer -> sieć albo None (wolne)."""
    brak = set(u.pins) - set(mapa)
    if brak:
        raise SystemExit("%s: nieopisane wyprowadzenia %s" % (u.ref, sorted(brak)))
    xs = [u.pin(n)[0] for n in u.pins]; ys = [u.pin(n)[1] for n in u.pins]
    zr = set()
    for n, net in mapa.items():
        p = u.pin(n)
        if net is None:
            s.nc(*p); continue
        if (p, net) in zr:
            continue                      # kilka wyprowadzeń w jednym punkcie
        zr.add((p, net))
        r = LEFT if p[0] == min(xs) else RIGHT if p[0] == max(xs) else UP if p[1] == min(ys) else DOWN
        e = (p[0] + {LEFT: -d, RIGHT: d}.get(r, 0), p[1] + {UP: -2.54, DOWN: 2.54}.get(r, 0))
        s.wire(*p, *e); s.label(net, *e, rot=r)


def porty(s, lst, x, y, per=12, dx=66.04):
    """Przyłącza arkusza: etykieta globalna połączona z lokalną o tej samej nazwie. lst: (sieć, kierunek)."""
    s.text("PRZYŁĄCZA ARKUSZA", x - 25.4, y - 5.08, bold=True)
    for i, (n, sh) in enumerate(lst):
        xx, yy = x + dx * (i // per), y + 5.08 * (i % per)
        s.glabel(n, xx, yy, rot=LEFT, shape=sh); s.wire(xx, yy, xx + 7.62, yy); s.label(n, xx + 7.62, yy)


def zasil(s, net, x, y, dy=5.08):
    """Etykieta lokalna szyny połączona z jej symbolem zasilania."""
    s.wire(x, y, x, y + dy)
    if net == "GND":
        s.label(net, x, y, rot=UP); pwr(s, net, x, y + dy)
    else:
        pwr(s, net, x, y); s.label(net, x, y + dy, rot=DOWN)


def rzad(s, x, y, dx, lst):
    """Rząd elementów dwukońcówkowych: (klucz, oznaczenie, sieć górna, sieć dolna[, dodatki])."""
    for i, q in enumerate(lst):
        if q:
            vpart(s, q[0], q[1], x + dx * i, y, q[2], q[3], **(q[4] if len(q) > 4 else {}))


def zacisk(s, key, ref, x, y, sieci, opis):
    t = part(s, key, ref, x, y, value=opis, side="top")
    for k, net in enumerate(sieci):
        p = t.pin(k + 1)
        if net is None:
            s.nc(*p); continue
        s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=LEFT)
    return t
