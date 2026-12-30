"""Generator schematu FRONT03 rev. A - płytka z diodami modułu EPW KARIS-8 (8 diod RGB kanałów, 4 ogólne, 5 diod stanu), taśma FFC 20 żył do KARIS01 (J401)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, sheet_symbol, vpart
from parts import FRONT

B = Board("FRONT03", "A", "Płytka z diodami modułu EPW KARIS-8", [("01_front", "Taśma i diody stanu", 2), ("02_rgb", "Diody RGB", 3)])
# diody stanu od góry: (opis, dioda, opornik, typ, anoda, katoda)
STAN = [("24V", "D233", None, "LED_G", "F_24V", "GND"), ("RUN", "D234", "R201", "LED_G", "LED_RUN", "K_OK"), ("TX", "D235", "R202", "LED_Y", "LED_TX", "K_OK"),
        ("RX", "D236", "R203", "LED_G", "LED_RX", "K_OK"), ("ERR", "D237", "R204", "LED_R", "+3V3", "K_ERR")]


def sheet_front(page):
    s = B.sheet("Taśma i diody stanu", page)
    s.section(20, 20, 130, 136, "A", "TAŚMA Z KARIS01 (J401)", [
        "Złącze od spodu, diody od góry. Styk n = styk 21 - n na KARIS01.",
        "Rezystory szeregowe i bezpieczniki są na KARIS01."])
    j = part(s, "FFC20", "J201", 88.9, 78.74, value="KARIS01 J401", side="top")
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


def sheet_rgb(page):
    s = B.sheet("Diody RGB", page)
    s.section(20, 20, 406, 186, "A", "12 DIOD RGB: TRZY STEROWNIKI PRĄDOWE TLC59711 W ŁAŃCUCHU", [
        "Dane: F_SDI > U201 (kanały 1-4) > U202 (kanały 5-8) > U203 (RGB1-RGB4 dowolnego użytku); zegar idzie tą samą drogą. Ramka 672 bity, najpierw porcja dla U203.",
        "Prąd: 41 x 1,21 V / 10k = 5 mA na strukturę przy pełnej jasności; program zmniejsza go 7-bitowo na kolor i 16-bitowo PWM. Strata w układzie do 0,18 W.",
        "Po włączeniu wszystkie wyjścia są wyłączone (BLANK = 1), dopóki program nie wyśle ramki."])
    for m in range(3):
        x0 = 128.27 * m
        n = 201 + m
        u = part(s, "TLC59711", "U%d" % n, 63.5 + x0, 99.06, side="bottom")
        pin_net(s, u.pin("9"), "F_SDI" if m == 0 else "SD%d" % m, LEFT, G3, 5.08)
        pin_net(s, u.pin("10"), "F_SCK" if m == 0 else "SC%d" % m, LEFT, G3, 5.08)
        nazwy = {p["name"]: q for q, p in u.pins.items()}
        s.nc(*u.pin("11")) if m == 2 else pin_net(s, u.pin("12" if "SDTO" in u.pins["12"]["name"] else "11"), "SD%d" % (m + 1), RIGHT if u.pin("12")[0] > u.x else LEFT, d=5.08)
        s.nc(*u.pin("12")) if m == 2 else pin_net(s, u.pin("11"), "SC%d" % (m + 1), LEFT, d=5.08)
        for q in ("19", "20"):
            pin_net(s, u.pin(q), "+3V3", UP, d=2.54)
        for q in ("2", "21"):
            pin_net(s, u.pin(q), "GND", DOWN, d=2.54)
        p = u.pin("1")
        s.wire(*p, 33.02 + x0, p[1])
        r = part(s, "R10k", "R%d" % (211 + m), 33.02 + x0, p[1] + 6.35, side="left")
        s.wire(33.02 + x0, p[1], *r.pin(1))
        pin_net(s, r.pin(2), "GND", DOWN, d=2.54)
        vpart(s, "C1u", "C%d" % n, 33.02 + x0, 63.5, "+3V3", "GND")
        for i in range(4):
            nm = "RGB%d" % (i + 1) if m == 2 else "K%d" % (4 * m + i + 1)
            x, y = 127.0 + x0, 55.88 + 33.02 * i
            d = part(s, "RGB", "D%d" % (201 + 4 * m + i), x, y, value="AI%d" % (4 * m + i + 1) if m < 2 else nm, side="top")
            for q in ("4", "5", "6"):
                a = d.pin(q)
                s.wire(*a, 111.76 + x0, a[1])
            s.wire(111.76 + x0, d.pin("5")[1], 111.76 + x0, d.pin("6")[1])
            s.wire(111.76 + x0, d.pin("5")[1], 109.22 + x0, d.pin("5")[1])
            s.label("LED_5V", 109.22 + x0, d.pin("5")[1], rot=180)
            for q, c in (("2", "R"), ("1", "G"), ("3", "B")):
                pin_net(s, d.pin(q), "%s_%s" % (nm, c), RIGHT, d=2.54)
            for k, c in enumerate("RGB"):
                pin_net(s, u.pin(str((3, 6, 13, 16)[i] + k)), "%s_%s" % (nm, c), RIGHT, d=2.54)
    s.section(20, 192, 220, 282, "B", "SPRZĘTOWE GASZENIE DIOD RGB", [
        "F_OK = 1 (watchdog widzi pracujący program): Q206 otwiera Q205 i diody mają zasilanie 5 V.",
        "Program stoi albo restart: F_OK = 0, diody gasną najpóźniej po ok. 0,13 s i nie pokazują starych wyników."])
    q5 = part(s, "AO3401", "Q205", 119.38, 231.14, side="right", mirror="x")
    pin_net(s, q5.pin("S"), "+5V", UP, d=5.08)
    pin_net(s, q5.pin("D"), "LED_5V", DOWN, d=5.08)
    pin_net(s, q5.pin("G"), "LED_G", LEFT, d=5.08)
    q6 = part(s, "QBSS", "Q206", 83.82, 254.0, side="right")
    pin_net(s, q6.pin("D"), "LED_G", UP, d=5.08)
    pin_net(s, q6.pin("S"), "GND", DOWN, d=2.54)
    pin_net(s, q6.pin("G"), "F_OK", LEFT, G3, 5.08)
    vpart(s, "R100k", "R209", 58.42, 231.14, "+5V", "LED_G")
    vpart(s, "C10u", "C207", 154.94, 251.46, "LED_5V", "GND")
    vpart(s, "C10u", "C208", 180.34, 251.46, "+5V", "GND")
    s.section(226, 192, 406, 240, "C", "ZŁA POLARYZACJA I PUNKTY SERWISOWE", [
        "D221 świeci prądem z odwrotnie podłączonych 24 V, bez programu; R205 i D205 są na KARIS01."])
    d = part(s, "LED_R", "D221", 254.0, 223.52, rot=90, side="right", value="REV 24V")
    s.wire(*d.pin("A"), d.pin("A")[0], d.pin("A")[1] - 2.54)
    s.label("GND", d.pin("A")[0], d.pin("A")[1] - 2.54, rot=UP)
    pin_net(s, d.pin("K"), "REV_K", DOWN, G3, 2.54)
    r = part(s, "R100k", "R210", 289.56, 223.52, side="right")
    s.wire(*r.pin(1), 289.56, r.pin(1)[1] - 2.54)
    s.label("GND", 289.56, r.pin(1)[1] - 2.54, rot=UP)
    pin_net(s, r.pin(2), "REV_K", DOWN, G3, 2.54)
    for i, (ref, net) in enumerate((("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"))):
        tp = part(s, "TP", ref, 320.04 + 27.94 * i, 223.52, value=net, side="right", rot=0 if net == "GND" else 180)
        pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    return s, None


def root_sheet(uuids_out):
    s = Sheet("FRONT03 - diody modułu EPW KARIS-8", B.proj, rev=B.rev, date="2026-12-28", comments=B.comments(1, "Spis i zasady"), refbase=1)
    s.text("FRONT03 - PŁYTKA Z DIODAMI EPW KARIS-8", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - pod przezroczystą pokrywą Gainta D6MG, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "ZASADY", [
        "Dioda RGB kanału pokazuje stan pomiaru; znaczenie kolorów ustala program (propozycja na KARIS01, arkusz 3).",
        "RGB1-RGB4: dowolny użytek, program może im przypisać kolor, miganie albo HEARTBEAT.",
        "Gdy program stanie: wszystkie RGB, RUN, TX i RX gasną, ERR świeci. Dzieje się to sprzętowo.",
        "24V i ZŁA POLARYZACJA świecą bez udziału programu.",
        "Mocowanie: 4 górne słupki obudowy przez tulejki 3,5 mm."])
    s.section(20, 114, 200, 162, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 124.46 + 19.05 * i, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 108, "B", "POLA OD LEWEJ", [
        "1. kanały 1-4 (górny rząd) i 5-8 (dolny)", "2. stan: 24V, RUN, TX, RX, ERR", "3. nazwa, RGB1-RGB4, zła polaryzacja"])
    s.section(206, 114, 406, 150, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Słupki, żebra i szerokość szyjki D6MG: pomiar i wydruk 1:1.",
        "2. Taśma FFC typu A (styki po tej samej stronie na obu końcach)."])
    return s


def build():
    return B.build(root_sheet, [sheet_front, sheet_rgb])


if __name__ == "__main__":
    build()
