"""Generator schematu CORE01 rev. E - płytka EPW CORE obok Raspberry Pi 5 (obudowa Gainta D9MG): zasilanie z 24 V, 2 x RS-485, nadzór."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, net_at, part, pin_net, pwr, rs485, sheet_symbol, vcap, vpart
from parts import FRONT

B = Board("CORE01", "E", "Płytka EPW CORE do Raspberry Pi 5", [
    ("01_zasilanie", "Zasilanie 24 V na 5 V", 2), ("02_raspberry", "Złącze Raspberry Pi", 3), ("03_uart", "Podwójny UART na SPI", 4),
    ("04_magistrala_a", "Magistrala RS-485 A", 5), ("05_magistrala_b", "Magistrala RS-485 B", 6), ("06_nadzor", "Nadzór i przycisk", 7), ("07_pomiary", "Pomiary, wentylator i front", 8), ("08_diagnostyka", "Pomiar 5 V i 3,3 V, praca z akumulatora", 9)])

# styk złącza 40-stykowego: (sieć, kształt, GPIO)
PI = {1: "+3V3", 17: "+3V3", 6: "GND", 9: "GND", 14: "GND", 20: "GND", 25: "GND", 30: "GND", 34: "GND", 39: "GND",
      19: ("SPI_MOSI", "output", 10), 21: ("SPI_MISO", "input", 9), 23: ("SPI_SCLK", "output", 11), 24: ("SPI_CE0_N", "output", 8),
      18: ("UART_RST_N", "output", 24), 22: ("UART_IRQ_N", "input", 25), 11: ("WD_KICK", "output", 17), 13: ("PWR_OK_N", "input", 27),
      15: ("LED_NET", "output", 22), 16: ("LED_ERR", "output", 23), 37: ("BTN_IO", "input", 26),
      8: ("HB_SDA", "bidirectional", 14), 10: ("HB_SCL", "output", 15), 7: ("BAT_N", "input", 4),
      3: ("I2C_SDA", "bidirectional", 2), 5: ("I2C_SCL", "output", 3), 29: ("LED_STUDIO", "output", 5), 31: ("LED_TEMP", "output", 6), 33: ("LED_BUSA", "output", 13),
      35: ("LED_BUSB", "output", 19), 32: ("FAN_PWM", "output", 12), 36: ("FAN_TACH", "input", 16), 27: "ID_SD", 28: "ID_SC"}


def to_gnd(s, p, d=2.54, net="GND"):
    s.wire(*p, p[0], p[1] + d)
    pwr(s, net, p[0], p[1] + d)


def sheet_power(page):
    s = B.sheet("Zasilanie 24 V na 5 V", page)
    s.section(20, 20, 406, 104, "A", "WEJŚCIE 24 V: BEZPIECZNIK, PRZEPIĘCIA, ODWROTNA POLARYZACJA, PODTRZYMANIE", [
        "Zasilanie 20,4-28 V DC. X201: 1 = +24 V, 2 = 0 V, 3 i 4 = FE (uziemienie funkcjonalne, ekrany kabli).",
        "D201 ogranicza udar do 45,4 V (U201 wytrzymuje 60 V). D202 (100 V) blokuje odwrotną polaryzację, przy udarze ujemnym widzi ok. 70 V.",
        "R207 (10 mΩ): pomiar prądu CORE, przy 3 A 30 mV i 0,09 W; układ pomiarowy na arkuszu 8.",
        "Podtrzymanie: 0,5 x 330 uF x (23^2 - 11^2) = 0,07 J, ok. 9 ms przy 7 W: tylko krótkie zapady. Zasilacz buforowy 24 V jest wymagany."])
    x = part(s, "TB4S", "X201", 35.56, 66.04, value="ZASILANIE 24 V", mirror="y", side="top")
    p1, p2, p3, p4 = [x.pin(i) for i in (1, 2, 3, 4)]
    y = p1[1]
    f = part(s, "FUSE3A", "F201", 63.5, y, rot=90, side="top")
    fa, fb = sorted([f.pin(1), f.pin(2)])
    s.wire(*p1, *fa)
    s.label("V_IN", 48.26, y)
    r = part(s, "R4k7P", "R208", 332.74, 55.88, side="right")
    pin_net(s, r.pin(1), "REV_K", UP, {"REV_K": "passive"}, 2.54)
    dr = part(s, "BAV21", "D204", 332.74, 71.12, rot=90, side="right")
    if dr.pin("A")[1] > dr.pin("K")[1]:
        raise SystemExit("D204: zły obrót")
    s.wire(*r.pin(2), *dr.pin("A"))
    pin_net(s, dr.pin("K"), "V_IN", DOWN, d=2.54)
    s.lines(345.0, 52.0, ["Odwrotne 24 V: prąd płynie", "GND > dioda na froncie >", "REV_K > R208 > D204 > V_IN,", "ok. 4,5 mA, bez programu."], step=3.9)
    s.wire(*p2, 45.72, p2[1])
    s.label("GND", 45.72, p2[1])
    for p in (p3, p4):
        s.wire(*p, 45.72, p[1])
    s.wire(45.72, p3[1], 45.72, p4[1])
    s.wire(45.72, p4[1], 50.8, p4[1])
    s.glabel("FE", 50.8, p4[1], shape="passive")
    s.wire(*fb, 101.6, y)
    s.wire(78.74, y, 78.74, y - 5.08)
    s.glabel("V24_F", 78.74, y - 5.08, rot=90, shape="passive")
    d1 = part(s, "SMCJ28CA", "D201", 91.44, y + 7.62, rot=90, side="right")
    s.wire(91.44, y, *d1.pin("A2"))
    to_gnd(s, d1.pin("A1"))
    d2 = part(s, "SK510", "D202", 109.22, y, rot=180, side="top")
    s.wire(101.6, y, *d2.pin("A"))
    rs = part(s, "RSH10m", "R207", 116.84 + 5.08, y, rot=90, side="bottom")
    ra, rb = sorted([rs.pin(1), rs.pin(2)])
    s.wire(*d2.pin("K"), *ra)
    s.wire(*rb, 215.9, y)
    s.wire(115.57, y, 115.57, y - 5.08)
    s.glabel("V24_P", 115.57, y - 5.08, rot=90, shape="passive")
    for xx, key, ref in ((132.08, "C1000u", "C201"), (149.86, "C4u7", "C202"), (170.18, "C4u7", "C203"), (190.5, "C4u7", "C204"), (208.28, "C100n", "C212")):
        c = part(s, key, ref, xx, y + 6.35, side="right")
        s.wire(xx, y, *c.pin(1))
        to_gnd(s, c.pin(2))
    s.wire(215.9, y, 215.9, y - 5.08)
    pwr(s, "+24V", 215.9, y - 5.08)
    s.flag(203.2, y)
    c = part(s, "C1n2k", "C205", 246.38, y + 6.35, side="right")
    s.wire(*c.pin(1), 246.38, y - 2.54)
    s.glabel("FE", 246.38, y - 2.54, rot=90, shape="passive")
    to_gnd(s, c.pin(2))
    s.flag(271.78, y)
    s.wire(271.78, y, 271.78, y + 7.62)
    pwr(s, "GND", 271.78, y + 7.62, show=True)

    s.section(20, 110, 270, 236, "B", "PRZETWORNICA 5,1 V: 3 A CIĄGLE, 5 A CHWILOWO", [
        "U201 (TPS54560B, 400 kHz) liczona według przykładu z karty TI dla 5 V / 5 A.",
        "Uwy = 0,8 V x (1 + 54,9k / 10,2k) = 5,11 V. Start przy ok. 14 V, wyłączenie przy ok. 11 V (R201, R202).",
        "L201: tętnienie 1,3 A przy 30 V, prąd szczytowy 5,6 A. Kompensacja R204, C207, C208 wprost z przykładu TI."])
    u = part(s, "TPS54560", "U201", 116.84, 165.1, side="top")
    vin, en, rt, comp = u.pin("VIN"), u.pin("EN"), u.pin("RT/CLK"), u.pin("COMP")
    boot, sw, fbp, g = u.pin("BOOT"), u.pin("SW"), u.pin("FB"), u.pin("7")
    s.wire(*vin, 45.72, vin[1])
    s.wire(45.72, vin[1], 45.72, vin[1] - 5.08)
    pwr(s, "+24V", 45.72, vin[1] - 5.08)
    ru = part(s, "R887k", "R201", 58.42, vin[1] + 6.35, side="right")
    s.wire(58.42, vin[1], *ru.pin(1))
    rd = part(s, "R76k8", "R202", 58.42, vin[1] + 19.05, side="right")
    s.wire(*ru.pin(2), *rd.pin(1))
    to_gnd(s, rd.pin(2))
    ym = ru.pin(2)[1] + 2.54
    s.wire(58.42, ym, 50.8, ym)
    s.label("EN_5V", 50.8, ym, rot=180)
    s.wire(*en, en[0] - 5.08, en[1])
    s.label("EN_5V", en[0] - 5.08, en[1], rot=180)
    s.wire(*comp, comp[0] - 5.08, comp[1])
    s.label("COMP", comp[0] - 5.08, comp[1], rot=180)
    s.wire(*rt, rt[0] - 5.08, rt[1])
    s.label("RT", rt[0] - 5.08, rt[1], rot=180)
    r = part(s, "R243k", "R203", 45.72, 212.09, side="right")
    s.wire(*r.pin(1), 45.72, r.pin(1)[1] - 2.54)
    s.label("RT", 45.72, r.pin(1)[1] - 2.54, rot=90)
    to_gnd(s, r.pin(2))
    r = part(s, "R16k9", "R204", 73.66, 203.2, side="right")
    s.wire(*r.pin(1), 73.66, 194.31)
    s.label("COMP", 73.66, 194.31, rot=90)
    c = part(s, "C4n7", "C207", 73.66, 214.63, side="right")
    s.wire(*r.pin(2), *c.pin(1))
    to_gnd(s, c.pin(2))
    c = part(s, "C47p", "C208", 93.98, 208.28, side="right")
    s.path((73.66, 196.85), (93.98, 196.85), c.pin(1))
    to_gnd(s, c.pin(2))
    to_gnd(s, g)
    cb = part(s, "C100n", "C206", 139.7, boot[1], rot=90, side="top")
    ca, cc = sorted([cb.pin(1), cb.pin(2)])
    s.wire(*boot, *ca)
    xs = 149.86
    s.path(cc, (xs, cc[1]), (xs, sw[1]))
    s.wire(*sw, xs, sw[1])
    d = part(s, "B560C", "D203", xs, sw[1] + 8.89, rot=270, side="right")
    s.wire(xs, sw[1], *d.pin("K"))
    to_gnd(s, d.pin("A"))
    l = part(s, "L8u2", "L201", 162.56, sw[1], rot=90, side="top")
    la, lb = sorted([l.pin(1), l.pin(2)])
    s.wire(xs, sw[1], *la)
    s.wire(*lb, 254.0, sw[1])
    rh = part(s, "R54k9", "R205", 180.34, sw[1] + 6.35, side="right")
    s.wire(180.34, sw[1], *rh.pin(1))
    rl = part(s, "R10k2", "R206", 180.34, sw[1] + 19.05, side="right")
    s.wire(*rh.pin(2), *rl.pin(1))
    to_gnd(s, rl.pin(2))
    ym = rh.pin(2)[1] + 2.54
    s.wire(180.34, ym, 172.72, ym)
    s.label("FB_5V", 172.72, ym, rot=180)
    s.wire(*fbp, fbp[0] + 2.54, fbp[1])
    s.label("FB_5V", fbp[0] + 2.54, fbp[1])
    for i in range(3):
        xx = 200.66 + 16.51 * i
        c = part(s, "C47uC", "C%d" % (209 + i), xx, sw[1] + 6.35, side="right")
        s.wire(xx, sw[1], *c.pin(1))
        to_gnd(s, c.pin(2))
    s.wire(254.0, sw[1], 254.0, sw[1] - 5.08)
    pwr(s, "+5V", 254.0, sw[1] - 5.08)
    s.flag(246.38, sw[1])
    s.section(276, 110, 406, 170, "C", "BILANS MOCY (SZACUNEK)", [
        "Raspberry Pi 5: typowo 5-8 W, szczyt do 25 W z urządzeniami USB.",
        "Dwie magistrale: 2 x 130 mA z 5 V = 1,3 W. Przekaźnik: 0,1 W.",
        "Wejście przy 8 W: ok. 0,4 A z 24 V; przy 26 W: 1,3 A (20 V: 1,6 A).",
        "Straty z D202: ok. 1,5 W przy 1,7 A, 5 W przy 5 A (D203 2,8 W).",
        "Prąd ciągły 3 A to założenie: potwierdzić pomiarem w obudowie.",
        "D203 i U201 potrzebują wylewki miedzi z przelotkami.",
        "Do Raspberry Pi: złącze J303 i przewód z wtykiem USB-C."])
    s.section(276, 176, 406, 236, "D", "UWAGI", [
        "J303 zajmuje gniazdo USB-C: drugiego zasilacza nie da się wpiąć.",
        "W Raspberry Pi ustawić PSU_MAX_CURRENT=3000 (EEPROM):",
        "urządzenia USB dostają wtedy łącznie do 0,6 A.",
        "Wartość 5000 dopiero po pomiarze temperatury w obudowie.",
        "+3V3 na tej płytce pochodzi z Raspberry Pi (styki 1, 17)."])
    return s, (20, 246, 250, 36, 3)


def sheet_pi(page):
    s = B.sheet("Złącze Raspberry Pi", page)
    s.section(20, 20, 210, 200, "A", "ZŁĄCZE 40-STYKOWE", [
        "Taśma 40 żył 1:1 do złącza Raspberry Pi, jak najkrótsza (do 10 cm). Styk 1 do styku 1, czerwona żyła.",
        "SPI0: UART-y magistral. GPIO0/1 (ID_SD, ID_SC): pamięć identyfikacyjna płytki.",
        "Styki 2 i 4 (+5 V) wolne: żyły taśmy są za cienkie na zasilanie komputera, idzie ono przez J303.",
        "I2C1 (GPIO2, 3) ma podciągnięcia na Raspberry Pi. GPIO14, 15: osobna magistrala I2C3 diod RGB. GPIO7, 18, 20, 21 wolne."])
    j = part(s, "IDC40", "J301", 109.22, 116.84, side="top")
    for n in range(1, 41):
        p = j.pin(str(n))
        sg = -1 if n % 2 else 1
        v = PI.get(n)
        if v is None:
            s.nc(*p)
        elif isinstance(v, str):
            s.wire(*p, p[0] + sg * 5.08, p[1])
            s.label(v, p[0] + sg * 5.08, p[1], rot=180 if n % 2 else 0)
        else:
            s.wire(*p, p[0] + sg * 17.78, p[1])
            s.glabel(v[0], p[0] + sg * 17.78, p[1], rot=180 if n % 2 else 0, shape=v[1])
    for x, net in ((40.64, "+5V"), (53.34, "+3V3"), (66.04, "GND")):
        gn = net == "GND"
        pwr(s, net, x, 180.34 if not gn else 187.96)
        s.wire(x, 180.34, x, 187.96)
        s.label(net, x, 180.34 if gn else 187.96, rot=90 if gn else 270)
    s.flag(81.28, 180.34)
    s.wire(81.28, 180.34, 81.28, 187.96)
    s.label("+3V3", 81.28, 187.96, rot=270)
    s.section(216, 20, 406, 120, "B", "PAMIĘĆ IDENTYFIKACYJNA PŁYTKI", [
        "Adres 0x50, układ jak w pierwszych płytkach HAT (nie HAT+).",
        "System czyta ją przy starcie i sam ładuje ustawienia płytki (UART-y na SPI).",
        "Zapis fabryczny: zewrzeć J302. Normalnie zapis zablokowany (WP = 1)."])
    u = part(s, "EE32", "U301", 292.1, 76.2, side="bottom")
    for a in ("A0", "A1", "A2"):
        p = u.pin(a)
        s.wire(*p, p[0] - 5.08, p[1])
        s.label("GND", p[0] - 5.08, p[1], rot=180)
    to_gnd(s, u.pin("GND"))
    v = u.pin("VCC")
    s.wire(*v, v[0], v[1] - 2.54)
    pwr(s, "+3V3", v[0], v[1] - 2.54)
    for nm, net in (("SDA", "ID_SD"), ("SCL", "ID_SC"), ("WP", "EE_WP")):
        p = u.pin(nm)
        s.wire(*p, p[0] + 7.62, p[1])
        s.label(net, p[0] + 7.62, p[1])
    for i, (net, ref, key) in enumerate((("ID_SD", "R301", "R3k9"), ("ID_SC", "R302", "R3k9"), ("EE_WP", "R303", "R10k"))):
        x = 330.2 + 15.24 * i
        r = part(s, key, ref, x, 72.39, side="right")
        s.wire(*r.pin(1), x, 66.04)
        pwr(s, "+3V3", x, 66.04)
        s.wire(*r.pin(2), x, 81.28)
        s.label(net, x, 81.28, rot=270)
    jw = part(s, "HDR2", "J302", 388.62, 73.66, value="ZAPIS", side="bottom")
    a, b = jw.pin(1), jw.pin(2)
    s.wire(*a, a[0] - 2.54, a[1])
    s.label("EE_WP", a[0] - 2.54, a[1], rot=180)
    s.path(b, (b[0], b[1] + 5.08))
    pwr(s, "GND", b[0], b[1] + 5.08)
    vcap(s, "C100n", "C301", 236.22, 68.58, "+3V3", "GND")
    vcap(s, "C10u", "C302", 254.0, 68.58, "+5V", "GND")
    s.section(216, 126, 406, 200, "C", "MECHANIKA I ZASILANIE RASPBERRY PI", [
        "Obudowa Gainta D9MG (9 TE): 24 mm na wtyki HDMI i USB-C, Raspberry Pi 56 mm, ta płytka 71,8 x 86,7 mm.",
        "J303: 1 = +5 V, 2 = 0 V. Przewód 0,75 mm2, do 20 cm, wtyk USB-C na 5 A.",
        "Zamiana żył niszczy komputer: przed pierwszym wpięciem sprawdzić biegunowość miernikiem."])
    j3 = part(s, "VH2", "J303", 320.04, 170.18, side="right")
    a, b = j3.pin(1), j3.pin(2)
    s.wire(*a, a[0] - 10.16, a[1])
    s.wire(a[0] - 10.16, a[1], a[0] - 10.16, a[1] - 5.08)
    pwr(s, "+5V", a[0] - 10.16, a[1] - 5.08)
    s.wire(*b, b[0] - 10.16, b[1])
    s.wire(b[0] - 10.16, b[1], b[0] - 10.16, b[1] + 5.08)
    pwr(s, "GND", b[0] - 10.16, b[1] + 5.08)
    return s, (20, 204, 386, 38, 5)


def sheet_uart(page):
    s = B.sheet("Podwójny UART na SPI", page)
    s.section(20, 20, 260, 200, "A", "UART SC16IS752 (SPI, 2 x 64 BAJTY BUFORA)", [
        "Sprzętowo steruje kierunkiem RS-485: RTS = 0 od pierwszego do ostatniego bitu ramki, bez udziału Linuksa.",
        "Q401, Q402 odwracają RTS: po restarcie RTS = 1, więc DE = 0 i magistrala jest wolna.",
        "Kwarc 14,7456 MHz: dokładnie 9600, 19200, 57600 i 115200 bit/s. SPI do 4 MHz."])
    u = part(s, "SC16IS752", "U401", 129.54, 116.84, side="bottom")
    v = u.pin("VDD")
    s.wire(*v, v[0], v[1] - 2.54)
    pwr(s, "+3V3", v[0], v[1] - 2.54)
    to_gnd(s, u.pin("22"))
    for pn, net, shp in (("5", "UART_RST_N", "input"), ("15", "UART_IRQ_N", "output"), ("10", "SPI_CE0_N", "input"), ("11", "SPI_MOSI", "input"),
                         ("12", "SPI_MISO", "output"), ("13", "SPI_SCLK", "input")):
        p = u.pin(pn)
        s.wire(*p, p[0] - 22.86, p[1])
        s.glabel(net, p[0] - 22.86, p[1], rot=180, shape=shp)
    for pn in ("14", "9"):
        p = u.pin(pn)
        s.wire(*p, p[0] - 5.08, p[1])
        s.label("GND", p[0] - 5.08, p[1], rot=180)
    for pn, net in (("6", "X1"), ("7", "X2")):
        p = u.pin(pn)
        s.wire(*p, p[0] - 5.08, p[1])
        s.label(net, p[0] - 5.08, p[1], rot=180)
    for pn, net, shp in (("3", "TX_A", "output"), ("4", "RX_A", "input"), ("23", "TX_B", "output"), ("24", "RX_B", "input")):
        p = u.pin(pn)
        s.wire(*p, p[0] + 22.86, p[1])
        s.glabel(net, p[0] + 22.86, p[1], shape=shp)
    for pn, net in (("1", "RTS_A"), ("17", "RTS_B"), ("2", "GND"), ("16", "GND")):
        p = u.pin(pn)
        s.wire(*p, p[0] + 5.08, p[1])
        s.label(net, p[0] + 5.08, p[1])
    for pn in ("18", "19", "20", "21", "25", "26", "27", "28"):
        s.nc(*u.pin(pn))
    # kwarc
    x0, y0 = 55.88, 162.56
    q = part(s, "XTAL14", "Y401", x0, y0, side="top")
    s.wire(*q.pin("1"), x0 - 15.24, y0)
    s.wire(*q.pin("3"), x0 + 15.24, y0)
    s.label("X1", x0 - 15.24, y0, rot=90)
    s.label("X2", x0 + 15.24, y0)
    for x, ref in ((x0 - 15.24, "C401"), (x0 + 15.24, "C402")):
        c = part(s, "C22p", ref, x, y0 + 6.35, side="left" if x < x0 else "right")
        s.wire(x, y0, *c.pin(1))
        to_gnd(s, c.pin(2))
    p = q.pin("4")
    to_gnd(s, p, y0 + 12.7 - p[1])
    p = q.pin("2")
    s.path(p, (x0 + 27.94, p[1]), (x0 + 27.94, y0 + 2.54))
    pwr(s, "GND", x0 + 27.94, y0 + 2.54)
    for i, (key, ref) in enumerate((("C100n", "C403"), ("C10u", "C404"))):
        vcap(s, key, ref, 157.48 + 15.24 * i, 58.42, "+3V3", "GND")
    for x, ref, key, net in ((198.12, "R401", "R1k", "UART_IRQ_N"), (213.36, "R402", "R10k", "UART_RST_N")):
        r = part(s, key, ref, x, 64.77, side="right")
        s.wire(*r.pin(1), x, 58.42)
        pwr(s, "+3V3", x, 58.42)
        s.wire(*r.pin(2), x, 71.12)
        s.glabel(net, x, 71.12, rot=270, shape="input")
    s.section(266, 20, 406, 120, "B", "ODWRÓCENIE KIERUNKU NADAWANIA", ["RTS = 0 (nadawanie): tranzystor zatkany, DE = 1.",
                                                                       "RTS = 1 (odbiór, restart): tranzystor przewodzi, DE = 0. R409, R410: odbiór także, gdy UART jeszcze nie działa."])
    for i, ch in enumerate("AB"):
        x = 304.8 + 60.96 * i
        t = part(s, "Q7002", "Q%d" % (401 + i), x, 91.44, side="right")
        g, sr, dr = t.pin("G"), t.pin("S"), t.pin("D")
        s.wire(*g, g[0] - 5.08, g[1])
        s.label("RTS_" + ch, g[0] - 5.08, g[1], rot=180)
        rg = part(s, "R10k", "R%d" % (409 + i), g[0] - 2.54, g[1] - 7.62, side="left")
        s.wire(*rg.pin(2), g[0] - 2.54, g[1])
        s.wire(*rg.pin(1), g[0] - 2.54, rg.pin(1)[1] - 2.54)
        pwr(s, "+3V3", g[0] - 2.54, rg.pin(1)[1] - 2.54)
        to_gnd(s, sr)
        r = part(s, "R4k7", "R%d" % (403 + i), dr[0], dr[1] - 11.43, side="right")
        s.wire(*r.pin(2), *dr)
        s.wire(*r.pin(1), dr[0], r.pin(1)[1] - 2.54)
        pwr(s, "+3V3", dr[0], r.pin(1)[1] - 2.54)
        ym = dr[1] - 3.81
        s.wire(dr[0], ym, dr[0] + 10.16, ym)
        s.glabel("DE_" + ch, dr[0] + 10.16, ym, shape="output")
    return s, (20, 206, 250, 60, 3)


def bus(ch):
    def f(page):
        s = B.sheet("Magistrala RS-485 %s" % ch, page)
        s.section(20, 20, 270, 170, "A", "MAGISTRALA %s, IZOLOWANA" % ch, [
            "Do 60 modułów na magistralę (praktycznie), adresy 1-127; THVD2410 to 1/8 obciążenia jednostkowego, więc elektrycznie do 256 węzłów.",
            "Każda magistrala ma własną izolację: zwarcie lub udar na jednej nie zatrzymuje drugiej.",
            "R%d08 i C%d07 łączą 0 V magistrali z uziemieniem FE: odprowadzają ładunki i zakłócenia." % (page, page)])
        rs485(s, page * 100, "BUS_" , 30.48, 43.18, "TX_" + ch, "RX_" + ch, "DE_" + ch, fe="FE", term="TB4S")
        s.section(276, 20, 406, 170, "B", "UWAGI", [
            "X%d01: 1 = A, 2 = B, 3 = 0 V magistrali, 4 = FE (ekran)." % page,
            "J%d01: terminator, założony, gdy CORE jest na końcu linii." % page,
            "U%d03 wytrzymuje trwale 24 V na A, B i 0V; rozpoznaje ciszę na linii." % page,
            "D%d01 NUP3105L przy zacisku: udary na liniach A i B." % page,
            "Skrętka ekranowana, ekran tylko tu do FE.",
            "Kabel między budynkami: dodatkowy ochronnik RS-485",
            "na obu końcach."])
        return s, (20, 246, 250, 36, 2)
    return f


def sheet_sup(page):
    s = B.sheet("Nadzór i przycisk", page)
    s.section(20, 20, 406, 112, "A", "WATCHDOG SPRZĘTOWY I STYK STANU CORE", [
        "EPW-OS zmienia stan WD_KICK 50 razy na sekundę. Pompa C701, D701, D702 utrzymuje Q701 w przewodzeniu i załącza K701.",
        "Gdy program lub Linux stanie, po ok. 1-4 s (rozrzut progu Q701) K701 puszcza: styk melduje awarię na zewnątrz (lampka, SMS, drugi sterownik).",
        "Moduły w tym czasie same przechodzą w swój stan awaryjny. Styk nie restartuje komputera: robi to watchdog w Raspberry Pi."])
    yk = 78.74
    s.wire(35.56, yk, 40.64, yk)
    s.glabel("WD_KICK", 35.56, yk, rot=180, shape="input")
    r = part(s, "R1k", "R701", 44.45, yk, rot=90, side="top")
    a, b = sorted([r.pin(1), r.pin(2)])
    c = part(s, "C1u", "C701", 57.15, yk, rot=90, side="bottom")
    ca, cb = sorted([c.pin(1), c.pin(2)])
    s.wire(*b, *ca)
    xn = 68.58
    s.wire(*cb, xn, yk)
    d1 = part(s, "1N4148", "D701", xn, yk - 7.62, rot=270, side="left")
    s.wire(xn, yk, *d1.pin("A"))
    s.wire(*d1.pin("K"), xn, d1.pin("K")[1] - 2.54)
    pwr(s, "+3V3", xn, d1.pin("K")[1] - 2.54)
    d2 = part(s, "1N4148", "D702", 78.74, yk, rot=0, side="top")
    s.wire(xn, yk, *d2.pin("K"))
    xr = 93.98
    s.wire(*d2.pin("A"), 124.46, yk)
    c = part(s, "C10u", "C702", xr, yk - 7.62, side="right")
    s.wire(xr, yk, *c.pin(2))
    s.wire(*c.pin(1), xr, c.pin(1)[1] - 2.54)
    pwr(s, "+3V3", xr, c.pin(1)[1] - 2.54)
    r = part(s, "R1k", "R702", 128.27, yk, rot=90, side="bottom")
    a, b = sorted([r.pin(1), r.pin(2)])
    s.wire(124.46, yk, *a)
    q = part(s, "AO3401", "Q701", 149.86, yk, side="right", mirror="x")
    qb, qe, qc = q.pin("G"), q.pin("S"), q.pin("D")
    s.wire(*b, *qb)
    r = part(s, "R220k", "R703", 138.43, yk - 7.62, side="left")
    s.wire(138.43, yk, *r.pin(2))
    s.wire(*r.pin(1), 138.43, r.pin(1)[1] - 2.54)
    pwr(s, "+3V3", 138.43, r.pin(1)[1] - 2.54)
    s.wire(*qe, qe[0], qe[1] - 5.08)
    pwr(s, "+3V3", qe[0], qe[1] - 5.08)
    yc = qc[1] + 5.08
    s.wire(*qc, qc[0], yc)
    s.wire(qc[0], yc, 165.1, yc)
    s.glabel("CORE_OK", 165.1, yc, shape="output")
    r = part(s, "R10k", "R704", qc[0], yc + 6.35, side="left")
    s.wire(qc[0], yc, *r.pin(1))
    to_gnd(s, r.pin(2))
    # przekaźnik
    r = part(s, "R4k7", "R705", 193.04, 93.98, rot=90, side="top")
    a, b = sorted([r.pin(1), r.pin(2)])
    s.wire(*a, a[0] - 2.54, a[1])
    s.glabel("CORE_OK", a[0] - 2.54, a[1], rot=180, shape="input")
    t = part(s, "BC847B", "Q702", 208.28, 93.98, side="right")
    s.wire(*b, *t.pin("B"))
    to_gnd(s, t.pin("E"))
    s.wire(*t.pin("C"), t.pin("C")[0], t.pin("C")[1] - 2.54)
    s.label("K_COIL", t.pin("C")[0], t.pin("C")[1] - 2.54, rot=90)
    k = part(s, "RELAY5", "K701", 246.38, 76.2, side="bottom")
    p = k.pin("1")
    s.wire(*p, p[0], p[1] - 2.54)
    pwr(s, "+5V", p[0], p[1] - 2.54)
    p = k.pin("8")
    s.path(p, (p[0], p[1] + 2.54), (p[0] - 5.08, p[1] + 2.54))
    s.label("K_COIL", p[0] - 5.08, p[1] + 2.54, rot=180)
    for pn, net, sg in (("3", "ST_COM", 1), ("2", "ST_NC", -1), ("4", "ST_NO", -1)):
        p = k.pin(pn)
        s.wire(*p, p[0], p[1] + sg * 2.54)
        s.label(net, p[0], p[1] + sg * 2.54, rot=270 if sg > 0 else 90)
    for pn in ("5", "6", "7"):
        s.nc(*k.pin(pn))
    d = part(s, "1N4148", "D703", 226.06, 66.04, rot=270, side="left")
    s.wire(*d.pin("K"), 226.06, d.pin("K")[1] - 2.54)
    pwr(s, "+5V", 226.06, d.pin("K")[1] - 2.54)
    s.wire(*d.pin("A"), 226.06, d.pin("A")[1] + 2.54)
    s.label("K_COIL", 226.06, d.pin("A")[1] + 2.54, rot=270)
    x = part(s, "TB3S", "X701", 287.02, 78.74, value="STAN CORE", side="top")
    for n, net in ((1, "ST_COM"), (2, "ST_NO"), (3, "ST_NC")):
        p = x.pin(n)
        s.wire(*p, p[0] - 5.08, p[1])
        s.label(net, p[0] - 5.08, p[1], rot=180)

    s.section(20, 118, 160, 236, "B", "WYKRYCIE ZANIKU 24 V", [
        "PWR_OK_N = 0: zasilanie dobre. 1: napięcie poniżej ok. 19,3 V.",
        "Od sygnału do wyłączenia zostaje kilka ms: znacznik awarii, nie zapis.",
        "Bazę chroni tryb WAL, zamknięcie systemu: zasilacz buforowy.",
        "D705 chroni bazę Q703 przy odwrotnej polaryzacji."])
    y = 185.42
    z = part(s, "Z15", "D704", 48.26, y - 20.32, rot=270, side="right")
    kz, az = z.pin("K"), z.pin("A")
    if kz[1] > az[1]:
        raise SystemExit("D704: zły obrót")
    s.wire(*kz, kz[0], kz[1] - 5.08)
    s.glabel("V24_F", kz[0], kz[1] - 5.08, rot=90, shape="passive")
    r = part(s, "R10kP", "R706", 48.26, y - 8.89, side="right")
    s.wire(*az, *r.pin(1))
    s.wire(*r.pin(2), 48.26, y)
    t = part(s, "BC847B", "Q703", 106.68, y, side="right")
    s.wire(48.26, y, *t.pin("B"))
    r = part(s, "R10k", "R707", 66.04, y + 7.62, side="right")
    s.wire(66.04, y, *r.pin(1))
    to_gnd(s, r.pin(2))
    d = part(s, "1N4148", "D705", 86.36, y + 7.62, rot=270, side="right")
    s.wire(86.36, y, *d.pin("K"))
    to_gnd(s, d.pin("A"))
    to_gnd(s, t.pin("E"))
    pc = t.pin("C")
    r = part(s, "R10k", "R708", pc[0], pc[1] - 11.43, side="right")
    s.wire(*r.pin(2), *pc)
    s.wire(*r.pin(1), pc[0], r.pin(1)[1] - 2.54)
    pwr(s, "+3V3", pc[0], r.pin(1)[1] - 2.54)
    s.wire(pc[0], pc[1] - 3.81, pc[0] + 12.7, pc[1] - 3.81)
    s.glabel("PWR_OK_N", pc[0] + 12.7, pc[1] - 3.81, shape="output")

    s.section(166, 118, 270, 236, "C", "PRZYCISK NA FRONCIE", [
        "Przytrzymanie 3 s: bezpieczne zamknięcie systemu.", "Krótko: test diod. Przycisk jest na płytce FRONT01.", "R812 chroni wejście Raspberry Pi przed ładunkiem z przycisku."])
    s.wire(190.5, 193.04, 208.28, 193.04)
    s.glabel("BTN_N", 208.28, 193.04, shape="output")
    vpart(s, "R1k", "R812", 246.38, 193.04, "BTN_N", "BTN_IO", {"BTN_N": "passive", "BTN_IO": "output"})
    r = part(s, "R10k", "R709", 190.5, 193.04 - 7.62, side="right")
    s.wire(190.5, 193.04, *r.pin(2))
    pin_net(s, r.pin(1), "+3V3", UP, d=2.54)
    c = part(s, "C100n", "C703", 190.5, 193.04 + 7.62, side="right")
    s.wire(190.5, 193.04, *c.pin(1))
    to_gnd(s, c.pin(2))

    s.section(276, 118, 406, 236, "D", "STYK STANU X701", [
        "1 = wspólny, 2 = zwarty gdy CORE działa, 3 = zwarty przy awarii.",
        "Obciążalność: do 1 A / 30 V DC, tylko obwody SELV (nie 230 V)."])
    return s, (20, 246, 250, 36, 3)


def sheet_meas(page):
    s = B.sheet("Pomiary, wentylator i front", page)
    I2 = {"I2C_SDA": "bidirectional", "I2C_SCL": "input", "V24_P": "passive", "V24_F": "passive", "FAN_PWM": "input", "FAN_TACH": "output", "CORE_OK": "input",
          "TX_A": "input", "RX_A": "input", "TX_B": "input", "RX_B": "input", "BTN_N": "passive"}
    I2.update({k: "input" for k in ("LED_BUSA", "LED_BUSB", "LED_NET", "LED_STUDIO", "LED_TEMP", "LED_ERR")})
    s.section(20, 20, 150, 104, "A", "TEMPERATURA I WILGOTNOŚĆ W OBUDOWIE", [
        "U801 SHT41, adres 0x44. Leży na chłodnym brzegu, oddzielony wycięciami.",
        "EPW OS liczy punkt rosy i ostrzega przed skraplaniem.",
        "Nie myć płytki po wlutowaniu: otwór czujnika musi zostać czysty."])
    u = part(s, "SHT41", "U801", 81.28, 71.12, side="right")
    pin_net(s, u.pin(1), "I2C_SDA", LEFT, I2, 7.62)
    pin_net(s, u.pin(2), "I2C_SCL", LEFT, I2, 7.62)
    pin_net(s, u.pin(3), "+3V3", UP, d=2.54)
    pin_net(s, u.pin(4), "GND", DOWN, d=2.54)
    vpart(s, "C100n", "C801", 121.92, 71.12, "+3V3", "GND")

    s.section(156, 20, 286, 104, "B", "POMIAR 24 V, PRĄDU I TEMPERATURY PRZETWORNICY", [
        "U802 INA237, adres 0x40. Mierzy napięcie za D202, prąd na R207 i własną temperaturę.",
        "Zakres 40,96 mV / 10 mΩ = 4,1 A. Napięcie do 85 V: wytrzymuje udar po D201.",
        "Napięcia 5 V i 3,3 V mierzy U901 (arkusz 9)."])
    u = part(s, "INA237", "U802", 215.9, 71.12, side="top")
    pin_net(s, u.pin(8), "+24V", LEFT, d=12.7)
    pin_net(s, u.pin(10), "V24_P", LEFT, I2, 7.62)
    p = u.pin(9)
    s.wire(*p, p[0] - 5.08, p[1])
    s.wire(p[0] - 5.08, p[1], p[0] - 5.08, p[1] + 5.08)
    s.wire(p[0] - 5.08, p[1] + 5.08, p[0] - 20.32, p[1] + 5.08)
    s.wire(p[0] - 20.32, p[1] + 5.08, p[0] - 20.32, p[1] - 2.54)
    pwr(s, "+24V", p[0] - 20.32, p[1] - 2.54)
    pin_net(s, u.pin(4), "I2C_SDA", RIGHT, I2, 7.62)
    pin_net(s, u.pin(5), "I2C_SCL", RIGHT, I2, 7.62)
    s.nc(*u.pin(3))
    for q in (u.pin(1), u.pin(2)):
        s.wire(*q, q[0] + 7.62, q[1])
        s.label("GND", q[0] + 7.62, q[1])
    pin_net(s, u.pin(6), "+3V3", UP, d=2.54)
    pin_net(s, u.pin(7), "GND", DOWN, d=2.54)
    vpart(s, "C100n", "C802", 266.7, 71.12, "+3V3", "GND")

    s.section(292, 20, 406, 170, "C", "WENTYLATOR OBUDOWY 5 V", [
        "J801: 1 = masa, 2 = +5 V załączane, 3 = obroty. Wentylator 30 x 30 x 10 mm, 5 V, do 0,2 A, 2 lub 3 przewody.",
        "GPIO12 = 1 kręci, 0 stoi. R801 daje 1, dopóki system nie przejmie sterowania.",
        "Załączać powoli (sekundy), nie sygnałem PWM: Q802 odcina całe zasilanie wentylatora.",
        "Obroty: 2 impulsy na obrót, tylko w wersji z 3 przewodami. F801 chroni szynę 5 V."])
    j = part(s, "FAN3", "J801", 381.0, 76.2, side="right")
    p = j.pin(1)
    s.wire(*p, p[0] - 12.7, p[1])
    s.label("GND", p[0] - 12.7, p[1], rot=180)
    for n, net in ((2, "FAN_SW"), (3, "TACH")):
        pin_net(s, j.pin(n), net, LEFT, d=12.7)
    vpart(s, "PTC035", "F801", 302.26, 71.12, "+5V", "FAN_5V")
    vpart(s, "C10u", "C803", 317.5, 71.12, "FAN_5V", "GND")
    vpart(s, "R10k", "R805", 332.74, 71.12, "FAN_5V", "FAN_G")
    vpart(s, "SS110F", "D801", 393.7, 71.12, "FAN_SW", "GND", rot=270, side="right")
    q = part(s, "AO3401", "Q802", 350.52, 71.12, side="right", mirror="x")
    pin_net(s, q.pin("S"), "FAN_5V", UP if q.pin("S")[1] < q.pin("D")[1] else DOWN, d=5.08); pin_net(s, q.pin("D"), "FAN_SW", DOWN if q.pin("S")[1] < q.pin("D")[1] else UP, d=5.08)
    pin_net(s, q.pin("G"), "FAN_G", LEFT, d=2.54)
    q = part(s, "QBSS", "Q801", 332.74, 111.76, side="right")
    pin_net(s, q.pin("D"), "FAN_G", UP, d=5.08)
    pin_net(s, q.pin("S"), "GND", DOWN, d=2.54)
    g = q.pin("G")
    s.wire(*g, 312.42, g[1])
    s.glabel("FAN_PWM", 312.42, g[1], rot=180, shape="input")
    r = part(s, "R10k", "R801", 322.58, g[1] - 6.35, side="left")
    s.wire(322.58, g[1], *r.pin(2))
    s.wire(*r.pin(1), 322.58, r.pin(1)[1] - 2.54); pwr(s, "+3V3", 322.58, r.pin(1)[1] - 2.54)
    vpart(s, "R10k", "R802", 358.14, 109.22, "+3V3", "TACH")
    vpart(s, "R1k", "R803", 373.38, 109.22, "TACH", "FAN_TACH", I2)
    vpart(s, "C10n", "C804", 391.16, 109.22, "FAN_TACH", "GND", I2)

    s.section(20, 110, 286, 236, "D", "TAŚMA DO PŁYTKI FRONTOWEJ FRONT01", [
        "J802, FFC 20 żył, styk n = styk 21 - n na FRONT01. Diody 24V, 5V, RUN i ruchu magistral działają bez udziału programu.",
        "Rezystory przy J802 oddzielają taśmę. R810 = 100k: zwarcie F_OK z sąsiednią żyłą daje na CORE_OK ok. 0,3 V, przekaźnik i tak opada.",
        "Żyłę 5 V (diody RGB do 86 mA) chroni F802, żyłę 3,3 V chroni F803.",
        "Dioda 24V: (28 - 2) / 10k = 2,6 mA, 68 mW na R804 (0805). Zasilana za D202: przy odwróconych 24 V jest odcięta."])
    j = part(s, "FFC20", "J802", 104.14, 180.34, value="FRONT01 J201", side="top")
    I2.update({"REV_K": "passive", "HB_SDA": "bidirectional", "HB_SCL": "input"})
    for n in range(1, 21):
        net, p = FRONT[n][0], j.pin(n)
        if net == "GND":
            s.wire(*p, p[0] - 3.81, p[1]); s.label("GND", p[0] - 3.81, p[1], rot=180)
        else:
            pin_net(s, p, net, LEFT, I2, 10.16 if net not in I2 else 30.48 if n % 2 else 50.8)
    s.wire(*j.pin("MP"), j.pin("MP")[0], j.pin("MP")[1] + 2.54); s.label("GND", j.pin("MP")[0], j.pin("MP")[1] + 2.54, rot=DOWN)
    for i, (ref, a, b) in enumerate((("R814", "HB_SDA", "F_SDA"), ("R815", "HB_SCL", "F_SCL"))):
        vpart(s, "R100", ref, 134.62 + 25.4 * i, 215.9, a, b, I2)
    for i, led in enumerate(("BUSA", "BUSB", "NET", "STUDIO", "TEMP", "ERR")):
        vpart(s, "R330", "R%d" % (816 + i), 180.34 + 16.51 * i, 215.9, "LED_" + led, "F_" + led, I2)
    for i, (key, ref, a, b) in enumerate((("R10kP", "R804", "+24V", "F_24V"), ("PTC035", "F802", "+5V", "F_5V"), ("R1k", "R806", "TX_A", "F_TX_A"), ("R1k", "R807", "RX_A", "F_RX_A"),
                                          ("R1k", "R808", "TX_B", "F_TX_B"), ("R1k", "R809", "RX_B", "F_RX_B"), ("R100k", "R810", "CORE_OK", "F_OK"), ("PTC035", "F803", "+3V3", "F_3V3"))):
        vpart(s, key, ref, 134.62 + 19.05 * i, 172.72, a, b, I2)

    s.section(292, 176, 406, 236, "E", "PUNKTY POMIAROWE", [])
    for i, (net, ref) in enumerate((("+24V", "TP801"), ("+5V", "TP802"), ("+3V3", "TP803"), ("GND", "TP804"))):
        x = 309.88 + 22.86 * i
        p = part(s, "TP", ref, x, 208.28, value=net, side="top")
        a = p.pin(1)
        pin_net(s, a, net, RIGHT, d=5.08)
    return s, (20, 242, 266, 42, 4)


def sheet_diag(page):
    s = B.sheet("Pomiar 5 V i 3,3 V, praca z akumulatora", page)
    G = {"I2C_SDA": "bidirectional", "I2C_SCL": "input", "BAT_N": "output", "CORE_OK": "input", "UART_RST_N": "input", "TX_A": "input", "RX_A": "input"}
    s.section(20, 20, 210, 150, "A", "POMIAR SZYN 5,1 V I 3,3 V", [
        "U901 ADS1015, I2C1, adres 0x48, własne odniesienie 2,048 V: wynik nie zależy od mierzonej szyny.",
        "Dzielniki 1:2 (10k / 10k, 1 %). Zakres 4,096 V, krok 2 mV, po dzielniku 4 mV. Błąd najgorszy ok. 1,5 %.",
        "U901 zasila 3,3 V z Raspberry Pi: przy zaniku 5 V cały odczyt znika. Wtedy obowiązuje PWR_OK_N i watchdog, nie ADC."])
    u = part(s, "ADS1015", "U901", 114.3, 96.52, side="bottom")
    pin_net(s, u.pin(9), "I2C_SDA", RIGHT, G, 7.62) if u.pin(9)[0] > 114.3 else pin_net(s, u.pin(9), "I2C_SDA", LEFT, G, 7.62)
    pin_net(s, u.pin(10), "I2C_SCL", RIGHT, G, 7.62) if u.pin(10)[0] > 114.3 else pin_net(s, u.pin(10), "I2C_SCL", LEFT, G, 7.62)
    s.nc(*u.pin(2))
    for p_ in (1, 6, 7):
        q = u.pin(p_); sg = 1 if q[0] > 114.3 else -1
        s.wire(*q, q[0] + sg * 3.81, q[1]); s.label("GND", q[0] + sg * 3.81, q[1], rot=0 if sg > 0 else 180)
    for p_, net in ((4, "A_5V"), (5, "A_3V3")):
        q = u.pin(p_); sg = 1 if q[0] > 114.3 else -1
        s.wire(*q, q[0] + sg * 7.62, q[1]); s.label(net, q[0] + sg * 7.62, q[1], rot=0 if sg > 0 else 180)
    pin_net(s, u.pin(8), "+3V3", UP, d=2.54); pin_net(s, u.pin(3), "GND", DOWN, d=2.54)
    vpart(s, "C100n", "C901", 162.56, 66.04, "+3V3", "GND")
    for x, r1, r2, c, top, net in ((33.02, "R901", "R902", "C902", "+5V", "A_5V"), (63.5, "R903", "R904", "C903", "+3V3", "A_3V3")):
        vpart(s, "R10k", r1, x, 81.28, top, net); vpart(s, "R10k", r2, x, 109.22, net, "GND"); vpart(s, "C100n", c, x + 12.7, 109.22, net, "GND")
    s.section(216, 20, 406, 150, "B", "WEJŚCIE PRACA Z AKUMULATORA (ZASILACZ BUFOROWY)", [
        "X901: tylko styk bezpotencjałowy zasilacza (zwarty = praca z akumulatora). Nie podawać obcego napięcia.",
        "Prąd styku (24 - 1,2) / (2k7 + 2k7) = 4,2 mA; R908 chroni U902, gdy ktoś poda 24 V na zacisk 2.",
        "U902 oddziela długi przewód od wejść Raspberry Pi; nie jest barierą, masa jest wspólna.",
        "BAT_N = 0: EPW OS odlicza czas i bezpiecznie zamyka system."])
    x9 = part(s, "TB2S", "X901", 251.46, 86.36, value="AKUMULATOR", mirror="y", side="top")
    for n, net in ((1, "BAT_1"), (2, "BAT_2")):
        pin_net(s, x9.pin(n), net, RIGHT if x9.pin(n)[0] > 251.46 else LEFT, d=7.62)
    vpart(s, "R2k7P", "R905", 281.94, 76.2, "+24V", "BAT_1"); vpart(s, "R2k7P", "R908", 281.94, 109.22, "BAT_2", "BAT_A")
    oc = part(s, "TLP291", "U902", 345.44, 88.9, side="top")
    pin_net(s, oc.pin("1"), "BAT_A", LEFT, d=2.54)
    p = oc.pin("2"); s.wire(*p, p[0] - 2.54, p[1]); s.wire(p[0] - 2.54, p[1], p[0] - 2.54, p[1] + 7.62); pwr(s, "GND", p[0] - 2.54, p[1] + 7.62)
    pin_net(s, oc.pin("4"), "BAT_N", RIGHT, G, 5.08); pin_net(s, oc.pin("3"), "GND", DOWN, d=5.08)
    vpart(s, "R2k2", "R906", 299.72, 111.76, "BAT_A", "GND")
    d = part(s, "1N4148", "D901", 320.04, 119.38, rot=270, side="right")
    if d.pin("K")[1] > d.pin("A")[1]:
        raise SystemExit("D901: zły obrót")
    pin_net(s, d.pin("K"), "BAT_A", UP, d=2.54); pin_net(s, d.pin("A"), "GND", DOWN, d=2.54)
    vpart(s, "R10k", "R907", 370.84, 121.92, "+3V3", "BAT_N", G); vpart(s, "C100n", "C904", 391.16, 124.46, "BAT_N", "GND", G)
    s.section(20, 156, 406, 236, "C", "PUNKTY SERWISOWE", ["Sondę masy zaczepić o TP804. Punktów zasilania nie zwierać. Magistral mierzyć po stronie logiki: po stronie izolowanej obowiązuje inna masa."])
    for i, (ref, net, v) in enumerate((("TP901", "CORE_OK", "OK"), ("TP902", "UART_RST_N", "RST"), ("TP903", "TX_A", "TXA"), ("TP904", "RX_A", "RXA"))):
        tp = part(s, "TP", ref, 50.8 + 45.72 * i, 208.28, value=v, side="right", rot=180)
        pin_net(s, tp.pin(1), net, UP, G, 5.08)
    return s, (20, 242, 266, 42, 4)


def root_sheet(uuids_out):
    s = Sheet("CORE01 - płytka do Raspberry Pi 5", B.proj, rev=B.rev, date="2026-12-27",
              comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("CORE01 - PŁYTKA EPW CORE DO RASPBERRY PI 5", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - jednostka centralna: Raspberry Pi 5 + EPW-OS, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "Robi ze zwykłego Raspberry Pi 5 sterownik na szynę TH35.",
        "Zasilanie 24 V DC, dwie izolowane magistrale RS-485, nadzór pracy.",
        "Ekran, sieć i USB: gniazda samego Raspberry Pi.",
        "Mierzy temperaturę, wilgotność i zasilanie; steruje wentylatorem.",
        "Diody i przycisk są na osobnej płytce FRONT01 pod pokrywą.",
        "Awaria CORE nie zatrzymuje modułów: mają własny stan awaryjny.",
        "Raspberry Pi wymienia się bez ruszania przewodów."])
    s.section(20, 114, 200, 282, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 130.81 + i * 17.78, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 58, 268, 72, "ZASILANIE", "arkusz 2: 24 V > 5,1 V")
    block(212, 84, 268, 104, "RASPBERRY PI 5", "arkusz 3: 40 styków")
    block(212, 116, 268, 130, "NADZÓR", "arkusz 7: styk stanu")
    block(290, 84, 342, 104, "PODWÓJNY UART", "arkusz 4: SPI")
    block(290, 116, 342, 130, "POMIARY I FRONT", "arkusz 8: I2C, wentylator")
    s.gline(262, 104, 262, 110, width=0.35, obstacle=False)
    s.gline(262, 110, 316, 110, width=0.35, obstacle=False)
    s.arrow(316, 110, 316, 116)
    block(360, 66, 402, 86, "MAGISTRALA A", "ark. 5: RS-485")
    block(360, 102, 402, 122, "MAGISTRALA B", "ark. 6: RS-485")
    s.arrow(240, 72, 240, 84)
    s.arrow(240, 104, 240, 116)
    s.arrow(268, 94, 290, 94)
    s.text("SPI", 276.0, 92.5)
    s.gline(342, 90, 351, 90, width=0.35, obstacle=False)
    s.gline(351, 90, 351, 76, width=0.35, obstacle=False)
    s.arrow(351, 76, 360, 76)
    s.gline(342, 98, 351, 98, width=0.35, obstacle=False)
    s.gline(351, 98, 351, 112, width=0.35, obstacle=False)
    s.arrow(351, 112, 360, 112)
    s.section(206, 156, 406, 206, "D", "STREFY I ODSTĘPY NA PCB", [
        "GND: zasilanie, Raspberry Pi, UART. FE: uziemienie funkcjonalne (X201, X501, X601).",
        "Magistrala A i magistrala B: dwie osobne strefy izolowane. Styk stanu: osobna strefa.",
        "Wszystkie strefy to obwody SELV - izolacja jest funkcjonalna. Odstęp 2,5 mm, od FE 1,5 mm, przy stykach K701 2,4 mm.",
        "Pętla C212, C202-C204, U201, D203 jak najmniejsza; L201 ekranowany, pod nim pełna masa."])
    s.section(206, 212, 406, 242, "E", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Płytka i zaciski w obudowie D9MG: wydruk 1:1, wysokość zacisków pod osłony.",
        "2. Wyprowadzenia PS501, PS601 (1, 2, 5, 7) z kartą kupionej przetwornicy.",
        "3. Styki G6K-2F-Y: 3 = wspólny, 2 = rozwierny, 4 = zwierny - z kartą Omron."])
    s.section(206, 246, 288, 282, "F", "REWIZJA D", ["Taśma FFC 20 żył, diody RGB,", "dioda złej polaryzacji, pomiar 5 V", "i 3,3 V, wejście PRACA Z AKUMULATORA,", "punkty serwisowe."])
    return s


def build():
    return B.build(root_sheet, [sheet_power, sheet_pi, sheet_uart, bus("A"), bus("B"), sheet_sup, sheet_meas, sheet_diag])


if __name__ == "__main__":
    build()
