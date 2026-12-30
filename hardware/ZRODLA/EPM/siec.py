"""Netlisty obu płytek i przypisanie sieci do stref izolacji (dla rozmieszczania i prowadzenia ścieżek)."""
import re

import os
W = os.environ.get("EPW_W", "/home/claude/work/revq")


class Plyta:
    def __init__(self, prj):
        self.prj, self.dir = prj, "%s/%s" % (W, prj)
        t = open("%s/%s.net" % (W, prj), encoding="utf-8").read()
        self.comps, self.nets, self.p2n = {}, {}, {}
        for b in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
            self.comps[re.search(r'\(ref "([^"]+)"', b)[1]] = dict(value=re.search(r'\(value "([^"]*)"', b)[1], fp=re.search(r'\(footprint "([^"]*)"', b)[1], dnp='(property (name "dnp"))' in b)
        for b in re.split(r"\n    \(net \(code ", t[t.index("(nets"):])[1:]:
            nm = re.search(r'\(name "([^"]*)"', b)[1]; self.nets[nm] = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', b)
            for r, p in self.nets[nm]:
                self.p2n[(r, p)] = nm
        self.st = {}
        if prj == "EPM01":
            BAR = {"U601", "U602", "U603", "PS501", "C507", "PS401", "U401"}
            sas = {}
            for nm, nd in self.nets.items():
                for r, _ in nd:
                    sas.setdefault(r, set()).add(nm)

            def obszar(start, stop=()):
                s, k = set(), [start]
                while k:
                    n = k.pop()
                    if n in s or "unconnected" in n:
                        continue
                    s.add(n)
                    for r, _ in self.nets[n]:
                        if r not in BAR and r[0] != "X" and r not in stop:
                            k += list(sas[r] - s)
                return s
            hv = {r for r, c in self.comps.items() if c["value"] in ("820k", "205k")}
            for st, n in (("M", self.of("U501", 2)), ("L", self.of("U202", 2)), ("R", self.of("U401", 9))):
                for q in obszar(n, hv):
                    self.st[q] = st
            for q in self.nets:                       # styki wyłączające: do 250 V AC, każdy osobno
                if re.fullmatch(r"K[12][AB]", q.split("/")[-1]): self.st[q] = q.split("/")[-1]
            for r in sorted(hv):                      # węzły dzielników: HV przy zacisku, HV2 dalej niż połowa napięcia, N przewód neutralny
                k = int(r[1:]) % 10; n_ = int(r[1:]) // 10 in (113, 121)
                self.st[self.of(r, 1)] = ("N" if k <= 5 else "HV2") if n_ else ("HV" if k <= 4 else "HV2")

    def of(self, r, p):
        return self.p2n.get((r, str(p)))

    def zone(self, n):
        return self.st.get(n)
