"""Kolizje płytek CORE, ADA, ADA Secure i EPM z obudową D9MG wg modelu 3D zmierzonego na sztuce (3D ContentCentral 815685). kol2.py <m3d>"""
import sys; sys.path.insert(0,'/home/claude/fin2/gen'); sys.path.insert(0,'/home/claude/gainta')
import kolizje as K, obudowa as ob
Y=90.5; X=160.0
def lustro(b): return (b[0],Y-b[4],b[2],b[3],Y-b[1],b[5])
def model(tul=3.5):
    w=[]; a=lambda n,*b: w.append((n,lustro(b)))
    a('dno',4,4,0,156,86.5,7.2)
    for b in ((2,2,0,4,88.5,9.8),(156,2,0,158,88.5,9.8),(2,2,0,158,4,9.8),(2,86.5,0,158,88.5,9.8)): a('rant podstawy',*b)
    a('bok',0,0,7.2,1.6,Y,55.4); a('bok',158.4,0,7.2,X,Y,55.4)
    for y0,y1 in ((0,1.8),(Y-1.8,Y)): a('ściana czołowa',0,y0,7.2,X,y1,13.2)
    for s in (0,1):
        f=(lambda y0,y1:(y0,y1)) if not s else (lambda y0,y1:(Y-y1,Y-y0))
        def q(n,x0,y0,z0,x1,y1,z1): c=f(y0,y1); a(n,x0,c[0],z0,x1,c[1],z1)
        for x0,x1 in ((1.6,4.2),(155.8,158.4)): q('ząb przy boku',x0,14.3,11.7,x1,15.9,26.2)
        for xc in (53.2,106.8):
            q('ścianka pól, stopka',xc-3.6,14.3,11.7,xc+3.6,15.9,26.2); q('ścianka pól, środek',xc-1.25,1.8,11.7,xc+1.25,15.9,26.2); q('ścianka pól, czoło',xc-3.9,0,13.2,xc+3.9,1.8,26.2)
        q('ściana środkowa',0,14.3,26.2,X,15.9,48.2); q('półka',0,14.3,46.8,X,24,48.2); q('szyjka',0,22.4,46.8,X,24,57.8)
        for xc in (35,125): q('żeberko pod półką',xc-1.2,16.1,45.1,xc+1.2,23.5,46.8)
        for xc in (5,80,155): q('słupek pozycji B',xc-1.25,16.75,42.2,xc+1.25,19.25,46.8)
        for i,xc in enumerate((26.4,80,133.6)):
            q('osłona, wierzch',xc-26.4,0,31.1,xc+26.4,13.9,32.7)
    for x,y,r in [(4.5,26,1.5),(4.5,64.5,1.5),(155.5,26,1.5),(155.5,64.5,1.5)]+[(30,64.5,1),(73,64.5,1),(109.8,64.5,1),(50.2,26,1),(87,26,1),(130,26,1)]: a('słupek frontu' if r>1 else 'mały słupek frontu',x-r,y-r,48.5,x+r,y+r,53.8)
    a('pokrywa',4.5,26,55.4,155.5,64.5,57.9)
    for b in ((1.6,24,158.4,26),(1.6,64.5,158.4,66.5),(1.6,24,4.5,66.5),(155.5,24,158.4,66.5)): a('ramka okna',b[0],b[1],53.8,b[2],b[3],55.4)
    for xc in BELKI: a('belka okna',xc-1.85,26,53.8,xc+1.85,64.5,55.4)
    return w
BELKI=(27.5,65.0,95.0,132.5)
if __name__=='__main__':
    ZB=10.1; T=float(sys.argv[2]) if len(sys.argv)>2 else 3.5
    for dev,(g,f,dx) in K.UR.items():
        if dev=='KARIS-8': continue
        ox,oy=(X-156.2)/2+dx,(Y-86.9)/2; FW=154.8; fx,fy=(X-FW)/2-.4+.4,(Y-46)/2
        P=K.wczytaj(f'{sys.argv[1]}/{g}.glb'); R=K.wczytaj(f'{sys.argv[1]}/{f}.glb'); fz=48.5-T-1.6
        # układ płytki w pliku = współrzędne KiCada; front: środek z obrysu
        lam=[v for k,v in R.items() if k.startswith('=>') or 'PCB' in k or 'soldermask' in k.lower()]
        xs=min(v[0] for v in lam),max(v[3] for v in lam); ys=min(v[1] for v in lam),max(v[4] for v in lam); fx=X/2-sum(xs)/2; fy=Y/2-sum(ys)/2
        print('==',dev,'front obrys',xs,ys,'przes',round(fx,2),round(fy,2))
        S=model()
        for nz,D,(px,py,pz) in ((g,P,(ox,oy,ZB)),(f,R,(fx,fy,fz))):
            for k,v in D.items():
                if k.startswith('=>') : continue
                b=[v[0]+px,v[1]+py,v[2]+pz,v[3]+px,v[4]+py,v[5]+pz]
                for n,c in S:
                    if K.styk(b,c): print('  ',nz,k,'|',n,'| nakładanie',[round(min(b[i+3],c[i+3])-max(b[i],c[i]),2) for i in range(3)],'część',[round(q,1) for q in b])
