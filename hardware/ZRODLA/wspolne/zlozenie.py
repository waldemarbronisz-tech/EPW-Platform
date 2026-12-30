"""Złożenie inżynierskie: obudowa + płytki (STEP z KiCada) w jednym pliku STEP na urządzenie. zlozenie.py <m3d> <cad> <paczka>"""
import os, sys
import cadquery as cq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obudowa as ob
UR = {"CORE": ("CORE01", "FRONT01", 84.2, "01_CORE"), "ADA": ("ADA01", "FRONT02", 0, "02_ADA"), "KARIS-8": ("KARIS01", "FRONT03", 0, "03_KARIS"), "ADA Secure": ("SEC01", "FRONT04", 0, "04_ADA_SECURE"), "EPM": ("EPM01", "FRONT05", 0, "05_EPM")}
m, c, out = sys.argv[1:4]
for u, (g, f, dx, kat) in UR.items():
    o = ob.OBUD[ob.TYP[u]]; px, py = o["plytka"]; a = cq.Assembly(name="EPW_" + u.replace(" ", "_"))
    for k, s in ob.czesci(ob.TYP[u], ob.WYC[u]).items(): a.add(s, name=k, color=cq.Color(.85, .92, .95, .35) if k == "pokrywa" else cq.Color(.6, .62, .63))
    a.add(cq.importers.importStep("%s/%s.step" % (m, g)), name=g, loc=cq.Location((px + dx, -py, ob.ZPCB)), color=cq.Color(.1, .4, .25)); a.add(cq.importers.importStep("%s/%s.step" % (m, f)), name=f, loc=cq.Location((px + o["front"][0], -(py + o["front"][1]), ob.ZF)), color=cq.Color(.1, .4, .25))
    d = "%s/%s/3D" % (out, kat); os.makedirs(d, exist_ok=True); a.save("%s/EPW_%s_zlozenie.step" % (d, u.replace(" ", "_")), "STEP"); print(u, flush=True)
