"""Pola lutownicze i korpusy pod stopkami ścianek obudowy D9MG (dotykają wierzchu płytki). Wymiary z modelu 3D. podpory.py <k>"""
import sys, pcbnew
ST=[(x-3.6-L,y0-L,x+3.6+L,y1+L) for L in (.2,) for x in (51.3,104.9) for y0,y1 in ((12.5,14.1),(72.8,74.4))]+[(x-1.25-.2,y0,x+1.25+.2,y1) for x in (51.3,104.9) for y0,y1 in ((0,14.1),(72.8,86.9))]+[(x0,y0-.2,x1,y1+.2) for x0,x1 in ((-1,2.5),(153.7,157)) for y0,y1 in ((12.5,14.1),(72.8,74.4))]
for n,dx in (("CORE01",84.2),("ADA01",0),("SEC01",0),("EPM01",0)):
    b=pcbnew.LoadBoard(f"{sys.argv[1]}/{n}/{n}.kicad_pcb"); zle={}
    for f in b.GetFootprints():
        if f.IsFlipped(): el=[p for p in f.Pads() if p.GetDrillSize().x]
        else: el=list(f.Pads())+[g for g in f.GraphicalItems() if g.GetLayer()==pcbnew.F_Fab and g.GetClass() in("MGRAPHIC","FP_SHAPE")]
        for p in el:
            q=p.GetBoundingBox(); a=(q.GetLeft()/1e6+dx,q.GetTop()/1e6,q.GetRight()/1e6+dx,q.GetBottom()/1e6)
            for s in ST:
                o=(min(a[2],s[2])-max(a[0],s[0]),min(a[3],s[3])-max(a[1],s[1]))
                if min(o)>0: zle.setdefault(f.GetReference(),[]).append(round(min(o),2))
    print(n,{k:max(v) for k,v in zle.items()})
