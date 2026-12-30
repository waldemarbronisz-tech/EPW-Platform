"""Pliki do produkcji i dokumentacja płytek: gerbery (KiCad 7), wiercenie, BOM, CPL (obie strony), schematy PDF (KiCad 9), rysunki montażowe i wydruk 1:1.
   Wszystko trafia do HOLD_FOR_REVIEW. Użycie: produkcja.py <k> <src> <paczka>"""
import csv, glob, io, os, re, shutil, subprocess, sys, zipfile
import cairosvg, pcbnew
K, SRC, OUT = [os.path.abspath(a) for a in sys.argv[1:4]]
GEN = os.environ["GEN"]; PR = os.environ["PR"]; sys.path.insert(0, GEN)      # jedna płytka na uruchomienie
T = {"CORE01": ("01_CORE", None, "revE", "E.1", 4), "FRONT01": ("01_CORE", "1_CORE", "revB", "B.3", 2), "ADA01": ("02_ADA", None, "revH", "H.1", 4), "FRONT02": ("02_ADA", "2_ADA", "revC", "C.3", 2), "KARIS01": ("03_KARIS", None, "revB", "B.1", 4), "FRONT03": ("03_KARIS", "3_KARIS-8", "revA", "A.3", 2), "SEC01": ("04_ADA_SECURE", None, "revB", "B.1", 4), "FRONT04": ("04_ADA_SECURE", "4_ADA-Secure", "revA", "A.4", 2), "EPM01": ("05_EPM", None, "revD", "D.1", 6), "FRONT05": ("05_EPM", None, "revD", "D.1", 6)}
sh = lambda *a: subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def widok(pcb, lay, lustro=False):
    b = pcbnew.LoadBoard(pcb)
    for f in b.GetFootprints(): f.Value().SetVisible(False)
    b.Save("/tmp/pw.kicad_pcb"); sh("kicad-cli", "pcb", "export", "svg", "--layers", lay, "--black-and-white", "--page-size-mode", "2", "--exclude-drawing-sheet", *(["--mirror"] if lustro else []), "-o", "/tmp/pw.svg", "/tmp/pw.kicad_pcb")
    t = open("/tmp/pw.svg", encoding="utf-8").read(); return re.search(r'viewBox="([^"]+)"', t)[1], t[t.index(">", t.index("<svg")) + 1:t.rindex("</svg>")]

for n in (sys.argv[4:] or T):
    kat, sk, rs, rev, nl = T[n]; d = os.path.join(OUT, kat); hold = os.path.join(d, "PRODUKCJA_HOLD_FOR_REVIEW"); h = os.path.join(hold, n)
    shutil.rmtree(h, ignore_errors=True); os.makedirs(h + "/g"); os.makedirs(d + "/BOM", exist_ok=True); shutil.rmtree(d + "/KICAD/" + n, ignore_errors=True); shutil.copytree(os.path.join(K, n), d + "/KICAD/" + n, ignore=shutil.ignore_patterns("*.kicad_prl", "*-backups", "fp-info-cache", "*.lck", "~*"))
    pcb = os.path.join(K, n, n + ".kicad_pcb"); wew = "".join(",In%d.Cu" % i for i in range(1, nl - 1)); b = pcbnew.LoadBoard(pcb)
    sh("kicad-cli", "pcb", "export", "gerbers", "--layers", "F.Cu%s,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" % wew, "--subtract-soldermask", "-o", h + "/g/", pcb); sh("kicad-cli", "pcb", "export", "drill", "--excellon-separate-th", "-o", h + "/g/", pcb)
    with zipfile.ZipFile("%s/%s_rev%s_gerber.zip" % (h, n, rev), "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(glob.glob(h + "/g/*")): z.write(f, os.path.basename(f))
    shutil.rmtree(h + "/g")
    if sk:
        J = os.path.join(SRC, sk, "JLCPCB"); bom = open("%s/%s_BOM_JLCPCB.csv" % (J, n), encoding="utf-8").read(); w = list(csv.reader(open("%s/%s_CPL_JLCPCB.csv" % (J, n), encoding="utf-8")))
        for r in w[1:]:                                 # stary CPL musi się zgadzać z obecną płytką
            f = b.FindFootprintByReference(r[0]); q = f.GetPosition(); nowe = "19-337" in str(f.GetFPID().GetLibItemName()) or (n == "FRONT03" and r[0] in ("D233", "D234", "D235", "D236", "D237"))
            if nowe: r[1:3] = ["%.4fmm" % (q.x / 1e6), "%.4fmm" % (-q.y / 1e6)]; r[4] = "%g" % (f.GetOrientationDegrees() % 360)      # diody zmienione 30.12
            assert abs(q.x / 1e6 - float(r[1][:-2])) < .001 and abs(q.y / 1e6 + float(r[2][:-2])) < .001 and abs((f.GetOrientationDegrees() - float(r[4])) % 360) < .01, r
        rc = open("%s/%s_lutowanie_reczne.txt" % (J, n), encoding="utf-8").read()
        for e in ("csv", "xlsx"): shutil.copy("%s/%s/%s_BOM_%s.%s" % (SRC, sk, n, rs, e), "%s/BOM/%s_BOM_rev%s.%s" % (d, n, rev, e))
    else:
        import jlc
        subprocess.run([sys.executable, GEN + "/bom.py", d + "/BOM"], check=True, env=dict(os.environ, PRJ=n), stdout=subprocess.DEVNULL)
        t = open(PR + "/%s.net" % n, encoding="utf-8").read(); ty = {}
        for blk in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
            p = dict(re.findall(r'\(property \(name "([^"]+)"\) \(value "([^"]*)"\)', blk)); ty[re.search(r'\(ref "([^"]+)"', blk)[1]] = (p.get("Typ", ""), "dnp" in blk, p.get("Producent", ""))
        w, gr, rl = [["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]], {}, []
        for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r"\d", "", f.GetReference()), int(re.sub(r"\D", "", f.GetReference()) or 0))):
            r = f.GetReference()
            if r not in ty or r[:2] == "TP" or ty[r][1]: continue
            if not all(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD or p.GetNumber() == "" for p in f.Pads()) and not re.search("ThermalVias|PowerPAD|EP", str(f.GetFPID().GetLibItemName())): rl.append("%s  %s" % (r, ty[r][0])); continue
            q = f.GetPosition(); w.append([r, "%.4fmm" % (q.x / 1e6), "%.4fmm" % (-q.y / 1e6), "Bottom" if f.IsFlipped() else "Top", "%g" % (f.GetOrientationDegrees() % 360)]); gr.setdefault((ty[r][0], str(f.GetFPID().GetLibItemName()), ty[r][2]), []).append(r)
        o = io.StringIO(); c = csv.writer(o); c.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Producent", "Uwagi"])
        for (m, fp, pr), rr in sorted(gr.items(), key=lambda k: k[1][0]): c.writerow([jlc.en(m), ",".join(rr), fp, jlc.LCSC.get(m, ""), pr, jlc.UW.get(m, "" if jlc.LCSC.get(m) else "dobrać w koszyku po typie i obudowie")])
        bom = o.getvalue(); rc = "Elementy lutowane ręcznie (przewlekane):\n" + "\n".join(rl) + "\n\nUWAGA: montaż z OBU stron. Obroty w CPL są z KiCada; dla spodu sprawdzić w podglądzie JLCPCB każdy układ.\n"
    open("%s/%s_BOM_JLCPCB.csv" % (h, n), "w", encoding="utf-8", newline="").write(bom)
    with open("%s/%s_CPL_JLCPCB.csv" % (h, n), "w", newline="", encoding="utf-8") as q: csv.writer(q).writerows(w)
    open("%s/%s_lutowanie_reczne.txt" % (h, n), "w", encoding="utf-8").write(rc)
    subprocess.run(["chroot", "/opt/q", "kicad-cli", "sch", "export", "pdf", "-o", "%s/KICAD/%s_schemat_rev%s.pdf" % (d, n, rev), "%s/%s/%s.kicad_sch" % (K, n, n)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    txt = lambda x, y, s, r=3.5: '<text x="%g" y="%g" font-size="%g" font-family="DejaVu Sans">%s</text>' % (x, y, r, s); dwu = any(f.IsFlipped() and f.GetReference()[0] not in "HJ" for f in b.GetFootprints()); L = [("góra", "F.Fab,F.SilkS,F.Courtyard,Edge.Cuts", 0)] + ([("spód, widok od spodu", "B.Fab,B.SilkS,B.Courtyard,Edge.Cuts", 1)] if dwu else [])
    ark = []; vb, s = widok(pcb, "F.Mask,F.Fab,Edge.Cuts"); ww, hh = [float(v) for v in vb.split()[2:]]
    ark.append((210, 297, txt(20, 16, "%s rev. %s: wydruk 1:1 do przymiarki, drukować w skali 100 %%" % (n, rev), 5) + '<svg x="22" y="32" width="%g" height="%g" viewBox="%s">%s</svg>' % (ww, hh, vb, s) + '<path d="M22 140h50M22 137v6M72 137v6" stroke="#000" stroke-width=".25" fill="none"/>' + txt(22, 148, "Odcinek kontrolny: dokładnie 50 mm")))
    for tt, lay, mi in L:
        vb, s = widok(pcb, lay, mi); k = min(392 / ww, 250 / hh); ark.append((420, 297, txt(14, 14, "%s rev. %s: rysunek montażowy, %s. HOLD FOR REVIEW" % (n, rev, tt), 5) + '<svg x="14" y="26" width="%g" height="%g" viewBox="%s">%s</svg>' % (ww * k, hh * k, vb, s)))
    for i, (a, c, s) in enumerate(ark): cairosvg.svg2pdf(bytestring=('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="%gmm" height="%gmm" viewBox="0 0 %g %g"><rect width="%g" height="%g" fill="#fff"/>%s</svg>' % (a, c, a, c, a, c, s)).encode(), write_to="/tmp/pa%d.pdf" % i)
    sh("pdfunite", *["/tmp/pa%d.pdf" % i for i in range(len(ark))], "%s/%s_wydruk_i_montaz.pdf" % (h, n)); print(n, "gotowe:", len(w) - 1, "pozycji w CPL", flush=True)
