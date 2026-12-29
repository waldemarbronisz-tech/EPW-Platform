"""Generator schematu SEC01 rev. B - ADA Secure (centrala alarmowa, 24 linie) do obudowy Gainta D9MG."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, rs485, sheet_symbol, vcap, vpart
from ksch import snap
from parts import FRONT

B = Board("SEC01", "B", "EPW ADA Secure: centrala alarmowa 24 linie", [
    ("01_zasilanie", "Zasilanie", 2), ("02_sterownik", "Sterownik", 3), ("03_watchdog_front", "Watchdog i front", 4),
    ("04_komunikacja", "Komunikacja RS-485", 5), ("05_zasilanie_12v", "Zasilanie 12 V", 6), ("06_linie_1_8", "Linie 1-8", 7),
    ("07_linie_9_16", "Linie 9-16", 8), ("08_linie_17_24", "Linie 17-24", 9), ("09_pomiary", "Pomiary i ekspander", 10),
    ("10_wyjscia", "Wyjścia", 11), ("11_magistrala_alarmowa", "Magistrala alarmowa i zaciski", 12)])

# PC13-PC15 nie mogą zasilać diod (karta ST). PB8 to BOOT0: przy starcie ściąga go R304, potem jest zwykłym wyjściem LED_TX.
PINMAP = {
    "MUX1": ("PA0", "input", "ADC1_IN1"), "MUX2": ("PA1", "input", "ADC1_IN2"), "LED_ERR": ("PA2", "output", "GPIO"), "LED_RX": ("PA3", "output", "GPIO"),
    "MUX3": ("PA4", "input", "ADC2_IN17"), "F_SCK": ("PA5", "output", "SPI1_SCK"), "MUX4": ("PA6", "input", "ADC2_IN3"), "F_SDI": ("PA7", "output", "SPI1_MOSI"),
    "LED_RUN": ("PA8", "output", "GPIO"), "U_TXD": ("PA9", "output", "USART1_TX"), "U_RXD": ("PA10", "input", "USART1_RX"), "EXP_INT": ("PA11", "input", "EXTI11"),
    "U_DE": ("PA12", "output", "USART1_DE"), "I2C_SCL": ("PA15", "bidirectional", "I2C1_SCL"), "CS_CZ": ("PB0", "input", "ADC1_IN15"), "CS_SYG": ("PB1", "input", "ADC1_IN12"),
    "WD_KICK": ("PB2", "output", "GPIO"), "S_DZW": ("PB3", "output", "GPIO"), "S_WEW": ("PB4", "output", "GPIO"), "S_SWI": ("PB5", "output", "GPIO"),
    "I2C_SDA": ("PB7", "bidirectional", "I2C1_SDA"), "LED_TX": ("PB8", "output", "GPIO"), "FLT_CZ": ("PB9", "input", "GPIO"), "K_TXD": ("PB10", "output", "USART3_TX"),
    "K_RXD": ("PB11", "input", "USART3_RX"), "MUX_A": ("PB12", "output", "GPIO"), "MUX_B": ("PB13", "output", "GPIO"), "K_DE": ("PB14", "output", "USART3_DE"),
    "MUX_C": ("PB15", "output", "GPIO"), "WD_OK": ("PC13", "input", "GPIO"), "FLT_SYG": ("PC14", "input", "GPIO")}
FREE = ("PB6", "PC15")


def sheet_power(page):
    s = B.sheet("Zasilanie", page)
    s.section(20, 20, 250, 130, "A", "ZACISK ZASILANIA, ZABEZPIECZENIA", [
        "Zasilanie: 24 V DC (18-30 V) z zacisków X1201-1 i X1201-2 (arkusz 12), z UPS. Czujki i syreny mają osobny tor (arkusz 6), żeby ich zwarcie nie wyłączyło elektroniki.",
        "W szafie: bezpiecznik zwłoczny 4 A przed modułem.",
        "F201 ogranicza prąd przy zwarciu, D202 tłumi przepięcia obu biegunowości, D201 chroni przed odwrotną polaryzacją."])
    for k, net in enumerate(("V_IN", "GND")):
        x = 30.48 + 15.24 * k
        if net == "GND":
            pwr(s, net, x, 106.68)
            s.wire(x, 99.06, x, 106.68)
            s.label(net, x, 99.06, rot=UP)
        else:
            s.glabel(net, x, 99.06, rot=90, shape="input")
            s.wire(x, 99.06, x, 104.14)
            s.flag(x, 104.14, rot=180)
    y = 60.96
    f1 = part(s, "MFSM030", "F201", 78.74, y, rot=90, side="top")
    fa, fb = sorted([f1.pin(1), f1.pin(2)])
    s.wire(63.5, y, *fa)
    s.glabel("V_IN", 63.5, y, rot=180, shape="input")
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
        "Prąd czujek i syren nie płynie przez F201."], step=3.9)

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
        "U203 zasila mikrokontroler, przełączniki linii i front.",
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
        "+3V3: STM32 ok. 45 mA, magistrale ok. 10 mA, front ok. 65 mA (siedem TLC59711). Razem ok. 120 mA.",
        "Straty U203: 1,7 V x 120 mA = 0,2 W.",
        "Magistrala CORE: do 142 mA z +5V przez PS501. Przekaźniki: 2 x 21 mA.",
        "Diody RGB: 84 x 2,5 mA = 210 mA (wszystko białe, pełna jasność; zwykle poniżej 60 mA).",
        "+5V razem najwyżej ok. 0,52 A; U202 daje do 0,6 A.",
        "+24V: 2,6 W / 0,85 / 24 V = ok. 130 mA; przy 18 V 170 mA. F201 trzyma 0,3 A (ok. 0,2 A przy 60 st.).",
        "Czujki, syreny i manipulator: osobny tor 24 V, bilans na arkuszu 6."])
    s.section(20, 206, 250, 282, "E", "ZNACZNIKI ŹRÓDEŁ, POMIAR NAPIĘĆ, DIODA ZŁEJ POLARYZACJI", [
        "M_24V = 24 V x 10 / 160 (48,4 V daje 3,0 V), M_5V = 5 V / 2. Mierzy je przełącznik U1001 (arkusz 10); odczyt przeliczać przez VREFINT, z którego wynika też +3,3 V.",
        "Napięcie za D201 jest niższe od zacisku o ok. 0,4 V: program dodaje poprawkę. Zasilania izolowanego RS-485 nie mierzymy: przewód przeszedłby przez barierę.",
        "Odwrotne 24 V: prąd płynie GND > dioda na froncie > REV_K > R205 > D205 > V_IN, (24 - 2,7) / 4k7 = 4,5 mA, bez udziału programu i zasilania."])
    for x, ref1, k1, ref2, cref, top, mid in ((114.3, "R206", "R150k", "R207", "C210", "+24V", "M_24V"), (152.4, "R208", "R10k", "R209", "C211", "+5V", "M_5V")):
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
    pin_net(s, d5.pin("K"), "V_IN", DOWN, {"V_IN": "input"}, 2.54)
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
        "USART1 (CORE): PA9, PA10, PA12 DE. USART3 (magistrala alarmowa): PB10, PB11, PB14 DE. SPI1 (front): PA5, PA7. I2C1 (ekspander): PA15, PB7. Pomiary: PA0, PA1, PA4, PA6, PB0, PB1.",
        "PB12, PB13, PB15 wybierają linię w czterech przełącznikach naraz. PB3, PB5, PB4: dźwięk, światło, sygnalizator wewnętrzny. PB6 i PC15 wolne."])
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
    s.lines(182.0, 196.0, ["PC13 odczytuje watchdog.",
                           "Po starcie wyłączyć w programie ściąganie",
                           "UCPD na PB4 (bit UCPD1_DBDIS)."], step=3.9)

    s.section(256, 20, 406, 104, "B", "ADRES MODBUS", [
        "Pozycje 1-7: adres 1-127 binarnie, ON = 1. Pozycja 8 (CFG): ON = ustawienia",
        "fabryczne 19200 8E1 do pierwszej konfiguracji. Czyta je ekspander U1002 (ark. 10)."])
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
        "Diody RGB: SPI1 z DMA (bajty bez przerw), najwyżej 10 MHz, co 20 ms.",
        "Ramka ma 1568 bitów = 7 x 224: pierwsza porcja trafia do ostatniego układu, U207 na froncie",
        "(ogólne RGB1-4), ostatnia do U201 (linie 1-4). Kolory i miganie ustala program.",
        "Propozycja dla linii: zielony = spokój, czerwony = naruszenie, fioletowy = sabotaż,",
        "żółty = blokada, niebieski = pamięć alarmu, zgaszona = linia nieużywana.",
        "Rezystory szeregowe w liniach frontu są na arkuszu 4."])
    return s, (256, 184, 150, 60, 3)


def sheet_wd(page):
    s = B.sheet("Watchdog i front", page)
    s.section(20, 20, 200, 150, "A", "TAŚMA DO PŁYTKI FRONTOWEJ (FFC 20 ŻYŁ, 1 mm)", [
        "Złącze frontu jest od spodu, więc styk n łączy się ze stykiem 21 - n na FRONT04.",
        "Zasilanie i masa są na obu końcach: przy taśmie złego typu szyny się nie zwierają.",
        "F401 i F402 chronią +3,3 V i +5 V przy zwarciu taśmy, rezystory w liniach ograniczają prąd zwarcia."])
    j = part(s, "FFC20", "J401", 121.92, 86.36, value="FRONT04 J201", side="top")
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
    for i, (ref, a_, b_) in enumerate((("R401", "F_SCK", "FF_SCK"), ("R402", "F_SDI", "FF_SDI"), ("R406", "WD_EN", "FF_OK"))):
        yy = 60.96 + 15.24 * i
        r = part(s, "R220" if i < 2 else "R100k", ref, 58.42, yy, rot=90, side="top")
        r1, r2 = sorted([r.pin(1), r.pin(2)])
        pin_net(s, r1, a_, LEFT, {a_: "input"}, d=5.08)
        pin_net(s, r2, b_, RIGHT, d=2.54)
    for i, (ref, a_) in enumerate((("R421", "RUN"), ("R422", "TX"), ("R423", "RX"), ("R424", "ERR"))):
        yy = 116.84 + 10.16 * i
        r = part(s, "R330", ref, 48.26, yy, rot=90, side="top")
        r1, r2 = sorted([r.pin(1), r.pin(2)])
        pin_net(s, r1, "LED_" + a_, LEFT, {"LED_" + a_: "input"}, d=5.08)
        pin_net(s, r2, "FF_" + a_, RIGHT, d=2.54)

    s.section(206, 110, 406, 196, "B", "WATCHDOG SPRZĘTOWY: DIODY, SYRENY, PRZEKAŹNIKI", [
        "WD_KICK = 1 kHz z pętli głównej (nie z timera sprzętowego). Pompa C405, D405, D406 obniża bazę Q401",
        "o ok. 2,2 V poniżej 3,3 V: Q401 przewodzi i WD_EN = 1. Brak zmian na WD_KICK (program stoi w dowolnym",
        "stanie): po ok. 60-130 ms C406 się rozładowuje, WD_EN = 0: diody gasną, syreny milkną, oba przekaźniki puszczają."])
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
    s.glabel("WD_EN", qc[0] + 5.08, yo, rot=0, shape="output")
    r10 = part(s, "R10k", "R410", qc[0], yo + 6.35, side="left")
    s.wire(*r10.pin(1), qc[0], yo)
    s.wire(*r10.pin(2), qc[0], yo + 11.43)
    pwr(s, "GND", qc[0], yo + 11.43)
    r = part(s, "R47k", "R425", 335.28, 170.18, rot=90, side="top")
    r1, r2 = sorted([r.pin(1), r.pin(2)])
    pin_net(s, r1, "WD_EN", LEFT, {"WD_EN": "input"}, d=5.08)
    pin_net(s, r2, "WD_OK", RIGHT, {"WD_OK": "output"}, d=5.08)
    tp = part(s, "TP", "TP401", 358.14, 180.34, value="WD_EN", side="right", rot=180)
    pin_net(s, tp.pin(1), "WD_EN", UP, {"WD_EN": "input"}, d=2.54)
    s.section(20, 156, 200, 240, "C", "ZASADY DLA PROGRAMU", [
        "1. WD_KICK zmieniać w pętli głównej, po sprawdzeniu wszystkich zadań. Przerwa najwyżej 50 ms.",
        "2. Sterowanie z timera lub DMA wyłącza sens watchdoga.",
        "3. Niezależnie włączyć watchdog wewnętrzny IWDG (restart programu).",
        "4. WD_OK odczytuje WD_EN. Test przy starcie: 200 ms bez impulsów, ma być 0.",
        "5. Po restarcie program odczytuje z pamięci Flash stan uzbrojenia i trwający alarm, i wraca do nich. Restart nigdy nie rozbraja.",
        "",
        "Taśma: FF_OK = 1, gdy program pracuje. Przy 0 front gasi wszystkie diody RGB, RUN, TX i RX, a ERR zapala się sam:",
        "nie widać wtedy nieaktualnych stanów. R406 = 100 kΩ: zwarcie sąsiednich żył nie podtrzyma WD_EN (najwyżej ok. 0,3 V)."])
    s.section(206, 20, 406, 104, "D", "CO ROBI WATCHDOG W TYM MODULE", [
        "Program stoi: syreny cichną, przekaźniki puszczają, diody gasną, ERR świeci. Zasilanie czujek zostaje.",
        "Przekaźnik ustawiony jako „sprawny” (cewka pod napięciem, styk zwarty) otwiera się wtedy sam:",
        "powiadamiacz GSM albo CORE dowiaduje się o awarii centrali. IWDG restartuje program po ok. 1 s."])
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
        "Adres: 0x20 ekspander U1002."])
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
        "X501, patrząc od przodu, od lewej: A, B, 0V, A, B, 0V (przelot do sąsiada), EKRAN, dwa styki wolne.",
        "J501 - terminator 120 om: tylko na dwóch końcach magistrali.",
        "Pomyłkowe 24 V na A, B lub 0V niczego nie niszczy: U503 znosi trwale +-70 V, D501 pracuje do 32 V. U503 rozpoznaje ciszę i przerwę bez rezystorów polaryzacji.",
        "D501 tłumi udary (ogranicza do 66 V). F501 i R505: terminator 104-120 Ω, przy 24 V między A i B F501 odcina prąd.",
        "Bariera: ISO7731F 5 kV rms, PS501 3 kV DC. W tym module izolacja jest funkcjonalna (wszystkie obwody SELV).",
        "Ekran obu kabli na jednym zacisku EKRAN; uziemiony w jednym punkcie (przy CORE). R508, C507 odprowadzają zakłócenia."])
    return s, (20, 246, 250, 36, 3)


def zasil(s, net, x, y, dy=5.08):
    """Etykieta lokalna szyny połączona z jej symbolem zasilania."""
    if net == "GND":
        s.wire(x, y, x, y + dy); s.label(net, x, y, rot=UP); pwr(s, net, x, y + dy)
    else:
        s.wire(x, y, x, y + dy); pwr(s, net, x, y); s.label(net, x, y + dy, rot=DOWN)


def uklad(s, u, mapa, glob=None, d=7.62):
    """Wyprowadzenia układu do etykiet; mapa: numer -> sieć albo None (wolne)."""
    xs = [u.pin(n)[0] for n in u.pins]; ys = [u.pin(n)[1] for n in u.pins]
    for n, net in mapa.items():
        p = u.pin(n)
        if net is None:
            s.nc(*p)
            continue
        if p[0] == min(xs):
            r = LEFT
        elif p[0] == max(xs):
            r = RIGHT
        else:
            r = UP if p[1] == min(ys) else DOWN
        dd = d + 7.62 if glob and net in glob else d
        e = (p[0] + {LEFT: -dd, RIGHT: dd}.get(r, 0), p[1] + {UP: -2.54, DOWN: 2.54}.get(r, 0))
        s.wire(*p, *e)
        if glob and net in glob:
            s.glabel(net, *e, rot=r, shape=glob[net])
        else:
            s.label(net, *e, rot=r)


def sheet_12v(page):
    s = B.sheet("Zasilanie 12 V", page)
    s.section(20, 20, 406, 104, "A", "WEJŚCIE TORU CZUJEK I SYREN", [
        "F601 (3 A zwłoczny) chroni ścieżki, D601 tłumi udary obu biegunowości, D602 (100 V, 5 A) blokuje odwrotną polaryzację. Zanik lub przepalenie F601: +12 V spada do zera, program zgłasza awarię, elektronika pracuje dalej."])
    y = 60.96
    s.glabel("V_IN", 35.56, y, rot=180, shape="input")
    f = part(s, "FUSE3A", "F601", 55.88, y, rot=90, side="top")
    fa, fb = sorted([f.pin(1), f.pin(2)])
    s.wire(35.56, y, *fa)
    d2 = part(s, "SK510", "D602", 104.14, y, rot=180, side="top")
    s.wire(*fb, *d2.pin("A"))
    d1 = part(s, "SMCJ28CA", "D601", 78.74, y + 10.16, rot=90, side="right")
    s.wire(78.74, y, *d1.pin("A2")); pin_net(s, d1.pin("A1"), "GND", DOWN, d=2.54)
    s.wire(*d2.pin("K"), 210.82, y)
    s.glabel("+24VP", 210.82, y, rot=0, shape="output")
    for i, (key, ref) in enumerate((("C1000u", "C601"), ("C4u7", "C602"), ("C4u7", "C603"))):
        x = 129.54 + 25.4 * i
        c = part(s, key, ref, x, y + 10.16, side="right")
        s.wire(x, y, *c.pin(1)); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    s.lines(236.0, 48.0, [
        "Bilans 24 V: 12 V x 2,5 A / 0,88 / 24 V = 1,4 A (przy 18 V: 1,9 A), plus wyjścia ustawione na 24 V.",
        "D602: strata ok. 1 W przy 2 A, potrzebuje miedzi.",
        "SMCJ28CA ogranicza udar do ok. 45 V; TPS4H160B wytrzymuje 48 V przez 400 ms, przetwornica 60 V.",
        "Transil jest przed diodą, więc chroni ją też przed udarem ujemnym."], step=5.0)
    s.section(20, 110, 270, 240, "B", "PRZETWORNICA 12 V / 2,5 A", [
        "U601 (TPS54560B, 400 kHz). Uwy = 0,8 V x (1 + 143k / 10,2k) = 12,0 V. Start przy ok. 14 V, wyłączenie przy ok. 11 V (R601, R602).",
        "L601 22 µH: tętnienie 0,8 A przy 30 V, prąd szczytowy 2,9 A, nasycenie 5,6 A. Kompensacja: zero R604, C604 1,6 kHz (biegun obciążenia ok. 1,1 kHz),",
        "częstotliwość graniczna ok. 21 kHz przy 30 µF pojemności rzeczywistej, C605 tłumi powyżej 340 kHz. Stabilność potwierdzić na prototypie skokiem obciążenia."])
    u = part(s, "TPS54560", "U601", 116.84, 170.18, side="top")
    vin, en, rt, comp = u.pin("VIN"), u.pin("EN"), u.pin("RT/CLK"), u.pin("COMP")
    boot, sw, fbp, g = u.pin("BOOT"), u.pin("SW"), u.pin("FB"), u.pin("7")
    s.wire(*vin, 45.72, vin[1]); s.path((45.72, vin[1]), (45.72, vin[1] - 5.08)); s.glabel("+24VP", 45.72, vin[1] - 5.08, rot=90, shape="input")
    ru = part(s, "R887k", "R601", 58.42, vin[1] + 6.35, side="right"); s.wire(58.42, vin[1], *ru.pin(1))
    rd = part(s, "R76k8", "R602", 58.42, vin[1] + 19.05, side="right"); s.wire(*ru.pin(2), *rd.pin(1)); pin_net(s, rd.pin(2), "GND", DOWN, d=2.54)
    ym = ru.pin(2)[1] + 2.54
    s.wire(58.42, ym, 50.8, ym); s.label("EN_12V", 50.8, ym, rot=180)
    for p, n in ((en, "EN_12V"), (comp, "COMP"), (rt, "RT")):
        s.wire(*p, p[0] - 5.08, p[1]); s.label(n, p[0] - 5.08, p[1], rot=180)
    vpart(s, "R243k", "R603", 45.72, 217.17, "RT", "GND")
    r = part(s, "R10k", "R604", 73.66, 208.28, side="right"); s.wire(*r.pin(1), 73.66, 199.39); s.label("COMP", 73.66, 199.39, rot=90)
    c = part(s, "C10n", "C604", 73.66, 219.71, side="right"); s.wire(*r.pin(2), *c.pin(1)); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    c = part(s, "C47p", "C605", 93.98, 213.36, side="right"); s.path((73.66, 201.93), (93.98, 201.93), c.pin(1)); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    pin_net(s, g, "GND", DOWN, d=2.54)
    cb = part(s, "C100n", "C606", 139.7, boot[1], rot=90, side="top"); ca, cc = sorted([cb.pin(1), cb.pin(2)])
    s.wire(*boot, *ca); xs = 149.86
    s.path(cc, (xs, cc[1]), (xs, sw[1])); s.wire(*sw, xs, sw[1])
    d = part(s, "B560C", "D603", xs, sw[1] + 8.89, rot=270, side="right"); s.wire(xs, sw[1], *d.pin("K")); pin_net(s, d.pin("A"), "GND", DOWN, d=2.54)
    l = part(s, "L22u", "L601", 162.56, sw[1], rot=90, side="top"); la, lb = sorted([l.pin(1), l.pin(2)])
    s.wire(xs, sw[1], *la); s.wire(*lb, 254.0, sw[1])
    rh = part(s, "R143k", "R605", 180.34, sw[1] + 6.35, side="right"); s.wire(180.34, sw[1], *rh.pin(1))
    rl = part(s, "R10k2", "R606", 180.34, sw[1] + 19.05, side="right"); s.wire(*rh.pin(2), *rl.pin(1)); pin_net(s, rl.pin(2), "GND", DOWN, d=2.54)
    ym = rh.pin(2)[1] + 2.54
    s.wire(180.34, ym, 172.72, ym); s.label("FB_12V", 172.72, ym, rot=180)
    s.wire(*fbp, fbp[0] + 2.54, fbp[1]); s.label("FB_12V", fbp[0] + 2.54, fbp[1])
    for i in range(3):
        xx = 200.66 + 16.51 * i
        c = part(s, "C22u25", "C%d" % (607 + i), xx, sw[1] + 6.35, side="right"); s.wire(xx, sw[1], *c.pin(1)); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    s.wire(254.0, sw[1], 254.0, sw[1] - 5.08); s.glabel("+12V", 254.0, sw[1] - 5.08, rot=90, shape="output")
    s.section(276, 110, 406, 240, "C", "WYBÓR NAPIĘCIA I ZASILANIE LINII", [
        "Zworka 1-2 = 12 V (ustawienie fabryczne), 2-3 = 24 V. J601: czujki, J602: syreny",
        "i sygnalizator. Przestawiać bez zasilania. 24 V na czujce 12 V ją niszczy: program",
        "mierzy oba napięcia i zgłasza niezgodność z ustawieniem w EPW Studio.",
        "Manipulator ma zawsze 12 V. D604 oddziela linie: obce 24 V na linii nie wraca do +12 V."])
    for i, (ref, net) in enumerate((("J601", "V_CZ"), ("J602", "V_SYG"))):
        j = part(s, "HDR3", ref, 325.12, 154.94 + 25.4 * i, value=("CZUJKI" if i == 0 else "SYRENY") + " 12/24 V", side="right")
        for pn, n, sh in ((1, "+12V", "input"), (2, net, "output"), (3, "+24VP", "input")):
            p = j.pin(pn); s.wire(*p, p[0] - 7.62, p[1]); s.glabel(n, p[0] - 7.62, p[1], rot=180, shape=sh)
    d4 = part(s, "SS110F", "D604", 325.12, 208.28, rot=180, side="top")
    s.wire(*d4.pin("A"), 307.34, 208.28); s.glabel("+12V", 307.34, 208.28, rot=180, shape="input")
    s.wire(*d4.pin("K"), 360.68, 208.28); s.glabel("V_LIN", 360.68, 208.28, rot=0, shape="output")
    c = part(s, "C1u", "C610", 345.44, 215.9, side="right"); s.wire(345.44, 208.28, *c.pin(1)); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    tp = part(s, "TP", "TP601", 386.08, 215.9, value="+12V", side="right", rot=180); pin_net(s, tp.pin(1), "+12V", UP, {"+12V": "input"}, 2.54)
    return s, (20, 246, 250, 36, 3)


# która nóżka przełącznika obsługuje kolejne linie grupy (od lewej strony zacisku): numery wejść Y
KOL_G, KOL_D = (6, 4, 2, 1, 0, 3, 5, 7), (7, 5, 3, 0, 1, 2, 4, 6)
YPIN = ("13", "14", "15", "12", "1", "5", "2", "4")


def sheet_lines(page, first):
    n0 = page * 100
    s = B.sheet("Linie %d-%d" % (first, first + 7), page)
    s.section(20, 20, 406, 200, "A", "OSIEM LINII DOZOROWYCH: POMIAR OPORU", [
        "Linia dostaje V_LIN (ok. 11,7 V) przez 2,2 kΩ. Na zacisku: zwarcie 0 %, 1,1 kΩ 33 %, 2,2 kΩ 50 %, przerwa 100 % napięcia V_LIN. Program dzieli wynik przez V_LIN zmierzone tym samym torem (arkusz 10), więc wahania zasilania się znoszą.",
        "2EOL: 1,1 kΩ równolegle do styku alarmu i 1,1 kΩ w szereg z całością, w czujce. EOL: 2,2 kΩ w czujce. NC i NO: bez rezystorów. Progi ok. 17 / 42 / 75 %. Dzielnik 33 / 133: 11,7 V daje 2,9 V. Filtr 25 kΩ x 100 nF, 2,5 ms.",
        "Obce 24 V na linii: przez 2,2 kΩ i 100 kΩ płynie najwyżej kilka mA, transil 30 V nie przewodzi, a przełącznik 74HC4851 nie przenosi zakłócenia na inne linie. Prąd linii 5,3 mA przy zwarciu, 2,7 mA przy 2EOL i EOL w spokoju 2,7-3,5 mA."])
    kol = KOL_D if first == 17 else KOL_G
    for i in range(8):
        n, x = first + i, 30.48 + 46.99 * i
        L, M = "L%d" % n, "LM%d" % n
        s.text("LINIA %d" % n, x - 4.0, 50.0, bold=True)
        r1 = part(s, "R2k2P", "R%d" % (1300 + n), x, 66.04, side="right"); r2 = part(s, "R100k", "R%d" % (1400 + n), x, 104.14, side="left"); r3 = part(s, "R33k", "R%d" % (1500 + n), x, 142.24, side="left")
        pin_net(s, r1.pin(1), "V_LIN", UP, {"V_LIN": "input"}, 2.54); s.wire(*r1.pin(2), *r2.pin(1)); s.wire(*r2.pin(2), *r3.pin(1)); pin_net(s, r3.pin(2), "GND", DOWN, d=2.54)
        d = part(s, "SMF30A", "D%d" % (1300 + n), x + 17.78, 91.44, rot=270, side="right"); c = part(s, "C100n", "C%d" % (1300 + n), x + 17.78, 129.54, side="right")
        s.path((x, 83.82), (x + 17.78, 83.82), d.pin("K")); s.path((x, 121.92), (x + 17.78, 121.92), c.pin(1))
        pin_net(s, d.pin("A"), "GND", DOWN, d=2.54); pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
        s.path((x + 17.78, 83.82), (x + 22.86, 83.82)); s.label(L, x + 22.86, 83.82); s.path((x + 17.78, 121.92), (x + 22.86, 121.92)); s.label(M, x + 22.86, 121.92)
    zasil(s, "GND", 50.8, 170.18)
    t = part(s, "TB9S", "X%d" % (n0 + 1), 71.12, 226.06, value="LINIE %d-%d" % (first, first + 7), side="top")
    # patrząc od przodu od lewej: 0V, potem linie rosnąco; górne listwy mają styk 1 z prawej
    sieci = ["GND"] + ["L%d" % (first + i) for i in range(8)]
    for k, net in enumerate(sieci if first == 17 else sieci[::-1]):
        p = t.pin(k + 1); s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=180)
    s.text("ZACISK (0 V czujek także na listwie w szafie)", 32.0, 208.0)
    u = part(s, "HC4851", "U%d" % (n0 + 1), 190.5, 226.06, side="top")
    mapa = {YPIN[kol[i]]: "LM%d" % (first + i) for i in range(8)}
    mx = "MUX%d" % (page - 6)
    mapa.update({"3": mx, "11": "MUX_A", "10": "MUX_B", "9": "MUX_C", "6": "GND", "16": "+3V3", "8": "GND", "7": "GND"})
    uklad(s, u, mapa, {mx: "output", "MUX_A": "input", "MUX_B": "input", "MUX_C": "input"})
    zasil(s, "+3V3", 116.84, 213.36)
    vpart(s, "C100n", "C%d" % (n0 + 1), 134.62, 219.71, "+3V3", "GND")
    s.lines(236.0, 212.0, ["Linia: wejście przełącznika (ABC)"] + ["%d: Y%d     %d: Y%d" % (first + i, kol[i], first + i + 4, kol[i + 4]) for i in range(4)] + [
        "Po zmianie adresu odczekać 5 µs; próbkowanie min. 6 µs."], step=4.2)
    return s, (20, 246, 250, 36, 3)


def sheet_meas(page):
    s = B.sheet("Pomiary i ekspander", page)
    s.section(20, 20, 220, 236, "A", "POMIARY POMOCNICZE (PRZEŁĄCZNIK U1001)", [
        "M_LIN: ten sam dzielnik co w liniach, odniesienie do przeliczenia oporu.",
        "M_CZ, M_SYG: napięcie za zworkami J601 i J602, dzielnik 10 / 110 (30 V daje 2,7 V).",
        "O_DZW, O_SWI, O_WEW: napięcia na wyjściach syren (arkusz 11)."])
    glob = {"V_LIN": "input", "V_CZ": "input", "V_SYG": "input"}
    for i, (src, m, k1, k2, a, b_, c_) in enumerate((("V_LIN", "M_LIN", "R100k", "R33k", "R1001", "R1002", "C1002"), ("V_CZ", "M_CZ", "R100k", "R10k", "R1003", "R1004", "C1003"), ("V_SYG", "M_SYG", "R100k", "R10k", "R1005", "R1006", "C1004"))):
        x = 38.1 + 58.42 * i
        vpart(s, k1, a, x, 66.04, src, m, glob)
        vpart(s, k2, b_, x, 96.52, m, "GND")
        vpart(s, "C100n", c_, x + 22.86, 96.52, m, "GND")
    u = part(s, "HC4851", "U1001", 111.76, 165.1, side="top")
    g = {"M_24V": "input", "M_5V": "input", "O_DZW": "input", "O_SWI": "input", "O_WEW": "input", "MUX4": "output", "MUX_A": "input", "MUX_B": "input", "MUX_C": "input"}
    uklad(s, u, {"13": "M_24V", "14": "M_LIN", "15": "M_CZ", "12": "M_SYG", "1": "O_DZW", "5": "O_SWI", "2": "O_WEW", "4": "M_5V",
                 "3": "MUX4", "11": "MUX_A", "10": "MUX_B", "9": "MUX_C", "6": "GND", "16": "+3V3", "8": "GND", "7": "GND"}, g)
    vpart(s, "C100n", "C1001", 45.72, 165.1, "+3V3", "GND")
    zasil(s, "+3V3", 172.72, 144.78); zasil(s, "GND", 187.96, 144.78)
    s.lines(26.0, 200.0, ["Y0 M_24V   Y1 M_LIN   Y2 M_CZ   Y3 M_SYG   Y4 O_DZW   Y5 O_SWI   Y6 O_WEW   Y7 M_5V",
                          "Wszystkie cztery przełączniki mają wspólny adres MUX_A, MUX_B, MUX_C: osiem kroków mierzy komplet.",
                          "Cały cykl trwa poniżej 1 ms. Naruszenie uznaje program po ustawionym czasie (np. 0,2 s)."], step=5.0)
    s.section(226, 20, 406, 236, "B", "EKSPANDER U1002 (I2C 0x20)", [
        "P00-P07: przełącznik adresu S301. P10-P13: załączenie wyjść zasilania czujek (1 = włączone).",
        "P14, P15: wybór kanału pomiaru prądu w U1101 i U1102. P16, P17: przekaźniki.",
        "Po starcie wszystkie nóżki są wejściami: czujki dostają zasilanie od razu (RN1001),",
        "przekaźniki są puszczone (R1007, R1008). Zerowanie czujek dymu: wyjście na chwilę na 0."])
    u = part(s, "TCA9555", "U1002", 317.5, 104.14, side="top")
    g = {"I2C_SCL": "input", "I2C_SDA": "bidirectional", "EXP_INT": "output", "CFG": "input", "SEL": "output", "SEH": "output", "P1_ZAL": "output", "P2_ZAL": "output"}
    g.update({"ADDR%d" % i: "input" for i in range(7)}); g.update({"CZ%d_ZAL" % i: "output" for i in range(1, 5)})
    m = {str(4 + i): "ADDR%d" % i for i in range(7)}
    m.update({"11": "CFG", "13": "CZ1_ZAL", "14": "CZ2_ZAL", "15": "CZ3_ZAL", "16": "CZ4_ZAL", "17": "SEL", "18": "SEH", "19": "P1_ZAL", "20": "P2_ZAL",
              "22": "I2C_SCL", "23": "I2C_SDA", "1": "EXP_INT", "21": "GND", "2": "GND", "3": "GND", "24": "+3V3", "12": "GND"})
    uklad(s, u, m, g)
    vpart(s, "C100n", "C1005", 246.38, 160.02, "+3V3", "GND"); vpart(s, "R10k", "R1009", 266.7, 160.02, "+3V3", "EXP_INT", {"EXP_INT": "output"})
    zasil(s, "+3V3", 251.46, 187.96); zasil(s, "GND", 266.7, 187.96)
    rn = part(s, "RP10k", "RN1001", 309.88, 185.42, side="right")
    for k in range(4):
        s.wire(*rn.pin(str(8 - k)), rn.pin(str(8 - k))[0], 175.26); pin_net(s, rn.pin(str(k + 1)), "CZ%d_ZAL" % (k + 1), DOWN, g, 5.08)
    s.wire(rn.pin("8")[0], 175.26, rn.pin("5")[0], 175.26); pwr(s, "+3V3", rn.pin("8")[0], 175.26)
    for i, ref in enumerate(("R1007", "R1008")):
        vpart(s, "R10k", ref, 350.52 + 20.32 * i, 187.96, "P%d_ZAL" % (i + 1), "GND", g)
    s.lines(232.0, 218.0, ["Zapis do ekspandera powtarzać co cykl i czytać z powrotem: zakłócenie nie może wyłączyć czujek na stałe."])
    return s, (20, 246, 250, 36, 5)


def sheet_out(page):
    s = B.sheet("Wyjścia", page)
    G = {"V_CZ": "input", "V_SYG": "input", "SEL": "input", "SEH": "input", "FLT_CZ": "output", "FLT_SYG": "output", "CS_CZ": "output", "CS_SYG": "output", "O_DZW": "output", "O_SWI": "output", "O_WEW": "output",
         "WD_EN": "input", "S_DZW": "input", "S_SWI": "input", "S_WEW": "input", "P1_ZAL": "input", "P2_ZAL": "input", "R1C": "output", "R1N": "output", "R2C": "output", "R2N": "output"}
    G.update({"CZ%d_ZAL" % i: "input" for i in range(1, 5)})

    def tvs(n, x, net):
        """Transil wyjścia; tu sieć lokalna dostaje nazwę globalną i idzie na zacisk (arkusz 12)."""
        d = part(s, "SMF30A", "D%d" % n, x, 134.62, rot=270, side="right"); k = d.pin("K")
        s.wire(*k, k[0], k[1] - 5.08); s.glabel(net, k[0], k[1] - 5.08, rot=UP, shape="output"); s.wire(k[0], k[1] - 2.54, k[0] + 3.81, k[1] - 2.54); s.label(net, k[0] + 3.81, k[1] - 2.54)
        pin_net(s, d.pin("A"), "GND", DOWN, d=2.54)

    s.section(20, 20, 210, 150, "A", "ZASILANIE CZUJEK: 4 WYJŚCIA, KAŻDE Z POMIAREM I WYŁĄCZANIEM", [
        "Ograniczenie prądu R1101: 0,8 V x 2500 / 3,3k = 0,6 A na wyjście. Pomiar: I / 300 x 1 kΩ, dzielnik 1/2: 0,1 A daje 0,16 V, awaria 2,1-3,1 V.",
        "Zwarcie jednego wyjścia nie gasi pozostałych. FLT_CZ = 0: przeciążenie, przegrzanie albo brak obciążenia."])
    u = part(s, "TPS4H160", "U1101", 88.9, 93.98, side="bottom")
    uklad(s, u, {"3": "CZ4_ZAL", "4": "CZ3_ZAL", "5": "CZ2_ZAL", "6": "CZ1_ZAL", "7": "SEH", "8": "SEL", "14": "+3V3", "13": "GND", "9": "FLT_CZ", "10": "IS_CZ", "11": "CL_CZ",
                 "28": "U4", "27": "U4", "26": "U3", "25": "U3", "18": "U2", "17": "U2", "16": "U1", "15": "U1", "2": None, "19": None, "24": None,
                 "20": "V_CZ", "21": "V_CZ", "22": "V_CZ", "23": "V_CZ", "1": "GND", "12": "GND", "29": "GND"}, {k: v for k, v in G.items() if k != "V_CZ"}, d=5.08)
    vpart(s, "R3k3", "R1101", 134.62, 60.96, "CL_CZ", "GND"); vpart(s, "R1k", "R1102", 149.86, 60.96, "IS_CZ", "GND")
    vpart(s, "R10k", "R1103", 165.1, 60.96, "IS_CZ", "CS_CZ", G); vpart(s, "R10k", "R1104", 165.1, 99.06, "CS_CZ", "GND", G); vpart(s, "C10n", "C1103", 180.34, 99.06, "CS_CZ", "GND", G)
    vpart(s, "R10k", "R1105", 180.34, 60.96, "+3V3", "FLT_CZ", G); vpart(s, "C4u7", "C1101", 134.62, 93.98, "V_CZ", "GND"); vpart(s, "C100n", "C1102", 149.86, 93.98, "V_CZ", "GND")
    s.wire(195.58, 60.96, 195.58, 71.12); s.glabel("V_CZ", 195.58, 60.96, rot=90, shape="input"); s.label("V_CZ", 195.58, 71.12, rot=DOWN)
    for i in range(4):
        tvs(1101 + i, 134.62 + 17.78 * i, "U%d" % (i + 1))
    s.section(216, 20, 406, 150, "B", "SYGNALIZATORY: DŹWIĘK, ŚWIATŁO, WEWNĘTRZNY", [
        "Ograniczenie R1106: 2000 / 1,5k = 1,3 A na wyjście; na syrenę przyjmować najwyżej 1 A. Suma z 12 V: do 2,5 A razem z czujkami.",
        "Wyłączone wyjście: R1111-R1113 podają ok. 1 mA. Z opornikiem 2,2 kΩ 0,5 W na końcu kabla jest ok. 18 % V_SYG, przerwa ponad 75 %, zwarcie 0.",
        "FLT_SYG czytać tylko przy włączonym wyjściu: przy wyłączonym klucz sam widzi brak obciążenia. Pomiar: I / 300 x 820 Ω / 2, liniowy do 1,4 A."])
    u = part(s, "TPS4H160", "U1102", 284.48, 93.98, side="bottom")
    uklad(s, u, {"3": "GND", "4": "ZW", "5": "ZS", "6": "ZD", "7": "SEH", "8": "SEL", "14": "+3V3", "13": "GND", "9": "FLT_SYG", "10": "IS_SYG", "11": "CL_SYG",
                 "28": "WOLNE", "27": "WOLNE", "26": "WEW", "25": "WEW", "18": "SWI", "17": "SWI", "16": "DZW", "15": "DZW", "2": None, "19": None, "24": None,
                 "20": "V_SYG", "21": "V_SYG", "22": "V_SYG", "23": "V_SYG", "1": "GND", "12": "GND", "29": "GND"}, {k: v for k, v in G.items() if k != "V_SYG"}, d=5.08)
    vpart(s, "R1k5", "R1106", 330.2, 60.96, "CL_SYG", "GND"); vpart(s, "R820", "R1107", 345.44, 60.96, "IS_SYG", "GND")
    vpart(s, "R10k", "R1108", 360.68, 60.96, "IS_SYG", "CS_SYG", G); vpart(s, "R10k", "R1109", 360.68, 99.06, "CS_SYG", "GND", G); vpart(s, "C10n", "C1106", 375.92, 99.06, "CS_SYG", "GND", G)
    vpart(s, "R10k", "R1110", 375.92, 60.96, "+3V3", "FLT_SYG", G); vpart(s, "C4u7", "C1104", 330.2, 93.98, "V_SYG", "GND"); vpart(s, "C100n", "C1105", 345.44, 93.98, "V_SYG", "GND")
    s.wire(391.16, 60.96, 391.16, 71.12); s.glabel("V_SYG", 391.16, 60.96, rot=90, shape="input"); s.label("V_SYG", 391.16, 71.12, rot=DOWN)
    vpart(s, "R10k", "R1120", 391.16, 93.98, "WOLNE", "GND")
    for i, n in enumerate(("DZW", "SWI", "WEW")):
        tvs(1105 + i, 330.2 + 17.78 * i, n)
    s.section(20, 156, 160, 240, "C", "NADZÓR LINII SYREN", ["O_x = napięcie wyjścia x 10 / 110."])
    for i, n in enumerate(("DZW", "SWI", "WEW")):
        x = 27.94 + 40.64 * i
        vpart(s, "R10k", "R%d" % (1111 + i), x, 182.88, "V_SYG", n)
        vpart(s, "R100k", "R%d" % (1114 + i), x + 12.7, 182.88, n, "O_" + n, G)
        vpart(s, "R10k", "R%d" % (1117 + i), x + 12.7, 217.17, "O_" + n, "GND", G)
        vpart(s, "C100n", "C%d" % (1107 + i), x + 26.67, 217.17, "O_" + n, "GND", G)
    zasil(s, "GND", 152.4, 205.74); zasil(s, "+3V3", 152.4, 182.88)
    s.section(166, 156, 406, 240, "D", "ZEZWOLENIE WATCHDOGA I DWA PRZEKAŹNIKI", [
        "Bramki U1103: syrena gra tylko, gdy program żyje. Przekaźniki: Q1103 odcina obie cewki, gdy WD_EN = 0. Styki 1 A / 30 V DC, bez napięcia własnego."])
    u = part(s, "LVC08", "U1103", 204.47, 205.74, side="bottom")
    uklad(s, u, {"1": "S_DZW", "2": "WD_EN", "4": "S_SWI", "5": "WD_EN", "9": "S_WEW", "10": "WD_EN", "12": "GND", "13": "GND", "3": "ZD", "6": "ZS", "8": "ZW", "11": None, "14": "+3V3", "7": "GND"}, G, d=5.08)
    vpart(s, "C100n", "C1110", 241.3, 187.96, "+3V3", "GND")
    rn = part(s, "RP10k", "RN1101", 246.38, 217.17, side="right")
    for k, n in enumerate(("S_DZW", "S_SWI", "S_WEW", "GND")):
        pin_net(s, rn.pin(str(8 - k)), n, UP, {q: v for q, v in G.items() if q != "GND"}, 2.54) if n != "GND" else (s.path(rn.pin("5"), (rn.pin("5")[0], rn.pin("5")[1] - 1.27), (rn.pin("5")[0] + 3.81, rn.pin("5")[1] - 1.27), (rn.pin("5")[0] + 3.81, 226.06), (rn.pin("4")[0], 226.06)))
        s.wire(*rn.pin(str(k + 1)), rn.pin(str(k + 1))[0], 226.06)
    s.wire(rn.pin("1")[0], 226.06, rn.pin("4")[0], 226.06); pwr(s, "GND", rn.pin("1")[0], 226.06)
    for i in range(2):
        x = 287.02 + 54.61 * i
        k = part(s, "RELAY5", "K%d" % (1101 + i), x, 190.5, side="bottom")
        pin_net(s, k.pin("1"), "+5V", UP, d=2.54); p = k.pin("8"); s.wire(*p, p[0], p[1] + 2.54); s.label("KC%d" % (i + 1), p[0], p[1] + 2.54, rot=DOWN)
        pin_net(s, k.pin("3"), "R%dC" % (i + 1), DOWN, G, 2.54); pin_net(s, k.pin("4"), "R%dN" % (i + 1), UP, G, 2.54)
        for q in ("2", "5", "6", "7"):
            s.nc(*k.pin(q))
        q = part(s, "AO3400", "Q%d" % (1101 + i), x - 2.54, 219.71, side="right")
        uklad(s, q, {"1": "P%d_ZAL" % (i + 1), "3": "KC%d" % (i + 1), "2": "K_MASA"}, G, d=-5.08)
        d = part(s, "1N4148", "D%d" % (1108 + i), x + 19.05, 219.71, rot=270, side="right")
        pin_net(s, d.pin("K"), "+5V", UP, d=2.54); s.wire(*d.pin("A"), d.pin("A")[0], d.pin("A")[1] + 2.54); s.label("KC%d" % (i + 1), d.pin("A")[0], d.pin("A")[1] + 2.54, rot=DOWN)
    q = part(s, "AO3400", "Q1103", 391.16, 203.2, side="bottom")
    uklad(s, q, {"1": "WD_EN", "3": "K_MASA", "2": "GND"}, G, d=2.54)
    return s, (20, 246, 250, 36, 5)


def sheet_bus2(page):
    s = B.sheet("Magistrala alarmowa i zaciski", page)
    s.section(20, 20, 220, 236, "A", "MAGISTRALA ALARMOWA: MANIPULATORY, EKSPANDERY, MODUŁ GSM", [
        "RS-485 bez izolacji, wspólne 0 V. Działa bez CORE. U1201 wytrzymuje trwale 24 V podane na A lub B, transile D1201 i D1202 tłumią udary.",
        "Ucięty przewód lub brak odpowiedzi urządzenia: sabotaż. Protokół własny EPW albo OSDP (manipulatory z RS-485); manipulatory Satel, DSC i podobne nie pasują.",
        "Zasilanie +12 V: F1201 trzyma 0,3 A (0,2 A przy 60 st.), D1206 nie wpuszcza obcych 24 V z zacisku na szynę +12 V (na zacisku ok. 11,6 V). Ekspander i moduł GSM zasilać z 24 V z szafy."])
    u = part(s, "THVD2410", "U1201", 76.2, 88.9, side="top")
    g = {"K_TXD": "input", "K_RXD": "output", "K_DE": "input", "+12V": "input", "V_IN": "output", "R1C": "input", "R1N": "input", "R2C": "input", "R2N": "input"}
    uklad(s, u, {"1": "K_RXD", "2": "K_DE", "3": "K_DE", "4": "K_TXD", "5": "GND", "6": "KA", "7": "KB", "8": "+3V3"}, g, d=10.16)
    vpart(s, "C100n", "C1201", 116.84, 78.74, "+3V3", "GND")
    vpart(s, "R10k", "R1201", 132.08, 78.74, "K_DE", "GND", g); vpart(s, "R10k", "R1202", 147.32, 78.74, "+3V3", "K_TXD", g); vpart(s, "R10k", "R1203", 162.56, 78.74, "+3V3", "K_RXD", g)
    for i, n in enumerate(("KA", "KB")):
        d = part(s, "SMAJ30CA", "D%d" % (1201 + i), 45.72 + 20.32 * i, 144.78, rot=90, side="right")
        for q, nn, r in (("A2", n, UP), ("A1", "GND", DOWN)):
            pin_net(s, d.pin(q), nn, r, d=2.54)
    vpart(s, "PTC005", "F1202", 91.44, 144.78, "KA", "KT"); vpart(s, "R120W", "R1204", 106.68, 167.64, "KR", "KB")
    j = part(s, "HDR2", "J1201", 121.92, 144.78, value="TERMINATOR", side="right")
    for q, n in ((1, "KT"), (2, "KR")):
        p = j.pin(q); s.wire(*p, p[0] - 7.62, p[1]); s.label(n, p[0] - 7.62, p[1], rot=180)
    vpart(s, "MSMF030", "F1201", 152.4, 144.78, "+12V", "K12F", g); vpart(s, "SS110F", "D1206", 172.72, 109.22, "K12F", "K12", rot=90)
    vpart(s, "SMF30A", "D1203", 172.72, 144.78, "K12", "GND", rot=270)
    zasil(s, "GND", 190.5, 139.7); zasil(s, "+3V3", 190.5, 78.74)
    s.lines(26.0, 190.0, ["J1201: terminator 104-120 om, założyć, gdy moduł jest na końcu magistrali (zwykle tak). F1202 i R1204 wytrzymują pomyłkowe 24 V.",
                          "Kabel: skrętka, do 300 m przy 19200 bit/s; spadek napięcia zasilania policzyć dla manipulatora.",
                          "Przewody magistrali prowadzić razem z liniami alarmowymi, nie z 230 V."], step=5.0)
    s.section(226, 20, 406, 236, "B", "ZACISKI DOLNE: ŚRODEK I PRAWA STRONA", [
        "X1101: zasilanie czujek +1 do +4, 0 V, dźwięk, światło, sygnalizator wewnętrzny, 0 V.",
        "X1201: zasilanie 24 V, 0 V, +12 V / A / B magistrali alarmowej, przekaźnik 1 i 2 (styki zwierne)."])
    for i, (x, tyt, sieci) in enumerate((("X1101", "CZUJKI I SYRENY", ("U1", "U2", "U3", "U4", "GND", "DZW", "SWI", "WEW", "GND")),
                                         ("X1201", "ZASILANIE, MAGISTRALA, PRZEKAŹNIKI", ("V_IN", "GND", "K12", "KA", "KB", "R1C", "R1N", "R2C", "R2N")))):
        t = part(s, "TB9S", x, 281.94 + 81.28 * i, 88.9, value=tyt, side="top")
        for k, net in enumerate(sieci):
            p = t.pin(k + 1)
            gl = net in g or (i == 0 and net != "GND")
            s.wire(*p, p[0] - (15.24 if gl else 7.62), p[1])
            s.glabel(net, p[0] - 15.24, p[1], rot=180, shape=g.get(net, "input")) if gl else s.label(net, p[0] - 7.62, p[1], rot=180)
    zasil(s, "GND", 236.22, 114.3)
    for i in range(2):
        d = part(s, "SMAJ30CA", "D%d" % (1204 + i), 317.5 + 30.48 * i, 149.86, rot=90, side="right")
        pin_net(s, d.pin("A2"), "R%dC" % (i + 1), UP, g, 2.54); pin_net(s, d.pin("A1"), "R%dN" % (i + 1), DOWN, g, 2.54)
    s.lines(232.0, 186.0, ["D1204, D1205 chronią styki przekaźników. Do styków tylko obwody SELV do 30 V, nigdy 230 V.",
                           "0 V na X1201-2 jest wspólne dla zasilania i magistrali alarmowej (dwie żyły w tulejce podwójnej).",
                           "Zera czujek zbiera listwa w szafie; do modułu wraca jedna żyła 1,5 mm2 na X1101-5."], step=5.0)
    return s, (20, 246, 250, 36, 3)


def root_sheet(uuids_out):
    s = Sheet("SEC01 - centrala alarmowa ADA Secure", B.proj, rev=B.rev, date="2026-12-28", comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("EPW ADA SECURE", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - płytka SEC01 rewizja %s: 24 linie alarmowe, syreny, manipulator, w obudowie Gainta D9MG; diody na płytce FRONT04" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "Alarmem rządzi ten moduł, także bez CORE: linie, strefy, czasy, kody, stan uzbrojenia, syrena.",
        "Awaria ani restart nigdy nie rozbrajają. Sama utrata CORE nie włącza syreny (można to zmienić w Studio).",
        "24 linie, każda NC / NO / EOL / 2EOL; funkcje linii, wyjść, przekaźników i diod ustala EPW Studio.",
        "Bez akumulatora: podtrzymanie daje UPS 24 V w szafie. Bez 230 V na płytce.",
        "CORE: izolowany RS-485, Modbus RTU, adres 1-127 z przełącznika S301.",
        "Magistrala alarmowa: manipulatory, ekspandery linii, moduł GSM.",
        "To nie jest certyfikowana centrala alarmowa (EN 50131)."])
    s.section(20, 114, 200, 284, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 124.46 + i * 14.605, 160.02, 7.62, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 56, 262, 70, "24 LINIE", "arkusze 7-9")
    block(284, 56, 336, 70, "3 x 74HC4851", "arkusze 7-9")
    block(354, 56, 402, 70, "STM32G431", "arkusz 3")
    block(212, 88, 262, 102, "24 V z UPS", "arkusze 2, 6: 12 / 5 / 3,3 V")
    block(284, 88, 336, 102, "CZUJKI, SYRENY", "ark. 11: 2 x TPS4H160B")
    block(212, 124, 262, 138, "MAG. ALARMOWA", "arkusz 12")
    block(284, 124, 336, 138, "FRONT04", "ark. 4: taśma J401")
    block(354, 124, 402, 138, "RS-485 IZOL. DO CORE", "arkusz 5: X501")
    s.arrow(262, 63, 284, 63); s.arrow(336, 63, 354, 63); s.arrow(262, 95, 284, 95)
    s.arrow(378, 70, 378, 124)
    s.gline(366, 70, 366, 113, width=0.35, obstacle=False); s.gline(366, 113, 237, 113, width=0.35, obstacle=False)
    s.arrow(310, 113, 310, 124); s.arrow(237, 113, 237, 124); s.arrow(310, 113, 310, 102)
    s.section(206, 156, 406, 246, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Zmierzyć D9MG: słupki, żebra, ścianki przy zaciskach. Wydruk 1:1 włożyć do obudowy.",
        "2. PS501: nóżki 1, 2, 5, 7 porównać z kupioną sztuką. Dioda RGB 61-238: ścięty róg.",
        "3. SMF30A i SS110 w SOD-123FL: pola porównać z kartą kupionego typu.",
        "4. Piny STM32 wczytać do CubeMX, uruchomić ERC w programie KiCad.",
        "5. Prototyp: stabilność 12 V przy skoku obciążenia, grzanie D602, U601 i U1102 przy 2,5 A,",
        "    progi linii z prawdziwą czujką i 100 m kabla, nadzór linii syreny z kupioną syreną.",
        "6. Prototyp: zanik i powrót 24 V przy uzbrojonym systemie, restart w czasie alarmu."])
    return s


def build():
    return B.build(root_sheet, [sheet_power, sheet_mcu, sheet_wd, sheet_comm, sheet_12v, lambda p: sheet_lines(p, 1), lambda p: sheet_lines(p, 9), lambda p: sheet_lines(p, 17), sheet_meas, sheet_out, sheet_bus2])


if __name__ == "__main__":
    build()
