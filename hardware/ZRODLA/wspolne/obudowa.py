"""Obudowy Gainta D9MG / D6MG: model parametryczny (CadQuery) z rysunków producenta d9mg.pdf i d6mg.pdf (rev. A, 2010-04-15).
   Układ: x wzdłuż szyny, y od górnego rzędu zacisków w dół, z od spodu obudowy. Pochodzenie wymiarów w tabeli WYM.
   Użycie: obudowa.py <wyjście>"""
import json, os, sys
import cadquery as cq

WYM = {  # nazwa: (wartość mm, źródło)
    "szerokość y": (90.2, "rysunek"), "wysokość całkowita": (57.5, "rysunek"), "podstawa, wysokość": (9.5, "rysunek"), "część środkowa y": (61.6, "rysunek"), "szyjka y": (45.1, "rysunek"),
    "górna krawędź osłon zacisków z": (32.5, "rysunek"), "półka części środkowej z": (48.0, "rysunek"), "dno -> spód pokrywy": (48.2, "rysunek"), "pokrywa y": (42.0, "rysunek"), "pokrywa grubość": (2.5, "rysunek"),
    "osłona x": (52.69, "rysunek"), "osłona y": (13.9, "rysunek"), "osłona z": (19.4, "rysunek"), "otwór śruby w osłonie": (4.2, "rysunek"), "raster zacisków": (5.08, "rysunek"),
    "górna krawędź korpusu przy zaciskach z": (26.0, "rysunek, przeliczone z części"), "dno wewnątrz z": (7.3, "obliczone: 57,5 - 2,0 - 48,2"),
    "ścianka środkowa: dolna krawędź nad płytką": (14.5, "model 3D D9MG"), "ścianki między polami x": (7.0, "podziałka osłon 52,8 minus rząd zacisków 45,7; ze skali rysunku wychodzi 7,6"), "żebra pod pokrywą x": (3.7, "model 3D D9MG"), "żebra, wysokość": (2.1, "rysunek, przypisanie do żeber przyjęte"),
    "płytka nad dnem": (2.8, "model 3D D9MG: wierzch płytki 11,7, dno 7,2"), "koniec słupków frontu pod licem": (9.0, "ze skali rysunku"), "tulejka frontu": (4.0, "założenie projektu; przy 3,5 żeberka pod półką dotykają płytki"), "kanał szyny TH35 y": (35.4, "norma TH35 + luz, położenie przyjęte"), "głębokość kanału szyny": (5.5, "PRZYJĘTE"),
    "grubość ścian": (1.6, "przyjęte; boki D9MG 1,9 z rysunku, a na wysokości płytki 1,6, bo producent podaje płytkę 156,2 mm"), "Raspberry Pi nad dnem": (4.0, "PRZYJĘTE: tulejki")}
w = lambda k: WYM[k][0]
Y, Z, ZD, ZT = w("szerokość y"), w("wysokość całkowita"), w("dno wewnątrz z"), w("ścianki między polami x")
ZPCB = ZD + w("płytka nad dnem"); ZTOP = ZPCB + 1.6                              # spód i wierzch płytki głównej
ZF = Z - w("koniec słupków frontu pod licem") - w("tulejka frontu") - 1.6        # spód płytki frontowej
OBUD = {"D9MG": dict(L=159.5, bok=1.9, pok=155.4, pola=3, plytka=(1.65, 1.65), zebra=(25.6, 63.1, 93.1, 130.6), front=(0.3, 20.5), slup=(2.45, 153.15)),
        "D6MG": dict(L=106.25, bok=1.5, pok=102.1, pola=2, plytka=(1.72, 1.65), zebra=(44, 61), front=(0.7, 20.5), slup=None)}


def pudla(o):
    """Ściany jako prostopadłościany (x0, y0, z0, x1, y1, z1): ta sama lista służy do modelu i do kontroli kolizji."""
    d = OBUD[o]; L, b, g = d["L"], d["bok"], 1.6; y1, y2 = (Y - 61.6) / 2, (Y + 61.6) / 2; s1, s2 = (Y - 45.1) / 2, (Y + 45.1) / 2; px, py = d["plytka"]; zd = ZTOP + 14.5
    p = {"podstawa": [(0, 0, 0, L, Y, ZD), (0, 0, ZD, L, 1.0, 9.5), (0, Y - 1.0, ZD, L, Y, 9.5), (0, 0, ZD, 1.0, Y, 9.5), (L - 1.0, 0, ZD, L, Y, 9.5)]}
    k = [(0, 0, 9.5, 1.6, Y, 13.1), (L - 1.6, 0, 9.5, L, Y, 13.1), (0, 0, 13.1, b, Y, 26.0), (L - b, 0, 13.1, L, Y, 26.0), (0, y1, 26.0, b, y2, 48.0), (L - b, y1, 26.0, L, y2, 48.0), (0, s1, 48.0, b, s2, Z), (L - b, s1, 48.0, L, s2, Z)]
    for a, c in ((0, g), (Y - g, Y)): k.append((0, a, 9.5, L, c, 13.1))
    k += [(b, y1, zd, L - b, y1 + g, 48.0), (b, y2 - g, zd, L - b, y2, 48.0), (b, y1, 48.0 - g, L - b, s1 + g, 48.0), (b, s2 - g, 48.0 - g, L - b, y2, 48.0), (b, s1, 48.0, L - b, s1 + g, Z), (b, s2 - g, 48.0, L - b, s2, Z)]
    for i in range(d["pola"] - 1):                      # ścianki między polami zacisków, prawie do płytki
        xc = px + 5.0 + 8 * 5.08 + 6.08 + i * 52.8
        for a, c in ((g, y1), (y2, Y - g)): k += [(xc - ZT / 2, a, ZTOP + 1.0, xc + ZT / 2, c, 26.0)]
    for x in d["zebra"]: k += [(px + x - 2.0, s1 + g, Z - 2.0 - 0.5 - 2.1, px + x + 2.0, s2 - g, Z - 2.5)]
    fx, fy = px + d["front"][0], py + d["front"][1]; FW = 155.6 if o == "D9MG" else 101.4
    for x in (2.45, FW - 2.45):
        for y in (3.85, 42.15): k.append((fx + x - 2.2, fy + y - 2.2, ZF + 1.6 + 3.5, fx + x + 2.2, fy + y + 2.2, Z - 2.5))
    p["korpus"] = k; p["pokrywa"] = [((L - d["pok"]) / 2, (Y - 42) / 2, Z - 2.5, (L + d["pok"]) / 2, (Y + 42) / 2, Z)]
    return p


def bryla(q):
    s = None
    for x0, y0, z0, x1, y1, z1 in q:
        a = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0)); s = a if s is None else s.union(a)
    return s


def oslona(o, i, dol):
    """Osłona zacisków: górna ścianka z 9 otworami 4,2 mm i grzebień wejść przewodów od czoła."""
    px = OBUD[o]["plytka"][0]; xc = px + 5.0 + 4 * 5.08 + i * 52.8; x0 = xc - 52.69 / 2; s = cq.Workplane("XY").box(52.69, 13.9, 1.6, centered=False).translate((x0, 0, 30.9)).union(cq.Workplane("XY").box(52.69, 1.6, 19.4, centered=False).translate((x0, 0, 13.1)))
    for a in (x0, x0 + 51.49): s = s.union(cq.Workplane("XY").box(1.2, 13.9, 6.5, centered=False).translate((a, 0, 26.0)))
    for k in range(9):
        x = xc + (k - 4) * 5.08; s = s.cut(cq.Workplane("XY").circle(2.1).extrude(4).translate((x, 1.65 + 5.65, 30))).cut(cq.Workplane("XY").box(3.9, 3, 9.6, centered=(True, True, False)).translate((x, 0.8, 13.0)))
    return s.mirror("XZ").translate((0, Y, 0)) if dol else s


def czesci(o, wyc=()):
    """wyc: dodatkowe wycięcia w korpusie i osłonach (x0, y0, z0, x1, y1, z1), np. gniazda LAN i USB."""
    p = pudla(o); d = OBUD[o]; r = {"podstawa": bryla(p["podstawa"]).cut(cq.Workplane("XY").box(d["L"] + 2, 35.4, 5.5, centered=False).translate((-1, 27.4, -0.001))), "korpus": bryla(p["korpus"]).edges("|X and (>Z or <Z)").fillet(0.3) if False else bryla(p["korpus"]), "pokrywa": bryla(p["pokrywa"])}
    for i in range(d["pola"]):
        for k in (0, 1): r["oslona_%s%d" % ("gd"[k], i + 1)] = oslona(o, i, k)
    r["zatrzask"] = cq.Workplane("XY").box(28.5, 33.5, 5.2, centered=(True, False, False)).translate((d["L"] / 2, Y - 27.0, 0.2)).cut(cq.Workplane("XY").box(12, 6, 9, centered=(True, False, True)).translate((d["L"] / 2, Y + 1.0, 2)))
    for c in wyc:
        q = bryla([c]); r["korpus"] = r["korpus"].cut(q); r["pokrywa"] = r["pokrywa"].cut(q)
        for n in list(r):
            if n.startswith("oslona"):
                t = r[n].cut(q)
                if t.val().Volume() > 1: r[n] = t
    return {k: v.mirror("XZ") for k, v in r.items()}   # y w dół -> układ prawoskrętny KiCada (y ujemne)


# wycięcia wymagane przez projekt (układ obudowy); CORE: USB i LAN Raspberry Pi oraz taśma 40 żył, EPM: LAN na froncie
WYC = {"CORE": [(1.65 + 26.0, 70.0, 10.0, 1.65 + 80.5, 91.0, 31.0), (1.65 + 72.0, 13.0, 20.0, 1.65 + 93.0, 17.5, 38.0), (1.65 + 93.5, 1.65, 12.0, 1.65 + 104.8, 14.4, 30.0), (1.65 + 0.3 + 75.0 + 3.25 - 4.4, 1.65 + 20.5 + 20.0 + 2.25 - 4.0, 50.0, 1.65 + 0.3 + 75.0 + 3.25 + 4.4, 1.65 + 20.5 + 20.0 + 2.25 + 4.0, 58.0)], "ADA": [], "KARIS-8": [], "ADA Secure": [], "EPM": [(1.65 + 0.3 + 141.56 - 8.9, 73.0, ZF - 14.0, 1.65 + 0.3 + 141.56 + 8.9, 91.0, ZF + 0.4)]}
TYP = {"CORE": "D9MG", "ADA": "D9MG", "KARIS-8": "D6MG", "ADA Secure": "D9MG", "EPM": "D9MG"}

if __name__ == "__main__":
    out = sys.argv[1]; json.dump({k: list(v) for k, v in WYM.items()}, open(os.path.join(out, "wymiary_obudow.json"), "w"), ensure_ascii=False, indent=1)
    KOL = {"podstawa": (.72, .73, .72), "korpus": (.78, .79, .78), "pokrywa": (.85, .92, .95), "zatrzask": (.2, .2, .22)}
    for u, o in TYP.items():
        n = u.replace(" ", "_"); os.makedirs(os.path.join(out, n), exist_ok=True); a = cq.Assembly(name=n)
        for k, s in czesci(o, WYC[u]).items():
            s.val().exportStl(os.path.join(out, n, k + ".stl"), 0.05, 0.2); a.add(s, name=k, color=cq.Color(*KOL.get(k, (.7, .71, .7))))
        a.save(os.path.join(out, "%s_obudowa_%s.step" % (n, o)), "STEP"); print(u, o, "gotowe", flush=True)
