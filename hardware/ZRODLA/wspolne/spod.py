"""Opisy części od spodu na warstwę montażową spodu. spod.py <katalog projektu>"""
import os, sys, pcbnew
d = sys.argv[1]; p = os.path.join(d, os.path.basename(d) + ".kicad_pcb"); b = pcbnew.LoadBoard(p); L = [f for f in b.GetFootprints() if f.IsFlipped()]
for f in L:
    for q in (f.Reference(), f.Value()):
        if q.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_Fab): q.SetLayer(pcbnew.B_Fab)
b.Save(p)
