"""Ostrzeżenie przy stykach przekaźników na spodzie płytki. napis.py <katalog>"""
import sys,os,math,pcbnew
d=sys.argv[1].rstrip('/'); n=os.path.basename(d); p=d+'/%s.kicad_pcb'%n; b=pcbnew.LoadBoard(p); MM=pcbnew.FromMM
rel=[f for f in b.GetFootprints() if 'G6K' in f.GetFPIDAsString()]; cx=sum(f.GetPosition().x for f in rel)/len(rel)/1e6; cy=sum(f.GetPosition().y for f in rel)/len(rel)/1e6
B=lambda q:(q.GetLeft()/1e6-.2,q.GetTop()/1e6-.2,q.GetRight()/1e6+.2,q.GetBottom()/1e6+.2); z=[]
for f in b.GetFootprints():
    if f.IsFlipped(): z.append(B(f.GetBoundingBox(False,False)))
    z+=[B(q.GetBoundingBox()) for q in f.Pads() if q.GetDrillSize().x]
z+=[B(q.GetBoundingBox()) for q in b.GetDrawings() if q.GetLayer()==pcbnew.B_SilkS]; e=b.GetBoardEdgesBoundingBox(); best=None
for i in range(-120,121):
    for j in range(-120,121):
        for a in (0,90):
            w,h=(21,1.9) if a==0 else (1.9,21); x,y=cx+i*.25,cy+j*.25; r=math.hypot(i,j)
            if (best is None or r<best[0]) and e.GetLeft()/1e6+1<x-w/2 and x+w/2<e.GetRight()/1e6-1 and e.GetTop()/1e6+1<y-h/2 and y+h/2<e.GetBottom()/1e6-1 and not any(x-w/2<q[2] and x+w/2>q[0] and y-h/2<q[3] and y+h/2>q[1] for q in z): best=(r,x,y,a)
print(n,best); q=pcbnew.PCB_TEXT(b); q.SetText('STYKI: MAX 30 V DC, NIE 230 V'); q.SetPosition(pcbnew.VECTOR2I(MM(best[1]),MM(best[2]))); q.SetLayer(pcbnew.B_SilkS); q.SetTextSize(pcbnew.VECTOR2I(MM(.8),MM(1.0))); q.SetTextThickness(MM(.15)); q.SetMirrored(True); q.SetTextAngleDegrees(best[3]); b.Add(q); b.Save(p)
