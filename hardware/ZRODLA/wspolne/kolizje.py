"""Kontrola kolizji i luzów: bryły części z eksportu KiCada (GLB) względem ścian obudowy i drugiej płytki. kolizje.py <m3d> <raport.md>"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, mathutils
import obudowa as ob
UR = {"CORE": ("CORE01", "FRONT01", 84.2), "ADA": ("ADA01", "FRONT02", 0), "KARIS-8": ("KARIS01", "FRONT03", 0), "ADA Secure": ("SEC01", "FRONT04", 0), "EPM": ("EPM01", "FRONT05", 0)}

def wczytaj(p):
    """[(oznaczenie, x0, y0, z0, x1, y1, z1)] w mm, y w dół, z od spodu laminatu; osobno zakres laminatu"""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=p); r = {}; bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        q = o; nm = o.name
        while q.parent: nm = q.name; q = q.parent
        c = [o.matrix_world @ mathutils.Vector(v) for v in o.bound_box]; b = [min(v.x for v in c), min(-v.y for v in c), min(v.z for v in c), max(v.x for v in c), max(-v.y for v in c), max(v.z for v in c)]
        k = nm.split(".")[0]; a = r.get(k); r[k] = b if a is None else [min(a[i], b[i]) for i in range(3)] + [max(a[i], b[i]) for i in range(3, 6)]
    return {k: [round(v * 1000, 2) for v in b] for k, b in r.items()}

def styk(a, b): return all(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) > 0.05 for i in range(3))
def luz(a, b): return sum(max(0, b[i] - a[i + 3], a[i] - b[i + 3]) ** 2 for i in range(3)) ** .5

def sciany(dev):
    o = ob.TYP[dev]; p = ob.pudla(o); d = ob.OBUD[o]; r = [(k, b) for k in p for b in p[k]]
    for i in range(d["pola"]):                          # osłony: ścianka górna i czoło (otworów na śruby nie liczę)
        xc = d["plytka"][0] + 5.0 + 4 * 5.08 + i * 52.8
        for y0, y1, c0, c1 in ((0, 13.9, 0, 1.6), (ob.Y - 13.9, ob.Y, ob.Y - 1.6, ob.Y)): r += [("osłona, wierzch", (xc - 26.3, y0, 30.9, xc + 26.3, y1, 32.5)), ("osłona, czoło", (xc - 26.3, c0, 22.6, xc + 26.3, c1, 30.9))]
    for c in ob.WYC[dev]:                               # wycięcia: ścianę dzielę na część przed i za wycięciem
        n = []
        for k, b in r:
            if not styk(b, c): n.append((k, b)); continue
            b = list(b)
            for i in range(3):
                if b[i] < c[i]: q = list(b); q[i + 3] = c[i]; n.append((k, tuple(q))); b[i] = c[i]
                if b[i + 3] > c[i + 3]: q = list(b); q[i] = c[i + 3]; n.append((k, tuple(q))); b[i + 3] = c[i + 3]
        r = n
    return r


if __name__ == "__main__":
    m3d, rap = sys.argv[1:3]; L = ["# Kontrola kolizji i luzów\n", "Bryły części: prostopadłościany z eksportu 3D KiCada 9. Ściany obudowy: `obudowa.py`. **Wynik jest tak dobry jak wymiary obudowy**: pozycje „ze skali” i „PRZYJĘTE” trzeba zmierzyć na sztuce.\n",
        "| Wymiar obudowy | mm | Pochodzenie |\n|---|---|---|"] + ["| %s | %s | %s |" % (k, str(v[0]).replace(".", ","), v[1]) for k, v in ob.WYM.items()]; ile = {}
    for dev, (g, f, dx) in UR.items():
        if not os.path.exists("%s/%s.glb" % (m3d, g)): print("brak", g); continue
        d = ob.OBUD[ob.TYP[dev]]; px, py = d["plytka"]; ox, oy, oz = (px + dx, py, ob.ZPCB); fx, fy, fz = px + d["front"][0], py + d["front"][1], ob.ZF
        G = {k: [v[0] + ox, v[1] + oy, v[2] + oz, v[3] + ox, v[4] + oy, v[5] + oz] for k, v in wczytaj("%s/%s.glb" % (m3d, g)).items()}; R = {k: [v[0] + fx, v[1] + fy, v[2] + fz, v[3] + fx, v[4] + fy, v[5] + fz] for k, v in wczytaj("%s/%s.glb" % (m3d, f)).items()}
        S = sciany(dev); kol, tez = [], []; bez = lambda D: {k: v for k, v in D.items() if not k.startswith("=>")}
        for nz, D in ((g, bez(G)), (f, bez(R))):
            for k, v in D.items():
                for n, b in S:
                    if styk(v, b): kol.append((nz, k, n, [round(min(v[i + 3], b[i + 3]) - max(v[i], b[i]), 1) for i in range(3)]))
        lam = [px + dx, py, ob.ZPCB, px + dx + (71.8 if dev == "CORE" else 156.1 if d["L"] > 120 else 102.7), py + 86.8, ob.ZTOP]; laf = [fx, fy, fz, fx + (155.6 if d["L"] > 120 else 101.4), fy + 46, fz + 1.6]
        for n, b in S:
            for nz, q in (("laminat " + g, lam), ("laminat " + f, laf)):
                if styk(q, b): kol.append((nz, "-", n, [round(min(q[i + 3], b[i + 3]) - max(q[i], b[i]), 1) for i in range(3)]))
        for k, v in bez(R).items():
            for q, u in bez(G).items():
                if styk(v, u): kol.append((f, k, "%s na %s" % (q, g), [round(min(v[i + 3], u[i + 3]) - max(v[i], u[i]), 1) for i in range(3)]))
        top = sorted(((round(v[5] - ob.ZTOP, 1), k) for k, v in bez(G).items()), reverse=True)[:4]; nis = min(bez(R).values(), key=lambda v: v[2])[2]; pod = min(v[2] for v in bez(G).values()) - ob.ZD
        pf = min((fz - v[5], k) for k, v in bez(G).items() if v[4] > fy and v[1] < fy + 46)
        L += ["\n## EPW %s (%s, %s + %s)\n" % (dev, ob.TYP[dev], g, f), "- najwyższe części płytki głównej nad laminatem: " + ", ".join("%s %s mm" % (k, str(h).replace(".", ",")) for h, k in top), "- najmniejszy luz pod laminatem frontu: %.1f mm (%s)" % pf, "- luz najniższej końcówki nad dnem: %.1f mm" % pod, "- kolizje: **%d**" % len(kol)] + (["\n| Płytka | Część | Z czym | Nakładanie x / y / z, mm |\n|---|---|---|---|"] + ["| %s | %s | %s | %s |" % (a, c, n, " / ".join(str(q).replace(".", ",") for q in z)) for a, c, n, z in kol] if kol else [])
        ile[dev] = len(kol); print(dev, len(kol), kol[:14], flush=True)
    open(rap, "w", encoding="utf-8").write("\n".join(L) + "\n")
