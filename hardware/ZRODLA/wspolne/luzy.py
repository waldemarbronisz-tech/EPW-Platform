import sys; sys.path.insert(0,'/home/claude/gainta'); from kol2 import *
import pcbnew
T=float(sys.argv[1]); M='/home/claude/fin2/m3d'; KK='/home/claude/fin2/k'
BLK=lambda x:min(abs(x-c) for c in BELKI)
for dev,(g,f,dx) in K.UR.items():
    if dev=='KARIS-8': continue
    print('==',dev); S=model(); ox,oy=1.9+dx,1.8
    for nz,(px,py,pz) in ((g,(ox,oy,10.1)),(f,(2.2,22.25,48.5-T-1.6))):
        D=K.wczytaj(f'{M}/{nz}.glb')
        for k,v in D.items():
            if k.startswith('=>'): continue
            z0=max(v[2],1.6) if (v[5]>1.7) else v[2]                      # część od góry: korpus nad laminatem
            b=[v[0]+px,v[1]+py,z0+pz,v[3]+px,v[4]+py,v[5]+pz]
            m=min((K.luz(b,c),n) for n,c in S if n not in('dno',))
            if m[0]<0.8: print('  luz %.2f'%m[0],nz,k,m[1],[round(q,1) for q in b])
        lam=[1.9+dx,1.8,10.1,1.9+dx+156.1,88.6,11.7] if nz==g else [2.6,22.25,pz,157.4,68.25,pz+1.6]
        print('  laminat',nz,sorted((round(K.luz(lam,c),2),n) for n,c in S)[:6])
        b=pcbnew.LoadBoard(f'{KK}/{nz}/{nz}.kicad_pcb')
        # nóżki i miedź przy rancie i dnie
        if nz==g:
            for F in b.GetFootprints():
                for p in F.Pads():
                    q=p.GetPosition(); X0,Y0=q.x/1e6+ox,q.y/1e6+oy
                    if p.GetDrillSize().x and p.GetNumber() and (X0<4.8 or X0>155.2 or Y0<4.8 or Y0>85.7): print('  nóżka nad rantem',F.GetReference(),p.GetNumber(),round(X0,1),round(Y0,1))
                if F.IsFlipped():
                    bb=F.GetBoundingBox(False,False); 
                    if bb.GetLeft()/1e6+ox<4.2 or bb.GetRight()/1e6+ox>155.8 or bb.GetTop()/1e6+oy<4.2 or bb.GetBottom()/1e6+oy>86.3: print('  część od spodu nad rantem',F.GetReference())
        else:
            for F in b.GetFootprints():
                n=F.GetFPIDAsString()
                if 'LED' in n and not F.IsFlipped():
                    q=F.GetPosition(); X0,Y0=q.x/1e6+2.2,q.y/1e6+22.25
                    if BLK(X0)<1.85+1.2 or not(5.5<X0<154.5 and 27<Y0<63.5): print('  dioda przy ramce/belce',F.GetReference(),F.GetValue(),round(X0,1),round(Y0,1),'do osi belki %.1f'%BLK(X0))
            for t in b.GetDrawings():
                if t.GetClass() in('PTEXT','PCB_TEXT') and t.GetLayer()==pcbnew.F_SilkS:
                    r=t.GetBoundingBox(); x0,x1,y0,y1=r.GetLeft()/1e6+2.2,r.GetRight()/1e6+2.2,r.GetTop()/1e6+22.25,r.GetBottom()/1e6+22.25
                    h=[c for c in BELKI if x0<c+1.85 and x1>c-1.85]
                    if h or x0<4.5 or x1>155.5 or y0<26 or y1>64.5: print('  napis zasłonięty',t.GetText(),[round(q,1) for q in(x0,x1,y0,y1)],h)
