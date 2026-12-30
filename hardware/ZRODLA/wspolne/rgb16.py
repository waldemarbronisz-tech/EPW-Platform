"""Diody RGB 5 x 5 mm (Everlight 61-238) zamienione na 1,6 x 1,6 mm (Everlight 19-337/R6GHBHC-A01/2T), nowe opisy, KARIS-8: diody stanu poza żebrem.
   rgb16.py <katalog projektu> <nowa rewizja>
   Karta DSE-0002657 rev. 6, widok z góry: katody po lewej 2 niebieska, 4 czerwona, 6 zielona (od góry), anody po prawej 1, 3, 5.
   Obrót 180 st. daje na płytce tę samą kolejność co stara dioda. Pod starą diodą szły obce ścieżki, więc prowadzę je od nowa (trasy16.py)."""
import glob, os, re, sys
import pcbnew
MM = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
d, rev = sys.argv[1].rstrip("/"), sys.argv[2]; n = os.path.basename(d); pcb = f"{d}/{n}.kicad_pcb"
FP = "LED_RGB_Everlight_19-337"; ZN = {"4": "5", "1": "6", "5": "3", "2": "4", "6": "1", "3": "2"}      # stara nóżka -> nowa

def wzor():
    s = [f'(footprint "{FP}" (version 20221018) (generator epw_gen)', '  (layer "F.Cu")', '  (descr "Everlight 19-337/R6GHBHC-A01/2T, 1,6x1,6x0,35 mm, pola wg karty DSE-0002657, widok z gory, katody z lewej")', '  (attr smd)',
         '  (fp_text reference "D**" (at 0 -1.9) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))', '  (fp_text value "RGB" (at 0 1.9) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))',
         '  (fp_rect (start -0.8 -0.8) (end 0.8 0.8) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))', '  (fp_line (start -0.5 -0.8) (end -0.5 0.8) (stroke (width 0.1) (type solid)) (layer "F.Fab"))',
         '  (fp_line (start -1.4 -0.8) (end -1.4 0.8) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))', '  (fp_rect (start -1.35 -1.2) (end 1.35 1.2) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for k, x, y, w, h in (("2", -.675, -.725, .55, .4), ("4", -.75, 0, .7, .5), ("6", -.675, .725, .55, .4), ("1", .675, -.725, .55, .4), ("3", .75, 0, .7, .5), ("5", .675, .725, .55, .4)):
        s.append(f'  (pad "{k}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    return "\n".join(s + [")"]) + "\n"

lib = f"{d}/lib/EPW.pretty"; open(f"{lib}/{FP}.kicad_mod", "w").write(wzor())
for f in ("LED_RGB_61-238.kicad_mod", "../EPW.3dshapes/LED_RGB_61-238.step"):
    if os.path.exists(f"{lib}/{f}"): os.remove(f"{lib}/{f}")
b = pcbnew.LoadBoard(pcb); ile = 0; kasuj = []
for s in [f for f in b.GetFootprints() if "61-238" in f.GetFPIDAsString()]:
    g = pcbnew.FootprintLoad(lib, FP); g.SetFPID(pcbnew.LIB_ID("EPW", FP)); g.SetReference(s.GetReference()); g.SetValue(s.GetValue()); g.SetPath(s.GetPath()); g.SetPosition(s.GetPosition()); b.Add(g); g.SetOrientationDegrees(180)
    g.Reference().SetVisible(s.Reference().IsVisible()); g.Reference().SetLayer(s.Reference().GetLayer()); g.Value().SetVisible(s.Value().IsVisible())
    try: g.SetProperties({**s.GetProperties(), "Typ": "19-337/R6GHBHC-A01/2T", "Opis": "Dioda RGB 1,6x1,6 mm, trzy osobne struktury"})
    except Exception: pass
    for p in s.Pads():
        q = g.FindPadByNumber(ZN[p.GetNumber()]); q.SetNet(p.GetNet())
    kasuj.append(s); ile += 1
for s in kasuj: b.Delete(s)
b.Save(pcb); b = pcbnew.LoadBoard(pcb)
if n == "FRONT03":                                    # diody stanu 3 mm w prawo, spod żebra
    for r in range(233, 238):
        f = b.FindFootprintByReference("D%d" % r); c = f.GetPosition(); f.SetPosition(pcbnew.VECTOR2I(c.x + MM(3), c.y))
# napisy: (tekst, x, y) -> (x, y, wysokość)
def napis(t, x, y, h=None, nx=None, ny=None):
    k = [q for q in b.GetDrawings() if hasattr(q, "GetText") and q.GetLayer() == pcbnew.F_SilkS and q.GetText() == t and abs(q.GetPosition().x - MM(x)) < 60000 and abs(q.GetPosition().y - MM(y)) < 60000]
    assert len(k) == 1, (t, x, y, len(k)); q = k[0]; q.SetPosition(V(x if nx is None else nx, y if ny is None else ny))
    if h: q.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); q.SetTextThickness(MM(max(.15, h * .13)))
def nowy(t, x, y, h):
    q = pcbnew.PCB_TEXT(b); q.SetText(t); q.SetPosition(V(x, y)); q.SetLayer(pcbnew.F_SilkS); q.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); q.SetTextThickness(MM(max(.15, h * .13))); b.Add(q)
if n in ("FRONT01", "FRONT02"):
    for i, (x, y) in enumerate(((136.7, 18.2), (144.7, 18.2), (136.7, 26.2), (144.7, 26.2))): nowy(str(i + 1), x, y - 2.5, 1.4)
if n == "FRONT03":
    for i, x in enumerate((8.3, 16.0, 23.7, 31.4)): napis("AI%d" % (i + 1), x, 7.3, 1.6, ny=8.8); napis("AI%d" % (i + 5), x, 39.8, 1.6, ny=38.2)
    napis("WEJŚCIA ANALOGOWE", 19.8, 3.6, ny=5.6); napis("0-10 V / 4-20 mA", 19.8, 43.2, ny=41.4)
    for t, y in (("24V", 9.5), ("RUN", 14.7), ("TX", 19.9), ("RX", 25.1), ("ERR", 30.3)): napis(t, 49.5, y, nx=52.6)
    for t, x, y, m in (("1", 72.9, 18.2, 74.8), ("3", 72.9, 26.2, 74.8), ("2", 89.7, 18.2, 87.8), ("4", 89.7, 26.2, 87.8)): napis(t, x, y, nx=m)
if n == "FRONT04":
    X = (33.35, 41.05, 48.75, 56.45, 98.85, 106.55, 114.25, 121.95)
    for i in range(24): w, k = i % 12 // 4, i % 4 + 4 * (i // 12); napis(str(i + 1), X[k], (4.3, 13.5, 22.7)[w], 1.5, ny=(8.4, 17.6, 26.8)[w] - 2.4)
    napis("LINIE 1-12", 38.3, 1.7, ny=3.4); napis("LINIE 13-24", 110.4, 1.7, ny=3.4)
    for t, x, y, m in (("1", 132.3, 18.2, 134.2), ("3", 132.3, 26.2, 134.2), ("2", 149.1, 18.2, 147.2), ("4", 149.1, 26.2, 147.2)): napis(t, x, y, nx=m)
if n == "FRONT05":
    for t, x in (("5", 32.6), ("6", 40.8), ("7", 49.0), ("8", 57.2)): napis(t, x, 11.0, ny=12.6)
    for t, x, y, m in (("1", 136.7, 10.3, 11.8), ("2", 144.7, 10.3, 11.8), ("3", 136.7, 26.1, 19.8), ("4", 144.7, 26.1, 19.8)): napis(t, x, y, ny=m)
    nowy("ZŁA POLARYZACJA", 14.7, 33.2, 1.3); nowy("24 V", 14.7, 38.4, 1.2)
for q in b.GetDrawings():
    if hasattr(q, "GetText") and re.search(r"rev\. [A-G](\.\d)? 20", q.GetText()): q.SetText(re.sub(r"rev\. [A-G](\.\d)? ", f"rev. {rev} ", q.GetText())); print(q.GetText())
b.GetTitleBlock().SetRevision(rev); b.Save(pcb)
# schematy
def blok(t, i):
    p, k, s = 0, i, 0
    while True:
        c = t[k]
        if s: s = c != '"'
        elif c == '"': s = 1
        elif c == "(": p += 1
        elif c == ")":
            p -= 1
            if not p: return i, k + 1
        k += 1
for p in glob.glob(d + "/*.kicad_sch") + [d + "/lib/EPW.kicad_sym"]:
    t = open(p, encoding="utf-8").read(); o = t
    for w, wz, zam in ((r'\(symbol "(?:EPW:)?LED_RGB_3CH"', r'\(number "(\d)"', '(number "%s"'), (r'\(symbol \(lib_id "EPW:LED_RGB_3CH"\)', r'\(pin "(\d)"', '(pin "%s"')):
        for m in reversed(list(re.finditer(w, t))): i, j = blok(t, m.start()); t = t[:i] + re.sub(wz, lambda q: zam % ZN[q[1]], t[i:j]) + t[j:]
    for x, y in (("EPW:LED_RGB_61-238", "EPW:" + FP), ("61-238/RSGCBKC-B02/ET", "19-337/R6GHBHC-A01/2T"), ("Dioda RGB 5x5 mm", "Dioda RGB 1,6x1,6 mm"), ("Dioda RGB 61-238: kropka oznacza nóżkę 1, ścięty róg porównać z kartą.", "Dioda RGB 19-337: kreska na nadruku to strona katod, porównać z kartą.")): t = t.replace(x, y)
    if p.endswith("_sch"): t = re.sub(r'\(rev "[^"]*"\)', f'(rev "{rev}")', t)
    if t != o: open(p, "w", encoding="utf-8").write(t)
print(n, "diod wymienionych:", ile)
