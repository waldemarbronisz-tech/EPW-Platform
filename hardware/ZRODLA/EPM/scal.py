"""scal.py <układ z dobrą stroną 24 V> <układ z dobrą stroną pomiarową> <wynik>: strony bariery są niezależne, więc można je dobierać osobno."""
import sys, pcbnew
from siec import Plyta
P = Plyta("EPM01"); l, m = pcbnew.LoadBoard(sys.argv[1]), pcbnew.LoadBoard(sys.argv[2]); n = 0
for f in m.GetFootprints():
    r = f.GetReference(); z = {P.zone(P.of(r, p.GetNumber())) for p in f.Pads() if P.of(r, p.GetNumber())} - {None}
    if z and z <= {"L", "R"}:
        q = l.FindFootprintByReference(r)
        if f.IsFlipped() != q.IsFlipped(): f.Flip(f.GetPosition(), False)
        f.SetOrientation(q.GetOrientation()); f.SetPosition(q.GetPosition()); n += 1
m.Save(sys.argv[3]); print("przeniesione", n)
