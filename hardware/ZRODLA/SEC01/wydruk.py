"""Arkusze A4 w skali 1:1 (przymiarka w obudowie) i rysunki montażowe SEC01 i FRONT04."""
import re
import subprocess

import cairosvg
import pcbnew

W = "/home/claude/work/revsn/"


def warstwy(prj, lay, etyk=False):
    b = pcbnew.LoadBoard(W + "%s/%s.kicad_pcb" % (prj, prj))
    for f in b.GetFootprints():
        f.Value().SetVisible(False); f.Reference().SetVisible(False)
        for g in f.GraphicalItems():
            if g.GetClass() == "MTEXT" and g.GetText() not in ("${REFERENCE}", "%R"):
                g.SetVisible(False)
    pcbnew.SaveBoard("/tmp/wydruk.kicad_pcb", b)
    subprocess.run(["kicad-cli", "pcb", "export", "svg", "--layers", lay, "--black-and-white", "--page-size-mode", "2", "--exclude-drawing-sheet", "-o", "/tmp/wydruk.svg", "/tmp/wydruk.kicad_pcb"], check=True, stdout=subprocess.DEVNULL)
    t = open("/tmp/wydruk.svg", encoding="utf-8").read()
    return re.search(r'viewBox="([^"]+)"', t)[1], t[t.index(">", t.index("<svg")) + 1:t.rindex("</svg>")]


txt = lambda x, y, s, r=3.5: '<text x="%g" y="%g" font-size="%g" font-family="DejaVu Sans">%s</text>' % (x, y, r, s)
LIN = lambda x, y: '<path d="M%g %gh50M%g %gv6M%g %gv6" stroke="#000" stroke-width=".25" fill="none"/>' % (x, y, x, y - 3, x + 50, y - 3) + txt(x, y + 8, "Odcinek kontrolny: dokładnie 50 mm")


def plytka(prj, lay2):
    vb, a = warstwy(prj, "F.Mask,F.Courtyard,Edge.Cuts" + lay2); _, f = warstwy(prj, "F.Fab,Edge.Cuts")
    w, h = [float(v) for v in vb.split()[2:]]
    return lambda x, y, k: '<svg x="%g" y="%g" width="%g" height="%g" viewBox="%s"><g opacity="0.35">%s</g>%s</svg>' % (x, y, w * k, h * k, vb, a, f)


ada, fr = plytka("SEC01", ""), plytka("FRONT04", ",F.SilkS")
S = lambda w, h, c, t: '<svg xmlns="http://www.w3.org/2000/svg" width="%gmm" height="%gmm" viewBox="0 0 %g %g"><rect width="%g" height="%g" fill="#fff"/>%s%s</svg>' % (w, h, w, h, w, h, txt(20, 16, t, 5), c)
st = [S(210, 297, txt(20, 24, "Drukować w skali 100 %, bez dopasowania do strony.") + ada(22, 32, 1) + LIN(22, 134) + fr(22, 158, 1) + txt(22, 214, "FRONT04 leży nad SEC01: 0,65 mm od lewego boku i 20,5 mm od górnej krawędzi płytki głównej.")
        + txt(22, 221, "Sprawdzić: słupki, szyjkę przy pokrywie (ok. 42 mm), tulejki 3,5 mm,")
        + txt(22, 228, "ścianki między zaciskami, żebra (diody mają wypaść między nimi)."), "SEC01 rev. B i FRONT04 rev. A: wydruk 1:1 do przymiarki"),
      S(420, 297, ada(14, 26, 2.36), "SEC01 rev. B: rysunek montażowy (powiększony 2,36 x, arkusz A3)"),
      S(420, 297, fr(14, 40, 2.4), "FRONT04 rev. A: rysunek montażowy (powiększony 2,4 x, arkusz A3)")]
for i, s in enumerate(st):
    cairosvg.svg2pdf(bytestring=s.encode(), write_to="/tmp/w%d.pdf" % i)
subprocess.run(["pdfunite", "/tmp/w0.pdf", "/tmp/w1.pdf", "/tmp/w2.pdf", W + "r/SEC01_wydruk.pdf"], check=True)
