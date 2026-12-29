"""Bilans miejsca: suma obrysów montażowych (courtyard) z netlisty wobec wolnej powierzchni płytek D9MG."""
import re, os
W = "/home/claude/work/revp"


def wym(fp):
    l, n = fp.split(":"); t = open("lib/EPW.pretty/%s.kicad_mod" % n if l == "EPW" else "/usr/share/kicad/footprints/%s.pretty/%s.kicad_mod" % (l, n), encoding="utf-8").read()
    X, Y = [], []
    for ln in t.split("\n"):
        if "F.CrtYd" in ln:
            for x, y in re.findall(r"\((?:start|end|xy) ([-\d.]+) ([-\d.]+)\)", ln):
                X.append(float(x)); Y.append(float(y))
    if not X:
        i = t.find("CrtYd"); q = re.findall(r"\((?:start|end|xy) ([-\d.]+) ([-\d.]+)\)", t); X = [float(a) for a, _ in q]; Y = [float(b) for _, b in q]
    return (max(X) - min(X)) * (max(Y) - min(Y))


for prj, wolne in (("EPM01", 156.2 * 86.9 - 2 * 6 * 0 - 2 * 156.2 * 11.5), ("FRONT05", 155.6 * 46.0)):
    t = open("%s/%s.net" % (W, prj), encoding="utf-8").read(); s = 0; w = {}
    for b in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
        r = re.search(r'\(ref "([^"]+)"', b)[1]; fp = re.search(r'\(footprint "([^"]*)"', b)[1]
        if r[0] == "X" and prj == "EPM01":
            continue
        a = wym(fp); s += a; k = r[0]; w[k] = w.get(k, 0) + a
    print(prj, "obrysy %.0f mm2, wolne na jednej stronie %.0f mm2, wypełnienie %.0f %%" % (s, wolne, 100 * s / wolne), {k: round(v) for k, v in sorted(w.items(), key=lambda q: -q[1])})
