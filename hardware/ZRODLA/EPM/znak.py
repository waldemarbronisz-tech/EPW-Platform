import re
import pcbnew
from skladaj import MM, V


def logo(r, x, y, k, ly=pcbnew.F_SilkS):
    """Znak EPW z pikseli (wariant A: dioda w E = wejścia, w W = wyjścia); siatka 28 x 8."""
    M = "M1 0h6v1h-6zM0 1h7v1h-7zM0 2h2v1h-2zM0 3h6v2h-6zM0 5h2v1h-2zM0 6h7v1h-7zM1 7h6v1h-6zM9 0h6v1h-6zM9 1h7v1h-7zM9 2h2v2h-2zM14 2h2v2h-2zM9 4h7v1h-7zM9 5h6v1h-6zM9 6h2v2h-2zM18 0h2v6h-2zM26 0h2v6h-2zM22 3h2v2h-2zM21 5h4v1h-4zM18 6h10v1h-10zM19 7h3v1h-3zM24 7h3v1h-3z"
    for a, b_, w, h in re.findall(r"M(\d+) (\d+)h(\d+)v(\d+)h-\d+z", M):
        a, b_, w, h = map(int, (a, b_, w, h))
        s = pcbnew.PCB_SHAPE(r.b, pcbnew.SHAPE_T_RECT)
        s.SetStart(V(x + a * k, y + b_ * k)); s.SetEnd(V(x + (a + w) * k, y + (b_ + h) * k)); s.SetFilled(True); s.SetWidth(0); s.SetLayer(ly)
        r.b.Add(s)
