"""Generator schematu FRONT04 rev. A - płytka z diodami EPW ADA Secure (24 diody RGB linii, 4 ogólne, 5 diod stanu), taśma FFC 20 żył do SEC01 (J401)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, sheet_symbol, vpart
from parts import FRONT

B = Board("FRONT04", "A", "Płytka z diodami EPW ADA Secure", [("01_front", "Taśma i diody stanu", 2), ("02_linie_1_12", "Diody linii 1-12", 3), ("03_linie_13_24", "Diody linii 13-24", 4), ("04_ogolne", "Diody ogólne i zasilanie diod", 5)])
# diody stanu od góry: (opis, dioda, opornik, typ, anoda, katoda)
STAN = [("24V", "D233", None, "LED_G", "F_24V", "GND"), ("RUN", "D234", "R201", "LED_G", "LED_RUN", "K_OK"), ("TX", "D235", "R202", "LED_Y", "LED_TX", "K_OK"),
        ("RX", "D236", "R203", "LED_G", "LED_RX", "K_OK"), ("ERR", "D237", "R204", "LED_R", "+3V3", "K_ERR")]


def sheet_front(page):
    s = B.sheet("Taśma i diody stanu", page)
    s.section(20, 20, 130, 136, "A", "TAŚMA Z SEC01 (J401)", [
        "Złącze od spodu, diody od góry. Styk n = styk 21 - n na SEC01.",
        "Rezystory szeregowe i bezpieczniki są na SEC01."])
    j = part(s, "FFC20", "J201", 88.9, 78.74, value="SEC01 J401", side="top")
    for n in range(1, 21):
        p, net = j.pin(21 - n), FRONT[n][1]
        dg = 27.94 if net in ("F_SCK", "F_SDI", "F_OK", "REV_K") else 10.16
        s.wire(*p, p[0] - dg, p[1])
        s.glabel(net, p[0] - dg, p[1], rot=180, shape="passive") if net in ("F_SCK", "F_SDI", "F_OK", "REV_K") else s.label(net, p[0] - 10.16, p[1], rot=180)
    pin_net(s, j.pin("MP"), "GND", DOWN, d=2.54)
    for x, net in ((27.94, "+3V3"), (43.18, "GND"), (58.42, "+5V")):
        g = net == "GND"
        s.flag(x, 111.76) if g else pwr(s, net, x, 111.76)
        s.wire(x, 111.76, x, 121.92)
        s.flag(x, 121.92, rot=180) if not g else pwr(s, net, x, 121.92)
        s.wire(x, 116.84, x + 3.81, 116.84)
        s.label(net, x + 3.81, 116.84)
    vpart(s, "C10u", "C205", 119.38, 68.58, "+3V3", "GND")

    s.section(20, 142, 286, 206, "B", "DIODY STANU I LOGIKA ZANIKU PROGRAMU", [
        "F_OK = 1: program pracuje. Gdy stanie: OE_N = 1, RUN, TX, RX gasną, ERR zapala się sprzętowo.",
        "ERR świeci też na polecenie programu (LED_ERR)."])
    for i, (nm, dref, rref, key, a_, k_) in enumerate(STAN):
        x = 27.94 + 17.78 * i
        d = part(s, key, dref, x, 187.96, rot=90, side="right", hide_value=True)
        if rref:
            r = part(s, "R1k" if nm == "ERR" else "R680", rref, x, 175.26, side="right")
            s.wire(*r.pin(2), *d.pin("A"))
            pin_net(s, r.pin(1), a_, UP, d=2.54)
        else:
            pin_net(s, d.pin("A"), a_, UP, d=5.08)
        pin_net(s, d.pin("K"), k_, DOWN, d=2.54)
        s.text(nm, x - 6.5, 182.2, bold=True)
    for i, (ref, g, dr) in enumerate((("Q201", "F_OK", "OE_N"), ("Q202", "F_OK", "K_OK"), ("Q203", "OE_N", "K_ERR"), ("Q204", "LED_ERR", "K_ERR"))):
        q = part(s, "QBSS", ref, 124.46 + 27.94 * i, 177.8, side="right")
        pin_net(s, q.pin("G"), g, LEFT, d=2.54)
        pin_net(s, q.pin("D"), dr, UP, d=2.54)
        pin_net(s, q.pin("S"), "GND", DOWN, d=2.54)
    for i, (ref, key, a_, b_) in enumerate((("R205", "R10k", "+3V3", "OE_N"), ("R206", "R1Ms", "F_OK", "GND"), ("R207", "R100k", "LED_ERR", "GND"))):
        vpart(s, key, ref, 231.14 + 17.78 * i, 177.8, a_, b_)
    return s, (136, 20, 150, 40, 2)


G3 = {"F_SCK": "input", "F_SDI": "input", "F_OK": "input", "REV_K": "passive"}


G3 = {"F_SCK": "input", "F_SDI": "input", "F_OK": "input", "REV_K": "passive", "LED_5V": "input"}


def sterownik_rgb(s, m, x0, kolejny):
    """Układ U20m z czterema diodami; m = 1..7, kolejny = czy łańcuch idzie dalej."""
    g = dict(G3)
    for k in range(1, 7):
        g["SD%d" % k] = "output" if k == m else "input"; g["SC%d" % k] = "output" if k == m else "input"
    u = part(s, "TLC59711", "U%d" % (200 + m), 63.5 + x0, 99.06, side="bottom")
    pin_net(s, u.pin("9"), "F_SDI" if m == 1 else "SD%d" % (m - 1), LEFT, g, 5.08)
    pin_net(s, u.pin("10"), "F_SCK" if m == 1 else "SC%d" % (m - 1), LEFT, g, 5.08)
    if kolejny:
        pin_net(s, u.pin("12"), "SD%d" % m, LEFT, g, 5.08); pin_net(s, u.pin("11"), "SC%d" % m, LEFT, g, 5.08)
    else:
        s.nc(*u.pin("11")); s.nc(*u.pin("12"))
    for q in ("19", "20"):
        pin_net(s, u.pin(q), "+3V3", UP, d=2.54)
    for q in ("2", "21"):
        pin_net(s, u.pin(q), "GND", DOWN, d=2.54)
    p = u.pin("1"); s.wire(*p, 33.02 + x0, p[1])
    r = part(s, "R20k", "R%d" % (210 + m), 33.02 + x0, p[1] + 6.35, side="left"); s.wire(33.02 + x0, p[1], *r.pin(1)); pin_net(s, r.pin(2), "GND", DOWN, d=2.54)
    vpart(s, "C1u", "C%d" % (210 + m), 33.02 + x0, 63.5, "+3V3", "GND")
    for i in range(4):
        n = 4 * (m - 1) + i + 1
        nm = "K%d" % n if n < 25 else "RGB%d" % (n - 24)
        x, y = 127.0 + x0, 55.88 + 33.02 * i
        d = part(s, "RGB", "D%d" % (200 + n), x, y, value="L%d" % n if n < 25 else nm, side="top")
        for q in ("4", "5", "6"):
            a = d.pin(q); s.wire(*a, 111.76 + x0, a[1])
        s.wire(111.76 + x0, d.pin("5")[1], 111.76 + x0, d.pin("6")[1]); s.wire(111.76 + x0, d.pin("5")[1], 109.22 + x0, d.pin("5")[1])
        s.glabel("LED_5V", 109.22 + x0, d.pin("5")[1], rot=180, shape="input") if m < 7 else s.label("LED_5V", 109.22 + x0, d.pin("5")[1], rot=180)
        for q, c in (("2", "R"), ("1", "G"), ("3", "B")):
            pin_net(s, d.pin(q), "%s_%s" % (nm, c), RIGHT, d=2.54)
        for k, c in enumerate("RGB"):
            pin_net(s, u.pin(str((3, 6, 13, 16)[i] + k)), "%s_%s" % (nm, c), RIGHT, d=2.54)


def sheet_rgb(page, blok):
    s = B.sheet("Diody linii %d-%d" % (12 * blok + 1, 12 * blok + 12), page)
    s.section(20, 20, 406, 186, "A", "12 DIOD RGB LINII: TRZY STEROWNIKI PRĄDOWE TLC59711 W ŁAŃCUCHU", [
        "Dane: F_SDI > U201 > U202 > ... > U207; zegar idzie tą samą drogą. Ramka 1568 bitów, najpierw porcja dla U207 (RGB1-RGB4), na końcu dla U201 (linie 1-4).",
        "Prąd: 41 x 1,21 V / 20k = 2,5 mA na strukturę przy pełnej jasności; program zmniejsza go 7-bitowo na kolor i 16-bitowo PWM. Jasność za pokrywą sprawdzić na prototypie.",
        "Po włączeniu wszystkie wyjścia są wyłączone (BLANK = 1), dopóki program nie wyśle ramki."])
    for m in range(3):
        sterownik_rgb(s, 3 * blok + m + 1, 128.27 * m, True)
    return s, (20, 192, 250, 40, 3)


def sheet_ogolne(page):
    s = B.sheet("Diody ogólne i zasilanie diod", page)
    s.section(20, 20, 160, 186, "A", "RGB1-RGB4 DOWOLNEGO UŻYTKU", ["Np. uzbrojony, alarm, awaria, HEARTBEAT: ustala EPW Studio."])
    sterownik_rgb(s, 7, 0, False)
    s.section(166, 20, 406, 106, "B", "SPRZĘTOWE GASZENIE DIOD RGB", [
        "F_OK = 1 (watchdog widzi pracujący program): Q206 otwiera Q205 i diody mają zasilanie 5 V.",
        "Program stoi albo restart: F_OK = 0, diody gasną najpóźniej po ok. 0,13 s i nie pokazują starych stanów."])
    q5 = part(s, "AO3401", "Q205", 264.16, 60.96, side="right", mirror="x")
    pin_net(s, q5.pin("S"), "+5V", UP, d=5.08); p = q5.pin("D"); s.wire(*p, p[0], p[1] + 5.08); s.glabel("LED_5V", p[0], p[1] + 5.08, rot=DOWN, shape="output"); pin_net(s, q5.pin("G"), "LED_G", LEFT, d=5.08)
    q6 = part(s, "QBSS", "Q206", 228.6, 83.82, side="right")
    pin_net(s, q6.pin("D"), "LED_G", UP, d=5.08); pin_net(s, q6.pin("S"), "GND", DOWN, d=2.54); pin_net(s, q6.pin("G"), "F_OK", LEFT, G3, 5.08)
    vpart(s, "R100k", "R209", 198.12, 60.96, "+5V", "LED_G")
    vpart(s, "C10u", "C207", 304.8, 81.28, "LED_5V", "GND"); vpart(s, "C10u", "C208", 330.2, 81.28, "+5V", "GND"); vpart(s, "C10u", "C209", 355.6, 81.28, "LED_5V", "GND")
    s.section(166, 112, 406, 186, "C", "ZŁA POLARYZACJA I PUNKTY SERWISOWE", [
        "D241 świeci prądem z odwrotnie podłączonych 24 V, bez programu; R205 i D205 są na SEC01."])
    d = part(s, "LED_R", "D241", 190.5, 149.86, rot=90, side="right", value="REV 24V")
    s.wire(*d.pin("A"), d.pin("A")[0], d.pin("A")[1] - 2.54); s.label("GND", d.pin("A")[0], d.pin("A")[1] - 2.54, rot=UP); pin_net(s, d.pin("K"), "REV_K", DOWN, G3, 2.54)
    r = part(s, "R100k", "R210", 226.06, 149.86, side="right")
    s.wire(*r.pin(1), 226.06, r.pin(1)[1] - 2.54); s.label("GND", 226.06, r.pin(1)[1] - 2.54, rot=UP); pin_net(s, r.pin(2), "REV_K", DOWN, G3, 2.54)
    for i, (ref, net) in enumerate((("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"))):
        tp = part(s, "TP", ref, 256.54 + 27.94 * i, 149.86, value=net, side="right", rot=0 if net == "GND" else 180)
        pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    return s, (20, 192, 250, 36, 3)


def root_sheet(uuids_out):
    s = Sheet("FRONT04 - diody EPW ADA Secure", B.proj, rev=B.rev, date="2026-12-28", comments=B.comments(1, "Spis i zasady"), refbase=1)
    s.text("FRONT04 - PŁYTKA Z DIODAMI EPW ADA SECURE", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - pod przezroczystą pokrywą Gainta D9MG, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "ZASADY", [
        "Dioda RGB linii pokazuje jej stan; kolory i miganie ustala program (propozycja na SEC01, arkusz 3).",
        "RGB1-RGB4: dowolny użytek, program może im przypisać kolor, miganie albo HEARTBEAT.",
        "Gdy program stanie: wszystkie RGB, RUN, TX i RX gasną, ERR świeci. Dzieje się to sprzętowo.",
        "24V i ZŁA POLARYZACJA świecą bez udziału programu.",
        "Mocowanie: 4 górne słupki obudowy przez tulejki 3,5 mm."])
    s.section(20, 114, 200, 200, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 124.46 + 19.05 * i, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 108, "B", "POLA OD LEWEJ", [
        "1. nazwa, zła polaryzacja", "2. linie 1-12", "3. stan: 24V, RUN, TX, RX, ERR", "4. linie 13-24", "5. RGB1-RGB4"])
    s.section(206, 114, 406, 150, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Słupki, żebra i ścianki D9MG: pomiar i wydruk 1:1.",
        "2. Taśma FFC typu A (styki po tej samej stronie na obu końcach)."])
    return s


def build():
    return B.build(root_sheet, [sheet_front, lambda p: sheet_rgb(p, 0), lambda p: sheet_rgb(p, 1), sheet_ogolne])


if __name__ == "__main__":
    build()
