"""Kolizje gotowych tras EPM01 (ścieżki, przelotki, pola, tory ręczne) bez składania płytki."""
import json,sys
import tras_epm01 as T, skladaj as sk, pcbnew
from shapely.geometry import LineString,Point
from shapely.strtree import STRtree
w=json.load(open('epm01_revB_pomiar.json'))+json.load(open('epm01_revB_logika.json')); g=[]
for q in w: g.append((Point(q[3],q[4]).buffer(.25) if q[1]<0 else LineString([(q[3],q[4]),(q[5]+1e-6,q[6])]).buffer(q[2]/2),q[0],None if q[1]<0 else {q[1]}))
b=pcbnew.LoadBoard(T.PCB)
for x in list(b.GetTracks())+list(b.Zones()): b.Delete(x)
T.dociagnij(b); T.reczne(b)
L=[(e[2],e[1],e[0]) for e in sk.miedz(b,[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.In3_Cu,pcbnew.In4_Cu,pcbnew.B_Cu],False)]+g
t=STRtree([l[0] for l in L]); zl={}
for i,k in zip(*t.query([l[0] for l in L],predicate='dwithin',distance=.14)):
    if i<k and L[i][1]!=L[k][1] and L[i][1] and L[k][1] and (L[i][2] is None or L[k][2] is None or set(L[i][2])&set(L[k][2])): zl.setdefault((L[i][1],L[k][1]),[]).append(tuple(round(v,1) for v in L[k][0].centroid.coords[0]))
for k,v in zl.items(): print(k,v[:3])
