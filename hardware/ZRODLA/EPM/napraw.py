"""Naprawa lokalna: sieci z kłopotem i ich sąsiedzi prowadzeni od nowa, reszta tras zostaje. napraw.py R IT sieć [sieć...]"""
import json, sys
import pcbnew
import tras_epm01 as T
import skladaj as sk
from trasa import trasuj
import plac_epm01 as pl
from shapely.geometry import LineString
from shapely.ops import unary_union
R, IT, zle = float(sys.argv[1]), int(sys.argv[2]), set(sys.argv[3:])
w = json.load(open("epm01_revB_pomiar.json")); b = pcbnew.LoadBoard(T.PCB)
for x in list(b.GetTracks()) + list(b.Zones()): b.Delete(x)
T.dociagnij(b); T.reczne(b); g = lambda q: LineString([(q[3], q[4]), (q[5] + 1e-6, q[6])])
z = unary_union([g(q) for q in w if q[0] in zle]).buffer(R) if R < 90 else None
pads = [(p.GetNetname(), p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in b.GetPads() if p.GetNetname() in zle]
from shapely.geometry import Point
pz = unary_union([Point(x, y).buffer(R) for _, x, y in pads]); z = pz.union(z) if z is not None else pz
duze = {T.GM, T.V5M} - zle
if ":" in sys.argv[3]:                                 # x:y zamiast nazw sieci: tylko otoczenie punktu
    zle = set(); z = Point(*map(float, sys.argv[3].split(":"))).buffer(R)
S = {q[0] for q in w if g(q).intersects(z)} - duze | zle; print("od nowa:", len(S), sorted(T.K(n) for n in S))
sk.tory(b, [q for q in w if q[0] not in S])
sk.tory(b, json.load(open("epm01_revB_logika.json")))
n, k = trasuj(b, T.W, T.H, T.LY, [("naprawa", sorted(S), pl.M_TR, {})], T.szer, T.odst, iters=IT)
print("kłopoty:", k)
json.dump([q for q in w if q[0] not in S] + [q for q in n if q[0] not in k], open("/tmp/czesc.json", "w"))
if not k: json.dump([q for q in w if q[0] not in S] + n, open("epm01_revB_pomiar.json", "w")); print("ZAPISANE")
