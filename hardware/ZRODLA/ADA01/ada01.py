"""Generator schematu ADA01 rev. H - moduł 16 wejść i 16 wyjść 24 V DC na jednej płytce do obudowy Gainta D9MG (dawna baza ADA01 i głowa CPU01)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, rs485, sheet_symbol, vcap, vpart
from ksch import snap
from parts import FRONT

B = Board("ADA01", "H", "Moduł 16 wejść i 16 wyjść 24 V DC", [
    ("01_zasilanie", "Zasilanie", 2), ("02_sterownik", "Sterownik", 3), ("03_watchdog_front", "Watchdog, wyzwolenie i front", 4),
    ("04_komunikacja", "Komunikacja RS-485", 5), ("05_wyjscia_a", "Wyjścia DO01-DO08 (grupa A)", 6), ("06_wyjscia_b", "Wyjścia DO09-DO16 (grupa B)", 7),
    ("07_odczyt", "Odczyt stanu wyjść", 8), ("08_wejscia", "Wejścia DI01-DI16", 9)])

# sygnał: (wyprowadzenie, kształt etykiety, funkcja). Linie EXTI rozłączne: 1, 2, 4, 11.
# PC13-PC15 nie mogą zasilać diod (karta ST). PB8 to BOOT0: przy starcie ściąga go R304, potem jest zwykłym wyjściem LED_TX.
PINMAP = {
    "LED_RUN": ("PA0", "output", "GPIO"), "LED_TX": ("PB8", "output", "GPIO"), "M_5V_ADC": ("PA1", "input", "ADC1_IN2"), "M_24V_ADC": ("PB0", "input", "ADC1_IN15"), "LED_ERR": ("PA2", "output", "GPIO"), "LED_RX": ("PA3", "output", "GPIO"),
    "INT_IO": ("PA4", "input", "EXTI4"), "F_SCK": ("PA5", "output", "SPI1_SCK"), "F_LATCH": ("PA6", "output", "GPIO"), "F_SDI": ("PA7", "output", "SPI1_MOSI"),
    "ADDR0": ("PA8", "input", "GPIO"), "U_TXD": ("PA9", "output", "USART1_TX"),
    "U_RXD": ("PA10", "input", "USART1_RX"), "ADDR1": ("PA11", "input", "GPIO"), "U_DE": ("PA12", "output", "USART1_DE"),
    "I2C_SCL": ("PA15", "bidirectional", "I2C1_SCL"), "TRIP_IN": ("PB1", "input", "EXTI1"),
    "DRV_ALARM_A": ("PB2", "input", "EXTI2"), "ADDR2": ("PB3", "input", "GPIO"), "ADDR3": ("PB5", "input", "GPIO"),
    "I2C_SDA": ("PB7", "bidirectional", "I2C1_SDA"), "ADDR4": ("PB9", "input", "GPIO"), "ADDR5": ("PB4", "input", "GPIO"), "ADDR6": ("PB6", "input", "GPIO"),
    "WD_OK": ("PC13", "input", "GPIO"),
    "CFG": ("PC14", "input", "GPIO"), "COM_REV_N": ("PC15", "input", "GPIO"), "WD_KICK": ("PB10", "output", "GPIO"),
    "DRV_ALARM_B": ("PB11", "input", "EXTI11"), "DRV_SS_N": ("PB12", "output", "GPIO"), "DRV_CLK": ("PB13", "output", "SPI2_SCK"),
    "DRV_MISO": ("PB14", "input", "SPI2_MISO"), "DRV_MOSI": ("PB15", "output", "SPI2_MOSI")}
FREE = ()


def sheet_power(page):
    s = B.sheet("Zasilanie", page)
    s.section(20, 20, 250, 130, "A", "ZACISK ZASILANIA, ZABEZPIECZENIA", [
        "Elektronika modułu: 24 V DC (18-30 V). Obciążenia zasilają osobno zaciski COM (arkusze 6 i 7).",
        "Styki 1-2 i 3-4 są połączone: przelot zasilania do sąsiedniego modułu (do 2 A). Styki 5, 7, 9 wolne: odstęp między strefami.",
        "F201 ogranicza prąd przy zwarciu, D202 tłumi przepięcia obu biegunowości, D201 chroni przed odwrotną polaryzacją."])
    x1 = part(s, "TB9S", "X201", 38.1, 71.12, value="ZASILANIE I 0 V WYJŚĆ", mirror="y", side="top")
    for k, net in enumerate(("V_IN", "V_IN", "GND", "GND", None, "GND_A", None, "GND_B", None)):
        p = x1.pin(k + 1)
        if net is None:
            s.nc(*p)
        else:
            s.wire(*p, p[0] + 7.62, p[1])
            (s.glabel(net, p[0] + 7.62, p[1], rot=0, shape="passive") if False else s.label(net, p[0] + 7.62, p[1]))
    # nazwy lokalne na szyny
    for k, net in enumerate(("GND", "GND_A", "GND_B")):
        x = 30.48 + 15.24 * k
        s.wire(x, 99.06, x, 106.68)
        s.label(net, x, 99.06, rot=UP)
        pwr(s, net, x, 106.68)
    y = 60.96
    f1 = part(s, "MFSM030", "F201", 78.74, y, rot=90, side="top")
    fa, fb = sorted([f1.pin(1), f1.pin(2)])
    s.wire(66.04, y, *fa)
    s.label("V_IN", 66.04, y, rot=180)
    d1 = part(s, "SS34", "D201", 109.22, y, rot=180, side="top")
    s.wire(*fb, *d1.pin("A"))
    s.wire(*d1.pin("K"), 147.32, y)
    d2 = part(s, "SMAJ30CA", "D202", 93.98, y + 7.62, rot=90, side="right")
    s.wire(93.98, y, *d2.pin("A2"))
    c1 = part(s, "C47u", "C201", 124.46, y + 7.62, side="right")
    s.wire(124.46, y, *c1.pin(1))
    yb = 78.74
    s.wire(*d2.pin("A1"), 93.98, yb)
    pwr(s, "GND", 93.98, yb)
    s.wire(*c1.pin(2), 124.46, yb)
    pwr(s, "GND", 124.46, yb)
    s.wire(147.32, y, 147.32, y - 5.08)
    pwr(s, "+24V", 147.32, y - 5.08)
    vpart(s, "R10kP", "R204", 147.32 + 12.7, 72.39, "+24V", "F_24V", {"F_24V": "output"})
    s.text("dioda 24V na froncie", 164.0, 66.0)
    for i, (ref, net) in enumerate((("TP201", "+24V"), ("TP202", "+5V"), ("TP203", "+3V3"), ("TP204", "GND"))):
        tp = part(s, "TP", ref, 78.74 + 25.4 * i, 101.6, value=net, side="right", rot=0 if net == "GND" else 180)
        pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    s.lines(196.0, 60.0, [
        "Transil D202 przed diodą D201 chroni",
        "ją też przed udarem ujemnym. Przy",
        "odwrotnym podłączeniu nie przewodzi.",
        "SMAJ30CA ogranicza udar do 48,4 V,",
        "wejście U202 wytrzymuje 60 V.",
        "Prąd przelotu nie płynie przez F201."], step=3.9)

    s.section(20, 136, 250, 200, "B", "PRZETWORNICA 5 V", [
        "U202 (LMR16006X: 4-60 V, 0,6 A, 700 kHz). Uwy = 0,765 V x (1 + 54,9k / 10k) = 4,96 V.",
        "L201: tętnienie 0,18 A przy 30 V. SHDN niepodłączony = praca (wewnętrzne podciągnięcie)."])
    pwr(s, "+24V", 30.48, 163.83)
    u2 = part(s, "LMR16006", "U202", 88.9, 175.26, side="top")
    vin, gnd, sw, fb, cbt = u2.pin("VIN"), u2.pin("GND"), u2.pin("SW"), u2.pin("FB"), u2.pin("CB")
    s.path((30.48, 163.83), (30.48, vin[1]), vin)
    s.nc(*u2.pin("~{SHDN}"))
    s.wire(*gnd, gnd[0], gnd[1] + 2.54)
    pwr(s, "GND", gnd[0], gnd[1] + 2.54)
    for x, key, ref in ((38.1, "C2u2", "C207"), (55.88, "C2u2", "C208")):
        c = part(s, key, ref, x, vin[1] + 6.35, side="right")
        s.wire(x, vin[1], *c.pin(1))
        s.wire(*c.pin(2), x, c.pin(2)[1] + 2.54)
        pwr(s, "GND", x, c.pin(2)[1] + 2.54)
    cb = part(s, "C100n", "C209", 109.22, cbt[1], rot=90, side="top")
    ca, cc = sorted([cb.pin(1), cb.pin(2)])
    s.wire(*cbt, *ca)
    s.path(cc, (116.84, cc[1]), (116.84, sw[1]))
    s.wire(*sw, 116.84, sw[1])
    d = part(s, "SS34", "D204", 116.84, sw[1] + 7.62, rot=270, side="right")
    s.wire(116.84, sw[1], *d.pin("K"))
    s.wire(*d.pin("A"), 116.84, d.pin("A")[1] + 2.54)
    pwr(s, "GND", 116.84, d.pin("A")[1] + 2.54)
    l = part(s, "L33u", "L201", 129.54, sw[1], rot=90, side="top")
    la, lb = sorted([l.pin(1), l.pin(2)])
    s.wire(116.84, sw[1], *la)
    s.wire(*lb, 187.96, sw[1])
    rh = part(s, "R54k9", "R202", 146.05, sw[1] + 5.08, side="right")
    s.wire(146.05, sw[1], *rh.pin(1))
    rl = part(s, "R10k", "R203", 146.05, sw[1] + 15.24, side="right")
    s.wire(*rh.pin(2), *rl.pin(1))
    ym = snap(rh.pin(2)[1] + 1.27)
    s.wire(146.05, ym, 138.43, ym)
    s.label("FB_5V", 138.43, ym, rot=180)
    s.wire(*fb, fb[0] + 2.54, fb[1])
    s.label("FB_5V", fb[0] + 2.54, fb[1])
    s.wire(*rl.pin(2), 146.05, rl.pin(2)[1] + 1.27)
    pwr(s, "GND", 146.05, rl.pin(2)[1] + 1.27)
    for x, key, ref in ((161.29, "C22u", "C202"), (173.99, "C22u", "C203")):
        c = part(s, key, ref, x, sw[1] + 6.35, side="right")
        s.wire(x, sw[1], *c.pin(1))
        s.wire(*c.pin(2), x, c.pin(2)[1] + 2.54)
        pwr(s, "GND", x, c.pin(2)[1] + 2.54)
    s.wire(187.96, sw[1], 187.96, sw[1] - 5.08)
    pwr(s, "+5V", 187.96, sw[1] - 5.08)
    s.flag(181.61, sw[1])
    r1 = part(s, "R1k5", "R201", 200.66, 162.56, side="right")
    pwr(s, "+5V", *r1.pin(1))
    led = part(s, "LED_G", "D203", 200.66, 175.26, rot=90, side="right")
    s.wire(*r1.pin(2), *led.pin("A"))
    s.wire(*led.pin("K"), 200.66, 184.15)
    pwr(s, "GND", 200.66, 184.15)
    s.text("ZASILANIE", 212.0, 168.5)

    s.section(256, 20, 406, 130, "C", "STABILIZATOR 3,3 V", [
        "U203 zasila mikrokontroler, logikę wejść i wyjść oraz front.",
        "Strona magistrali RS-485 ma osobne, izolowane zasilanie",
        "(PS501 i U502, arkusz 5)."])
    ld = part(s, "AP2112K", "U203", 325.12, 78.74, side="top")
    vi, vo, lg, en = ld.pin("VIN"), ld.pin("VOUT"), ld.pin("GND"), ld.pin("EN")
    xi = vi[0] - 5.08
    s.path(vi, (285.75, vi[1]))
    s.path(en, (xi, en[1]), (xi, vi[1]))
    s.wire(285.75, vi[1], 285.75, vi[1] - 5.08)
    pwr(s, "+5V", 285.75, vi[1] - 5.08)
    s.nc(*ld.pin("NC"))
    c = part(s, "C1u", "C204", 294.64, vi[1] + 7.62, side="right")
    s.wire(*c.pin(1), 294.64, vi[1])
    s.wire(*c.pin(2), 294.64, vi[1] + 15.24)
    s.wire(294.64, vi[1] + 15.24, 370.84, vi[1] + 15.24)
    s.wire(*lg, lg[0], vi[1] + 15.24)
    s.wire(*vo, 381.0, vo[1])
    for x, key, ref in ((355.6, "C10u", "C205"), (370.84, "C100n", "C206")):
        c = part(s, key, ref, x, vi[1] + 7.62, side="right")
        s.wire(*c.pin(1), x, vi[1])
        s.wire(*c.pin(2), x, vi[1] + 15.24)
    pwr(s, "GND", 340.36, vi[1] + 15.24)
    s.wire(381.0, vo[1], 381.0, vo[1] - 5.08)
    pwr(s, "+3V3", 381.0, vo[1] - 5.08)

    s.section(256, 136, 406, 200, "D", "BILANS PRĄDOWY (SZACUNEK - ZMIERZYĆ NA PROTOTYPIE)", [
        "+3V3: STM32 ok. 45 mA, wejścia i wyjścia ok. 35 mA, RS-485 ok. 5 mA,",
        "front: diody ok. 48 mA i U205 ok. 8 mA. Razem ok. 141 mA.",
        "Straty U203: 1,7 V x 141 mA = 0,24 W, przyrost ok. 42 stopnie.",
        "Magistrala: do 95 mA przy nadawaniu + 18,5 mA obciążenia wstępnego,",
        "z +5V przez PS501 (ok. 80 %): do 142 mA.",
        "Diody RGB: 12 x 6 mA = 73 mA (wszystko białe, pełna jasność). +5V razem do 0,36 A = 1,8 W; U202 daje do 0,6 A.",
        "+24V: 1,8 W / 0,85 / 24 V = ok. 88 mA; przy 18 V 118 mA.",
        "F201 trzyma 0,3 A (ok. 0,2 A przy 60 stopniach): jest zapas."])
    s.section(20, 206, 250, 282, "E", "ZNACZNIKI ŹRÓDEŁ, POMIAR NAPIĘĆ, DIODA ZŁEJ POLARYZACJI", [
        "M_24V_ADC = 24 V x 10 / 160 (48,4 V daje 3,0 V), M_5V_ADC = 5 V / 2. Dzielniki 1 %; odczyt przeliczać przez VREFINT, z którego wynika też +3,3 V.",
        "Napięcie za D201 jest niższe od zacisku o ok. 0,4 V: program dodaje poprawkę. Zasilania izolowanego RS-485 nie mierzymy: przewód przeszedłby przez barierę.",
        "Odwrotne 24 V: prąd płynie GND > dioda na froncie > REV_K > R205 > D205 > V_IN, (24 - 2,7) / 4k7 = 4,5 mA, bez udziału programu i zasilania."])
    for x, ref1, k1, ref2, cref, top, mid in ((114.3, "R206", "R150k", "R207", "C210", "+24V", "M_24V_ADC"), (152.4, "R208", "R10k", "R209", "C211", "+5V", "M_5V_ADC")):
        r1 = part(s, k1, ref1, x, 240.03, side="left")
        r2 = part(s, "R10k", ref2, x, 257.81, side="left")
        pin_net(s, r1.pin(1), top, UP, d=2.54)
        s.wire(*r1.pin(2), *r2.pin(1))
        pin_net(s, r2.pin(2), "GND", DOWN, d=2.54)
        c = part(s, "C100n", cref, x + 12.7, 257.81, side="right")
        s.path((x, 248.92), (x + 12.7, 248.92), c.pin(1))
        pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
        s.path((x + 12.7, 248.92), (x + 12.7, 243.84))
        s.glabel(mid, x + 12.7, 243.84, rot=90, shape="output")
    r = part(s, "R4k7P", "R205", 200.66, 243.84, side="right")
    pin_net(s, r.pin(1), "REV_K", UP, {"REV_K": "passive"}, 2.54)
    d5 = part(s, "BAV21", "D205", 200.66, 257.81, rot=90, side="right")
    if d5.pin("A")[1] > d5.pin("K")[1]:
        raise SystemExit("D205: zły obrót")
    s.wire(*r.pin(2), *d5.pin("A"))
    pin_net(s, d5.pin("K"), "V_IN", DOWN, d=2.54)
    for i, net in enumerate(("+24V", "GND")):
        x = 38.1 + i * 38.1
        if net != "+24V":
            s.flag(x, 243.84)
            s.wire(x, 243.84, x, 254.0)
            pwr(s, net, x, 254.0, show=True)
        else:
            pwr(s, net, x, 243.84)
            s.wire(x, 243.84, x, 254.0)
            s.flag(x, 254.0, rot=180)
    return s, (256, 206, 150, 36, 2)


def sheet_mcu(page):
    s = B.sheet("Sterownik", page)
    s.section(20, 20, 250, 240, "A", "MIKROKONTROLER STM32G431CBT6", [
        "Goły układ LQFP-48 zamiast modułu. Zegar: kwarc 8 MHz, pętla PLL do 170 MHz.",
        "SPI2 (klucze): PB13 SCK, PB14 MISO, PB15 MOSI, PB12 wybór. SPI1 (front): PA5 SCK, PA7 MOSI, PA6 zatrzask. USART1: PA9 TX, PA10 RX, PA12 DE. I2C1: PA15 SCL, PB7 SDA.",
        "Przerwania na osobnych liniach EXTI: PB1, PB2, PA4, PB11. INT_IO jest wspólne dla U805 i U905 (otwarty dren): po przerwaniu odczytać oba."])
    u = part(s, "STM32G431", "U301", 134.62, 137.16, side="bottom")
    used = {v[0]: k for k, v in PINMAP.items()}
    ytop = u.pin("24")[1] - 5.08
    for n in ("1", "24", "36", "48"):
        p = u.pin(n)
        s.wire(*p, p[0], ytop)
    s.wire(u.pin("1")[0], ytop, u.pin("48")[0], ytop)
    pwr(s, "+3V3", u.pin("24")[0], ytop)
    va = u.pin("VDDA")
    s.path(va, (va[0], va[1] - 2.54), (va[0] + 5.08, va[1] - 2.54))
    s.label("VDDA", va[0] + 5.08, va[1] - 2.54)
    vr = u.pin("VREF+")
    s.wire(*vr, vr[0] - 7.62, vr[1])
    s.label("VDDA", vr[0] - 7.62, vr[1], rot=180)
    yg = u.pin("23")[1] + 3.81
    s.wire(*u.pin("23"), u.pin("23")[0], yg)
    s.wire(*u.pin("19"), u.pin("19")[0], yg)
    s.wire(u.pin("23")[0], yg, u.pin("19")[0], yg)
    pwr(s, "GND", u.pin("23")[0], yg)
    local = {"PG10": "NRST", "PF0": "OSC_IN", "PF1": "OSC_OUT", "PA13": "SWDIO", "PA14": "SWCLK"}
    for num, p in u.pins.items():
        nm = p["name"]
        at = u.pin(num)
        left = at[0] < u.x
        sg = -1 if left else 1
        if nm in used:
            s.wire(*at, at[0] + sg * 10.16, at[1])
            s.glabel(used[nm], at[0] + sg * 10.16, at[1], rot=180 if left else 0, shape=PINMAP[used[nm]][1])
        elif nm in local:
            s.wire(*at, at[0] + sg * 2.54, at[1])
            s.label(local[nm], at[0] + sg * 2.54, at[1], rot=180 if left else 0)
        elif nm in FREE:
            s.nc(*at)
    # odsprzęganie
    for i, (key, ref) in enumerate((("C100n", "C301"), ("C100n", "C302"), ("C100n", "C303"), ("C100n", "C304"), ("C10u", "C305"))):
        vcap(s, key, ref, 185.42 + 12.7 * i, 58.42, "+3V3", "GND")
    s.text("Po jednym 100 nF przy każdym VDD i przy VBAT", 183.0, 52.0)
    # filtr VDDA
    fb = part(s, "FB", "L301", 190.5, 104.14, side="right")
    pwr(s, "+3V3", *fb.pin(1))
    s.wire(*fb.pin(2), 190.5, 114.3)
    s.wire(190.5, 114.3, 220.98, 114.3)
    s.label("VDDA", 220.98, 114.3)
    s.flag(213.36, 114.3)
    for x, key, ref in ((190.5, "C1u", "C306"), (205.74, "C100n", "C307")):
        c = part(s, key, ref, x, 120.65, side="right")
        s.wire(*c.pin(1), x, 114.3)
        s.wire(*c.pin(2), x, 127.0)
        pwr(s, "GND", x, 127.0)
    # kwarc
    x0, y0 = 60.96, 68.58
    q = part(s, "XTAL8", "Y301", x0, y0, side="top")
    a, b = q.pin("1"), q.pin("3")
    s.wire(*a, 45.72, y0)
    s.wire(*b, 76.2, y0)
    s.label("OSC_IN", 45.72, y0, rot=90)
    s.label("OSC_OUT", 76.2, y0)
    for x, ref in ((45.72, "C308"), (76.2, "C309")):
        c = part(s, "C12p", ref, x, y0 + 6.35, side="left" if x < x0 else "right")
        s.wire(x, y0, *c.pin(1))
        s.wire(*c.pin(2), x, y0 + 12.7)
        pwr(s, "GND", x, y0 + 12.7)
    s.path(q.pin("4"), (x0, y0 + 12.7))
    pwr(s, "GND", x0, y0 + 12.7)
    g = q.pin("2")
    s.path(g, (x0 + 27.94, g[1]), (x0 + 27.94, y0 + 2.54))
    pwr(s, "GND", x0 + 27.94, y0 + 2.54)
    # NRST, BOOT0
    c = part(s, "C100n", "C310", 45.72, 113.03, side="right")
    s.wire(*c.pin(1), 45.72, 106.68)
    s.label("NRST", 45.72, 106.68, rot=90)
    s.wire(*c.pin(2), 45.72, 119.38)
    pwr(s, "GND", 45.72, 119.38)
    r = part(s, "R10k", "R304", 66.04, 113.03, side="right")
    s.wire(*r.pin(1), 66.04, 106.68)
    s.glabel("LED_TX", 66.04, 106.68, rot=90, shape="input")
    s.wire(*r.pin(2), 66.04, 119.38)
    pwr(s, "GND", 66.04, 119.38)
    s.text("PB8 = BOOT0: R304 daje 0 przy starcie", 28.0, 130.0)
    # SWD
    j = part(s, "SWD5", "J301", 71.12, 160.02, value="SWD", side="right")
    for n, net in ((1, "+3V3"), (2, "SWDIO"), (3, "SWCLK"), (4, "NRST"), (5, "GND")):
        p = j.pin(n)
        if n in (1, 5):
            s.path(p, (p[0] - 5.08, p[1]), (p[0] - 5.08, p[1] + (-5.08 if n == 1 else 5.08)))
            pwr(s, net, p[0] - 5.08, p[1] + (-5.08 if n == 1 else 5.08))
        else:
            s.wire(*p, p[0] - 12.7, p[1])
            s.label(net, p[0] - 12.7, p[1], rot=180)
    s.lines(28.0, 180.0, ["Programowanie ST-Link przez SWD.", "Styk 1 to napięcie odniesienia:", "nie zasilać modułu z programatora."], step=3.9)
    s.lines(182.0, 196.0, ["Wolnych nóg brak. PC13 odczytuje watchdog.",
                           "Po starcie wyłączyć w programie ściąganie",
                           "UCPD na PB4 i PB6 (bit UCPD1_DBDIS)."], step=3.9)

    s.section(256, 20, 406, 104, "B", "ADRES MODBUS", [
        "Pozycje 1-7: adres 1-127 binarnie, ON = 1. Pozycja 8 (CFG): ON = ustawienia",
        "fabryczne 19200 8E1 do pierwszej konfiguracji. Podciągnięcia wewnętrzne."])
    sw = part(s, "DIP8", "S301", 327.66, 68.58, side="top")
    for i in range(8):
        p = sw.pin(str(i + 1))
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel("ADDR%d" % i if i < 7 else "CFG", p[0] - 12.7, p[1], rot=180, shape="output")
    rp = [sw.pin(str(n)) for n in range(9, 17)]
    xb = rp[0][0] + 5.08
    for p in rp:
        s.wire(*p, xb, p[1])
    s.wire(xb, min(p[1] for p in rp), xb, max(p[1] for p in rp) + 5.08)
    pwr(s, "GND", xb, max(p[1] for p in rp) + 5.08)

    for i, (ref, net) in enumerate((("TP205", "U_TXD"), ("TP206", "U_RXD"), ("TP207", "NRST"))):
        tp = part(s, "TP", ref, 160.02 + 20.32 * i, 218.44, value={"U_TXD": "TXD", "U_RXD": "RXD"}.get(net, net), side="right", rot=180)
        pin_net(s, tp.pin(1), net, UP, {"U_TXD": "input", "U_RXD": "input"}, d=2.54)
    s.section(256, 110, 406, 180, "C", "DIODY I PROGRAM", [
        "LED_RUN, LED_TX, LED_RX, LED_ERR: stan wysoki = świeci, oporniki 330 om (arkusz 4) i 680 om (front).",
        "RUN miga z pętli głównej. TX i RX program przedłuża do ok. 20 ms na ramkę.",
        "Diody: SPI1 z DMA (bajty bez przerw) co 20 ms. Zatrzask F_LATCH po ramce.",
        "Ramka ma 256 bitów: najpierw 224 bity dla U205 (diody RGB), potem 32 bity kanałów.",
        "Kolejność bajtów kanałów: pierwszy DO09-16, potem DO01-08, DI09-16, DI01-08; w bajcie",
        "najpierw kanał 8, na końcu kanał 1 (najstarszy bit pierwszy).",
        "Dioda wyjścia pokazuje odczyt napięcia z U805, nie rozkaz.",
        "Rezystory szeregowe w liniach frontu są na arkuszu 4."])
    return s, (256, 184, 150, 60, 2)


def sheet_wd(page):
    s = B.sheet("Watchdog, wyzwolenie i front", page)
    s.section(20, 20, 200, 150, "A", "TAŚMA DO PŁYTKI FRONTOWEJ (FFC 20 ŻYŁ, 1 mm)", [
        "Złącze frontu jest od spodu, więc styk n łączy się ze stykiem 21 - n na FRONT02.",
        "Zasilanie i masa są na obu końcach: przy taśmie złego typu szyny się nie zwierają.",
        "F401 i F402 chronią +3,3 V i +5 V przy zwarciu taśmy, rezystory w liniach ograniczają prąd zwarcia."])
    j = part(s, "FFC20", "J401", 121.92, 86.36, value="FRONT02 J201", side="top")
    gl = {"F_24V": "output", "REV_K": "passive"}
    for n in range(1, 21):
        net = FRONT[n][0]
        pin_net(s, j.pin(n), net, LEFT, gl, d=25.4 if net in gl else 10.16) if net != "GND" else (s.wire(*j.pin(n), j.pin(n)[0] - 3.81, j.pin(n)[1]), s.label("GND", j.pin(n)[0] - 3.81, j.pin(n)[1], rot=180))
    m = j.pin("MP")
    pin_net(s, m, "GND", DOWN, d=2.54)
    s.wire(149.86, 71.12, 149.86, 78.74)
    s.label("GND", 149.86, 71.12, rot=UP)
    pwr(s, "GND", 149.86, 78.74)
    vpart(s, "PTC035", "F401", 162.56, 78.74, "+3V3", "F_3V3")
    vpart(s, "C10u", "C401", 152.4, 101.6, "F_3V3", "GND")
    vpart(s, "PTC035", "F402", 182.88, 78.74, "+5V", "F_5V")
    vpart(s, "C10u", "C402", 177.8, 101.6, "F_5V", "GND")
    vpart(s, "R330", "R426", 142.24, 129.54, "COM_REV_N", "FF_REVC", {"COM_REV_N": "input"})
    vpart(s, "R10k", "R427", 160.02, 124.46, "+3V3", "COM_REV_N", {"COM_REV_N": "input"})
    for i, (ref, a_, b_) in enumerate((("R401", "F_SCK", "FF_SCK"), ("R402", "F_SDI", "FF_SDI"), ("R403", "F_LATCH", "FF_LATCH"), ("R406", "DRV_EN", "FF_OK"))):
        yy = 60.96 + 15.24 * i
        r = part(s, "R220" if i < 3 else "R100k", ref, 58.42, yy, rot=90, side="top")
        r1, r2 = sorted([r.pin(1), r.pin(2)])
        pin_net(s, r1, a_, LEFT, {a_: "input"}, d=5.08)
        pin_net(s, r2, b_, RIGHT, d=2.54)
    for i, (ref, a_) in enumerate((("R421", "RUN"), ("R422", "TX"), ("R423", "RX"), ("R424", "ERR"))):
        yy = 116.84 + 10.16 * i
        r = part(s, "R330", ref, 48.26, yy, rot=90, side="top")
        r1, r2 = sorted([r.pin(1), r.pin(2)])
        pin_net(s, r1, "LED_" + a_, LEFT, {"LED_" + a_: "input"}, d=5.08)
        pin_net(s, r2, "FF_" + a_, RIGHT, d=2.54)

    r = part(s, "R10k", "R407", 182.88, 124.46, side="right")
    s.wire(*r.pin(1), 182.88, 116.84)
    pwr(s, "+3V3", 182.88, 116.84)
    s.wire(*r.pin(2), 182.88, 132.08)
    s.glabel("DRV_SS_N", 182.88, 132.08, rot=270, shape="input")

    s.section(206, 20, 406, 104, "B", "WEJŚCIE WYZWALAJĄCE Z MODUŁU POMIAROWEGO EPM", [
        "Tor niezależny od magistrali i komputera nadrzędnego: styk wyjściowy EPM zasila diodę U402,",
        "sygnał trafia na przerwanie sterownika, który wykonuje zapisaną wcześniej reakcję.",
        "D404 chroni diodę transoptora przed odwrotnym napięciem. R416 podnosi próg do ok. 7-11 V, C407 tłumi szpilki."])
    r3 = part(s, "R10kP", "R414", 251.46, 71.12, rot=90, side="top")
    a1, a2 = sorted([r3.pin(1), r3.pin(2)])
    s.wire(240.03, a1[1], *a1)
    s.glabel("TRIP_P", 240.03, a1[1], rot=180, shape="input")
    oc = part(s, "TLP291", "U402", 284.48, 73.66, side="top")
    an, ka, co, em = oc.pin("1"), oc.pin("2"), oc.pin("4"), oc.pin("3")
    s.wire(*a2, *an)
    dp = part(s, "1N4148", "D404", 261.62, an[1] + 3.81, rot=270, side="left")
    ylow = ka[1] + 5.08
    s.wire(*dp.pin("A"), dp.pin("A")[0], ylow)
    rg = part(s, "R2k2", "R416", 267.97, an[1] + 3.81, side="right")
    s.wire(*rg.pin(1), 267.97, an[1])
    s.wire(*rg.pin(2), 267.97, ylow)
    cf = part(s, "C10n", "C407", 322.58, co[1] + 5.08, side="right")
    s.wire(*cf.pin(1), 322.58, co[1])
    s.wire(*cf.pin(2), 322.58, co[1] + 10.16)
    pwr(s, "GND", 322.58, co[1] + 10.16)
    s.path(ka, (ka[0], ylow), (240.03, ylow))
    s.glabel("TRIP_M", 240.03, ylow, rot=180, shape="input")
    s.wire(*co, 335.28, co[1])
    s.glabel("TRIP_IN", 335.28, co[1], rot=0, shape="output")
    rp2 = part(s, "R22k", "R405", 314.96, co[1] - 3.81, side="right")
    s.wire(*rp2.pin(2), 314.96, co[1])
    pwr(s, "+3V3", *rp2.pin(1))
    s.path(em, (em[0] + 5.08, em[1]), (em[0] + 5.08, em[1] + 5.08))
    pwr(s, "GND", em[0] + 5.08, em[1] + 5.08)
    s.gline(284.48, 53.0, 284.48, 61.0, width=0.3, dash=True)
    s.gline(284.48, 79.80, 284.48, 98.30, width=0.3, dash=True)
    s.text("od EPM", 230.0, 94.30)
    s.text("sterownik (SELV)", 288.0, 94.30)
    s.section(206, 110, 406, 196, "C", "WATCHDOG SPRZĘTOWY WYJŚĆ", [
        "WD_KICK = 1 kHz z pętli głównej (nie z timera sprzętowego). Pompa C405, D405, D406 obniża bazę Q401",
        "o ok. 2,2 V poniżej 3,3 V: Q401 przewodzi i DRV_EN = 1. Brak zmian na WD_KICK (program stoi w dowolnym",
        "stanie): po ok. 60-130 ms C406 się rozładowuje, DRV_EN = 0 i klucze wyłączają wyjścia bez udziału programu."])
    yk = 160.02
    s.glabel("WD_KICK", 227.33, yk - 12.7, rot=180, shape="input")
    r11 = part(s, "R1k", "R411", 229.87, yk - 6.35, side="left")
    s.path((227.33, yk - 12.7), (229.87, yk - 12.7), r11.pin(1))
    s.path(r11.pin(2), (229.87, yk), (231.14, yk))
    c5 = part(s, "C100n", "C405", 234.95, yk, rot=90, side="bottom")
    cl, cr = sorted([c5.pin(1), c5.pin(2)])
    xn = 243.84
    s.wire(*cr, xn, yk)
    d5 = part(s, "1N4148", "D405", xn, yk - 6.35, rot=270, side="left")
    s.wire(*d5.pin("A"), xn, yk)
    ytop = yk - 12.7
    s.wire(*d5.pin("K"), xn, ytop)
    d6 = part(s, "1N4148", "D406", 252.73, yk, side="bottom")
    s.wire(xn, yk, *d6.pin("K"))
    xr = 261.62
    s.wire(*d6.pin("A"), xr, yk)
    c6 = part(s, "C1u", "C406", xr, yk - 6.35, side="left")
    s.wire(*c6.pin(2), xr, yk)
    s.wire(*c6.pin(1), xr, ytop)
    r8 = part(s, "R47k", "R408", 271.78, yk, rot=90, side="bottom")
    rl, rr2 = sorted([r8.pin(1), r8.pin(2)])
    s.wire(xr, yk, *rl)
    xb = 281.94
    s.wire(*rr2, xb, yk)
    r9 = part(s, "R220k", "R409", xb, yk - 6.35, side="left")
    s.wire(*r9.pin(2), xb, yk)
    s.wire(*r9.pin(1), xb, ytop)
    q = part(s, "BC857B", "Q401", 292.10, yk, mirror="x", side="right")
    s.wire(xb, yk, *q.pin("B"))
    s.path(q.pin("E"), (q.pin("E")[0], ytop), (xn, ytop))
    pwr(s, "+3V3", 274.32, ytop)
    qc = q.pin("C")
    yo = yk + 10.16
    s.path(qc, (qc[0], yo), (qc[0] + 5.08, yo))
    s.glabel("DRV_EN", qc[0] + 5.08, yo, rot=0, shape="output")
    r10 = part(s, "R10k", "R410", qc[0], yo + 6.35, side="left")
    s.wire(*r10.pin(1), qc[0], yo)
    s.wire(*r10.pin(2), qc[0], yo + 11.43)
    pwr(s, "GND", qc[0], yo + 11.43)
    r = part(s, "R47k", "R425", 335.28, 170.18, rot=90, side="top")
    r1, r2 = sorted([r.pin(1), r.pin(2)])
    pin_net(s, r1, "DRV_EN", LEFT, {"DRV_EN": "input"}, d=5.08)
    pin_net(s, r2, "WD_OK", RIGHT, {"WD_OK": "output"}, d=5.08)
    tp = part(s, "TP", "TP401", 358.14, 180.34, value="DRV_EN", side="right", rot=180)
    pin_net(s, tp.pin(1), "DRV_EN", UP, {"DRV_EN": "input"}, d=2.54)
    s.section(20, 156, 200, 240, "D", "ZASADY DLA PROGRAMU", [
        "1. Najpierw konfiguracja i adres, potem SPI, na końcu impulsy WD_KICK.",
        "2. WD_KICK zmieniać w pętli głównej, po sprawdzeniu wszystkich zadań.",
        "   Sterowanie z timera lub DMA wyłącza sens watchdoga.",
        "3. Po powrocie DRV_EN klucze mają wyjścia wyłączone do nowej ramki SPI.",
        "4. Niezależnie włączyć watchdog wewnętrzny IWDG (restart programu).",
        "5. WD_KICK startuje jako wejście: przy restarcie DRV_EN = 0 (R410).",
        "6. Przerwa między impulsami WD_KICK najwyżej 50 ms.",
        "7. WD_OK (R425) odczytuje DRV_EN. Test przy starcie: odczekać 200 ms bez impulsów, ma być 0;",
        "   jeśli jest 1, nie załączać wyjść i zgłosić błąd watchdoga.",
        "",
        "Taśma: FF_OK = 1, gdy watchdog przepuszcza wyjścia. Przy 0 front sprzętowo gasi diody kanałów i RGB, a ERR zapala sam.",
        "R406 = 100 kΩ: zwarcie sąsiednich żył nie podtrzyma DRV_EN (najwyżej ok. 0,3 V). F_24V idzie przez 10 kΩ, REV_K przez 4k7.",
        "COM_REV_N = 0: w grupie A albo B zamieniono COM z 0 V. Która to grupa, wskazuje DRV_ALARM_A albo DRV_ALARM_B."])
    return s, (20, 246, 250, 36, 3)


def sheet_comm(page):
    s = B.sheet("Komunikacja RS-485", page)
    s.section(20, 20, 270, 160, "A", "MAGISTRALA RS-485 (MODBUS RTU), IZOLOWANA", [
        "U501 izoluje sygnały, PS501 i U502 zasilają stronę magistrali. Półdupleks, do 500 kbit/s, 1/8 obciążenia jednostkowego (256 węzłów).",
        "Stan spoczynkowy, gdy sterownik jest w resecie: DE = 0, nadajnik wyłączony, magistrala wolna.",
        "R501 obciąża przetwornicę PS501 na biegu jałowym (bez obciążenia jej napięcie rośnie)."])
    rs485(s, page * 100, "M_", 30.48, 43.18, "U_TXD", "U_RXD", "U_DE", fe="EKRAN", term="TB9S")
    s.section(20, 166, 120, 240, "B", "MAGISTRALA I2C", [
        "Podciągnięcia 4k7 do 3,3 V, jedyne na płytce.",
        "Adresy: 0x20 odczyt wyjść, 0x21 wejścia DI."])
    for i, (net, ref) in enumerate((("I2C_SCL", "R509"), ("I2C_SDA", "R510"))):
        x = 45.72 + i * 30.48
        rr = part(s, "R4k7", ref, x, 205.74, side="right")
        pwr(s, "+3V3", *rr.pin(1))
        s.wire(*rr.pin(2), x, 218.44)
        s.glabel(net, x, 218.44, rot=270, shape="bidirectional")
    for i, (ref, net, v) in enumerate((("TP501", "M_5V", "5V BUS"), ("TP502", "M_0V", "0V BUS"))):
        tp = part(s, "TP", ref, 142.24 + 25.4 * i, 226.06, value=v, side="right", rot=180)
        pin_net(s, tp.pin(1), net, UP, d=2.54)
    s.section(126, 166, 406, 240, "C", "UWAGI", [
        "X501 od lewej: A, B, 0V, A, B, 0V (przelot do sąsiada), EKRAN, EPM +, EPM - (wyzwolenie, arkusz 4).",
        "J501 - terminator 120 om: tylko na dwóch końcach magistrali.",
        "Pomyłkowe 24 V na A, B lub 0V niczego nie niszczy: U503 znosi trwale +-70 V, D501 pracuje do 32 V. U503 rozpoznaje ciszę i przerwę bez rezystorów polaryzacji.",
        "D501 tłumi udary (ogranicza do 66 V). F501 i R505: terminator 104-120 Ω, przy 24 V między A i B F501 odcina prąd.",
        "Bariera: ISO7731F 5 kV rms, PS501 3 kV DC. W tym module izolacja jest funkcjonalna (wszystkie obwody SELV).",
        "Ekran obu kabli na jednym zacisku EKRAN; uziemiony w jednym punkcie (przy CORE). R508, C507 odprowadzają zakłócenia."])
    return s, (20, 246, 250, 36, 3)


def sheet_outputs(page, first):
    last = first + 8 - 1
    g = "A" if first == 1 else "B"
    n = page * 100
    COM, GP = "COM_" + g, "GND_" + g
    s = B.sheet("Wyjścia DO%02d-DO%02d (grupa %s)" % (first, last, g), page)
    s.section(20, 20, 270, 176, "A", "KLUCZ 8-KANAŁOWY OD PLUSA Z IZOLACJĄ - GRUPA %s" % g, [
        "U%d podaje +24 V z %s na wyjścia DO; obciążenie łączy wyjście z 0 V. Sterowanie przez SPI i barierę w układzie." % (n + 1, COM),
        "Układ sam ogranicza prąd zwarcia, wyłącza przegrzany kanał i gasi przepięcia cewek (rozmagnesowanie do ok. -30 V).",
        "Diody przy cewkach nie są konieczne. Każde wyjście ma dwa wyprowadzenia. Q%d odcina COM przy złej polaryzacji: 4 A x 4 A x 25 mΩ = 0,4 W (na gorąco ok. 0,6 W)." % (n + 1)])
    u = part(s, "ISO808A", "U%d" % (n + 1), 109.22, 109.22, side="bottom")
    for pinname, net, shape in (("OUT_EN", "DRV_EN", "input"), ("~{SS}", "DRV_SS_N", "input"),
                                ("CLK", "DRV_CLK", "input"),
                                ("SDI", "DRV_MOSI" if g == "A" else "DRV_CASCADE", "input"),
                                ("SDO", "DRV_CASCADE" if g == "A" else "DRV_MISO", "output")):
        p = u.pin(pinname)
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel(net, p[0] - 12.7, p[1], rot=180, shape=shape)
    f, pg = u.pin("~{FAULT}"), u.pin("~{PGOOD}")
    s.wire(*f, f[0] - 12.7, f[1])
    s.path(pg, (pg[0] - 5.08, pg[1]), (pg[0] - 5.08, f[1]))
    s.glabel("DRV_ALARM_" + g, f[0] - 12.7, f[1], rot=180, shape="output")
    v, gd = u.pin("VDD"), u.pin("GNDDD")
    s.wire(*v, v[0], v[1] - 5.08)
    pwr(s, "+3V3", v[0], v[1] - 5.08)
    s.wire(*gd, gd[0], gd[1] + 5.08)
    pwr(s, "GND", gd[0], gd[1] + 5.08)
    vcap(s, "C100n", "C%d" % (n + 1), 40.64, 58.42, "+3V3", "GND")
    rp = part(s, "R10k", "R%d" % (n + 1), 60.96, 64.77, side="right")
    s.wire(*rp.pin(1), 60.96, 58.42)
    pwr(s, "+3V3", 60.96, 58.42)
    s.wire(*rp.pin(2), 60.96, 72.39)
    s.glabel("DRV_ALARM_" + g, 60.96, 72.39, rot=270, shape="input")
    # zasilanie strony mocy
    vc, gc = u.pin("VCC"), u.pin("GNDCC")
    s.wire(*vc, vc[0], vc[1] - 5.08)
    pwr(s, COM, vc[0], vc[1] - 5.08)
    # masa klucza przez diodę - ochrona przy zamianie biegunów COM / 0 V
    yg = gc[1] + 5.08
    s.wire(*gc, gc[0], yg)
    s.wire(gc[0], yg, 137.16, yg)
    s.label("GNDCC_%s" % g, 122.0, yg)
    dg = part(s, "SS110F", "D%d" % (n + 1), 140.97, yg, rot=180, side="top")
    rg = part(s, "R4k7P", "R%d" % (n + 2), 140.97, yg + 7.62, rot=90, side="bottom")
    a1, a2 = sorted([rg.pin(1), rg.pin(2)])
    s.wire(*a1, a1[0], yg)
    s.wire(*a2, a2[0], yg)
    s.wire(*dg.pin("K"), 152.4, yg)
    s.wire(152.4, yg, 152.4, yg + 5.08)
    pwr(s, GP, 152.4, yg + 5.08)
    # wyjścia i zacisk
    xt = part(s, "TB9S", "X%d" % (n + 1), 243.84, 109.22, value="DO%02d-DO%02d" % (first, last), side="right")
    for k in range(8):
        p = u.pin("OUT%d" % (k + 1))
        net = "DO%02d" % (first + 7 - k)      # OUT1 = ostatni kanał: na płytce wyjścia leżą wtedy w kolejności zacisków
        s.wire(*p, p[0] + 15.24, p[1])
        s.glabel(net, p[0] + 15.24, p[1], rot=0, shape="output")
        net = "DO%02d" % (first + k)
        q = xt.pin(str(k + 2))
        s.wire(*q, q[0] - 12.7, q[1])
        s.glabel(net, q[0] - 12.7, q[1], rot=180, shape="input")
    q1 = xt.pin("1")
    CI, GQ = "COM_IN_" + g, "GQ_" + g
    s.path(q1, (q1[0] - 2.54, q1[1]), (q1[0] - 2.54, q1[1] - 7.62))
    s.label(CI, q1[0] - 2.54, q1[1] - 7.62, rot=UP)
    # odcięcie COM przy złej polaryzacji: MOSFET przewodzi tylko wtedy, gdy COM jest dodatni względem 0 V grupy
    qm = part(s, "DMP6023", "Q%d" % (n + 1), 195.58, 60.96, side="top")
    pin_net(s, qm.pin("5"), CI, LEFT, d=5.08)
    qs = qm.pin("1")
    s.wire(*qs, *qm.pin("3"))
    s.wire(*qs, qs[0] + 10.16, qs[1])
    s.wire(qs[0] + 10.16, qs[1], qs[0] + 10.16, qs[1] - 5.08)
    pwr(s, COM, qs[0] + 10.16, qs[1] - 5.08)
    s.flag(qs[0] + 5.08, qs[1])
    pin_net(s, qm.pin("4"), GQ, DOWN, d=2.54)
    zz = part(s, "Z12", "D%d" % (n + 3), 233.68, 66.04, rot=270, side="right")
    if zz.pin("K")[1] > zz.pin("A")[1]:
        raise SystemExit("dioda Zenera: zły obrót")
    pin_net(s, zz.pin("K"), COM, UP, d=2.54)
    pin_net(s, zz.pin("A"), GQ, DOWN, d=2.54)
    vpart(s, "R10k", "R%d" % (n + 3), 251.46, 66.04, GQ, GP)
    s.wire(218.44, 137.16, 218.44, 144.78)
    s.flag(218.44, 137.16)
    pwr(s, GP, 218.44, 144.78)
    s.text("1 = COM (z lewej)", 249.0, 93.0)
    s.text("2-9 = DO", 249.0, 97.5)
    s.text("0 V grupy: zacisk X201", 226.0, 141.0)
    # bariera
    s.gline(109.22, 58.0, 109.22, 74.0, width=0.3, dash=True)
    s.gline(109.22, 158.0, 109.22, 170.0, width=0.3, dash=True)
    s.text("strona sterownika (GND)", 66.0, 171.5)
    s.text("strona obciążeń (%s)" % GP, 114.0, 171.5)

    # --- B: zabezpieczenia i zworka ---
    s.section(20, 182, 270, 242, "B", "FILTR, ZWORKA MASY I WYKRYCIE ZŁEJ POLARYZACJI COM", [
        "D%d tłumi udary na COM: ograniczenie 45,4 V przy 33 A, granica układu 45 V, dlatego przewód COM prowadzić razem z 0 V." % (n + 2),
        "C%d-C%d przy wyprowadzeniach 19 i 37. R%d (0 Ω) łączy masę grupy z masą modułu, F%d chroni przy zamianie biegunów. Bez R%d grupa jest odizolowana (w jego miejsce 1 MΩ)." % (n + 2, n + 3, n + 4, n + 1, n + 4),
        "Zamiana COM z 0 V: Q%d nie przewodzi (obciążenia bez prądu), U%d zwiera COM_REV_N: świeci dioda na froncie i wie o tym program." % (n + 1, n + 2)])
    tv = part(s, "SMCJ28CA", "D%d" % (n + 2), 45.72, 218.44, rot=90, side="right")
    s.wire(*tv.pin("A2"), 45.72, 210.82)
    s.label(CI, 45.72, 210.82, rot=UP)
    s.wire(*tv.pin("A1"), 45.72, 226.06)
    pwr(s, GP, 45.72, 226.06)
    for x, key, ref in ((83.82, "C4u7", "C%d" % (n + 2)), (116.84, "C100n", "C%d" % (n + 3))):
        c = part(s, key, ref, x, 218.44, side="right")
        s.wire(*c.pin(1), x, 210.82)
        pwr(s, COM, x, 210.82)
        s.wire(*c.pin(2), x, 226.06)
        s.label("GNDCC_%s" % g, x, 226.06, rot=270)
    yj = 215.9
    pwr(s, GP, 160.02, yj + 12.7)
    s.wire(160.02, yj, 160.02, yj + 12.7)
    ff = part(s, "MSMF014", "F%d" % (n + 1), 170.18, yj, rot=90, side="top")
    f1, f2 = sorted([ff.pin(1), ff.pin(2)])
    s.wire(160.02, yj, *f1)
    j = part(s, "R0", "R%d" % (n + 4), 187.96, yj, rot=90, side="top")
    j1, j2 = sorted([j.pin(1), j.pin(2)])
    s.wire(*f2, *j1)
    s.path(j2, (198.12, j2[1]), (198.12, yj + 12.7))
    pwr(s, "GND", 198.12, yj + 12.7)
    # wykrycie zamiany COM z 0 V
    vpart(s, "R3k3P", "R%d" % (n + 5), 208.28, 208.28, GP, "OA_" + g)
    oc = part(s, "TLP291", "U%d" % (n + 2), 236.22, 218.44, side="top")
    pin_net(s, oc.pin("1"), "OA_" + g, LEFT, d=2.54)
    dr = part(s, "1N4148", "D%d" % (n + 4), 220.98, 231.14, rot=90, side="right")
    if dr.pin("A")[1] > dr.pin("K")[1]:
        raise SystemExit("dioda wykrywania: zły obrót")
    s.path(oc.pin("2"), (220.98, oc.pin("2")[1]), dr.pin("A"))
    pin_net(s, dr.pin("K"), CI, DOWN, d=2.54)
    pin_net(s, oc.pin("4"), "COM_REV_N", RIGHT, {"COM_REV_N": "output"}, d=2.54)
    pin_net(s, oc.pin("3"), "GND", DOWN, d=2.54)

    s.section(276, 20, 406, 92, "C", "DANE KLUCZA ISO808A (KARTA ST)", [
        "Prąd roboczy: do 0,7 A na kanał; w projekcie 0,5 A.",
        "Ograniczenie zwarcia: min. 0,7 A na kanał.",
        "Rezystancja: maks. 0,26 om przy 125 stopniach.",
        "Straty: 8 x 0,5 A x 0,5 A x 0,26 = 0,52 W;",
        "z zasilaniem układu 0,9 W, przyrost ok. 15 stopni.",
        "Upływ kanału wyłączonego: maks. 5 uA.",
        "COM: 19-28 V (alarm poniżej ok. 16 V), granica 45 V.",
        "Bariera: 2 kV rms (1 min); robocza maks. 180 V DC,",
        "czyli izolacja funkcjonalna w obwodach SELV."])
    s.section(276, 98, 406, 158, "D", "STEROWANIE I DIAGNOSTYKA", [
        "Ramka 16 bitów: najpierw bajt grupy B, potem A.",
        "CPOL = 0, CPHA = 0. UWAGA: OUT1 (bit 0) = DO%02d, OUT8 (bit 7) = DO%02d." % (last, first),
        "SDO: bajt FF = błąd grupy; 00 = brak błędu albo EN = 0.",
        "DRV_ALARM_%s = 0: błąd klucza albo COM < ok. 16 V." % g,
        "Ramka: SS w stanie niskim krócej niż 136 us.",
        "DRV_EN = 0 zeruje rejestr: po powrocie watchdoga",
        "wyjścia są wyłączone do nowej ramki SPI.",
        "Wewnętrzny watchdog układu NIE wykrywa",
        "zawieszenia sterownika - robi to Q401 (arkusz 4)."])
    s.section(276, 164, 406, 242, "E", "OBCIĄŻENIA W SZAFACH EG I WF", [
        "Cewki PIR6W i R15 24 V DC, wejścia SSR, lampki 24 V.",
        "R15 24 V: ok. 1,5 W = 63 mA - zapas ośmiokrotny.",
        "8 cewek R15 naraz: 0,5 A na grupę.",
        "",
        "Cewki KMG, KM1, KM2 (bistabilne): tryb impulsowy,",
        "czas odmierza sterownik modułu, nie EPW-OS.",
        "Napięć 230 V nie wolno wprowadzać na ten moduł.",
        "Zamiana COM z 0 V: Q%d odcina, obciążenia stoją," % (n + 1),
        "na froncie świeci ZŁA POLARYZACJA."])
    return s, (20, 246, 250, 36, 3)


def sheet_feedback(page):
    s = B.sheet("Odczyt stanu wyjść", page)
    s.text("ODCZYT RZECZYWISTEGO NAPIĘCIA NA WYJŚCIACH - 16 KANAŁÓW", 20.0, 22.0, size=2.0, bold=True)
    s.lines(20.0, 28.5, ["Linia przerywana = bariera izolacyjna transoptora (TLP291-4, 2,5 kV rms, droga 5 mm). "
                         "Lewa strona: obciążenia (GND_A / GND_B), prawa: sterownik (GND)."])
    for c in range(2):
        x_o = 95.25 + c * 105.41
        s.text("OBCIĄŻENIA", x_o - 40.0, 40.0, bold=True)
        s.text("STEROWNIK", x_o + 6.0, 40.0, bold=True)
        s.text("DO%02d-DO%02d" % (8 * c + 1, 8 * c + 8), x_o - 8.0, 36.0, bold=True)
        s.gline(x_o, 38.0, x_o, 44.5, width=0.3, dash=True)
        s.gline(x_o, 187.0, x_o, 193.0, width=0.3, dash=True)
        for k in range(8):
            ch = 8 * c + k + 1
            y = 55.88 + 17.78 * k
            ref = "U%d" % (page * 100 + 1 + (ch - 1) // 4)
            unit = (ch - 1) % 4 + 1
            o = part(s, "TLP291-4", ref, x_o, y, unit=unit, hide_value=(unit != 1), side="top")
            pins = {n: o.pin(n) for n in o.pins}
            an = [p for p in pins.values() if p[0] < x_o and p[1] < y][0]
            ka = [p for p in pins.values() if p[0] < x_o and p[1] > y][0]
            co = [p for p in pins.values() if p[0] > x_o and p[1] < y][0]
            em = [p for p in pins.values() if p[0] > x_o and p[1] > y][0]
            r = part(s, "R8k2", "R%d" % (page * 100 + ch), x_o - 16.51, an[1], rot=90, side="top")
            rl, rr = sorted([r.pin(1), r.pin(2)])
            s.wire(*rr, *an)
            ds = part(s, "1N4148", "D%d" % (page * 100 + ch), x_o - 33.02, an[1], rot=180, side="top", hide_value=True)
            s.wire(*ds.pin("K"), *rl)
            s.wire(*ds.pin("A"), x_o - 49.53, an[1])
            s.glabel("DO%02d" % ch, x_o - 49.53, an[1], rot=180, shape="input")
            gx = "GND_A" if c == 0 else "GND_B"
            s.wire(*ka, x_o - 22.86, ka[1])
            s.label(gx, x_o - 22.86, ka[1], rot=180)
            if k == 7:
                s.wire(x_o - 12.7, ka[1], x_o - 12.7, ka[1] + 5.08)
                pwr(s, gx, x_o - 12.7, ka[1] + 5.08)
            s.wire(*co, x_o + 22.86, co[1])
            s.label("FB%02d" % ch, x_o + 22.86, co[1])
            s.path(em, (x_o + 12.7, em[1]), (x_o + 12.7, em[1] + 2.54))
            pwr(s, "GND", x_o + 12.7, em[1] + 2.54)

    ex = part(s, "TCA9555", "U%d" % (page * 100 + 5), 115.57, 238.76, side="bottom")
    s.text("EKSPANDER WEJŚĆ I2C - adres 0x20", 86.0, 200.0, bold=True)
    for i in range(16):
        p = ex.pin("P%d%d" % divmod(i, 8))
        s.wire(*p, p[0] + 7.62, p[1])
        s.label("FB%02d" % (i + 1), p[0] + 7.62, p[1])
    s.lines(22.0, 266.0, ["INT zgłasza każdą zmianę wejść (otwarty dren,",
                          "podciągnięcie R933, wspólne z U905).",
                          "Przy starcie wszystkie porty są wejściami."])
    s.text("PODCIĄGNIĘCIA WEJŚĆ ODCZYTU", 172.0, 200.0, bold=True)
    for j in range(4):
        xr = 177.8 + (j % 2) * 38.1
        yr = 215.9 + (j // 2) * 30.48
        rn = part(s, "RP10k", "RN%d" % (page * 100 + 1 + j), xr, yr, side="right")
        ytop = rn.pin("5")[1] - 2.54
        for k in range(4):
            up, dn = rn.pin(str(8 - k)), rn.pin(str(k + 1))
            s.wire(*up, up[0], ytop)
            s.wire(*dn, dn[0], dn[1] + 2.54)
            s.label("FB%02d" % (4 * j + k + 1), dn[0], dn[1] + 2.54, rot=270)
        s.wire(rn.pin("8")[0], ytop, rn.pin("5")[0], ytop)
        pwr(s, "+3V3", rn.pin("8")[0], ytop)
    for nm, net in (("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"), ("~{INT}", "INT_IO")):
        p = ex.pin(nm)
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel(net, p[0] - 12.7, p[1], rot=180, shape="output" if net == "INT_IO" else "bidirectional")
    adr = [ex.pin(a) for a in ("A2", "A1", "A0")]
    xa = adr[0][0] - 5.08
    for a in adr:
        s.wire(*a, xa, a[1])
    s.wire(xa, adr[0][1], xa, adr[-1][1] + 5.08)
    pwr(s, "GND", xa, adr[-1][1] + 5.08)
    v, g = ex.pin("VCC"), ex.pin("GND")
    s.wire(*v, v[0], v[1] - 2.54)
    pwr(s, "+3V3", v[0], v[1] - 2.54)
    s.wire(*g, g[0], g[1] + 2.54)
    pwr(s, "GND", g[0], g[1] + 2.54)
    vcap(s, "C100n", "C%d" % (page * 100 + 1), 55.88, 208.28, "+3V3", "GND")

    s.section(292, 20, 406, 104, "A", "ZASADA ODCZYTU", [
        "Napięcie na wyjściu DO zasila diodę",
        "transoptora. Jego tranzystor zwiera",
        "wejście do masy: odczyt 0 = wyjście pod",
        "napięciem, 1 = wyjście wyłączone.",
        "Odczyt pokazuje stan rzeczywisty, nie rozkaz.",
        "Wykrywa: klucz zwarty (rozkaz 0, odczyt 0),",
        "zwarcie obciążenia lub brak COM (rozkaz 1,",
        "odczyt 1). Nie wykrywa przerwy w obciążeniu.",
        "INT_IO zgłasza zmianę bez odpytywania.",
        "Ten stan pokazują diody DO na froncie."])
    s.section(292, 110, 406, 172, "B", "PRĄD I MARGINES", [
        "(24 V - 0,7 V - 1,2 V) / 8k2 = 2,7 mA,",
        "strata na rezystorze 0,06 W (przy 28 V: 0,08 W).",
        "Przy 19 V: 2,1 mA. W nasyceniu CTR min. 30 %",
        "(karta Toshiba) daje 0,6 mA, potrzeba 0,33 mA.",
        "Upływ klucza 5 uA nie przełącza odczytu.",
        "16 wyjść załączonych: 43 mA z szyn COM.",
        "D801-D816 (1N4148WS, 75 V): przy wyłączaniu",
        "cewki wyjście schodzi do ok. -30 V, a dioda",
        "transoptora wytrzymuje wstecz tylko 5-6 V."])
    s.section(292, 178, 406, 242, "C", "WYMAGANIA DLA PCB", [
        "Linia przerywana = bariera izolacyjna.",
        "Strefy GND, GND_A i GND_B rozdzielić pasem",
        "min. 2,5 mm także pod U601 i U701.",
        "Diody i oporniki kanałów w osi zacisków."])
    return s, (230, 200, 59, 60, 1)


def sheet_inputs(page):
    n = page * 100
    s = B.sheet("Wejścia DI01-DI16", page)
    s.text("WEJŚCIA CYFROWE 24 V DC - 16 KANAŁÓW, DWIE GRUPY Z WŁASNYM 0 V", 20.0, 22.0, size=2.0, bold=True)
    s.lines(20.0, 28.5, ["Linia przerywana = bariera izolacyjna transoptora (TLP291-4). Lewa strona: obwody czujników, prawa: sterownik (GND)."])
    for c in range(2):
        x_o = 95.25 + c * 105.41
        g0 = "DI_0V_A" if c == 0 else "DI_0V_B"
        s.text("CZUJNIKI", x_o - 40.0, 40.0, bold=True)
        s.text("STEROWNIK", x_o + 6.0, 40.0, bold=True)
        s.text("DI%02d-DI%02d" % (8 * c + 1, 8 * c + 8), x_o - 8.0, 36.0, bold=True)
        s.gline(x_o, 38.0, x_o, 44.5, width=0.3, dash=True)
        s.gline(x_o, 187.0, x_o, 193.0, width=0.3, dash=True)
        for k in range(8):
            ch = 8 * c + k + 1
            y = 53.34 + 17.78 * k
            unit = 4 - (ch - 1) % 4      # kolejność na płytce zgodna z zaciskami
            o = part(s, "TLP291-4", "U%d" % (n + 1 + (ch - 1) // 4), x_o, y, unit=unit, hide_value=(unit != 1), side="top")
            pins = {q: o.pin(q) for q in o.pins}
            an = [p for p in pins.values() if p[0] < x_o and p[1] < y][0]
            ka = [p for p in pins.values() if p[0] < x_o and p[1] > y][0]
            co = [p for p in pins.values() if p[0] > x_o and p[1] < y][0]
            em = [p for p in pins.values() if p[0] > x_o and p[1] > y][0]
            r = part(s, "R4k7H", "R%d" % (n + ch), x_o - 20.32, an[1], rot=90, side="top")
            rl, rr = sorted([r.pin(1), r.pin(2)])
            xp = x_o - 11.43
            s.wire(*rr, xp, an[1])
            s.wire(xp, an[1], *an)
            rp = part(s, "R1k", "R%d" % (n + 16 + ch), xp, an[1] + 3.81, side="left")
            yb = rp.pin(2)[1]
            s.path(ka, (x_o - 7.62, ka[1]), (x_o - 7.62, yb), (xp, yb), (xp - 7.62, yb))
            s.label(g0, xp - 7.62, yb, rot=180)
            ds = part(s, "1N4148", "D%d" % (n + ch), x_o - 35.56, an[1], rot=180, side="top", hide_value=True)
            s.wire(*ds.pin("K"), *rl)
            s.wire(*ds.pin("A"), x_o - 50.8, an[1])
            s.label("DI%02d" % ch, x_o - 50.8, an[1], rot=180)
            s.wire(*co, x_o + 22.86, co[1])
            s.label("DIN%02d" % ch, x_o + 22.86, co[1])
            s.path(em, (x_o + 12.7, em[1]), (x_o + 12.7, em[1] + 2.54))
            pwr(s, "GND", x_o + 12.7, em[1] + 2.54)
    ex = part(s, "TCA9555", "U%d" % (n + 5), 115.57, 238.76, side="bottom")
    s.text("EKSPANDER WEJŚĆ I2C - adres 0x21", 86.0, 200.0, bold=True)
    for i in range(16):
        p = ex.pin("P%d%d" % divmod(i, 8))
        s.wire(*p, p[0] + 7.62, p[1])
        s.label("DIN%02d" % (i + 1), p[0] + 7.62, p[1])
    s.text("PODCIĄGNIĘCIA", 172.0, 200.0, bold=True)
    for j in range(4):
        xr = 177.8 + (j % 2) * 38.1
        yr = 215.9 + (j // 2) * 30.48
        rn = part(s, "RP10k", "RN%d" % (n + 1 + j), xr, yr, side="right")
        ytop = rn.pin("5")[1] - 2.54
        for k in range(4):
            up, dn = rn.pin(str(8 - k)), rn.pin(str(k + 1))
            s.wire(*up, up[0], ytop)
            s.wire(*dn, dn[0], dn[1] + 2.54)
            s.label("DIN%02d" % (4 * j + k + 1), dn[0], dn[1] + 2.54, rot=270)
        s.wire(rn.pin("8")[0], ytop, rn.pin("5")[0], ytop)
        pwr(s, "+3V3", rn.pin("8")[0], ytop)
    for nm, net in (("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"), ("~{INT}", "INT_IO")):
        p = ex.pin(nm)
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel(net, p[0] - 12.7, p[1], rot=180, shape="output" if net == "INT_IO" else "bidirectional")
    for a in ("A2", "A1", "A0"):
        p = ex.pin(a)
        s.wire(*p, p[0] - 7.62, p[1])
        s.label("GND" if a != "A0" else "+3V3", p[0] - 7.62, p[1], rot=180)
    v, g = ex.pin("VCC"), ex.pin("GND")
    s.wire(*v, v[0], v[1] - 2.54)
    pwr(s, "+3V3", v[0], v[1] - 2.54)
    s.wire(*g, g[0], g[1] + 2.54)
    pwr(s, "GND", g[0], g[1] + 2.54)
    vcap(s, "C100n", "C%d" % (n + 1), 45.72, 208.28, "+3V3", "GND")
    r = part(s, "R10k", "R%d" % (n + 33), 66.04, 214.63, side="right")
    s.wire(*r.pin(1), 66.04, 208.28)
    pwr(s, "+3V3", 66.04, 208.28)
    s.wire(*r.pin(2), 66.04, 220.98)
    s.glabel("INT_IO", 66.04, 220.98, rot=270, shape="input")
    s.section(292, 20, 406, 104, "A", "ZACISKI", ["9 = 0 V grupy (z lewej), 8-1 = DI kolejno w prawo. Sygnał: +24 V."])
    for c in range(2):
        g0 = "DI_0V_A" if c == 0 else "DI_0V_B"
        xt = part(s, "TB9S", "X%d" % (n + 1 + c), 336.55 + 50.8 * c, 66.04, value="DI%02d-DI%02d" % (8 * c + 1, 8 * c + 8), side="top")
        for k in range(9):
            p = xt.pin(str(9 - k))
            net = g0 if k == 0 else "DI%02d" % (8 * c + k)
            s.wire(*p, p[0] - 7.62, p[1])
            s.label(net, p[0] - 7.62, p[1], rot=180)
    s.section(292, 110, 406, 186, "B", "PRĄD, PROGI I MARGINES (IEC 61131-2 TYP 1)", [
        "24 V: (24 - 0,7 - 1,2) / 4k7 = 4,7 mA przez wejście,",
        "w tym 1,2 mA przez rezystor 1k, 3,5 mA przez transoptor.",
        "15 V (granica stanu 1): 2,8 mA, transoptor 1,6 mA;",
        "CTR min. 30 % daje 0,48 mA, podciągnięcie wymaga 0,33 mA.",
        "5 V (granica stanu 0): 0,75 mA idzie przez 1k, na diodzie",
        "transoptora ok. 0,75 V: nie przewodzi, pewne 0.",
        "Próg przełączania: typowo ok. 8 V, najgorzej ok. 13 V.",
        "30 V: 6,0 mA, strata na 4k7: 0,17 W (rezystor 0,25 W).",
        "D901-D916 chronią przy odwrotnej polaryzacji.",
        "Długie linie na zewnątrz budynku: ochronnik",
        "przepięciowy w szafie, nie na płytce."])
    s.section(292, 192, 406, 242, "C", "DLA PROGRAMU", [
        "0 na porcie = napięcie na wejściu.",
        "INT_IO przychodzi przy każdej zmianie: odczyt od razu,",
        "filtr drgań styków 5-20 ms ustawiany dla kanału.",
        "Krótki impuls program zatrzaskuje i trzyma do odczytu",
        "przez CORE (dzwonek nie zginie)."])
    return s, (230, 200, 59, 60, 1)


def root_sheet(uuids_out):
    s = Sheet("ADA01 - moduł wejść i wyjść", B.proj, rev=B.rev, date="2026-12-27", comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("ADA01 - MODUŁ 16 WEJŚĆ I 16 WYJŚĆ 24 V DC", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - moduł wykonawczy w obudowie Gainta D9MG, rewizja %s; diody na płytce FRONT02" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "16 wyjść +24 V DC, 0,5 A, i 16 wejść 24 V DC, w grupach po 8.",
        "Obciążenia: cewki przekaźników, wejścia SSR, lampki. Bez 230 V na płytce.",
        "Każde wyjście ma odczyt rzeczywistego napięcia (arkusz 8).",
        "Watchdog sprzętowy wyłącza wyjścia, gdy program stanie (arkusz 4).",
        "Impuls i stan po utracie łączności odmierza i pilnuje sterownik modułu.",
        "Protokół: Modbus RTU, adres 1-127 z przełącznika S301.",
        "Moduł wykonuje, nie decyduje: logika jest w EPW-OS (Logic Runtime)."])
    s.section(20, 114, 200, 282, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 129.54 + i * 17.78, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 56, 262, 70, "RS-485 IZOL.", "arkusz 5: X501")
    block(212, 84, 262, 104, "STM32G431", "arkusz 3")
    block(212, 118, 262, 132, "ZASILANIE", "ark. 2: 24 > 5 > 3,3 V")
    block(284, 56, 336, 70, "WEJŚCIA 2 x 8", "ark. 9: transoptory")
    block(284, 80, 336, 94, "KLUCZE 2 x 8", "ark. 6-7: ISO808A")
    block(284, 101, 336, 115, "ODCZYT WYJŚĆ", "arkusz 8")
    block(284, 124, 336, 138, "FRONT02", "ark. 4: taśma J401")
    block(354, 56, 402, 70, "ZACISKI DI", "X901, X902")
    block(354, 80, 402, 94, "ZACISKI DO", "X601, X701")
    block(354, 124, 402, 138, "WATCHDOG", "arkusz 4: DRV_EN")
    s.arrow(237, 70, 237, 84)
    s.arrow(237, 118, 237, 104)
    s.gline(262, 87, 270, 87, width=0.35, obstacle=False)
    s.gline(270, 63, 270, 87, width=0.35, obstacle=False)
    s.gline(270, 63, 284, 63, width=0.35, obstacle=False)
    s.arrow(262, 90, 284, 90)
    s.text("SPI", 273.0, 88.7)
    s.gline(262, 97, 277, 97, width=0.35, obstacle=False)
    s.gline(277, 97, 277, 108, width=0.35, obstacle=False)
    s.gline(277, 108, 284, 108, width=0.35, obstacle=False)
    s.gline(262, 101, 270, 101, width=0.35, obstacle=False)
    s.gline(270, 101, 270, 131, width=0.35, obstacle=False)
    s.arrow(270, 131, 284, 131)
    s.arrow(354, 63, 336, 63)
    s.arrow(336, 87, 354, 87)
    s.gline(366, 94, 366, 108, width=0.35, obstacle=False)
    s.arrow(366, 108, 336, 108)
    s.arrow(354, 131, 336, 131)
    s.section(206, 156, 406, 212, "D", "STREFY I ODSTĘPY NA PCB", [
        "GND: sterownik, zasilanie, logika kluczy i odczytu. M_0V: magistrala RS-485.",
        "GND_A / COM_A, GND_B / COM_B: wyjścia. DI_0V_A, DI_0V_B: wejścia. EPM +/-: wejście wyzwolenia.",
        "Wszystkie strefy to obwody SELV: izolacja jest funkcjonalna (zakłócenia, pętle masy).",
        "Odstęp między strefami min. 2,5 mm na każdej warstwie; EKRAN od magistrali i EPM 1,5 mm.",
        "R604, R704 (0 om) łączą masę grupy wyjść z GND przez bezpieczniki F601, F701;",
        "po ich wylutowaniu grupa jest odizolowana i wymaga własnego 0 V.",
        "Ścieżki COM na 4 A, wyjść na 0,7 A."])
    s.section(206, 216, 406, 242, "E", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Obudowa D9MG: ścianki, żebra, słupki i otwory osłon zmierzyć na sztuce, wydruk 1:1.",
        "2. ISO808A: pole pod układem = VCC (karta ST ma dwa sprzeczne wiersze): zmierzyć na sztuce.",
        "3. Piny STM32 wczytać do CubeMX. 4. Wyprowadzenia PS501 porównać z kupioną sztuką."])
    s.section(206, 246, 288, 282, "F", "REWIZJA G", [
        "Odcięcie i sygnał złej polaryzacji,",
        "diody RGB (front), pomiar 24 V, 5 V",
        "i 3,3 V, punkty serwisowe, taśma 20 żył.",
        "Ciepło przy wszystkich kanałach:",
        "ok. 7,5 W, ok. 25 stopni ponad szafę",
        "(szacunek, zmierzyć)."])
    return s


def build():
    return B.build(root_sheet, [sheet_power, sheet_mcu, sheet_wd, sheet_comm, lambda p: sheet_outputs(p, 1), lambda p: sheet_outputs(p, 9), sheet_feedback, sheet_inputs])


if __name__ == "__main__":
    build()
