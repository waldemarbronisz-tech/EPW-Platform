"""Sceny Blender urządzeń EPW z prawdziwej geometrii: płytki z KiCada (GLB) i obudowy z obudowa.py (STL).
   scena.py buduj <m3d> <cad> <wyjście>            -> pliki .blend urządzeń i rodziny
   scena.py render <plik.blend> <widok> <png> [szer wys próbki]
   Jednostka sceny: 1 = 1 mm. Kolekcje: ENG_* (geometria), MKT_* (tło, światła, napisy reklamowe)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import obudowa as ob

UR = {"CORE": dict(g="CORE01", f="FRONT01", dx=84.2, rev="CORE01 rev. E + FRONT01 rev. B.3", op="STEROWNIK CENTRALNY"), "ADA": dict(g="ADA01", f="FRONT02", dx=0, rev="ADA01 rev. H + FRONT02 rev. C.3", op="16 WEJŚĆ + 16 WYJŚĆ"),
      "KARIS-8": dict(g="KARIS01", f="FRONT03", dx=0, rev="KARIS01 rev. B + FRONT03 rev. A.3", op="8 WEJŚĆ ANALOGOWYCH"), "ADA Secure": dict(g="SEC01", f="FRONT04", dx=0, rev="SEC01 rev. B + FRONT04 rev. A.4", op="24 LINIE CZUJEK"),
      "EPM": dict(g="EPM01", f="FRONT05", dx=0, rev="EPM01 rev. D.1 + FRONT05 rev. D.1", op="POMIAR ENERGII")}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def mat(n, kol, met=0.0, rough=0.5, alfa=1.0, em=0.0, trans=0.0):
    m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*kol, 1); b.inputs["Metallic"].default_value = met; b.inputs["Roughness"].default_value = rough; b.inputs["Alpha"].default_value = alfa
    b.inputs["Transmission Weight"].default_value = trans
    if em: b.inputs["Emission Color"].default_value = (*kol, 1); b.inputs["Emission Strength"].default_value = em
    return m


def kol(n, w=None):
    c = bpy.data.collections.get(n) or bpy.data.collections.new(n)
    if c.name not in [q.name for q in (w or bpy.context.scene.collection).children]: (w or bpy.context.scene.collection).children.link(c)
    return c


def do(o, c):
    for q in list(o.users_collection): q.objects.unlink(o)
    c.objects.link(o)


def plytka(p, nazwa, c):
    """GLB z KiCada: scalone do jednej siatki na część, skala mm, y do góry ekranu dodatnie w głąb zgodnie z KiCadem (-y)."""
    przed = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); nowe = [o for o in bpy.data.objects if o not in przed]; bpy.context.view_layer.update()
    r = bpy.data.objects.new(nazwa, None); c.objects.link(r); gr = {}
    for o in nowe:
        if o.type != "MESH": continue
        q, nm = o, o.name
        while q.parent: nm = q.name; q = q.parent
        gr.setdefault("LAMINAT" if nm.startswith("=>") else nm.split(".")[0], []).append((o, o.matrix_world.copy()))
    puste = [o.name for o in nowe if o.type != "MESH"]
    for nm, l in gr.items():
        for o, w in l: o.parent = None; o.data = o.data.copy() if o.data.users > 1 else o.data; o.matrix_world = w
        bpy.ops.object.select_all(action="DESELECT")
        for o, _ in l: do(o, c); o.select_set(True)
        bpy.context.view_layer.objects.active = l[0][0]
        if len(l) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); o.data.transform(__import__("mathutils").Matrix.Scale(1000, 4)); o.name = "%s_%s" % (nazwa, nm); o.parent = r
    for n in puste: bpy.data.objects.remove(bpy.data.objects[n])
    return r


def stl(p, nazwa, m, c):
    bpy.ops.wm.stl_import(filepath=p); o = bpy.context.view_layer.objects.active; o.name = nazwa; o.data.materials.clear(); o.data.materials.append(m); do(o, c)
    if "oslona" in nazwa: return o                   # triangulacja przy otworach: bez fazy
    b = o.modifiers.new("faza", "BEVEL"); b.width = 0.35; b.segments = 2; b.limit_method = "ANGLE"; b.angle_limit = math.radians(50); return o


def napis(t, x, y, z, s, m, c, rot=(0, 0, 0), al="CENTER"):
    d = bpy.data.curves.new("napis_" + t[:12], "FONT"); d.body = t; d.size = s; d.align_x = al; d.align_y = "CENTER"; d.extrude = 0.02; d.font = bpy.data.fonts.load(FONT, check_existing=True); d.materials.append(m)
    o = bpy.data.objects.new("napis_" + t[:12], d); o.location = (x, y, z); o.rotation_euler = rot; c.objects.link(o); return o


def klocek(n, a, b, m, c, rodz=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(p + q) / 2 for p, q in zip(a, b)]); o = bpy.context.object; o.scale = [q - p for p, q in zip(a, b)]; bpy.ops.object.transform_apply(scale=True); o.name = n; o.data.materials.append(m); do(o, c); o.parent = rodz; return o


def raspberry(c, d):
    """Raspberry Pi 5: bryła uproszczona wg wymiarów płytki 85 x 56 mm; złącza w przybliżeniu (oznaczone w raporcie)."""
    r = bpy.data.objects.new("RaspberryPi5_przyblizony", None); c.objects.link(r); px, py = d["plytka"]; x, y, z = px + 25, py + 0.9, ob.ZD + 4.0
    lam, met, cz, zl = mat("Pi laminat", (.02, .22, .08), rough=.4), mat("blacha", (.75, .76, .78), 1, .3), mat("czarny", (.02, .02, .02), rough=.4), mat("złoto", (.8, .55, .15), 1, .3)
    B = lambda n, x0, y0, z0, x1, y1, z1, m: klocek("Pi_" + n, (x + x0, -(y + y1), z + z0), (x + x1, -(y + y0), z + z1), m, c, r)
    B("plytka", 0, 0, 0, 56, 85, 1.4, lam); B("USB1", 2.5, 70, 1.4, 15.7, 87.5, 17.4, met); B("USB2", 20.5, 70, 1.4, 33.7, 87.5, 17.4, met); B("LAN", 38, 66.5, 1.4, 54, 87.5, 14.9, met)
    B("procesor", 21, 22, 1.4, 38, 39, 3.8, met); B("GPIO", 49.2, 7, 1.4, 54.2, 58, 9.9, cz); B("USB_C", -1, 6.7, 1.4, 6.3, 15.7, 4.6, met); B("HDMI0", -1.2, 22.2, 1.4, 6.5, 29.2, 4.6, met); B("HDMI1", -1.2, 35.6, 1.4, 6.5, 42.6, 4.6, met); B("RP1", 22, 50, 1.4, 34, 62, 2.6, cz)
    return r


def urzadzenie(u, m3d, cad, kor):
    """Buduje jedno urządzenie w punkcie 0; obiekty-rodzice pozwalają rozsuwać warstwy. Zwraca słownik rodziców."""
    d = ob.OBUD[ob.TYP[u]]; q = UR[u]; px, py = d["plytka"]; c = kol("ENG_" + u, kor); co, cg, cf = kol("ENG_%s_obudowa" % u, c), kol("ENG_%s_plytka" % u, c), kol("ENG_%s_front" % u, c)
    szary, jasny, ciem = mat("PC-ABS szary", (.42, .44, .45), rough=.5), mat("PC-ABS osłony", (.34, .36, .37), rough=.5), mat("PA66 ciemny", (.05, .05, .06), rough=.5)
    szklo = mat("pokrywa przezroczysta", (.93, .97, 1), rough=.03, trans=1.0, alfa=1.0); szklo.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.12
    r = {}
    for k in ("baza", "plytka", "korpus", "front", "pokrywa"):
        r[k] = bpy.data.objects.new("%s_%s" % (u, k), None); c.objects.link(r[k])
    k = os.path.join(cad, u.replace(" ", "_"))
    for f in sorted(os.listdir(k)):
        n = f[:-4]; o = stl(os.path.join(k, f), "%s_%s" % (u, n), szklo if n == "pokrywa" else jasny if n.startswith("osl") else ciem if n == "zatrzask" else szary, co)
        o.parent = r["pokrywa"] if n == "pokrywa" else r["baza"] if n in ("podstawa", "zatrzask") else r["korpus"]
    g = plytka("%s/%s.glb" % (m3d, q["g"]), q["g"], cg); g.location = (px + q["dx"], -py, ob.ZPCB); g.parent = r["plytka"]
    f = plytka("%s/%s.glb" % (m3d, q["f"]), q["f"], cf); f.location = (px + d["front"][0], -(py + d["front"][1]), ob.ZF); f.parent = r["front"]
    if u == "CORE": raspberry(cg, d).parent = r["plytka"]
    # napis na korpusie, na skosie przy dolnym rzędzie zacisków
    t = mat("nadruk", (.03, .05, .12), rough=.6); yb = -((ob.Y + 61.6) / 2 - 2.6)
    for tx, x, s, a in (("EPW " + u.upper(), 4, 4.2, "LEFT"), ("BRONISZ LABS", d["L"] - 4, 3.4, "RIGHT")):
        o = napis(tx, x, yb - 1.5, 48.05, s, t, co, al=a); o.location.y = -(ob.Y + 45.1) / 2 - 4.2; o.parent = r["korpus"]
    return r


def swiatlo(n, loc, cel, moc, roz, kolr, c):
    l = bpy.data.lights.new(n, "AREA"); l.energy = moc; l.size = roz; l.color = kolr; o = bpy.data.objects.new(n, l); o.location = loc; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); c.objects.link(o)


def kamera(n, loc, cel, ogn, c):
    k = bpy.data.cameras.new(n); k.lens = ogn; k.clip_end = 20000; k.clip_start = 5; o = bpy.data.objects.new(n, k); o.location = loc; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); c.objects.link(o); return o


def okno98(x, y, z, w, h, tyt, linie, c, rot):
    """Okno w stylu lat 90. jako tło reklamowe (rysunek własny): ramka z fazą, pasek tytułu, trzy przyciski."""
    r = bpy.data.objects.new("okno_" + tyt[:10], None); c.objects.link(r); sz, ja, ci, ni = mat("okno szare", (.52, .52, .52), rough=.8), mat("okno jasne", (.95, .95, .95), rough=.8), mat("okno ciemne", (.1, .1, .1), rough=.8), mat("okno granat", (.0, .01, .22), rough=.6)
    p = lambda n, x0, y0, x1, y1, d, m: klocek(n, (x0, y0, d), (x1, y1, d + .6), m, c, r)
    p("w_cien", 0, 0, w, h, -.8, ci); p("w_swiatlo", 0, 1.2, w - 1.2, h, -.4, ja); p("w_tlo", 1.2, 1.2, w - 1.2, h - 1.2, 0, sz); p("w_pasek", 2.4, h - 13, w - 2.4, h - 2.4, .4, ni)
    for i in range(3): p("w_prz%d" % i, w - 12.5 - 10 * i, h - 11.6, w - 4 - 10 * i, h - 3.8, .8, sz)
    s = napis(tyt, 5, h - 7.8, 1.4, 6.0, ja, c, al="LEFT"); s.parent = r
    p("w_pole", 5, 5, w - 5, h - 17, .4, ja if False else mat("okno pole", (.012, .02, .05), rough=.5))
    for i, (t, k) in enumerate(linie):
        s = napis(t, 9, h - 25 - 9.5 * i, 1.4, 5.6, mat("led " + str(k), k, em=2.2), c, al="LEFT"); s.parent = r
    r.location = (x, y, z); r.rotation_euler = rot; return r


WID = {"przod34": ((-.62, -1.45, 1.05), 62), "tyl34": ((.7, 1.4, 1.0), 62), "gora": ((0, -.001, 2.1), 62), "otwarty": ((-.45, -1.15, 1.35), 60), "rozbity": ((-.85, -1.9, 1.0), 55), "inzynierski": ((-.55, -1.3, .95), 60), "reklama": ((-.5, -1.55, .72), 55), "przezroczysty": ((-.62, -1.45, 1.05), 62)}


def scena_wspolna(L, srodek):
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.use_denoising = True; s.cycles.max_bounces = 8; s.cycles.transparent_max_bounces = 12; s.view_settings.view_transform = "AgX"; s.unit_settings.system = "METRIC"; s.unit_settings.scale_length = 0.001; s.unit_settings.length_unit = "MILLIMETERS"
    w = bpy.data.worlds.new("swiat"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.75, .8, .88, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .3
    cs, cm, ck = kol("ENG_swiatla_studio"), kol("MKT_reklama"), kol("KAMERY"); cx, cy, cz = srodek; k = max(1.15, (L / 160) ** 2)
    swiatlo("glowne", (cx - 260, cy - 300, 420), srodek, 2.3e6 * k, 260, (1, .98, .95), cs); swiatlo("wypelnienie", (cx + 380, cy - 150, 260), srodek, 0.6e6 * k, 320, (.85, .92, 1), cs); swiatlo("kontra", (cx + 60, cy + 380, 320), srodek, 1.5e6 * k, 260, (1, 1, 1), cs)
    podl = klocek("podloga_studio", (cx - 6000, cy - 6000, -3.2), (cx + 6000, cy + 6000, -1.2), mat("tlo neutralne", (.6, .62, .66), rough=.6), cs)
    swiatlo("mkt_glowne", (cx - 200, cy - 340, 330), srodek, 4.2e6 * k, 180, (1, .97, .92), cm); swiatlo("mkt_blekit", (cx + 330, cy + 90, 160), srodek, 1.5e6 * k, 140, (.12, .5, 1), cm); swiatlo("mkt_bursztyn", (cx - 330, cy + 120, 120), srodek, 2.2e6 * k, 120, (1, .5, .1), cm); swiatlo("mkt_fiolet", (cx, cy + 330, 260), srodek, 1.6e6 * k, 200, (.5, .2, 1), cm)
    klocek("podloga_reklama", (cx - 6000, cy - 6000, -3.2), (cx + 6000, cy + 6000, -1.2), mat("grafit polerowany", (.018, .021, .03), met=.2, rough=.32), cm)
    return cm, ck


def swiecenie(cm):
    """Tylko ujęcie reklamowe: świecące krążki nad prawdziwymi diodami RGB (kolory ustawia program)."""
    K = [(.05, .6, 1), (1, .45, .04), (.5, .16, 1), (.08, 1, .3)]; i = 0; bpy.context.view_layer.update()
    for o in sorted([o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("FRONT") and "_D" in o.name], key=lambda o: o.name):
        b = [o.matrix_world @ Vector(v) for v in o.bound_box]; w, h = max(v.x for v in b) - min(v.x for v in b), max(v.y for v in b) - min(v.y for v in b)
        if 4.5 < w < 7 and 4.5 < h < 7:
            x, y, z = (max(v.x for v in b) + min(v.x for v in b)) / 2, (max(v.y for v in b) + min(v.y for v in b)) / 2, max(v.z for v in b)
            bpy.ops.mesh.primitive_cylinder_add(radius=1.9, depth=.12, location=(x, y, z + .1)); q = bpy.context.object; q.name = "swieci_" + o.name; q.data.materials.append(mat("swiatlo RGB %d" % (i % 4), K[i % 4], em=9)); do(q, cm); i += 1


def widok(w):
    """Ustawia widoczność i rozsunięcie warstw dla nazwanego ujęcia. Do użycia także w Blenderze (konsola: widok('rozbity'))."""
    s = bpy.context.scene; rek = w == "reklama" or w == "rodzina_reklama"
    for n in ("ENG_swiatla_studio", "MKT_reklama"): bpy.data.collections[n].hide_render = (n == "ENG_swiatla_studio") == rek
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (.02, .035, .08, 1) if rek else (.75, .8, .88, 1); s.world.node_tree.nodes["Background"].inputs[1].default_value = .5 if rek else .3
    s.render.film_transparent = w == "przezroczysty"; bpy.data.objects["podloga_studio"].hide_render = w == "przezroczysty"; bpy.data.objects["podloga_reklama"].hide_render = w == "przezroczysty"
    for o in bpy.data.objects:
        for k, dz in (("_plytka", 45), ("_korpus", 95), ("_front", 165), ("_pokrywa", 205)):
            if o.type == "EMPTY" and o.name.endswith(k) and o.name[:-len(k)] in UR: o.location.z = dz if w == "rozbity" else 0
    for o in bpy.data.objects:
        if o.parent and o.parent.type == "EMPTY" and o.parent.name.rsplit("_", 1)[0] in UR:
            k = o.parent.name.rsplit("_", 1)[1]; o.hide_render = w == "otwarty" and k in ("korpus", "pokrywa", "front")
            for q in o.children_recursive: q.hide_render = o.hide_render
    if w == "otwarty":
        for o in bpy.data.objects:                      # front odłożony za urządzeniem, żeby było widać obie płytki
            if o.type == "EMPTY" and o.name.endswith("_front") and o.name[:-6] in UR:
                o.location = (0, 76, 2 - ob.ZF + 1)
                for q in o.children_recursive: q.hide_render = False
    else:
        for o in bpy.data.objects:
            if o.type == "EMPTY" and o.name.endswith("_front") and o.name[:-6] in UR: o.location.x = o.location.y = 0
    if rek: bpy.data.lights["mkt_blekit"].energy = 1.5e6 * (2 if w.startswith("rodzina") else 1)
    s.camera = bpy.data.objects["kam_" + w]


def przod(png, szer=1600):
    """Widok frontu wprost: rzut równoległy, przezroczyste tło, kadr na obudowę."""
    widok("przezroczysty"); s = bpy.context.scene; b = [o.matrix_world @ Vector(v) for o in bpy.data.objects if o.type == "MESH" and any(k in o.name for k in ("_korpus", "_oslona", "_podstawa", "_zatrzask", "_osl")) for v in o.bound_box]
    x0, x1, y0, y1 = min(v.x for v in b) - 2, max(v.x for v in b) + 2, min(v.y for v in b) - 2, max(v.y for v in b) + 2
    k = kamera("kam_przod", ((x0 + x1) / 2, (y0 + y1) / 2, 600), ((x0 + x1) / 2, (y0 + y1) / 2, 0), 50, s.collection); k.rotation_euler = (0, 0, 0); k.data.type = "ORTHO"; k.data.ortho_scale = max(x1 - x0, y1 - y0); s.camera = k
    s.render.resolution_x, s.render.resolution_y = szer, round(szer * (y1 - y0) / (x1 - x0)); s.cycles.samples = 48; s.render.filepath = png; bpy.ops.render.render(write_still=True)


def buduj(m3d, cad, out):
    for u in UR:
        bpy.ops.wm.read_factory_settings(use_empty=True); L = ob.OBUD[ob.TYP[u]]["L"]; c = (L / 2, -ob.Y / 2, 26); urzadzenie(u, m3d, cad, bpy.context.scene.collection); cm, ck = scena_wspolna(L, c); R = 200 if L > 120 else 165
        for w, (k, og) in WID.items():
            cc = (c[0], c[1], c[2] + (95 if w == "rozbity" else 0)) if w != "otwarty" else (c[0], c[1] + 26, 8); v = Vector(k); f = R * ((1.55 if L > 120 else 1.9) if w == "rozbity" else 1.5 if w == "otwarty" else (1.2 if L > 120 else 1.4) if w == "reklama" else 1.05); kamera("kam_" + w, Vector(cc) + v * f, cc if w != "reklama" else (c[0], c[1] + 20, 50), og if w != "reklama" else 40, ck)
        okno98(c[0] - 118, c[1] + 128, 4, 236, 98, "EPW %s.exe" % u.upper().replace(" ", "_"), [("BRONISZ LABS", (.1, .75, 1)), ("EPW " + u.upper(), (1, .55, .08)), (UR[u]["op"], (.8, .85, .95)), (UR[u]["rev"], (.62, .35, 1)), ("PROTOTYP  C:\\EPW>_" if u != "EPM" else "PROTOTYP DO PRZEGLĄDU  C:\\EPW>_", (.2, .9, .35))], cm, (math.radians(80), 0, 0))
        bpy.context.scene.frame_end = 96; piv = bpy.data.objects.new("OBROT", None); piv.location = (c[0], c[1], 40); ck.objects.link(piv); k = kamera("kam_obrot", (0, -330, 190), (0, 0, 0), 62, ck); k.parent = piv
        for f, a in ((1, 0), (97, 2 * math.pi)): piv.rotation_euler = (0, 0, a); piv.keyframe_insert("rotation_euler", frame=f)
        try:
            for fc in piv.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for q in fc.keyframe_points: q.interpolation = "LINEAR"
        except Exception as e: print("interpolacja:", e)
        swiecenie(cm); widok("przod34"); os.makedirs(os.path.join(out, u.replace(" ", "_")), exist_ok=True); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, u.replace(" ", "_"), "EPW_%s.blend" % u.replace(" ", "_")), compress=True); print("scena", u, flush=True)


def rodzina(m3d, cad, out):
    bpy.ops.wm.read_factory_settings(use_empty=True); c = (0, 0, 28)
    uk = {"CORE": (-79.75, 175), "ADA": (-172, 45), "ADA Secure": (12, 45), "KARIS-8": (-150, -85), "EPM": (-10, -85)}
    for u in UR:
        r = urzadzenie(u, m3d, cad, bpy.context.scene.collection); g = bpy.data.objects.new("RODZINA_" + u, None); bpy.context.scene.collection.objects.link(g)
        for q in r.values(): q.parent = g
        g.location = (uk[u][0], uk[u][1] + 45, 0)
    cm, ck = scena_wspolna(380, (0, 40, 20))
    kamera("kam_rodzina", (-190, -540, 460), (0, 22, 8), 47, ck); kamera("kam_rodzina_reklama", (-60, -600, 280), (0, 80, 48), 42, ck); kamera("kam_przezroczysty", (-190, -540, 460), (0, 22, 8), 47, ck)
    for l in bpy.data.lights:
        if l.name.startswith("mkt_") or l.name in ("glowne", "wypelnienie", "kontra"): l.energy *= 0.36
    okno98(-215, 262, 4, 430, 132, "BRONISZ LABS - EPW", [("EPW FAMILY", (.1, .75, 1)), ("CORE   ADA   KARIS-8   ADA SECURE   EPM", (1, .55, .08)), ("JEDEN STEROWNIK, WIELE MODUŁÓW", (.8, .85, .95)), ("MODBUS RTU  /  24 V DC  /  TH35", (.62, .35, 1)), ("STATUS: PROTOTYPY", (.2, .9, .35)), ("C:\\EPW>_", (.8, .85, .95))], cm, (math.radians(80), 0, 0))
    swiecenie(cm); widok("rodzina"); os.makedirs(os.path.join(out, "FAMILY_LINEUP"), exist_ok=True); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "FAMILY_LINEUP", "EPW_RODZINA.blend"), compress=True); print("scena rodziny", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "buduj":
        if len(a) > 4: UR = {k: v for k, v in UR.items() if k in a[4:]}; buduj(*a[1:4])
        else: buduj(*a[1:4]); rodzina(*a[1:4])
    elif a[0] == "render":
        bpy.ops.wm.open_mainfile(filepath=a[1]); s = bpy.context.scene
        for zad in a[2:]:
            if zad.startswith("przod,"): przod(zad.split(",")[1]); continue
            w, png, sz, wy, pr = zad.split(","); widok(w); s.render.resolution_x, s.render.resolution_y = int(sz), int(wy); s.cycles.samples = int(pr); s.render.filepath = png; bpy.ops.render.render(write_still=True); print("render", w, flush=True)
