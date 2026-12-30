"""Bryły zastępcze dla części bez modelu w bibliotece KiCada: obrys z warstwy montażowej footprintu, wysokość z tabeli.
   Użycie: modele.py <katalog projektu>. Wysokości „karta” pochodzą z kart, „przybl.” są przybliżone i do sprawdzenia."""
import os, re, sys
import cadquery as cq
import pcbnew
# nazwa footprintu: (wysokość, rodzaj, kolor)
C, S, G, W, M = (0.07, 0.07, 0.08), (0.75, 0.75, 0.76), (0.1, 0.45, 0.2), (0.93, 0.93, 0.9), (0.55, 0.42, 0.2)
T = {"JST_XH": (9.8, "przybl.", W), "SOIC-4": (2.1, "przybl.", C), "L_Coilcraft_XAL1010": (10.0, "karta", C), "Mornsun_F_S": (10.16, "przybl.", C), "Texas_R-PDSO": (1.7, "przybl.", C), "JST_VH": (11.0, "przybl.", W), "Fuse_Littelfuse-NANO2": (2.69, "przybl.", W), "Sensirion": (0.54, "przybl.", C),
     "Molex_200528": (2.0, "przybl.", W), "LED_RGB_61-238": (1.4, "karta", W), "LED_RGB_Everlight_19-337": (0.35, "karta", W), "SOP-16": (2.1, "przybl.", C), "Fuse_1812": (1.0, "przybl.", G), "ISO808A": (3.5, "przybl.", C), "Fuse_2920": (1.0, "przybl.", G), "Diodes_PowerDI3333": (0.8, "przybl.", C),
     "HTSSOP-28": (1.2, "przybl.", C), "R_Shunt": (0.9, "przybl.", C), "WE_PPTI": (7.6, "przybl.", C), "HVSSOP-8": (1.1, "przybl.", C), "microSD": (1.83, "przybl.", S), "RJ45": (13.4, "przybl.", S)}
STD = "/usr/share/kicad/3dmodels"

def jest(m):
    p = re.sub(r"\$\{[^}]*\}", STD, m).rsplit(".", 1)[0]
    return "XAL1010" not in m and any(os.path.exists(p + e) for e in (".step", ".wrl"))

if __name__ == "__main__":
    d = sys.argv[1].rstrip("/"); prj = os.path.basename(d); pcb = os.path.join(d, prj + ".kicad_pcb"); b = pcbnew.LoadBoard(pcb); o = os.path.join(d, "lib", "EPW.3dshapes"); zrob = {}
    for f in b.GetFootprints():
        n = str(f.GetFPID().GetLibItemName()); k = [q for q in T if n.startswith(q)]
        if not k or any(jest(m.m_Filename) for m in f.Models()): continue
        if n not in zrob:
            os.makedirs(o, exist_ok=True); a0, p0, fl = f.GetOrientationDegrees(), f.GetPosition(), f.IsFlipped(); lay = pcbnew.B_Fab if fl else pcbnew.F_Fab; bb = []
            f.SetOrientationDegrees(0); px, py = p0.x / 1e6, p0.y / 1e6
            for g in [g for g in f.GraphicalItems() if g.GetClass() in ("MGRAPHIC", "FP_SHAPE") and g.GetLayer() in ((lay,) if not n.startswith(("Mornsun",)) else (lay, pcbnew.B_SilkS if fl else pcbnew.F_SilkS))] or list(f.Pads()):
                q = g.GetBoundingBox(); w = (g.GetWidth() / 2e6 if hasattr(g, "GetWidth") else 0)
                bb.append((q.GetLeft() / 1e6 + w - px, q.GetTop() / 1e6 + w - py, q.GetRight() / 1e6 - w - px, q.GetBottom() / 1e6 - w - py))
            f.SetOrientationDegrees(a0); x0, y0, x1, y1 = min(q[0] for q in bb), min(q[1] for q in bb), max(q[2] for q in bb), max(q[3] for q in bb)
            if fl: y0, y1 = -y1, -y0
            h, _, col = T[k[0]]; s = cq.Workplane("XY").box(x1 - x0, y1 - y0, h, centered=False).translate((x0, -y1, 0)); a = cq.Assembly()
            if k[0] == "RJ45":
                s = s.cut(cq.Workplane("XY").box(12.0, 9.0, 9.5, centered=(True, False, False)).translate(((x0 + x1) / 2, -y1, 1.8)))
            elif k[0] == "LED_RGB_61-238":
                a.add(cq.Workplane("XY").cylinder(0.1, 1.95, centered=(True, True, False)).translate((0, 0, 1.4)), color=cq.Color(0.95, 0.95, 0.8))
            elif k[0] == "JST_VH":
                s = s.cut(cq.Workplane("XY").box(x1 - x0 - 1.6, y1 - y0 - 2.4, 8.5, centered=False).translate((x0 + .8, -y1 + 1.2, 2.5)))
            a.add(s, color=cq.Color(*col)); a.save(os.path.join(o, n + ".step"), "STEP"); zrob[n] = 1
        f.Models().clear(); m = pcbnew.FP_3DMODEL(); m.m_Filename = "${KIPRJMOD}/lib/EPW.3dshapes/%s.step" % n; f.Models().push_back(m)
    b.Save(pcb); print(prj, "brył zastępczych:", len(zrob), sorted(zrob))
