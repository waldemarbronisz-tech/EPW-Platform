"""Poprawki po recenzji wymiarów: obrys z zapasem na frezowanie, otwory frontów 2,5 mm z odsuniętą miedzią, ostrzeżenia przy stykach. recenzja.py <katalog projektu>"""
import math,os,sys,pcbnew
d=sys.argv[1].rstrip('/'); n=os.path.basename(d); p=d+'/%s.kicad_pcb'%n; b=pcbnew.LoadBoard(p); MM=pcbnew.FromMM; V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
e=[q for q in b.GetDrawings() if q.GetLayer()==pcbnew.Edge_Cuts]
X=[c.x for q in e for c in (q.GetStart(),q.GetEnd())]; Y=[c.y for q in e for c in (q.GetStart(),q.GetEnd())]; x0,x1,y0,y1=min(X),max(X),min(Y),max(Y)
print(n,'obrys przed',(x1-x0)/1e6,(y1-y0)/1e6)
if n[:5]!='FRONT':
    dx=(0,150000) if n=='CORE01' else (100000,100000); dy=((y1-y0)-86600000)//2
    if abs((x1-x0)/1e6-155.9)>.06 or n in('CORE01','KARIS01'):
        if n not in('CORE01','KARIS01'): dx=(((x1-x0)-155900000)//2,)*2
        mx={x0:x0+dx[0],x1:x1-dx[1]}; my={y0:y0+dy,y1:y1-dy}
        for q in e:
            s,t=q.GetStart(),q.GetEnd(); q.SetStart(pcbnew.VECTOR2I(mx.get(s.x,s.x),my.get(s.y,s.y))); q.SetEnd(pcbnew.VECTOR2I(mx.get(t.x,t.x),my.get(t.y,t.y)))
else:
    for f in list(b.GetFootprints()):
        if 'MountingHole' in f.GetFPIDAsString():
            for q in f.Pads():
                q.SetDrillSize(pcbnew.VECTOR2I(MM(2.5),MM(2.5))); q.SetSize(pcbnew.VECTOR2I(MM(2.5),MM(2.5)))
            import re
            lb=[d+'/lib/'+q for q in os.listdir(d+'/lib') if q.endswith('.pretty') and os.path.exists(d+'/lib/'+q+'/%s.kicad_mod'%f.GetFPID().GetLibItemName())]
            if lb and '2.5mm_EPW' not in f.GetFPIDAsString():
                o_=lb[0]+'/%s.kicad_mod'%f.GetFPID().GetLibItemName(); t_=open(o_,encoding='utf-8').read(); nn='MountingHole_2.5mm_EPW'; t_=t_.replace(str(f.GetFPID().GetLibItemName()),nn); t_=re.sub(r'(pad "" np_thru_hole circle \(at 0 0\) )\(size 2\.7 2\.7\) \(drill 2\.7\)',r'\1(size 2.5 2.5) (drill 2.5)',t_); open(lb[0]+'/%s.kicad_mod'%nn,'w',encoding='utf-8').write(t_); f.SetFPID(pcbnew.LIB_ID(os.path.basename(lb[0])[:-7],nn))
            if any(q.GetIsRuleArea() and q.Outline().Outline(0).BBox().Contains(f.GetPosition()) for q in b.Zones() if q.GetIsRuleArea()): continue
            z=pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
            z.SetLayerSet(pcbnew.LSET.AllCuMask(b.GetCopperLayerCount())); o=z.Outline(); o.NewOutline(); c=f.GetPosition()
            for k in range(32): o.Append(int(c.x+MM(2.75)*math.cos(k*math.pi/16)),int(c.y+MM(2.75)*math.sin(k*math.pi/16)))
            b.Add(z)
def napis(s,x,y,size=1.0,a=0):
    q=pcbnew.PCB_TEXT(b); q.SetText(s); q.SetPosition(V(x,y)); q.SetLayer(pcbnew.F_SilkS); q.SetTextSize(V(size,size)); q.SetTextThickness(MM(.15)); q.SetTextAngleDegrees(a); b.Add(q)
G={'SEC01':(144.0,75.3,0),'CORE01':None}.get(n)
if n in('SEC01','CORE01'):
    # wolne miejsce na napis: szukane przy przekaźniku
    rel=[f for f in b.GetFootprints() if 'G6K' in f.GetFPIDAsString()]; cx=sum(f.GetPosition().x for f in rel)/len(rel)/1e6; cy=sum(f.GetPosition().y for f in rel)/len(rel)/1e6
    zaj=[]
    for f in b.GetFootprints():
        if not f.IsFlipped():
            q=f.GetBoundingBox(False,False); zaj.append((q.GetLeft()/1e6,q.GetTop()/1e6,q.GetRight()/1e6,q.GetBottom()/1e6))
            if f.Reference().IsVisible() and f.Reference().GetLayer()==pcbnew.F_SilkS: q=f.Reference().GetBoundingBox(); zaj.append((q.GetLeft()/1e6,q.GetTop()/1e6,q.GetRight()/1e6,q.GetBottom()/1e6))
    for q in b.GetDrawings():
        if q.GetLayer()==pcbnew.F_SilkS: q=q.GetBoundingBox(); zaj.append((q.GetLeft()/1e6,q.GetTop()/1e6,q.GetRight()/1e6,q.GetBottom()/1e6))
    best=None
    for s,h in (('MAX 30 V DC, NIE 230 V',.9),('MAX 30V DC\nNIE 230V',.9),('MAX 30V DC\nNIE 230V',.8)):
        w=max(len(l) for l in s.split('\n'))*h*.95+.4; hh=h*1.7*len(s.split('\n'))+.3
        for a in (0,90):
            W,H=(w,hh) if a==0 else (hh,w)
            for i in range(-100,101):
                for j in range(-100,101):
                    x,y=cx+i*.25,cy+j*.25; r=math.hypot(i,j)*.25
                    if r<25 and (best is None or r<best[0]) and x0/1e6+1<x-W/2 and x+W/2<x1/1e6-1 and y0/1e6+1<y-H/2 and y+H/2<y1/1e6-1 and not any(x-W/2<q[2] and x+W/2>q[0] and y-H/2<q[3] and y+H/2>q[1] for q in zaj): best=(r,s,h,x,y,a)
        if best: break
    print('napis',best)
    if best: napis(best[1],best[3],best[4],best[2],best[5])
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(p)
