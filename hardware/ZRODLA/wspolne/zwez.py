"""EPM01: ścieżki szersze niż 0,2 mm, które mają do obcej miedzi 0,15-0,19 mm, zwężone do pełnych 0,19; przelotki jednej sieci bliżej niż 0,25 mm otwór-otwór scalone. zwez.py <pcb>"""
import math, sys
sys.path.insert(0, "/home/claude/revn/gen")
import pcbnew, skladaj as sk
from shapely.geometry import LineString
from shapely.strtree import STRtree
p = sys.argv[1]; b = pcbnew.LoadBoard(p); LY = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
el = sk.miedz(b, LY, False); tr = STRtree([e[2] for e in el]); n = 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T or t.GetWidth() < 210000: continue
    s, e = t.GetStart(), t.GetEnd(); ln = LineString([(s.x / 1e6, s.y / 1e6), (e.x / 1e6 + 1e-6, e.y / 1e6)]); w = t.GetWidth() / 1e6; m = w
    for i in tr.query(ln.buffer(w / 2 + 0.2)):
        q = el[int(i)]
        if t.GetLayer() in q[0] and q[1] != t.GetNetname(): m = min(m, 2 * (ln.distance(q[2]) - 0.196))
    if 0.15 <= m < w - 1e-4: t.SetWidth(int(m * 1000) * 1000); n += 1
print("zwężone:", n); b.Save(p)
