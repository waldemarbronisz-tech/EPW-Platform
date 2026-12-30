"""Arkusz A4 w skali 1:1: obrys, elementy, otwory. Do przymiarki w obudowie i do montażu."""
import re
import subprocess
import sys

import cairosvg
import pcbnew

W = "/home/claude/work/revkn/"
b = pcbnew.LoadBoard(W + "CORE01/CORE01.kicad_pcb")
for f in b.GetFootprints():
    f.Value().SetVisible(False)
    f.Reference().SetVisible(False)
    for g in f.GraphicalItems():
        if g.GetClass() == "MTEXT" and g.GetText() not in ("${REFERENCE}", "%R"):
            g.SetVisible(False)
pcbnew.SaveBoard("/tmp/wydruk.kicad_pcb", b)
def warstwy(lay):
    subprocess.run(["kicad-cli", "pcb", "export", "svg", "--layers", lay, "--black-and-white", "--page-size-mode", "2", "--exclude-drawing-sheet", "-o", "/tmp/wydruk.svg", "/tmp/wydruk.kicad_pcb"], check=True, stdout=subprocess.DEVNULL)
    t = open("/tmp/wydruk.svg", encoding="utf-8").read()
    return re.search(r'viewBox="([^"]+)"', t)[1], t[t.index(">", t.index("<svg")) + 1:t.rindex("</svg>")]


vb, pady = warstwy("F.Mask,F.Courtyard,Edge.Cuts")
_, fab = warstwy("F.Fab,Edge.Cuts")
w, h = [float(v) for v in vb.split()[2:]]
body = '<g opacity="0.28">' + pady + "</g>" + fab + "".join('<text x="%g" y="62.5" font-size="1.4" font-family="DejaVu Sans" text-anchor="middle">%s</text>' % q for q in ((17.6, "PS501"), (44.1, "PS601")))


def plytka(x, y, k):
    return '<svg x="%g" y="%g" width="%g" height="%g" viewBox="%s">%s</svg>' % (x, y, w * k, h * k, vb, body)
def txt(x, y, s, r=3.5):
    return '<text x="%g" y="%g" font-size="%g" font-family="DejaVu Sans">%s</text>' % (x, y, r, s)
def strona(cialo, tyt):
    return '<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297"><rect width="210" height="297" fill="#fff"/>' + txt(25, 20, tyt, 5) + cialo + "</svg>"
s1 = strona(plytka(30, 40, 1) + txt(25, 28, "Drukować w skali 100 %, bez dopasowania do strony.") + '<path d="M30 145h50M30 142v6M80 142v6" stroke="#000" stroke-width=".25" fill="none"/>' + txt(30, 153, "Odcinek kontrolny: dokładnie 50 mm")
            + txt(30, 162, "Obrys 71,8 x 86,7 mm. Prawe otwory: słupki obudowy D9MG. Lewe: tuleje."), "CORE01 rev. D: wydruk 1:1 do przymiarki")
s2 = strona(plytka(18, 34, 2.4), "CORE01 rev. D: rysunek montażowy (powiększony)")
for i, s in enumerate((s1, s2)):
    cairosvg.svg2pdf(bytestring=s.encode(), write_to="/tmp/w%d.pdf" % i)
# płytka frontowa: 1:1 jako szablon otworów w pokrywie i powiększony rysunek montażowy
b = pcbnew.LoadBoard(W + "FRONT01/FRONT01.kicad_pcb")
for f in b.GetFootprints():
    f.Value().SetVisible(False)
    f.Reference().SetVisible(False)
pcbnew.SaveBoard("/tmp/wydruk.kicad_pcb", b)
vb, pady = warstwy("F.Mask,F.Courtyard,Edge.Cuts,F.SilkS")
_, fab = warstwy("F.Fab,Edge.Cuts")
w, h = [float(v) for v in vb.split()[2:]]
body = '<g opacity="0.45">' + pady + "</g>" + fab
s3 = strona(plytka(30, 34, 1) + '<path d="M30 78h50M30 75v6M80 75v6" stroke="#000" stroke-width=".25" fill="none"/>' + txt(30, 86, "Odcinek kontrolny: dokładnie 50 mm") + txt(25, 28, "Szablon 1:1: otwory M2,5 i otwór nad przyciskiem.")
            + txt(18, 104, "Powiększenie") + plytka(18, 110, 2.5), "FRONT01 rev. B: płytka frontowa")
cairosvg.svg2pdf(bytestring=s3.encode(), write_to="/tmp/w2.pdf")
subprocess.run(["pdfunite", "/tmp/w0.pdf", "/tmp/w1.pdf", "/tmp/w2.pdf", W + "r/CORE01_wydruk.pdf"], check=True)
