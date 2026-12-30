"""Pliki do zamówienia w JLCPCB: gerbery + wiercenie (zip), lista części i plik rozmieszczenia (tylko SMD od góry).
Numery LCSC wpisane są tylko tam, gdzie sprawdzono je na stronie LCSC / JLCPCB; resztę dobiera się w koszyku po typie i obudowie."""
import csv
import glob
import os
import re
import shutil
import subprocess
import sys
import zipfile

import pcbnew

W = "/home/claude/work/revq"
LCSC = {"TPS4H160BQPWPRQ1": "C471053", "DMN6068SE-13": "C209902", "ADS1115IDGSR": "C37593", "SMAJ30A": "C148230", "STM32G431CBT6": "C529355", "TCA9555PWR": "C465732", "TLP291-4(GB-TP,E)": "C60900", "ISO7731FDWR": "C2865127", "NUP3105LT1G": "C133092", "1206L005/60WR": "C315892", "AP2112K-3.3TRG1": "C51118", "74HC595PW": "C5948",
        "LMR16006XDDCR": "C87080", "MF-MSMF014-2": "C35455", "DMP6023LFGQ-7": "C461094", "TLC59711PWPR": "C116842", "61-238/RSGCBKC-B02/ET": "C111658", "19-337/R6GHBHC-A01/2T": "C264519", "ISO7762FDWR": "C5216457", "SN74LVC1G08DBVR": "C7666", "LP5012PWR": "C1518705", "ADS1015IDGSR": "C193969", "LED 0603 czerwona": "C2286", "10 kΩ 0,1 W 1 %, 0603": "C25804", "1 kΩ 0,1 W 1 %, 0603": "C21190", "100 nF 100 V X7R, 0603": ""}
UW = {"ISO808A": "nie znaleziono w LCSC: kupić osobno (RS, Farnell, DigiKey) i przylutować samemu albo wysłać do JLCPCB", "LED 0603 zielona, Vf maks. 2,2 V (GaP, nie InGaN)": "zielona o napięciu maks. 2,2 V, nie 3 V"}


def en(m):
    """Opis zrozumiały dla wyszukiwarki JLCPCB: 1k 0.1W 1% 0603, 100nF 100V X7R 0603."""
    if "(GB" in m:
        return m
    for a, b in (("kΩ", "k"), ("MΩ", "M"), ("Ω", "R"), ("µF", "uF"), ("±", ""), (" %", "%"), ("czerwona", "red"), ("zielona, Vf maks. 2,2 V (GaP, nie InGaN)", "green Vf max 2.2V"), ("żółta", "yellow"),
                 ("ferryt", "ferrite bead"), ("bezpiecznik polimerowy", "PTC resettable fuse"), (" (wejścia DI)", ""), ("°C", "C"), ("4 x ", "4x")):
        m = m.replace(a, b)
    m = re.sub(r"(\d),(\d)", r"\1.\2", m).replace(",", "")
    return re.sub(r"(\d) (k|M|R|uF|nF|pF|V|W|A)\b", r"\1\2", m)


def main(prj, warstwy):
    o = os.path.join(W, "jlc", prj); shutil.rmtree(o, ignore_errors=True); os.makedirs(o + "/g")
    pcb = os.path.join(W, prj, prj + ".kicad_pcb")
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--layers", warstwy, "--subtract-soldermask", "-o", o + "/g/", pcb], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "--excellon-separate-th", "-o", o + "/g/", pcb], check=True, stdout=subprocess.DEVNULL)
    with zipfile.ZipFile("%s/%s_gerber.zip" % (o, prj), "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(glob.glob(o + "/g/*")):
            z.write(f, os.path.basename(f))
    shutil.rmtree(o + "/g")
    t = open(os.path.join(W, prj + ".net"), encoding="utf-8").read(); ty = {}
    for blk in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
        p = dict(re.findall(r'\(property \(name "([^"]+)"\) \(value "([^"]*)"\)', blk))
        ty[re.search(r'\(ref "([^"]+)"', blk)[1]] = (re.search(r'\(value "([^"]*)"', blk)[1], p.get("Typ", ""), "dnp" in blk, p.get("Producent", ""))
    b = pcbnew.LoadBoard(pcb); cpl, gr, recznie = [], {}, []
    for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r"\d", "", f.GetReference()), int(re.sub(r"\D", "", f.GetReference()) or 0))):
        r = f.GetReference()
        if r not in ty or r[:2] == "TP" or ty[r][2]:
            continue
        smd = all(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in f.Pads() if p.GetNumber()) or ty[r][1] == "ISO808A"
        if not smd or f.IsFlipped():
            recznie.append((r, ty[r][1])); continue
        # środek: połowa obrysu pól (footprinty KiCada mają go w punkcie zerowym, tu liczony jawnie)
        q = f.GetPosition()
        cpl.append([r, "%.4fmm" % (q.x / 1e6), "%.4fmm" % (-q.y / 1e6), "Top", "%g" % (f.GetOrientationDegrees() % 360)])
        gr.setdefault((ty[r][1], str(f.GetFPID().GetLibItemName()), ty[r][3]), []).append(r)
    with open("%s/%s_CPL_JLCPCB.csv" % (o, prj), "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]); w.writerows(cpl)
    with open("%s/%s_BOM_JLCPCB.csv" % (o, prj), "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Producent", "Uwagi"])
        for (m, fp, pr), rr in sorted(gr.items(), key=lambda k: k[1][0]):
            w.writerow([en(m), ",".join(rr), fp, LCSC.get(m, ""), pr, UW.get(m, "" if LCSC.get(m) else "dobrać w koszyku po typie i obudowie")])
    with open("%s/%s_lutowanie_reczne.txt" % (o, prj), "w", encoding="utf-8") as h:
        h.write("Elementy, których JLCPCB nie montuje w tym zamówieniu (przewlekane albo od spodu):\n" + "".join("%s  %s\n" % q for q in recznie)
                + "\nUWAGA: obroty w pliku CPL są z KiCada. W podglądzie JLCPCB sprawdzić styk 1 i katodę każdego układu, tranzystora, diody oraz C201.\n")
    print(prj, "pozycji BOM:", len(gr), "z numerem LCSC:", sum(bool(LCSC.get(k[0])) for k in gr), "elementów SMD:", len(cpl), "ręcznie:", len(recznie))


if __name__ == "__main__":
    main("SEC01", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
    main("FRONT04", "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
