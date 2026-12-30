"""Poprawki poaudytowe na gotowych płytkach: znacznik diod RGB i kompletne biblioteki w projekcie.
   Użycie: poprawki.py <katalog projektu> [wzory]"""
import glob, os, re, shutil, sys
import pcbnew
mm = pcbnew.FromMM
WZ = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else set()   # wzory, które na płytce różnią się od biblioteki KiCada
STD = "/usr/share/kicad/footprints"

def linia(f, x1, y1, x2, y2, w, lay):
    s = pcbnew.FP_SHAPE(f, pcbnew.SHAPE_T_SEGMENT); s.SetStart0(pcbnew.VECTOR2I(mm(x1), mm(y1))); s.SetEnd0(pcbnew.VECTOR2I(mm(x2), mm(y2)))
    s.SetWidth(mm(w)); s.SetLayer(lay); s.SetDrawCoord(); f.Add(s)

def rgb(f):
    """Kropka przy nóżce 1 myli z ściętym rogiem obudowy (przy nóżce 3). Zostaje sam trójkąt przy ściętym rogu."""
    n = 0
    for g in list(f.GraphicalItems()):
        if g.GetClass() in ("MGRAPHIC", "FP_SHAPE") and g.GetLayer() == pcbnew.F_SilkS and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
            g.SetLayer(pcbnew.F_Fab); n += 1
    if n:
        for a in ((3.6, 2.0, 3.6, 3.1), (3.6, 3.1, 2.5, 3.1), (2.5, 3.1, 3.6, 2.0)): linia(f, *a, 0.15, pcbnew.F_SilkS)
        linia(f, 1.5, 2.5, 2.5, 1.5, 0.15, pcbnew.F_Fab)
    return n

for d in [sys.argv[1].rstrip("/")]:
    prj = os.path.basename(d); pcb = os.path.join(d, prj + ".kicad_pcb")
    if not os.path.exists(pcb): continue
    b = pcbnew.LoadBoard(pcb); lib = os.path.join(d, "lib"); n = 0; nick = {}
    for f in b.GetFootprints():
        if "61-238" in f.GetFPIDAsString(): n += rgb(f)
        i = f.GetFPID(); l, name = str(i.GetLibNickname()), str(i.GetLibItemName())
        if not l:
            name = name or ("Otwor" if f.GetReference().startswith("H") else f.GetReference().rstrip("0123456789") or "Znak")
            l = "EPW"; f.SetFPID(pcbnew.LIB_ID(l, name))
        nick.setdefault(l, {}).setdefault(name, f); r = f.GetReference()
        if r[:2] == "TP": f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
        if r[0] == "H" or r[:3] == "FID": f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY)
        if prj == "CORE01" and r == "J301":            # obrys złącza wystaje poza płytkę: bez nadruku na krawędzi
            for g in list(f.GraphicalItems()):
                if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() in ("MGRAPHIC", "FP_SHAPE") and g.GetBoundingBox().GetLeft() < mm(0.55): g.SetLayer(pcbnew.F_Fab)
    if prj == "CORE01":
        for z in b.Zones():
            if z.GetZoneName() == "5V_L201": z.SetAssignedPriority(6)   # dwie wylewki +5V miały ten sam priorytet
        prze = [x.GetBoundingBox() for f in b.GetFootprints() for x in list(f.Pads()) + [g for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS] + ([f.Reference()] if f.Reference().IsVisible() and f.Reference().GetLayer() == pcbnew.F_SilkS else [])] + [t.GetBoundingBox() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        for q in [q for q in b.GetDrawings() if hasattr(q, "GetText") and q.GetText() in ("FRONT, TASMA TYP A", "WENTYLATOR 5V", "FE", "0V", "AKU") and q.GetLayer() == pcbnew.F_SilkS]:
            p0 = q.GetPosition(); inne = [t.GetBoundingBox() for t in b.GetDrawings() if hasattr(t, "GetText") and t.m_Uuid.AsString() != q.m_Uuid.AsString() and t.GetLayer() == pcbnew.F_SilkS]; zas = 12 if len(q.GetText()) > 5 else 1.6
            for dx, dy in sorted(((a * .2, c * .2) for a in range(-int(zas * 5), int(zas * 5) + 1) for c in range(-int(zas * 5), int(zas * 5) + 1)), key=lambda v: v[0] ** 2 + v[1] ** 2):
                q.SetPosition(pcbnew.VECTOR2I(p0.x + mm(dx), p0.y + mm(dy))); bb = q.GetBoundingBox(); bb.Inflate(mm(-0.02))
                if bb.GetTop() > mm(0.4) and not any(bb.Intersects(z) for z in prze + inne): break
            else: q.SetPosition(p0); print("bez miejsca:", q.GetText())
    if prj in ("FRONT01", "FRONT02", "FRONT03", "FRONT04"):                # nowy numer: nadruk i dane projektu, miedź bez zmian
        for q in b.GetDrawings():
            if hasattr(q, "GetText") and re.search(r"rev\. [A-G] 2026-12", q.GetText()): q.SetText(re.sub(r"rev\. ([A-G]) ", r"rev. \1.1 ", q.GetText())); print(prj, q.GetText())
    b.Save(pcb); b = pcbnew.LoadBoard(pcb); io = pcbnew.PCB_PLUGIN()
    for l in nick:
        dst = os.path.join(lib, l + ".pretty"); os.makedirs(dst, exist_ok=True)
        for name in nick[l]:
            s = os.path.join(STD, l + ".pretty", name + ".kicad_mod"); t = os.path.join(dst, name + ".kicad_mod")
            if os.path.exists(s): shutil.copy(s, t)
    # wzory z płytki dla części własnych i zmienionych
    for f in b.GetFootprints():
        i = f.GetFPID(); l, name = str(i.GetLibNickname()), str(i.GetLibItemName()); dst = os.path.join(lib, l + ".pretty")
        if (l == "EPW" and (name == "LED_RGB_61-238" or not os.path.exists(os.path.join(dst, name + ".kicad_mod")))) or "%s:%s" % (l, name) in WZ:
            g = pcbnew.FOOTPRINT(f)
            if g.IsFlipped(): g.Flip(g.GetPosition(), False)
            g.SetOrientationDegrees(0); g.SetPosition(pcbnew.VECTOR2I(0, 0)); io.FootprintSave(dst, g)
    open(os.path.join(d, "fp-lib-table"), "w").write("(fp_lib_table\n  (version 7)\n" + "".join(
        '  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/lib/%s.pretty")(options "")(descr "kopia w projekcie"))\n' % (l, l) for l in sorted(nick)) + ")\n")
    print(prj, "znaczników RGB poprawionych:", n, "bibliotek:", len(nick))
