"""Każda nóżka z netlisty wobec sieci pola na płytce. zgodnosc.py <katalog projektów> <płytki...>"""
import re, subprocess, sys, pcbnew
for n in sys.argv[2:]:
    d = sys.argv[1] + "/" + n; subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", "/tmp/zg.net", "%s/%s.kicad_sch" % (d, n)], check=True, capture_output=True); t = open("/tmp/zg.net", encoding="utf-8").read(); N = {}
    for b in re.split(r"\n    \(net \(code ", t[t.index("(nets"):])[1:]:
        s = re.search(r'\(name "([^"]*)"', b)[1]
        for r, p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', b): N[(r, p)] = s
    b = pcbnew.LoadBoard("%s/%s.kicad_pcb" % (d, n)); P = {}
    for f in b.GetFootprints():
        for q in f.Pads():
            if q.GetNumber(): P.setdefault((f.GetReference(), q.GetNumber()), set()).add(q.GetNetname())
    zle = [(k, v, P.get(k)) for k, v in N.items() if P.get(k) != {v}]
    print("%s: %d z %d, od spodu %d %s" % (n, len(N) - len(zle), len(N), sum(f.IsFlipped() for f in b.GetFootprints()), zle[:4]))
