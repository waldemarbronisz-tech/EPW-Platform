"""Generator schematu KARIS01 rev. B - moduł 8 wejść analogowych 0-10 V / 4-20 mA (EPW KARIS-8 od Karoliny) do obudowy Gainta D6MG."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, rs485, sheet_symbol, vcap, vpart
from ksch import snap
from parts import FRONT

B = Board("KARIS01", "B", "EPW KARIS-8: moduł 8 wejść analogowych", [
    ("01_zasilanie", "Zasilanie", 2), ("02_sterownik", "Sterownik", 3), ("03_watchdog_front", "Watchdog i front", 4),
    ("04_komunikacja", "Komunikacja RS-485", 5), ("05_zaciski", "Zaciski i zasilanie czujników", 6), ("06_kanaly_1_4", "Kanały AI1-AI4", 7),
    ("07_kanaly_5_8", "Kanały AI5-AI8", 8), ("08_przetworniki", "Przetworniki i wybór trybu", 9)])

# PC13-PC15 nie mogą zasilać diod (karta ST). PB8 to BOOT0: przy starcie ściąga go R304, potem jest zwykłym wyjściem LED_TX.
PINMAP = {
    "LED_RUN": ("PA0", "output", "GPIO"), "LED_TX": ("PB8", "output", "GPIO"), "M_5V_ADC": ("PA1", "input", "ADC1_IN2"), "M_24V_ADC": ("PB0", "input", "ADC1_IN15"), "LED_ERR": ("PA2", "output", "GPIO"), "LED_RX": ("PA3", "output", "GPIO"),
    "M_24VS_ADC": ("PA4", "input", "ADC2_IN17"), "F_SCK": ("PA5", "output", "SPI1_SCK"), "F_SDI": ("PA7", "output", "SPI1_MOSI"),
    "ADDR0": ("PA8", "input", "GPIO"), "U_TXD": ("PA9", "output", "USART1_TX"),
    "U_RXD": ("PA10", "input", "USART1_RX"), "ADDR1": ("PA11", "input", "GPIO"), "U_DE": ("PA12", "output", "USART1_DE"),
    "I2C_SCL": ("PA15", "bidirectional", "I2C1_SCL"), "ADC_RDY1": ("PB1", "input", "EXTI1"), "ADC_RDY2": ("PB2", "input", "EXTI2"),
    "ADDR2": ("PB3", "input", "GPIO"), "ADDR3": ("PB5", "input", "GPIO"),
    "I2C_SDA": ("PB7", "bidirectional", "I2C1_SDA"), "ADDR4": ("PB9", "input", "GPIO"), "ADDR5": ("PB4", "input", "GPIO"), "ADDR6": ("PB6", "input", "GPIO"),
    "WD_OK": ("PC13", "input", "GPIO"), "CFG": ("PC14", "input", "GPIO"), "WD_KICK": ("PB10", "output", "GPIO"),
    "MODE_OE_N": ("PB11", "output", "GPIO"), "MODE_LATCH": ("PB12", "output", "GPIO"), "MODE_CLK": ("PB13", "output", "SPI2_SCK"), "MODE_SDI": ("PB15", "output", "SPI2_MOSI")}
FREE = ("PA6", "PB14", "PC15")


def sheet_power(page):
    s = B.sheet("Zasilanie", page)
    s.section(20, 20, 250, 130, "A", "ZACISK ZASILANIA, ZABEZPIECZENIA", [
        "Zasilanie: 24 V DC (18-30 V) z zacisków X601-8 i X601-9 (arkusz 6). Czujniki mają osobny tor za D206, żeby nie obciążały F201.",
        "W szafie: bezpiecznik zwłoczny 1 A przed modułem (chroni też diodę D206, 1 A).",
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
        "Prąd czujników nie płynie przez F201."], step=3.9)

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
        "U203 zasila mikrokontroler, przetworniki pomiarowe i front.",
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
        "+3V3: STM32 ok. 45 mA, przetworniki i RS-485 ok. 8 mA, front: diody stanu ok. 8 mA,",
        "trzy TLC59711 ok. 24 mA. Razem ok. 85 mA. Straty U203: 1,7 V x 85 mA = 0,15 W.",
        "Magistrala: do 95 mA przy nadawaniu + 18,5 mA obciążenia wstępnego,",
        "z +5V przez PS501 (ok. 80 %): do 142 mA.",
        "Diody RGB: 36 x 5 mA = 179 mA (wszystko białe, pełna jasność; zwykle poniżej 60 mA).",
        "+5V razem najwyżej ok. 0,41 A = 2,1 W; U202 daje do 0,6 A.",
        "+24V: 2,1 W / 0,85 / 24 V = ok. 101 mA; przy 18 V 135 mA. F201 trzyma 0,3 A (ok. 0,2 A przy 60 st.).",
        "Czujniki: 8 x do 0,1 A z osobnego toru +24VS."])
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
        "SPI2 (tryb wejść): PB13 SCK, PB15 MOSI, PB12 zatrzask, PB11 zezwolenie. SPI1 (front): PA5 SCK, PA7 MOSI. USART1: PA9 TX, PA10 RX, PA12 DE. I2C1: PA15 SCL, PB7 SDA.",
        "PB1 i PB2: przetwornik zgłasza gotowy wynik (otwarty dren). PA6, PB14 i PC15 wolne."])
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
        "Diody RGB: SPI1 z DMA (bajty bez przerw), najwyżej 10 MHz, co 20 ms.",
        "Ramka ma 672 bity = 3 x 224: pierwsza porcja trafia do ostatniego układu, U203 na froncie",
        "(ogólne RGB1-4), druga do U202 (kanały 5-8), trzecia do U201 (kanały 1-4).",
        "Kolor diody kanału: zielony = w zakresie, żółty = blisko granicy, czerwony = poza zakresem",
        "lub przerwa pętli, niebieski = kanał wyłączony. To propozycja, kolory ustala program.",
        "Rezystory szeregowe w liniach frontu są na arkuszu 4."])
    return s, (256, 184, 150, 60, 2)


def sheet_wd(page):
    s = B.sheet("Watchdog i front", page)
    s.section(20, 20, 200, 150, "A", "TAŚMA DO PŁYTKI FRONTOWEJ (FFC 20 ŻYŁ, 1 mm)", [
        "Złącze frontu jest od spodu, więc styk n łączy się ze stykiem 21 - n na FRONT03.",
        "Zasilanie i masa są na obu końcach: przy taśmie złego typu szyny się nie zwierają.",
        "F401 i F402 chronią +3,3 V i +5 V przy zwarciu taśmy, rezystory w liniach ograniczają prąd zwarcia."])
    j = part(s, "FFC20", "J401", 121.92, 86.36, value="FRONT03 J201", side="top")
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

    s.section(206, 110, 406, 196, "B", "WATCHDOG SPRZĘTOWY: DIODY I BOCZNIKI", [
        "WD_KICK = 1 kHz z pętli głównej (nie z timera sprzętowego). Pompa C405, D405, D406 obniża bazę Q401",
        "o ok. 2,2 V poniżej 3,3 V: Q401 przewodzi i WD_EN = 1. Brak zmian na WD_KICK (program stoi w dowolnym",
        "stanie): po ok. 60-130 ms C406 się rozładowuje, WD_EN = 0, diody gasną, boczniki 4-20 mA się odłączają."])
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
        "5. Zawieszony program nie szkodzi wejściom: prąd ogranicza układ przy każdym kanale (arkusze 7 i 8).",
        "",
        "Taśma: FF_OK = 1, gdy program pracuje. Przy 0 front gasi wszystkie diody RGB, RUN, TX i RX, a ERR zapala się sam:",
        "nie widać wtedy nieaktualnych stanów. R406 = 100 kΩ: zwarcie sąsiednich żył nie podtrzyma WD_EN (najwyżej ok. 0,3 V)."])
    s.section(206, 20, 406, 104, "D", "CO ROBI WATCHDOG W TYM MODULE", [
        "KARIS-8 tylko mierzy i nie ma wyjść, więc watchdog nie odcina żadnego obwodu procesowego.",
        "Pilnuje dwóch rzeczy: diody nie pokazują stanu z zawieszonego programu, a CORE widzi",
        "utratę odpowiedzi na magistrali i oznacza pomiary jako nieaktualne."])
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
        "Adresy: 0x48 kanały 1-4, 0x49 kanały 5-8."])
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
        "X501 od lewej: A, B, 0V, A, B, 0V (przelot do sąsiada), EKRAN, dwa styki wolne.",
        "J501 - terminator 120 om: tylko na dwóch końcach magistrali.",
        "Pomyłkowe 24 V na A, B lub 0V niczego nie niszczy: U503 znosi trwale +-70 V, D501 pracuje do 32 V. U503 rozpoznaje ciszę i przerwę bez rezystorów polaryzacji.",
        "D501 tłumi udary (ogranicza do 66 V). F501 i R505: terminator 104-120 Ω, przy 24 V między A i B F501 odcina prąd.",
        "Bariera: ISO7731F 5 kV rms, PS501 3 kV DC. W tym module izolacja jest funkcjonalna (wszystkie obwody SELV).",
        "Ekran obu kabli na jednym zacisku EKRAN; uziemiony w jednym punkcie (przy CORE). R508, C507 odprowadzają zakłócenia."])
    return s, (20, 246, 250, 36, 3)


def sheet_terminals(page):
    s = B.sheet("Zaciski i zasilanie czujników", page)
    s.section(20, 20, 250, 236, "A", "ZACISKI: KAŻDY KANAŁ MA +24 V, SYGNAŁ I 0 V", [
        "Patrząc od przodu. Góra od lewej: AI1-AI6, dół od lewej: AI7, AI8, wolny, +24 V i 0 V zasilania. Prawa dolna listwa to RS-485 (arkusz 5).",
        "Czujnik 2-przewodowy 4-20 mA: +24 V i AI. Czujnik 3-przewodowy: +24 V, AI, 0 V. Nadajnik z własnym zasilaniem: AI i 0 V.",
        "Każde +24 V czujnika ma własny bezpiecznik F601-F608: zwarcie jednego przewodu nie gasi pozostałych czujników."])
    # styki na schemacie od góry; na płytce górne listwy mają styk 1 z prawej
    rows = {"X701": [None] * 9, "X801": [None] * 9, "X601": [None] * 9}
    for ch in range(1, 9):
        trio = ("S%d_24V" % ch, "AI%d" % ch, "GND")
        x, k, top = ("X701", 3 * (ch - 1), 1) if ch < 4 else ("X801", 3 * (ch - 4), 1) if ch < 7 else ("X601", 3 * (ch - 7), 0)
        for i, net in enumerate(trio):
            rows[x][8 - k - i if top else k + i] = net
    rows["X601"][7], rows["X601"][8] = "V_IN", "GND"
    for i, (x, tyt) in enumerate((("X701", "AI1-AI3"), ("X801", "AI4-AI6"), ("X601", "AI7, AI8, ZASILANIE"))):
        t = part(s, "TB9S", x, 71.12 + 71.12 * i, 81.28, value=tyt, side="top")
        for k, net in enumerate(rows[x]):
            p = t.pin(k + 1)
            if net is None:
                s.nc(*p)
            elif net == "GND":
                s.wire(*p, p[0] - 7.62, p[1])
                s.label("GND", p[0] - 7.62, p[1], rot=180)
            elif net[:2] == "S%s" % net[1]:
                s.wire(*p, p[0] - 7.62, p[1])
                s.label(net, p[0] - 7.62, p[1], rot=180)
            else:
                s.wire(*p, p[0] - 20.32, p[1])
                s.glabel(net, p[0] - 20.32, p[1], rot=180, shape="output")
    s.wire(30.48, 101.6, 30.48, 109.22)
    s.label("GND", 30.48, 101.6, rot=UP)
    pwr(s, "GND", 30.48, 109.22)
    # rozdział +24VS na czujniki
    for ch in range(1, 9):
        x = 33.02 + 26.67 * (ch - 1)
        vpart(s, "MSMF014", "F%d" % (600 + ch), snap(x), 152.4, "+24VS", "S%d_24V" % ch)
    s.lines(26.0, 176.0, [
        "F601-F608 (MF-MSMF014): trzymają 0,14 A przy 23 st., ok. 0,1 A przy 60 st.; rozłączają przy 0,34 A. Na czujnik przyjmować najwyżej 0,1 A.",
        "Po usunięciu zwarcia bezpiecznik sam wraca. Program widzi zwarcie jako brak prądu w kanale (poniżej 3,6 mA).",
        "Moduł nie izoluje kanałów między sobą: wszystkie mają wspólne 0 V zasilania. Izolowany jest tylko RS-485.",
        "Ekrany kabli czujników łączyć z szyną PE szafy przy wejściu kabla, nie z zaciskiem modułu.",
        "Długie linie na zewnątrz budynku: dodatkowy ochronnik przepięciowy w szafie."], step=5.0)
    s.section(256, 20, 406, 150, "B", "TOR ZASILANIA CZUJNIKÓW", [
        "D206 blokuje odwrotną polaryzację (100 V, 1 A), D207 tłumi udary z zacisku zasilania,",
        "D208 udary wracające kablami czujników. Prąd: 8 x 0,1 A = 0,8 A, strata D206 ok. 0,5 W.",
        "Dzielnik R210, R211 daje programowi napięcie zasilania czujników."])
    y = 76.2
    s.glabel("V_IN", 269.24, y, rot=180, shape="input")
    d6 = part(s, "SS34", "D206", 302.26, y, rot=180, side="top")
    s.wire(269.24, y, *d6.pin("A"))
    d7 = part(s, "SMAJ30CA", "D207", 284.48, y + 7.62, rot=90, side="right")
    s.wire(284.48, y, *d7.pin("A2"))
    pin_net(s, d7.pin("A1"), "GND", DOWN, d=2.54)
    s.wire(*d6.pin("K"), 391.16, y)
    s.label("+24VS", 391.16, y)
    d8 = part(s, "SMAJ30A", "D208", 317.5, y + 7.62, rot=270, side="right")
    s.wire(317.5, y, *d8.pin("K"))
    pin_net(s, d8.pin("A"), "GND", DOWN, d=2.54)
    c = part(s, "C2u2", "C212", 335.28, y + 7.62, side="right")
    s.wire(335.28, y, *c.pin(1))
    pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    r1 = part(s, "R150k", "R210", 358.14, y + 7.62, side="right")
    s.wire(358.14, y, *r1.pin(1))
    r2 = part(s, "R10k", "R211", 358.14, y + 25.4, side="right")
    s.wire(*r1.pin(2), *r2.pin(1))
    pin_net(s, r2.pin(2), "GND", DOWN, d=2.54)
    ym = snap((r1.pin(2)[1] + r2.pin(1)[1]) / 2)
    s.wire(358.14, ym, 381.0, ym)
    s.glabel("M_24VS_ADC", 381.0, ym, rot=0, shape="output")
    c = part(s, "C100n", "C213", 375.92, ym + 7.62, side="right")
    s.wire(375.92, ym, *c.pin(1))
    pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    return s, (256, 156, 150, 80, 2)


def channel(s, ch, x0):
    """Jeden kanał: zabezpieczenie, dzielnik do przetwornika i załączany bocznik z ograniczeniem prądu."""
    n = 1000 + 100 * ch
    R = lambda k: "R%d" % (n + k)
    N, Q, SR, AI = "N%d" % ch, "BR%d" % ch, "SR%d" % ch, "AI%d" % ch
    y = 66.04
    s.text("KANAŁ %d" % ch, x0, 47.0, size=2.0, bold=True)
    s.glabel(AI, x0 + 2.54, y, rot=180, shape="input") if False else s.glabel(AI, x0 + 7.62, y - 7.62, rot=90, shape="input")
    f = part(s, "MSMF014", "F%d" % (n + 1), x0 + 17.78, y, rot=90, side="top")
    fa, fb = sorted([f.pin(1), f.pin(2)])
    s.path((x0 + 7.62, y - 7.62), (x0 + 7.62, y), fa)
    xs, xd = x0 + 43.18, x0 + 68.58
    s.wire(*fb, xd, y)
    s.label(N, x0 + 53.34, y)
    d = part(s, "SMAJ30A", "D%d" % (n + 1), x0 + 27.94, y + 7.62, rot=270, side="left")
    s.wire(x0 + 27.94, y, *d.pin("K"))
    pin_net(s, d.pin("A"), "GND", DOWN, d=2.54)
    # bocznik
    r1 = part(s, "R100A", R(1), xs, y + 10.16, side="right")
    s.wire(xs, y, *r1.pin(1))
    r2 = part(s, "R100A", R(2), xs, y + 25.4, side="right")
    s.wire(*r1.pin(2), *r2.pin(1))
    q = part(s, "DMN6068", "Q%d" % (n + 1), xs - 2.54, y + 48.26, side="right")
    s.wire(*r2.pin(2), *q.pin("D"))
    r3 = part(s, "R15A", R(3), xs, y + 76.2, side="right")
    s.wire(*q.pin("S"), *r3.pin(1))
    pin_net(s, r3.pin(2), "GND", DOWN, d=2.54)
    s.wire(*q.pin("G"), x0 + 20.32, q.pin("G")[1])
    s.glabel(Q, x0 + 20.32, q.pin("G")[1], rot=180, shape="input")
    # ograniczenie prądu
    ys = snap(y + 63.5)
    t = part(s, "BC847B", "Q%d" % (n + 2), x0 + 12.7, ys + 7.62, side="right") if False else part(s, "BC847B", "Q%d" % (n + 2), x0 + 15.24, y + 91.44, side="right")
    pin_net(s, t.pin("C"), Q, UP, {Q: "input"}, 5.08)
    pin_net(s, t.pin("E"), "GND", DOWN, d=2.54)
    r4 = part(s, "R1k", R(4), x0 + 30.48, y + 91.44, side="right")
    s.wire(*r4.pin(1), x0 + 30.48, ys)
    s.wire(x0 + 30.48, ys, xs, ys)
    s.label(SR, x0 + 33.02, ys)
    pin_net(s, r4.pin(2), "BB%d" % ch, DOWN, d=2.54)
    pin_net(s, t.pin("B"), "BB%d" % ch, LEFT, d=2.54)
    # dzielnik i filtr
    r5 = part(s, "R100kA", R(5), xd, y + 10.16, side="right")
    s.wire(xd, y, *r5.pin(1))
    r6 = part(s, "R40k2A", R(6), xd, y + 33.02, side="right")
    s.wire(*r5.pin(2), *r6.pin(1))
    pin_net(s, r6.pin(2), "GND", DOWN, d=2.54)
    ym = snap(y + 20.32)
    s.wire(xd, ym, xd + 17.78, ym)
    s.path((xd + 17.78, ym), (xd + 17.78, ym - 7.62))
    s.glabel("AM%d" % ch, xd + 17.78, ym - 7.62, rot=90, shape="output")
    c = part(s, "C470n", "C%d" % (n + 1), xd + 12.7, y + 40.64, side="right")
    s.wire(xd + 12.7, ym, *c.pin(1))
    pin_net(s, c.pin(2), "GND", DOWN, d=2.54)
    s.text("sterowanie bramki: arkusz 9", x0 + 1.0, y + 45.0)


def sheet_channels(page, first):
    s = B.sheet("Kanały AI%d-AI%d" % (first, first + 3), page)
    s.section(20, 20, 406, 186, "A", "TOR WEJŚCIOWY: PROGRAM WYBIERA 0-10 V ALBO 4-20 mA, BEZ ZWOREK", [
        "0-10 V: tranzystor zatkany, wejście widzi 28 kΩ. 4-20 mA: tranzystor załącza bocznik 100 + 100 + 15 = 215 Ω (z oporem tranzystora ok. 215,1 Ω, po równoległym dzielniku 213,5 Ω).",
        "Przetwornik mierzy napięcie za bezpiecznikiem, więc jego opór nie psuje dokładności. Dzielnik 8,06 / 28,06 = 0,2872: 10 V daje 2,87 V, 20 mA daje 1,23 V. Małe opory, żeby wejście przetwornika nie zmieniało wyniku (ok. 0,1-0,2 %). Filtr: 5,74 kΩ x 470 nF, 59 Hz.",
        "Dopóki program nie wybierze trybu, wszystkie wejścia są w trybie 0-10 V (pętla prądowa otwarta)."])
    for i in range(4):
        channel(s, first + i, 24.13 + 95.25 * i)
    s.section(20, 192, 250, 240, "B", "CO, GDY KTOŚ POMYLI PRZEWODY (OBLICZENIA)", [
        "24 V wprost na AI w trybie 4-20 mA: gdy na 15 Ω jest ok. 0,63 V, drugi tranzystor przymyka pierwszy. Prąd staje na ok. 42 mA, bez udziału programu.",
        "Przy 24 V: tranzystor (24 - 8,4 - 0,6) x 42 mA = 0,63 W (SOT-223 na miedzi), oporniki 100 Ω po 0,18 W (0,25 W). Przy 30 V: 0,88 W. Program widzi ponad 24 mA i rozłącza bocznik.",
        "24 V na AI w trybie 0-10 V: przez 20 kΩ płynie najwyżej ok. 1,1 mA w diodę ochronną przetwornika (dopuszczalne 10 mA).",
        "Minus 24 V na AI: transil przewodzi w przód, bezpiecznik kanału rozłącza. Udar: transil zatrzymuje go na ok. 48 V, tranzystor wytrzymuje 60 V."])
    s.section(256, 192, 406, 240, "C", "DOKŁADNOŚĆ (OBLICZENIE, BEZ KALIBRACJI)", [
        "Rezystory 0,1 %, przetwornik 0,15 %. Wejście ADC (6 MΩ do masy, 5-15 MΩ różnicowo)",
        "obciąża dzielnik 5,74 kΩ: stałe zaniżenie 0,1-0,2 %. Bez kalibracji ok. 1 %.",
        "Kalibracja każdego kanału w obu trybach jest OBOWIĄZKOWA, potem ok. 0,1 %.",
        "Krok: 0,44 mV albo 1 µA. Do potwierdzenia pomiarem."])
    return s, (20, 246, 250, 36, 3)


def sheet_adc(page):
    s = B.sheet("Przetworniki i wybór trybu", page)
    s.section(20, 20, 210, 150, "A", "PRZETWORNIKI 16-BITOWE ADS1115", [
        "Każdy mierzy cztery kanały po kolei. Zakres ±4,096 V dla 0-10 V, ±2,048 V dla 4-20 mA (ustawiany przed każdym pomiarem).",
        "Własne źródło odniesienia: wynik nie zależy od 3,3 V. ALERT/RDY zgłasza gotowy wynik (przerwanie)."])
    for i, (ref, adr) in enumerate((("U901", "GND"), ("U902", "+3V3"))):
        u = part(s, "ADS1115", ref, 68.58 + 91.44 * i, 88.9, side="top")
        for k in range(4):
            pin_net(s, u.pin("AIN%d" % k), "AM%d" % (4 * i + k + 1), LEFT, {"AM%d" % (4 * i + k + 1): "input"}, 7.62)
        a = u.pin("ADDR")
        s.wire(*a, a[0] + 2.54, a[1])
        s.label(adr, a[0] + 2.54, a[1])
        for nm, net, sh in (("SDA", "I2C_SDA", "bidirectional"), ("SCL", "I2C_SCL", "bidirectional"), ("ALERT/RDY", "ADC_RDY%d" % (i + 1), "output")):
            pin_net(s, u.pin(nm), net, RIGHT, {net: sh}, 15.24)
        pin_net(s, u.pin("VDD"), "+3V3", UP, d=5.08)
        pin_net(s, u.pin("GND"), "GND", DOWN, d=5.08)
        vpart(s, "C100n", "C%d" % (901 + i), 40.64 + 91.44 * i, 121.92, "+3V3", "GND")
        vpart(s, "R10k", "R%d" % (901 + i), 60.96 + 91.44 * i, 121.92, "+3V3", "ADC_RDY%d" % (i + 1), {"ADC_RDY%d" % (i + 1): "input"})
    s.lines(26.0, 146.0, ["Adresy I2C: U901 0x48 (ADDR na masie), U902 0x49 (ADDR na 3,3 V). Podciągnięcia I2C są na arkuszu 5."])
    for i, net in enumerate(("GND", "+3V3")):
        x = 91.44 + 12.7 * i
        g = net == "GND"
        s.wire(x, 129.54, x, 124.46) if g else s.wire(x, 121.92, x, 127.0)
        s.label(net, x, 124.46 if g else 127.0, rot=UP if g else DOWN)
        pwr(s, net, x, 129.54 if g else 121.92)
    s.section(216, 20, 406, 150, "B", "WYBÓR TRYBU: REJESTR 74HCT595 ZASILANY 5 V", [
        "Bit = 1: kanał w trybie 4-20 mA. Bramka dostaje 5 V, więc tranzystor ma pewne 0,1 Ω.",
        "Wyjścia działają tylko, gdy program żyje (WD_EN = 1) i MODE_OE_N = 0. Po zawieszeniu albo bez 3,3 V Q901 je odłącza,",
        "a drabinki RN903 i RN904 trzymają bramki na zerze. RN901 i RN902 pozwalają ogranicznikowi ściągnąć bramkę."])
    u = part(s, "HCT595", "U903", 256.54, 88.9, side="bottom")
    for pn, net in (("14", "MODE_SDI"), ("11", "MODE_CLK"), ("12", "MODE_LATCH")):
        pin_net(s, u.pin(pn), net, LEFT, {net: "input"}, 7.62)
    pin_net(s, u.pin("13"), "OE5", LEFT, d=2.54)
    s.wire(*u.pin("10"), u.pin("10")[0] - 2.54, u.pin("10")[1])
    s.label("+5V", u.pin("10")[0] - 2.54, u.pin("10")[1], rot=180)
    s.nc(*u.pin("9"))
    for k, pn in enumerate(("15", "1", "2", "3", "4", "5", "6", "7")):
        pin_net(s, u.pin(pn), "MD%d" % (k + 1), RIGHT, d=2.54)
    pin_net(s, u.pin("16"), "+5V", UP, d=2.54)
    pin_net(s, u.pin("8"), "GND", DOWN, d=2.54)
    vpart(s, "C100n", "C903", 231.14, 132.08, "+5V", "GND")
    vpart(s, "R10k", "R903", 246.38, 132.08, "+5V", "OE5")
    q9 = part(s, "QBSS", "Q901", 281.94, 132.08, side="right")
    pin_net(s, q9.pin("D"), "OE5", UP, d=2.54)
    pin_net(s, q9.pin("S"), "MODE_OE_N", DOWN, {"MODE_OE_N": "input"}, 2.54)
    pin_net(s, q9.pin("G"), "WD_EN", LEFT, {"WD_EN": "input"}, 5.08)
    s.wire(218.44 + 2.54, 121.92, 220.98, 127.0)
    pwr(s, "+5V", 220.98, 121.92)
    s.label("+5V", 220.98, 127.0, rot=DOWN)
    for j in range(2):
        for (ref, x, top, bot) in (("RN%d" % (901 + j), 299.72 + 53.34 * j, "MD", "GT"), ("RN%d" % (903 + j), 325.12 + 53.34 * j, "MD", "GND")):
            rn = part(s, "RP10k", ref, x, 91.44, side="right")
            for k in range(4):
                ch = 4 * j + k + 1
                pin_net(s, rn.pin(str(8 - k)), "MD%d" % ch, UP, d=2.54)
                if bot == "GT":
                    pin_net(s, rn.pin(str(k + 1)), "BR%d" % ch, DOWN, {"BR%d" % ch: "output"}, 5.08)
            if bot == "GND":
                yb = rn.pin("1")[1] + 2.54
                for k in range(4):
                    p = rn.pin(str(k + 1))
                    s.wire(*p, p[0], yb)
                s.wire(rn.pin("1")[0], yb, rn.pin("4")[0], yb)
                pwr(s, "GND", rn.pin("1")[0], yb)
    s.section(20, 156, 406, 236, "C", "PRZELICZENIA DLA PROGRAMU", [
        "u = kod x zakres / 32768 (zakres 4,096 V albo 2,048 V). Napięcie wejścia: U = u / 0,2872. Prąd pętli: I = U / 213,5 Ω. Stałe zastępuje kalibracja kanału.",
        "Szybkość: 128 próbek/s na układ, czyli ok. 30 pomiarów na sekundę na kanał. Tłumienie 50 Hz: średnia z pełnych okresów sieci.",
        "4-20 mA wg NAMUR NE 43: poniżej 3,6 mA przerwa lub zwarcie zasilania czujnika, powyżej 21 mA awaria czujnika. Tor mierzy do ok. 33 mA, ogranicza przy ok. 42 mA. Watchdog odłącza boczniki po ok. 0,13 s.",
        "0-10 V: przerwy przewodu nie da się odróżnić od 0 V (wejście 28 kΩ ściąga do zera). Tam, gdzie to ważne, wybrać czujnik 4-20 mA.",
        "Powyżej 24 mA przez 100 ms: odłączyć bocznik, zgłosić błąd, ponowić po 5 s. Zmieniając tryb, odrzucić wyniki z pierwszych 20 ms.",
        "Rejestry Modbus i tagi: propozycja w README."])
    return s, (20, 246, 250, 36, 3)


def root_sheet(uuids_out):
    s = Sheet("KARIS01 - moduł wejść analogowych", B.proj, rev=B.rev, date="2026-12-28", comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("EPW KARIS-8 OD KAROLINY", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - płytka KARIS01 rewizja %s: 8 wejść 0-10 V / 4-20 mA w obudowie Gainta D6MG; diody na płytce FRONT03" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "8 wejść analogowych, każde programowo 0-10 V albo 4-20 mA.",
        "Każdy kanał ma na zaciskach +24 V dla czujnika, sygnał i 0 V.",
        "Pomyłka w przewodach nie niszczy wejścia: prąd ogranicza układ, nie program.",
        "Kanały nie są izolowane od siebie, izolowany jest RS-485. Bez 230 V na płytce.",
        "Protokół: Modbus RTU, adres 1-127 z przełącznika S301.",
        "Moduł mierzy i zgłasza, nie decyduje: logika jest w EPW OS.",
        "To nie jest moduł wyjść: nastawy 0-10 V nie poda."])
    s.section(20, 114, 200, 282, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 129.54 + i * 17.78, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 56, 262, 70, "ZACISKI AI1-AI8", "arkusz 6")
    block(284, 56, 336, 70, "TOR WEJŚCIOWY x 8", "arkusze 7 i 8")
    block(354, 56, 402, 70, "2 x ADS1115", "arkusz 9")
    block(354, 88, 402, 102, "STM32G431", "arkusz 3")
    block(284, 88, 336, 102, "TRYB 0-10 / 4-20", "ark. 9: 74HCT595")
    block(212, 88, 262, 102, "ZASILANIE", "ark. 2: 24 > 5 > 3,3 V")
    block(354, 124, 402, 138, "RS-485 IZOL.", "arkusz 5: X501")
    block(284, 124, 336, 138, "FRONT03", "ark. 4: taśma J401")
    s.arrow(262, 63, 284, 63)
    s.arrow(336, 63, 354, 63)
    s.arrow(378, 70, 378, 88)
    s.arrow(354, 95, 336, 95)
    s.arrow(310, 88, 310, 70)
    s.arrow(378, 102, 378, 124)
    s.arrow(237, 88, 237, 70)
    s.gline(366, 102, 366, 113, width=0.35, obstacle=False)
    s.gline(366, 113, 310, 113, width=0.35, obstacle=False)
    s.arrow(310, 113, 310, 124)
    s.text("+24 V czujników", 239.0, 80.0)
    s.section(206, 156, 406, 282, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Zmierzyć D6MG: słupki, żebra i szyjkę przy pokrywie, ścianki przy zaciskach (wymiary ze skali rysunku, ±0,5 mm).",
        "2. Wydruk 1:1 włożyć do obudowy, przymierzyć zaciski do osłon i taśmę.",
        "3. PS501: nóżki 1, 2, 5, 7 porównać z kupioną sztuką.",
        "4. Dioda RGB 61-238: ścięty róg porównać z kartą katalogową.",
        "5. Piny STM32 wczytać do CubeMX, uruchomić ERC w programie KiCad.",
        "6. Prototyp: ograniczenie prądu przy 24 V i 30 V na wejściu, grzanie tranzystora, dokładność w temperaturze."])
    return s


def build():
    return B.build(root_sheet, [sheet_power, sheet_mcu, sheet_wd, sheet_comm, sheet_terminals, lambda p: sheet_channels(p, 1), lambda p: sheet_channels(p, 5), sheet_adc])


if __name__ == "__main__":
    build()
