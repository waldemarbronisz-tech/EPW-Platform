"""Schematy: biblioteki symboli w projekcie i znaczniki PWR_FLAG tam, gdzie ERC KiCada nie widzi źródła (zasilanie idzie przez diodę, bezpiecznik, dławik albo zacisk).
   Użycie: schematy.py <katalog projektu> <raport ERC>"""
import glob, os, re, sys, uuid

def blok(t, i):
    """Nawias od pozycji i do domknięcia (z pominięciem napisów)."""
    d, k, s = 0, i, False
    while True:
        c = t[k]
        if s:
            if c == "\\": k += 1
            elif c == '"': s = False
        elif c == '"': s = True
        elif c == "(": d += 1
        elif c == ")":
            d -= 1
            if not d: return t[i:k + 1]
        k += 1

d, rap = sys.argv[1].rstrip("/"), open(sys.argv[2], encoding="utf-8").read(); prj = os.path.basename(d)
root = open(os.path.join(d, prj + ".kicad_sch"), encoding="utf-8").read(); mapa = {"/": prj + ".kicad_sch"}
for m in re.finditer(r"\(sheet \(at", root):
    s = blok(root, m.start()); mapa["/" + re.search(r'"Sheet ?name" "([^"]*)"', s)[1] + "/"] = re.search(r'"Sheet ?file" "([^"]*)"', s)[1]
fl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pwr_flag.txt"), encoding="utf-8").read()
n, ile = 90, 0; arkusz = "/"; uzyte = set()
for l in re.split(r"\n(?=\*\*\*\*\* Sheet|\[)", rap):
    if l.startswith("***** Sheet"): arkusz = l.split("Sheet ", 1)[1].split("\n")[0].strip(); continue
    m = re.search(r"\[power_pin_not_driven\][^@]*@\(([\d.]+) mm, ([\d.]+) mm\)", l, re.S)
    if not m or (arkusz, m[1], m[2]) in uzyte: continue
    uzyte.add((arkusz, m[1], m[2])); p = os.path.join(d, mapa[arkusz]); t = open(p, encoding="utf-8").read()
    if '(symbol "power:PWR_FLAG"' not in t: t = t.replace("(lib_symbols", "(lib_symbols\n    " + fl, 1)
    sc = re.search(r'\(instances \(project "[^"]*" \(path "([^"]*)"', t)[1]; ref = "#FLG9%02d" % n; n += 1
    pr = lambda k, v: '    (property "%s" "%s" (at %s %s 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )\n' % (k, v, m[1], m[2])
    s = '  (symbol (lib_id "power:PWR_FLAG") (at %s %s 0) (unit 1)\n    (in_bom yes) (on_board yes) (dnp no)\n    (uuid %s)\n' % (m[1], m[2], uuid.uuid5(uuid.NAMESPACE_URL, prj + ref)) + pr("Reference", ref) + pr("Value", "PWR_FLAG") + pr("Footprint", "") + pr("Datasheet", "~") \
        + '    (pin "1" (uuid %s))\n    (instances (project "%s" (path "%s" (reference "%s") (unit 1))))\n  )\n' % (uuid.uuid5(uuid.NAMESPACE_URL, prj + ref + "p"), prj, sc, ref)
    i = t.index("\n  (symbol (lib_id"); t = t[:i + 1] + s + t[i + 1:]; open(p, "w", encoding="utf-8").write(t); ile += 1
for f in glob.glob(d + "/*.kicad_sch"):              # punkty pomiarowe to pola na płytce, nie części do kupienia
    t = open(f, encoding="utf-8").read(); u = t
    for m in list(re.finditer(r'\n  \(symbol \(lib_id', t)):
        q = blok(t, m.start() + 3)
        if re.search(r'"Reference" "TP\d', q): u = u.replace(q, q.replace("(in_bom yes)", "(in_bom no)", 1), 1)
    if u != t: open(f, "w", encoding="utf-8").write(u)
sym = {}
for f in glob.glob(d + "/*.kicad_sch"):
    t = open(f, encoding="utf-8").read(); L = blok(t, t.index("(lib_symbols"))
    for m in re.finditer(r'\(symbol "([^":]+):([^"]+)"', L):
        s = blok(L, m.start()); sym.setdefault(m[1], {})[m[2]] = s.replace('(symbol "%s:%s"' % (m[1], m[2]), '(symbol "%s"' % m[2], 1)
os.makedirs(d + "/lib", exist_ok=True)
for l, q in sym.items():
    open("%s/lib/%s.kicad_sym" % (d, l), "w", encoding="utf-8").write("(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n  " + "\n  ".join(q[k] for k in sorted(q)) + "\n)\n")
open(d + "/sym-lib-table", "w").write("(sym_lib_table\n  (version 7)\n" + "".join('  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/lib/%s.kicad_sym")(options "")(descr "kopia w projekcie"))\n' % (l, l) for l in sorted(sym)) + ")\n")
print(prj, "znaczników zasilania:", ile, "bibliotek symboli:", len(sym))
