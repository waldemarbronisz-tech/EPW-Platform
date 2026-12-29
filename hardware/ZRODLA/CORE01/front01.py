"""Generator schematu FRONT01 rev. B - płytka frontowa EPW CORE: 13 diod stanu i przycisk, taśma FFC 20 żył do CORE01 (J802)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, sheet_symbol, vpart
from parts import FRONT

B = Board("FRONT01", "B", "Płytka frontowa EPW CORE", [("01_front", "Diody i przycisk", 2), ("02_rgb", "Diody RGB i zła polaryzacja", 3)])

# kolejność na płytce: (opis, dioda, rezystor albo None, kolor, skąd, powrót)
LEDS = [("24V", "D201", None, "LED_G", "F_24V", "GND"), ("5V", "D202", "R214", "LED_G", "F_5V", "GND"), ("RUN", "D203", "R203", "LED_G", "OK", "GND"),
        ("BUS A", "D204", "R204", "LED_G", "LED_BUSA", "COM_OS"), ("TX A", "D205", "R205", "LED_Y", "L_TX_A", "GND"), ("RX A", "D206", "R206", "LED_G", "L_RX_A", "GND"),
        ("BUS B", "D207", "R207", "LED_G", "LED_BUSB", "COM_OS"), ("TX B", "D208", "R208", "LED_Y", "L_TX_B", "GND"), ("RX B", "D209", "R209", "LED_G", "L_RX_B", "GND"),
        ("NET", "D210", "R210", "LED_G", "LED_NET", "COM_OS"), ("STUDIO", "D211", "R211", "LED_G", "LED_STUDIO", "COM_OS"), ("TEMP", "D212", "R212", "LED_Y", "LED_TEMP", "COM_OS"),
        ("ALARM", "D213", "R213", "LED_R", "F_5V", "ALARM_K")]


def sheet_front(page):
    s = B.sheet("Diody i przycisk", page)
    s.section(20, 20, 130, 126, "A", "TAŚMA Z CORE01 (J802)", [
        "Styk n = styk 21 - n na CORE01. Rezystory szeregowe są na CORE01.",
        "Złącze od spodu płytki, diody od góry."])
    j = part(s, "FFC20", "J201", 99.06, 73.66, value="CORE01 J802", side="top")
    for n in range(1, 21):
        p, net = j.pin(21 - n), FRONT[n][1]
        if net in G3:
            dg = 43.18 if n % 2 else 25.4
            s.wire(*p, p[0] - dg, p[1]); s.glabel(net, p[0] - dg, p[1], rot=180, shape="passive")
        else:
            s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=180)
    p = j.pin("MP"); s.wire(*p, p[0], p[1] + 2.54); s.label("GND", p[0], p[1] + 2.54, rot=DOWN)
    for x, net in ((27.94, "+3V3"), (40.64, "GND")):
        g = net == "GND"
        pwr(s, net, x, 116.84 if g else 109.22)
        s.wire(x, 109.22, x, 116.84)
        s.label(net, x, 109.22 if g else 116.84, rot=UP if g else DOWN)
    for x, net in ((53.34, "+3V3"), (66.04, "GND")):
        s.flag(x, 109.22)
        s.wire(x, 109.22, x, 116.84)
        s.label(net, x, 116.84, rot=DOWN)

    s.section(136, 20, 290, 126, "B", "RUCH NA MAGISTRALACH: PRZEDŁUŻANIE BŁYSKU", [
        "Ramka trwa ok. 1 ms i nie byłoby jej widać. Zero na linii rozładowuje C201-C204 przez 1 kΩ na CORE01 (0,05 ms),",
        "ładowanie przez 220 kΩ trwa ok. 5 ms. Bramka z histerezą zapala diodę na czas ramki i chwilę po niej."])
    for i, ch in enumerate(("TX_A", "RX_A", "TX_B", "RX_B")):
        x0, y = 160.02 + (76.2 if i % 2 else 0), 60.96 + 35.56 * (i // 2)
        d = part(s, "BAT54", "D%d" % (221 + i), x0, y, side="top")
        k, a = d.pin("K"), d.pin("A")
        pin_net(s, k, "F_" + ch, LEFT, d=2.54)
        xn = x0 + 15.24
        g = part(s, "LVC14", "U201", x0 + 35.56, y, unit=i + 1, side="top")
        gi, go = g.pin(str((1, 3, 5, 9)[i])), g.pin(str((2, 4, 6, 8)[i]))
        s.wire(*a, *gi)
        r = part(s, "R220k", "R%d" % (221 + i), xn, y - 6.35, side="left")
        s.wire(xn, y, *r.pin(2))
        pin_net(s, r.pin(1), "+3V3", UP, d=2.54)
        c = part(s, "C47n", "C%d" % (201 + i), xn, y + 6.35, side="right")
        s.wire(xn, y, *c.pin(1))
        pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
        pin_net(s, go, "L_" + ch, RIGHT, d=2.54)

    s.section(296, 20, 406, 126, "C", "ZASILANIE BRAMEK I PRZYCISK", ["Przycisk zwiera BTN_N do masy. Podciągnięcie i filtr są na CORE01."])
    u = part(s, "LVC14", "U201", 320.04, 71.12, unit=7, side="right")
    pin_net(s, u.pin("14"), "+3V3", UP, d=2.54)
    pin_net(s, u.pin("7"), "GND", DOWN, d=2.54)
    vpart(s, "C100n", "C205", 345.44, 71.12, "+3V3", "GND")
    b = part(s, "BTN", "S201", 378.46, 71.12, side="top", value="TEST / WYŁ.")
    p1, p2 = sorted((b.pin("1"), b.pin("2")))
    pin_net(s, p1, "BTN_N", LEFT, d=2.54)
    pin_net(s, p2, "GND", RIGHT, d=5.08)

    s.section(20, 132, 290, 236, "D", "DIODY", [
        "Prąd ok. 1-2 mA. Rezystor diody 24V jest na CORE01.",
        "Powrót COM_OS: diody sterowane z EPW OS gasną, gdy system stanie, więc nie pokazują nieaktualnego stanu."])
    for i, (name, dref, rref, key, src, ret) in enumerate(LEDS):
        x = 30.48 + 20.32 * i
        d = part(s, key, dref, x, 193.04, rot=90, side="right", hide_value=True)
        a, k = d.pin("A"), d.pin("K")
        up = a[1] < k[1]
        if not up:
            raise SystemExit("dioda: zły obrót")
        if rref:
            r = part(s, {"R214": "R1k5", "R213": "R2k2"}.get(rref, "R1k"), rref, x, 175.26, side="right")
            s.wire(*r.pin(2), *a)
            pin_net(s, r.pin(1), src, UP, d=2.54)
        else:
            pin_net(s, a, src, UP, d=12.7)
        pin_net(s, k, ret, DOWN, d=2.54)
        s.text(name, x - 2.0, 218.0, bold=True)

    s.section(296, 132, 406, 236, "E", "RUN, ALARM I POWRÓT DIOD SYSTEMU", [
        "F_OK = 1: watchdog CORE01 widzi pracujący EPW OS.",
        "ALARM świeci od EPW OS albo sam, gdy system stoi.",
        "Zasila go 5 V: brak OK, także przy braku 3,3 V, otwiera Q202.",
        "Dlatego świeci też podczas startu."])
    for i, (pi, po, a, b_, x) in enumerate((("11", "10", "F_OK", "FAULT", 325.12), ("13", "12", "FAULT", "OK", 375.92))):
        g = part(s, "LVC14", "U201", x, 167.64, unit=5 + i, side="top")
        pin_net(s, g.pin(pi), a, LEFT, d=2.54)
        pin_net(s, g.pin(po), b_, RIGHT, d=2.54)
    for i, (ref, gate, drain) in enumerate((("Q201", "LED_ERR", "ALARM_K"), ("Q204", "OK", "AL_G"), ("Q202", "AL_G", "ALARM_K"), ("Q203", "OK", "COM_OS"))):
        q = part(s, "QBSS", ref, 314.96 + 25.4 * i, 199.39, side="right")
        pin_net(s, q.pin("G"), gate, LEFT, d=2.54)
        pin_net(s, q.pin("D"), drain, UP, d=2.54)
        pin_net(s, q.pin("S"), "GND", DOWN, d=2.54)
    vpart(s, "R100k", "R201", 307.34, 222.25, "LED_ERR", "GND")
    vpart(s, "R1Ms", "R202", 332.74, 222.25, "F_OK", "GND")
    vpart(s, "R100k", "R216", 358.14, 222.25, "OK", "GND")
    vpart(s, "R100k", "R215", 383.54, 222.25, "F_5V", "AL_G")
    return s, (20, 242, 250, 38, 2)


G3 = {"F_SCL": "input", "F_SDA": "bidirectional", "F_OK": "input", "REV_K": "passive", "F_5V": "input"}


def sheet_rgb(page):
    s = B.sheet("Diody RGB i zła polaryzacja", page)
    s.section(20, 20, 250, 170, "A", "CZTERY DIODY RGB DOWOLNEGO UŻYTKU: STEROWNIK PRĄDOWY U202", [
        "LP5012, adres 0x14, na osobnej magistrali I2C3 (GPIO14, 15): zwarcie taśmy nie zatrzyma czujników ani magistral RS-485.",
        "Prąd: 105 x 0,7 V / 10k2 = 7,2 mA na strukturę. Barwę, jasność (PWM 12 bitów, 29 kHz) i przejścia ustawia program.",
        "EN = F_OK: gdy EPW OS stanie, watchdog wyłącza U202 i diody gasną bez udziału programu. Po powrocie rejestry są wyzerowane."])
    u = part(s, "LP5012", "U202", 88.9, 104.14, side="bottom")
    for q, net in (("5", "F_SDA"), ("7", "F_SCL"), ("8", "F_OK")):
        pin_net(s, u.pin(q), net, LEFT, G3, 7.62)
    for q in ("1", "3"):
        p = u.pin(q); s.wire(*p, p[0] - 3.81, p[1]); s.label("GND", p[0] - 3.81, p[1], rot=180)
    s.nc(*u.pin("11"))
    pin_net(s, u.pin("4"), "+3V3", UP, d=2.54)
    for q in ("2", "6", "18"):
        pin_net(s, u.pin(q), "GND", DOWN, d=2.54)
    for q, net in (("9", "IREF"), ("10", "VCAP")):
        p = u.pin(q); s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=180)
    vpart(s, "R10k2", "R231", 33.02, 147.32, "IREF", "GND"); vpart(s, "C1u", "C231", 50.8, 147.32, "VCAP", "GND"); vpart(s, "C1u", "C232", 33.02, 63.5, "+3V3", "GND")
    vpart(s, "R4k7", "R232", 50.8, 63.5, "+3V3", "F_SDA", G3); vpart(s, "R4k7", "R233", 68.58, 63.5, "+3V3", "F_SCL", G3)
    vpart(s, "C10u", "C233", 144.78, 66.04, "F_5V", "GND", G3)
    for i in range(4):
        x, y = 187.96, 50.8 + 30.48 * i
        d = part(s, "RGB", "D%d" % (231 + i), x, y, value="RGB%d" % (i + 1), side="top")
        for q in ("4", "5", "6"):
            a = d.pin(q); s.wire(*a, 170.18, a[1])
        s.wire(170.18, d.pin("5")[1], 170.18, d.pin("6")[1]); s.wire(170.18, d.pin("5")[1], 165.1, d.pin("5")[1])
        s.glabel("F_5V", 165.1, d.pin("5")[1], rot=180, shape="input")
        for k, (q, c) in enumerate((("2", "R"), ("1", "G"), ("3", "B"))):
            pin_net(s, d.pin(q), "RGB%d_%s" % (i + 1, c), RIGHT, d=5.08)
            o = 3 * i + k
            pin_net(s, u.pin(str(12 + o if o < 6 else 13 + o)), "RGB%d_%s" % (i + 1, c), RIGHT, d=5.08)
    s.section(256, 20, 406, 104, "B", "ZŁA POLARYZACJA", ["D235 świeci prądem z odwrotnie podłączonych 24 V.", "Rezystor i dioda blokująca są na CORE01."])
    d = part(s, "LED_R", "D235", 299.72, 66.04, rot=90, side="right", value="REV 24V")
    s.wire(*d.pin("A"), d.pin("A")[0], d.pin("A")[1] - 5.08); s.label("GND", d.pin("A")[0], d.pin("A")[1] - 5.08, rot=UP)
    pin_net(s, d.pin("K"), "REV_K", DOWN, G3, 5.08)
    r = part(s, "R100k", "R234", 335.28, 66.04, side="right")
    s.wire(*r.pin(1), 335.28, r.pin(1)[1] - 2.54); s.label("GND", 335.28, r.pin(1)[1] - 2.54, rot=UP)
    pin_net(s, r.pin(2), "REV_K", DOWN, G3, 2.54)
    s.section(256, 110, 406, 170, "C", "PUNKTY SERWISOWE (PO ZDJĘCIU POKRYWY)", [])
    for i, (ref, net, v) in enumerate((("TP201", "F_5V", "5V"), ("TP202", "+3V3", "3V3"), ("TP203", "GND", "0V"))):
        tp = part(s, "TP", ref, 284.48 + 35.56 * i, 144.78, value=v, side="right", rot=0 if net == "GND" else 180)
        pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, G3, d=2.54)
    return s, (20, 246, 250, 36, 2)


def root_sheet(uuids_out):
    s = Sheet("FRONT01 - płytka frontowa", B.proj, rev=B.rev, date="2026-12-27", comments=B.comments(1, "Spis i zasady"), refbase=1)
    s.text("FRONT01 - PŁYTKA FRONTOWA EPW CORE", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - diody stanu i przycisk pod przezroczystą pokrywą, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "ZASADY", [
        "24V, 5V, RUN i ruch magistral świecą sprzętowo, bez udziału programu.",
        "Pozostałe diody zapala EPW OS; gdy system stanie, gasną.",
        "ALARM świeci z systemu albo sam, gdy system nie działa.",
        "Mocowanie: 4 górne słupki obudowy przez tulejki 3,5 mm (szyjka ma w środku ok. 42 mm)."])
    s.section(20, 114, 200, 162, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 124.46 + 19.05 * i, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "KOLEJNOŚĆ DIOD OD LEWEJ", ["%2d. %s" % (i + 1, l[0]) for i, l in enumerate(LEDS)])
    s.section(206, 156, 406, 242, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Wymiar i miejsce pod pokrywą D9MG-COVER-C: wydruk 1:1.",
        "2. Długość trzpienia przycisku: ma wystawać ok. 1 mm ponad pokrywę.",
        "3. Taśma FFC typu A (styki po tej samej stronie na obu końcach)."])
    return s


def build():
    return B.build(root_sheet, [sheet_front, sheet_rgb])


if __name__ == "__main__":
    build()
