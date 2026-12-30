"""Napisy frontów przesunięte z obszaru zasłoniętego ramką okna D9MG (model 3D, 30.12). napisy_okno.py <k>"""
import sys,pcbnew
for n,z in (("FRONT04",{"LINIE 1-12":30.2,"LINIE 13-24":30.2}),("FRONT05",{"LAN":40.6,"microSD":23.3})):
    p=f"{sys.argv[1]}/{n}/{n}.kicad_pcb"; b=pcbnew.LoadBoard(p)
    for t in b.GetDrawings():
        if "TEXT" in t.GetClass() and t.GetLayer()==pcbnew.F_SilkS and t.GetText() in z:
            q=t.GetPosition(); t.SetPosition(pcbnew.VECTOR2I(q.x,pcbnew.FromMM(z[t.GetText()]))); print(n,t.GetText())
    b.Save(p)
