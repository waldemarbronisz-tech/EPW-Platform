"""Generator schematu CPU01 rev. B - wspólna głowa modułów EPW (STM32G431, zasilanie, RS-485)."""
from ada01 import stack_symbol
from ksch import snap
from common import Board, Sheet, part, pwr, rs485, sheet_symbol, vcap

B = Board("CPU01", "B", "Głowa sterownika modułów EPW", [
    ("01_zasilanie", "Zasilanie", 2), ("02_sterownik", "Sterownik", 3),
    ("03_baza_watchdog", "Złącze bazy, watchdog i wyzwolenie", 4), ("04_komunikacja", "Komunikacja RS-485", 5)])

# sygnał: (wyprowadzenie, kształt etykiety, funkcja). Linie EXTI rozłączne: 0, 1, 2, 4, 11.
# PC13-PC15 nie mogą zasilać diod (karta ST), dlatego diody są na PA0-PA2.
PINMAP = {
    "LED_RUN": ("PA0", "output", "GPIO"), "LED_COMM": ("PA1", "output", "GPIO"), "LED_ERR": ("PA2", "output", "GPIO"),
    "B_IO3": ("PA4", "bidirectional", "EXTI4"), "B_IO4": ("PA5", "bidirectional", "GPIO/ADC"),
    "ADDR0": ("PA8", "input", "GPIO"), "U_TXD": ("PA9", "output", "USART1_TX"),
    "U_RXD": ("PA10", "input", "USART1_RX"), "ADDR1": ("PA11", "input", "GPIO"), "U_DE": ("PA12", "output", "USART1_DE"),
    "I2C_SCL": ("PA15", "bidirectional", "I2C1_SCL"), "B_INT_N": ("PB0", "input", "EXTI0"), "TRIP_IN": ("PB1", "input", "EXTI1"),
    "B_IO1": ("PB2", "bidirectional", "EXTI2"), "ADDR2": ("PB3", "input", "GPIO"), "ADDR3": ("PB5", "input", "GPIO"),
    "I2C_SDA": ("PB7", "bidirectional", "I2C1_SDA"), "ADDR4": ("PB9", "input", "GPIO"), "ADDR5": ("PB4", "input", "GPIO"), "ADDR6": ("PB6", "input", "GPIO"),
    "CFG": ("PA7", "input", "GPIO"), "WD_KICK": ("PB10", "output", "GPIO"),
    "B_IO2": ("PB11", "bidirectional", "EXTI11"), "B_SS_N": ("PB12", "output", "GPIO"), "B_SCK": ("PB13", "output", "SPI2_SCK"),
    "B_MISO": ("PB14", "input", "SPI2_MISO"), "B_MOSI": ("PB15", "output", "SPI2_MOSI"),
    "B_ID0": ("PC14", "input", "GPIO"), "B_ID1": ("PC15", "input", "GPIO")}
FREE = ("PA3", "PA6", "PC13")


def sheet_power(page):
    s = B.sheet("Zasilanie", page)
    s.section(20, 20, 250, 130, "A", "WEJŚCIE 24 V I ZABEZPIECZENIA", [
        "Zasilanie elektroniki modułu: 24 V DC (18-30 V). Obciążenia zasila osobno zacisk COM na bazie.",
        "Styki 1-3 i 2-4 są połączone: przelot zasilania do sąsiedniego modułu (do 2 A).",
        "F201 ogranicza prąd przy zwarciu, D202 tłumi przepięcia obu biegunowości, D201 chroni przed odwrotną polaryzacją."])
    x1 = part(s, "TB4", "X201", 35.56, 76.2, value="ZASILANIE 24 V", mirror="y", side="top")
    p1, p2, p3, p4 = [x1.pin(i) for i in (1, 2, 3, 4)]
    f1 = part(s, "MFSM030", "F201", 63.5, p1[1], rot=90, side="top")
    fa, fb = sorted([f1.pin(1), f1.pin(2)])
    s.wire(*p1, *fa)
    s.label("V_IN", 50.8, p1[1], rot=0)
    s.wire(*p3, 50.8, p3[1])
    s.label("V_IN", 50.8, p3[1], rot=0)
    s.text("1, 3 = +24 V", 24.0, 90.0)
    s.text("2, 4 = 0 V", 24.0, 94.0)
    d1 = part(s, "SS34", "D201", 93.98, p1[1], rot=180, side="top")
    s.wire(*fb, *d1.pin("A"))
    y = p1[1]
    s.wire(*d1.pin("K"), 139.7, y)
    d2 = part(s, "SMAJ30CA", "D202", 78.74, y + 7.62, rot=90, side="right")
    s.wire(78.74, y, *d2.pin("A2"))
    c1 = part(s, "C47u", "C201", 119.38, y + 7.62, side="right")
    s.wire(119.38, y, *c1.pin(1))
    yb = 99.06
    s.wire(*p2, 50.8, p2[1])
    s.label("GND", 50.8, p2[1], rot=0)
    s.path(p4, (45.72, p4[1]), (45.72, yb), (129.54, yb))
    s.wire(*d2.pin("A1"), 78.74, yb)
    s.wire(*c1.pin(2), 119.38, yb)
    pwr(s, "GND", 129.54, yb)
    s.wire(139.7, y, 139.7, y - 5.08)
    pwr(s, "+24V", 139.7, y - 5.08)
    s.lines(160.0, 60.0, [
        "Transil D202 przed diodą D201 chroni też D201",
        "przed udarem ujemnym. Dwukierunkowy - przy",
        "odwrotnym podłączeniu 24 V nie przewodzi.",
        "SMAJ30CA ogranicza udar do 48,4 V, a wejście U202",
        "wytrzymuje 60 V - przetwornica jest chroniona.",
        "Prąd przelotu 1-3 nie płynie przez F201."], step=3.9)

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

    s.section(256, 20, 406, 130, "C", "STABILIZATOR 3,3 V STEROWNIKA I BAZY", [
        "U203 zasila mikrokontroler i logikę bazy (styk 5 złącza).",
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
        "+3V3: STM32 ok. 45 mA, diody i RS-485 ok. 9 mA, baza ok. 35 mA: 89 mA.",
        "Straty U203: 1,7 V x 89 mA = 0,15 W.",
        "Magistrala: do 95 mA przy nadawaniu + 18,5 mA obciążenia wstępnego,",
        "z +5V przez PS501 (ok. 80 %): do 142 mA.",
        "+5V razem do 0,23 A = 1,2 W; U202 daje do 0,6 A.",
        "+24V: 1,2 W / 0,85 / 24 V = ok. 58 mA; przy 18 V 77 mA.",
        "F201 trzyma 0,3 A (ok. 0,2 A przy 60 stopniach) - jest zapas."])
    s.section(20, 206, 250, 282, "E", "SZYNY ZASILAJĄCE I ZNACZNIKI ŹRÓDEŁ", [
        "+24V wejście U202,  +5V stabilizator U203, PS501 i styki 1, 2 bazy,  +3V3 sterownik i baza,",
        "Strona magistrali RS-485 ma własne sieci lokalne (arkusz 5).",
        "Znaczniki PWR_FLAG wskazują źródło szyny dla kontroli ERC - nie są elementami."])
    for i, net in enumerate(("+24V", "GND")):
        x = 45.72 + i * 60.96
        if net != "+24V":
            s.flag(x, 243.84)
            s.wire(x, 243.84, x, 254.0)
            pwr(s, net, x, 254.0, show=True)
        else:
            pwr(s, net, x, 243.84)
            s.wire(x, 243.84, x, 254.0)
            s.flag(x, 254.0, rot=180)
    return s, None


def sheet_mcu(page):
    s = B.sheet("Sterownik", page)
    s.section(20, 20, 250, 240, "A", "MIKROKONTROLER STM32G431CBT6", [
        "Goły układ LQFP-48 zamiast modułu. Zegar: kwarc 8 MHz, pętla PLL do 170 MHz.",
        "SPI2: PB13 SCK, PB14 MISO, PB15 MOSI, PB12 wybór. USART1: PA9 TX, PA10 RX, PA12 DE (sprzętowe). I2C1: PA15 SCL, PB7 SDA.",
        "Przerwania na osobnych liniach EXTI: PB0, PB1, PB2, PA4, PB11. PA4, PA5 mogą być też wejściami analogowymi."])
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
    local = {"PG10": "NRST", "PF0": "OSC_IN", "PF1": "OSC_OUT", "PB8": "BOOT0", "PA13": "SWDIO", "PA14": "SWCLK"}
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
    s.label("BOOT0", 66.04, 106.68, rot=90)
    s.wire(*r.pin(2), 66.04, 119.38)
    pwr(s, "GND", 66.04, 119.38)
    s.text("BOOT0 = 0: start z pamięci Flash", 28.0, 130.0)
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
    s.lines(170.0, 200.0, ["Wolne: PA3, PA6, PC13.",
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

    s.section(256, 110, 406, 180, "C", "SYGNALIZACJA PRACY", ["Stan wysoki = świeci, ok. 1,2 mA na diodę."])
    for i, (sig, dref, rref, key, meaning) in enumerate((
            ("LED_RUN", "D301", "R301", "LED_G", "PRACA - pętla programu działa"),
            ("LED_COMM", "D302", "R302", "LED_Y", "TRANSMISJA - ramka na RS-485"),
            ("LED_ERR", "D303", "R303", "LED_R", "BŁĄD - niezgodność lub alarm"))):
        y = 133.35 + i * 13.97
        s.glabel(sig, 276.86, y, rot=180, shape="input")
        r = part(s, "R1k", rref, 288.29, y, rot=90, side="top")
        r1, r2 = sorted([r.pin(1), r.pin(2)])
        s.wire(276.86, y, *r1)
        d = part(s, key, dref, 304.8, y, rot=180, side="top")
        s.wire(*r2, *d.pin("A"))
        k = d.pin("K")
        s.path(k, (k[0] + 5.08, k[1]), (k[0] + 5.08, k[1] + 2.54))
        pwr(s, "GND", k[0] + 5.08, k[1] + 2.54)
        s.text(meaning, 324.0, y + 0.8)
    return s, (256, 186, 150, 54, 2)


def sheet_base(page):
    s = B.sheet("Złącze bazy, watchdog i wyzwolenie", page)
    s.section(20, 20, 200, 150, "A", "ZŁĄCZE BAZY 2x12", [
        "Gniazdo żeńskie od spodu głowy. Ten sam rozkład dla wszystkich baz.",
        "IO1, IO2: alarmy grup wyjść. IO3: przerwanie wejść DI.",
        "IO4: rezerwa, wejście cyfrowe lub analogowe 0-3,3 V. Styk 21: klucz (zaślepić)."])
    stack_symbol(s, "SOCK24", "J401", 104.14, 88.9, 0, {
        "B_SCK": "input", "B_MOSI": "input", "B_MISO": "output", "B_SS_N": "input", "B_OUT_EN": "input", "B_INT_N": "output"})
    s.lines(26.0, 118.0, ["Kod bazy ID1/ID0: 00 rezerwa, 01 ADA, 10 ADA Secure, 11 brak bazy.",
                          "Program sprawdza kod przy starcie. Niezgodność z zapisaną",
                          "konfiguracją: watchdog nie dostaje impulsów, wyjścia wyłączone."], step=3.9)
    # jawne połączenie etykiet z szynami globalnymi
    for x, net in ((152.4, "+5V"), (165.1, "+3V3"), (177.8, "GND")):
        pwr(s, net, x, 60.96 if net != "GND" else 68.58)
        s.wire(x, 60.96, x, 68.58)
        s.label(net, x, 60.96 if net == "GND" else 68.58, rot=90 if net == "GND" else 270)
    for x, ref, sig, gl in ((152.4, "R413", "B_INT_N", True), (167.64, "R414", "ID0", False), (182.88, "R415", "ID1", False)):
        r = part(s, "R10k", ref, x, 118.11, side="right")
        pwr(s, "+3V3", *r.pin(1))
        s.wire(*r.pin(2), x, 127.0)
        if gl:
            s.glabel(sig, x, 127.0, rot=270, shape="input")
        else:
            s.glabel("B_" + sig, x, 127.0, rot=270, shape="output")

    s.section(206, 20, 406, 104, "B", "WEJŚCIE WYZWALAJĄCE Z MODUŁU POMIAROWEGO EPM", [
        "Tor niezależny od magistrali i komputera nadrzędnego: styk wyjściowy EPM zasila diodę U402,",
        "sygnał trafia na przerwanie sterownika, który wykonuje zapisaną wcześniej reakcję.",
        "D404 chroni diodę transoptora przed odwrotnym napięciem. R416 podnosi próg do ok. 6 V, C407 tłumi szpilki."])
    xt = part(s, "TB2", "X402", 232.41, 71.12, value="WYZWOLENIE EPM", mirror="y", side="top")
    s.text("+", 227.0, 71.90)
    s.text("-", 227.0, 74.50)
    r3 = part(s, "R10kP", "R404", 251.46, 71.12, rot=90, side="top")
    a1, a2 = sorted([r3.pin(1), r3.pin(2)])
    s.wire(*xt.pin(1), *a1)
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
    s.path(ka, (ka[0], ylow), (240.03, ylow), (240.03, xt.pin(2)[1]), xt.pin(2))
    s.wire(*co, 335.28, co[1])
    s.glabel("TRIP_IN", 335.28, co[1], rot=0, shape="output")
    rp2 = part(s, "R22k", "R405", 314.96, co[1] - 3.81, side="right")
    s.wire(*rp2.pin(2), 314.96, co[1])
    pwr(s, "+3V3", *rp2.pin(1))
    s.path(em, (em[0] + 5.08, em[1]), (em[0] + 5.08, em[1] + 5.08))
    pwr(s, "GND", em[0] + 5.08, em[1] + 5.08)
    s.gline(284.48, 53.0, 284.48, 61.0, width=0.3, dash=True)
    s.gline(284.48, 79.80, 284.48, 98.30, width=0.3, dash=True)
    s.text("od EPM", 226.0, 94.30)
    s.text("sterownik (SELV)", 288.0, 94.30)
    s.section(206, 110, 406, 196, "C", "WATCHDOG SPRZĘTOWY WYJŚĆ", [
        "WD_KICK = 1 kHz z pętli głównej (nie z timera sprzętowego). Pompa C405, D405, D406 obniża bazę Q401",
        "o ok. 2,2 V poniżej 3,3 V: Q401 przewodzi i OUT_EN = 1. Brak zmian na WD_KICK (program stoi w dowolnym",
        "stanie): po ok. 90-150 ms C406 się rozładowuje, OUT_EN = 0 i baza wyłącza wyjścia bez udziału programu."])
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
    s.glabel("B_OUT_EN", qc[0] + 5.08, yo, rot=0, shape="output")
    r10 = part(s, "R10k", "R410", qc[0], yo + 6.35, side="left")
    s.wire(*r10.pin(1), qc[0], yo)
    s.wire(*r10.pin(2), qc[0], yo + 11.43)
    pwr(s, "GND", qc[0], yo + 11.43)
    s.section(20, 156, 200, 240, "D", "ZASADY DLA PROGRAMU", [
        "1. Najpierw odczyt kodu bazy, potem konfiguracja SPI, na końcu impulsy WD_KICK.",
        "2. WD_KICK zmieniać w pętli głównej, po sprawdzeniu wszystkich zadań.",
        "   Sterowanie z timera lub DMA wyłącza sens watchdoga.",
        "3. Po powrocie OUT_EN klucze mają wyjścia wyłączone do nowej ramki SPI.",
        "4. Niezależnie włączyć watchdog wewnętrzny IWDG (restart programu).",
        "5. WD_KICK startuje jako wejście: przy restarcie OUT_EN = 0 (R410)."])
    return s, (20, 246, 250, 36, 3)


def sheet_comm(page):
    s = B.sheet("Komunikacja RS-485", page)
    s.section(20, 20, 270, 160, "A", "MAGISTRALA RS-485 (MODBUS RTU), IZOLOWANA", [
        "U501 izoluje sygnały, PS501 i U502 zasilają stronę magistrali. Półdupleks, do 500 kbit/s, 1/8 obciążenia jednostkowego (256 węzłów).",
        "Stan spoczynkowy, gdy sterownik jest w resecie: DE = 0, nadajnik wyłączony, magistrala wolna.",
        "R501 obciąża przetwornicę PS501 na biegu jałowym (bez obciążenia jej napięcie rośnie)."])
    rs485(s, page * 100, "M_", 30.48, 43.18, "U_TXD", "U_RXD", "U_DE", term="TB6")
    s.section(20, 166, 120, 240, "B", "MAGISTRALA I2C BAZY", [
        "Podciągnięcia 4k7 do 3,3 V - jedyne na głowie i bazie.",
        "Adresy: 0x20 odczyt wyjść, 0x21 wejścia DI (ADA)."])
    for i, (net, ref) in enumerate((("I2C_SCL", "R509"), ("I2C_SDA", "R510"))):
        x = 45.72 + i * 30.48
        rr = part(s, "R4k7", ref, x, 205.74, side="right")
        pwr(s, "+3V3", *rr.pin(1))
        s.wire(*rr.pin(2), x, 218.44)
        s.glabel(net, x, 218.44, rot=270, shape="bidirectional")
    s.section(126, 166, 406, 240, "C", "UWAGI", [
        "X501: 1, 4 = A; 2, 5 = B; 3, 6 = 0 V magistrali (przelot do sąsiada).",
        "J501 - terminator 120 om: tylko na dwóch końcach magistrali.",
        "Pomyłkowe 24 V na A, B lub 0V niczego nie niszczy: U503 znosi trwale +-70 V, D501 pracuje do 32 V. U503 rozpoznaje ciszę i przerwę bez rezystorów polaryzacji.",
        "D501 tłumi udary (ogranicza do 66 V). F501 i R505: terminator 104-120 Ω, przy 24 V między A i B F501 odcina prąd.",
        "Bariera: ISO7731F 5 kV rms, PS501 3 kV DC. W tym module izolacja jest funkcjonalna (wszystkie obwody SELV).",
        "Magistrala: skrętka ekranowana, ekran uziemiony w jednym punkcie (przy CORE, zacisk FE)."])
    return s, (20, 246, 250, 36, 3)


def root_sheet(uuids_out):
    s = Sheet("CPU01 - głowa sterownika", B.proj, rev=B.rev, date="2026-12-26",
              comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("CPU01 - GŁOWA STEROWNIKA MODUŁÓW EPW", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - wspólna płytka górna dla baz ADA, ADA Secure i EPM, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "Jedna głowa do wszystkich modułów: różni się tylko baza i program.",
        "Zawiera: STM32G431, zasilanie 24 V, izolowany RS-485,",
        "sprzętowy watchdog wyjść i wejście wyzwalające z EPM.",
        "Uszkodzoną głowę wymienia się bez ruszania przewodów wyjść i wejść.",
        "Płytka 48 x 62 mm, zaciski pionowe - wtyki wkłada się od przodu.",
        "Program sprawdza kod bazy i przy niezgodności nie załącza wyjść.",
        "Protokół: Modbus RTU, adres z przełącznika S301 (1-127)."])
    s.section(20, 114, 200, 282, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 132.08 + i * 18.29, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 58, 268, 72, "ZASILANIE", "arkusz 2: 24 V > 5 V > 3,3 V")
    block(212, 84, 268, 104, "STEROWNIK", "arkusz 3: STM32G431")
    block(212, 116, 268, 130, "RS-485", "arkusz 5")
    block(290, 58, 342, 72, "WATCHDOG", "arkusz 4: OUT_EN")
    block(290, 84, 342, 104, "ZŁĄCZE BAZY", "arkusz 4: 2x12")
    block(360, 84, 402, 104, "BAZA", "ADA / SECURE")
    block(290, 116, 342, 130, "WYZWOLENIE EPM", "arkusz 4")
    s.arrow(240, 72, 240, 84)
    s.arrow(268, 94, 290, 94)
    s.text("SPI, I2C", 271.0, 92.5)
    s.gline(268, 88, 279, 88, width=0.35, obstacle=False)
    s.gline(279, 88, 279, 65, width=0.35, obstacle=False)
    s.arrow(279, 65, 290, 65)
    s.arrow(316, 72, 316, 84)
    s.arrow(342, 94, 360, 94)
    s.arrow(240, 104, 240, 116)
    s.gline(290, 123, 279, 123, width=0.35, obstacle=False)
    s.gline(279, 123, 279, 100, width=0.35, obstacle=False)
    s.arrow(279, 100, 268, 100)
    s.section(206, 156, 406, 212, "D", "STREFY I ODSTĘPY NA PCB", [
        "GND: sterownik, zasilanie, złącze bazy.",
        "M_0V: magistrala RS-485 (X501, strona wtórna PS501, U501, U502).",
        "Wejście EPM (X402, R404, D404, dioda U402): osobna strefa.",
        "Wszystkie strefy to obwody SELV - izolacja jest funkcjonalna.",
        "Odstęp między strefami min. 2,5 mm, także na warstwach wewnętrznych.",
        "Wyprowadzenia przewlekane przyciąć od spodu do 1,5 mm (baza jest 11 mm niżej)."])
    s.section(206, 216, 406, 242, "E", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Przydział pinów STM32G431CBT6 wczytać do CubeMX (USART1 z DE, SPI2, I2C1, EXTI).",
        "2. Zgodność złącza z bazą: wydruk 1:1 obu płytek, styk 1 na styk 1.",
        "3. Kolejność wyprowadzeń PS501 (1, 2, 5, 7) porównać z kartą kupionej przetwornicy."])
    s.section(206, 246, 288, 282, "F", "REWIZJA B", ["Tańsza: ISO1410 zamiast ADM2587E,", "przetwornica z części, bez zegara,", "adresy 1-127."])
    return s


def build():
    return B.build(root_sheet, [sheet_power, sheet_mcu, sheet_base, sheet_comm])


if __name__ == "__main__":
    build()
