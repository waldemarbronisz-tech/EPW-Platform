import cadquery as cq, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, json
s=cq.importers.importStep('/home/claude/gainta/src/User Library-GAINTA_D9MG.STEP'); S=s.solids().vals()
def przekroj(k,z):
    r=cq.Workplane('XY',origin=(80,45,z)).rect(220,140).extrude(.001).val().intersect(k); return [f for f in r.Faces() if abs(f.normalAt().z)>.99 and f.normalAt().z>0]
def dz(ax,ff,c):
    for f in ff:
        for w in [f.outerWire()]+f.innerWires():
            for e in w.Edges():
                p=[e.positionAt(t/8) for t in range(9)] if e.geomType()!='LINE' else [e.startPoint(),e.endPoint()]; ax.plot([q.x for q in p],[q.y for q in p],c,lw=.8)
if __name__=='__main__':
    Z=[(12.4,'korpus'),(20,'korpus'),(44,'korpus'),(47.5,'korpus'),(50,'korpus'),(53.5,'pokrywa')]
    fig,A=plt.subplots(3,2,figsize=(24,20))
    for (z,n),a in zip(Z,A.flat):
        a.set_title('z=%s %s'%(z,n)); dz(a,przekroj(S[2],z),'b'); 
        if z>52: dz(a,przekroj(S[6],z),'r')
        a.set_aspect('equal'); a.grid(alpha=.4); a.set_xticks(range(0,161,10)); a.set_yticks(range(0,91,10))
    plt.tight_layout(); plt.savefig('/tmp/prz.png',dpi=80)
