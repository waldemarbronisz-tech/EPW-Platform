"""Generator schematu ADA01 rev. E - baza 16 wejść i 16 wyjść 24 V DC (pod głowę CPU01), pełny SMD."""
from common import Board, Sheet, STACK, part, pwr, sheet_symbol, vcap

B = Board("ADA01", "E", "Baza 16 wejść i 16 wyjść 24 V DC", [
    ("01_glowa", "Złącze głowy CPU01", 2), ("02_wyjscia_a", "Wyjścia DO01-DO08 (grupa A)", 3),
    ("03_wyjscia_b", "Wyjścia DO09-DO16 (grupa B)", 4), ("04_odczyt", "Odczyt stanu wyjść", 5),
    ("05_wejscia", "Wejścia DI01-DI16", 6)])


def stack_symbol(s, key, ref, x, y, side_idx, shapes, dx=15.24):
    """Złącze 2x12; side_idx: 0 = sygnały głowy, 1 = sygnały bazy."""
    j = part(s, key, ref, x, y, side="top")
    for n, pair in STACK.items():
        net = pair[side_idx]
        p = j.pin(str(n))
        sgn = -1 if n % 2 else 1
        if net is None:
            s.nc(*p)
            continue
        if net in ("GND", "+5V", "+3V3"):
            s.wire(*p, p[0] + sgn * 5.08, p[1])
            s.label(net, p[0] + sgn * 5.08, p[1], rot=180 if n % 2 else 0)
        elif net.startswith("ID"):
            s.wire(*p, p[0] + sgn * 5.08, p[1])
            s.label(net, p[0] + sgn * 5.08, p[1], rot=180 if n % 2 else 0)
        else:
            s.wire(*p, p[0] + sgn * dx, p[1])
            s.glabel(net, p[0] + sgn * dx, p[1], rot=180 if n % 2 else 0, shape=shapes.get(net, "bidirectional"))
    return j


def sheet_stack(page):
    s = B.sheet("Złącze głowy CPU01", page)
    s.section(20, 20, 240, 150, "A", "ZŁĄCZE GŁOWA - BAZA", [
        "Listwa męska 2x12 od góry bazy, gniazdo żeńskie od spodu głowy: odstęp płytek 11 mm.",
        "Głowa daje zasilanie 3,3 V, SPI, I2C i zezwolenie OUT_EN z watchdoga sprzętowego.",
        "KLUCZ: kołek 21 usunąć, otwór 21 w gnieździe głowy zaślepić - wtedy głowa nie wejdzie odwrotnie."])
    stack_symbol(s, "PIN24", "J201", 127.0, 96.52, 1, {
        "DRV_CLK": "output", "DRV_MOSI": "output", "DRV_MISO": "input", "DRV_SS_N": "output", "DRV_EN": "output",
        "DRV_ALARM_A": "input", "DRV_ALARM_B": "input", "INT_FB": "input", "INT_DI": "input"})
    s.lines(26.0, 128.0, ["Styki 1, 2 (+5 V) i 22 (IO4) są wolne na tej bazie. Styk 18: przerwanie wejść DI. Styk 21 to klucz.",
                          "Masa na 6 stykach, także między liniami SPI. Prąd 3,3 V bazy: ok. 35 mA."])
    s.section(246, 20, 406, 150, "B", "STANY BEZPIECZNE PRZY RESTARCIE STEROWNIKA", [
        "R201: OUT_EN = 0, wyjścia wyłączone.",
        "R202: klucze nie są wybrane, gdy sterownik nie steruje SS.",
        "Po zdjęciu głowy znika też +3V3: klucze nie mają zasilania logiki."])
    r = part(s, "R47k", "R201", 279.4, 88.9, side="right")
    s.wire(*r.pin(1), 279.4, 78.74)
    s.glabel("DRV_EN", 279.4, 78.74, rot=90, shape="input")
    s.wire(*r.pin(2), 279.4, 97.79)
    pwr(s, "GND", 279.4, 97.79)
    r = part(s, "R10k", "R202", 314.96, 88.9, side="right")
    s.wire(*r.pin(1), 314.96, 78.74)
    pwr(s, "+3V3", 314.96, 78.74)
    s.wire(*r.pin(2), 314.96, 97.79)
    s.glabel("DRV_SS_N", 314.96, 97.79, rot=270, shape="input")
    s.section(20, 156, 240, 240, "C", "SZYNY I KOD BAZY", [
        "+3V3, +5V i GND przychodzą z głowy (znaczniki PWR_FLAG wskazują źródło dla ERC, nie są elementami).",
        "Kod bazy ID1/ID0: 00 = rezerwa, 01 = ADA, 10 = ADA Secure, 11 = brak bazy (podciągnięcia w głowie).",
        "Program głowy odczytuje kod przy starcie i przy niezgodności nie załącza wyjść."])
    for i, net in enumerate(("+3V3", "GND", "+5V")):
        x = 45.72 + i * 30.48
        if net == "GND":
            s.flag(x, 190.5)
            s.wire(x, 190.5, x, 203.2)
            pwr(s, net, x, 203.2, show=True)
        else:
            pwr(s, net, x, 190.5)
            s.wire(x, 190.5, x, 203.2)
            s.flag(x, 203.2, rot=180)
        s.wire(x, 195.58, x + 5.08, 195.58)
        s.label(net, x + 5.08, 195.58)
    r = part(s, "R10k", "R203", 152.4, 195.58, side="right")
    pwr(s, "+3V3", *r.pin(1))
    s.wire(*r.pin(2), 152.4, 207.01)
    s.label("ID0", 152.4, 207.01, rot=270)
    r = part(s, "R1k", "R204", 182.88, 195.58, side="right")
    s.wire(*r.pin(1), 182.88, 187.96)
    s.label("ID1", 182.88, 187.96, rot=90)
    s.wire(*r.pin(2), 182.88, 203.2)
    pwr(s, "GND", 182.88, 203.2)
    vcap(s, "C10u", "C201", 210.82, 187.96, "+3V3", "GND")
    s.section(246, 156, 406, 240, "D", "MECHANIKA", [
        "Baza 98 x 90 mm, głowa 48 x 62 mm nad jej częścią wyjściową:",
        "zaciski X301, X401, X601, X602 i diody zostają odsłonięte.",
        "Zaciski głowy są pionowe (wtyk od przodu), więc ich nie zasłaniają.",
        "Elementy bazy pod głową: do 9 mm wysokości (odstęp 11 mm",
        "minus wyprowadzenia przewlekane głowy przycięte do 1,5 mm).",
        "Najwyższe: ISO808A 3,6 mm, SMCJ28CA 2,6 mm.",
        "Wszystko poza zaciskami i listwą jest SMD."])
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
        "Diody przy cewkach nie są konieczne. Każde wyjście ma w układzie dwa wyprowadzenia - oba połączyć na płytce."])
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
    dg = part(s, "SS34", "D%d" % (n + 1), 140.97, yg, rot=180, side="top")
    rg = part(s, "R4k7P", "R%d" % (n + 2), 140.97, yg + 7.62, rot=90, side="bottom")
    a1, a2 = sorted([rg.pin(1), rg.pin(2)])
    s.wire(*a1, a1[0], yg)
    s.wire(*a2, a2[0], yg)
    s.wire(*dg.pin("K"), 152.4, yg)
    s.wire(152.4, yg, 152.4, yg + 5.08)
    pwr(s, GP, 152.4, yg + 5.08)
    # wyjścia i zacisk
    xt = part(s, "TB10", "X%d" % (n + 1), 243.84, 109.22, value="DO%02d-DO%02d" % (first, last), side="right")
    for k in range(8):
        p = u.pin("OUT%d" % (k + 1))
        net = "DO%02d" % (first + k)
        s.wire(*p, p[0] + 15.24, p[1])
        s.glabel(net, p[0] + 15.24, p[1], rot=0, shape="output")
        q = xt.pin(str(k + 2))
        s.wire(*q, q[0] - 12.7, q[1])
        s.glabel(net, q[0] - 12.7, q[1], rot=180, shape="input")
    q1, q10 = xt.pin("1"), xt.pin("10")
    s.path(q1, (q1[0] - 2.54, q1[1]), (q1[0] - 2.54, q1[1] - 15.24))
    pwr(s, COM, q1[0] - 2.54, q1[1] - 15.24)
    s.wire(q1[0] - 2.54, q1[1] - 7.62, q1[0] - 12.7, q1[1] - 7.62)
    s.flag(q1[0] - 12.7, q1[1] - 7.62)
    s.path(q10, (q10[0] - 2.54, q10[1]), (q10[0] - 2.54, q10[1] + 15.24))
    pwr(s, GP, q10[0] - 2.54, q10[1] + 15.24)
    s.wire(q10[0] - 2.54, q10[1] + 7.62, q10[0] - 12.7, q10[1] + 7.62)
    s.flag(q10[0] - 12.7, q10[1] + 7.62, rot=180)
    s.text("1 = COM (+24 V)", 249.0, 93.0)
    s.text("2-9 = DO", 249.0, 97.5)
    s.text("10 = 0 V", 249.0, 129.0)
    # bariera
    s.gline(109.22, 58.0, 109.22, 74.0, width=0.3, dash=True)
    s.gline(109.22, 158.0, 109.22, 170.0, width=0.3, dash=True)
    s.text("strona sterownika (GND)", 66.0, 171.5)
    s.text("strona obciążeń (%s)" % GP, 114.0, 171.5)

    # --- B: zabezpieczenia i zworka ---
    s.section(20, 182, 270, 242, "B", "FILTR ZASILANIA GRUPY I ZWORKA MASY", [
        "D%d tłumi udary na COM: ograniczenie 45,4 V przy 33 A, granica układu 45 V, dlatego przewód COM prowadzić razem z 0 V." % (n + 2),
        "C%d-C%d przy wyprowadzeniach 19 i 37. R%d (0 Ω) łączy masę grupy z masą modułu, F%d chroni przy zamianie biegunów. Bez R%d grupa jest odizolowana." % (n + 2, n + 3, n + 4, n + 1, n + 4)])
    tv = part(s, "SMCJ28CA", "D%d" % (n + 2), 45.72, 218.44, rot=90, side="right")
    s.wire(*tv.pin("A2"), 45.72, 210.82)
    pwr(s, COM, 45.72, 210.82)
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
    rm = part(s, "R1M", "R%d" % (n + 3), 177.8, yj + 7.62, rot=90, side="bottom")
    m1, m2 = sorted([rm.pin(1), rm.pin(2)])
    s.wire(160.02, yj + 7.62, *m1)
    s.wire(*m2, 198.12, yj + 7.62)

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
        "CPOL = 0, CPHA = 0, najstarszy bit pierwszy.",
        "SDO: bajt FF = błąd grupy; 00 = brak błędu albo EN = 0.",
        "DRV_ALARM_%s = 0: błąd klucza albo COM < ok. 16 V." % g,
        "Ramka: SS w stanie niskim krócej niż 136 us.",
        "DRV_EN = 0 zeruje rejestr: po powrocie watchdoga",
        "wyjścia są wyłączone do nowej ramki SPI.",
        "Wewnętrzny watchdog układu NIE wykrywa",
        "zawieszenia sterownika - robi to głowa CPU01."])
    s.section(276, 164, 406, 242, "E", "OBCIĄŻENIA W SZAFACH EG I WF", [
        "Cewki PIR6W i R15 24 V DC, wejścia SSR, lampki 24 V.",
        "R15 24 V: ok. 1,5 W = 63 mA - zapas ośmiokrotny.",
        "8 cewek R15 naraz: 0,5 A na grupę.",
        "",
        "Cewki KMG, KM1, KM2 (bistabilne): tryb impulsowy,",
        "czas odmierza sterownik karty, nie EPW-OS.",
        "Napięć 230 V nie wolno wprowadzać na tę kartę.",
        "UWAGA: zamiana COM z 0 V załącza obciążenia, a przy",
        "cewkach z diodą gaszącą robi zwarcie (limit 6 A)."])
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
            led = part(s, "LED_G", "D%d" % (page * 100 + ch), x_o - 29.21, an[1], rot=180, side="top", hide_value=True)
            s.wire(*led.pin("K"), *rl)
            ds = part(s, "1N4148", "D%d" % (page * 100 + 16 + ch), x_o - 41.91, an[1], rot=180, side="top", hide_value=True)
            s.wire(*led.pin("A"), *ds.pin("K"))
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

    ex = part(s, "TCA9555", "U505", 115.57, 238.76, side="bottom")
    s.text("EKSPANDER WEJŚĆ I2C - adres 0x20", 86.0, 200.0, bold=True)
    for i in range(16):
        p = ex.pin("P%d%d" % divmod(i, 8))
        s.wire(*p, p[0] + 7.62, p[1])
        s.label("FB%02d" % (i + 1), p[0] + 7.62, p[1])
    s.lines(22.0, 266.0, ["INT zgłasza każdą zmianę wejść (otwarty dren,",
                          "podciągnięcie na głowie CPU01).",
                          "Przy starcie wszystkie porty są wejściami."])
    s.text("PODCIĄGNIĘCIA WEJŚĆ ODCZYTU", 172.0, 200.0, bold=True)
    for j in range(4):
        xr = 177.8 + (j % 2) * 38.1
        yr = 215.9 + (j // 2) * 30.48
        rn = part(s, "RP10k", "RN%d" % (501 + j), xr, yr, side="right")
        ytop = rn.pin("5")[1] - 2.54
        for k in range(4):
            up, dn = rn.pin(str(8 - k)), rn.pin(str(k + 1))
            s.wire(*up, up[0], ytop)
            s.wire(*dn, dn[0], dn[1] + 2.54)
            s.label("FB%02d" % (4 * j + k + 1), dn[0], dn[1] + 2.54, rot=270)
        s.wire(rn.pin("8")[0], ytop, rn.pin("5")[0], ytop)
        pwr(s, "+3V3", rn.pin("8")[0], ytop)
    for nm, net in (("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"), ("~{INT}", "INT_FB")):
        p = ex.pin(nm)
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel(net, p[0] - 12.7, p[1], rot=180, shape="output" if net == "INT_FB" else "bidirectional")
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
    vcap(s, "C100n", "C501", 55.88, 208.28, "+3V3", "GND")

    s.section(292, 20, 406, 104, "A", "ZASADA ODCZYTU", [
        "Napięcie na wyjściu DO zasila diodę na panelu",
        "i transoptor. Tranzystor transoptora zwiera",
        "wejście do masy: odczyt 0 = wyjście pod",
        "napięciem, 1 = wyjście wyłączone.",
        "Odczyt pokazuje stan rzeczywisty, nie rozkaz.",
        "Wykrywa: klucz zwarty (rozkaz 0, odczyt 0),",
        "zwarcie obciążenia lub brak COM (rozkaz 1,",
        "odczyt 1). Nie wykrywa przerwy w obciążeniu.",
        "INT_FB zgłasza zmianę bez odpytywania.",
        "Adres U505: 0x20 (A0-A2 na masie)."])
    s.section(292, 110, 406, 172, "B", "PRĄD I MARGINES", [
        "(24 V - 0,7 V - 2,2 V - 1,2 V) / 8k2 = 2,4 mA,",
        "strata na rezystorze 0,05 W (przy 28 V: 0,07 W).",
        "W nasyceniu CTR min. 30 % (karta Toshiba);",
        "daje 0,7 mA, podciągnięcie wymaga 0,33 mA.",
        "Upływ klucza 5 uA nie zapala diody.",
        "16 wyjść załączonych: 39 mA z szyn COM.",
        "D517-D532 (1N4148WS, 75 V): przy wyłączaniu cewki",
        "wyjście schodzi do ok. -30 V, a LED i transoptor",
        "wytrzymują wstecz tylko 5-6 V."])
    s.section(292, 178, 406, 242, "C", "WYMAGANIA DLA PCB", [
        "Linia przerywana = bariera izolacyjna.",
        "Strefy GND, GND_A i GND_B rozdzielić pasem",
        "min. 2,5 mm także pod U301 i U401.",
        "Diody D501-D516 przy zaciskach, poza obrysem głowy,",
        "w kolejności zacisków."])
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
            unit = (ch - 1) % 4 + 1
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
            rp = part(s, "R2k2", "R%d" % (n + 16 + ch), xp, an[1] + 3.81, side="left")
            yb = rp.pin(2)[1]
            s.path(ka, (x_o - 7.62, ka[1]), (x_o - 7.62, yb), (xp, yb), (xp - 7.62, yb))
            s.label(g0, xp - 7.62, yb, rot=180)
            led = part(s, "LED_G", "D%d" % (n + ch), x_o - 31.75, an[1], rot=180, side="top", hide_value=True)
            s.wire(*led.pin("K"), *rl)
            ds = part(s, "1N4148", "D%d" % (n + 16 + ch), x_o - 43.18, an[1], rot=180, side="top", hide_value=True)
            s.wire(*led.pin("A"), *ds.pin("K"))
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
    for nm, net in (("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"), ("~{INT}", "INT_DI")):
        p = ex.pin(nm)
        s.wire(*p, p[0] - 12.7, p[1])
        s.glabel(net, p[0] - 12.7, p[1], rot=180, shape="output" if net == "INT_DI" else "bidirectional")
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
    s.glabel("INT_DI", 66.04, 220.98, rot=270, shape="input")
    s.section(292, 20, 406, 104, "A", "ZACISKI", ["1 i 10 = 0 V grupy (COM), 2-9 = DI. Sygnał: +24 V ze styku."])
    for c in range(2):
        g0 = "DI_0V_A" if c == 0 else "DI_0V_B"
        xt = part(s, "TB10", "X%d" % (n + 1 + c), 336.55 + 50.8 * c, 66.04, value="DI%02d-DI%02d" % (8 * c + 1, 8 * c + 8), side="top")
        for k in range(10):
            p = xt.pin(str(k + 1))
            net = g0 if k in (0, 9) else "DI%02d" % (8 * c + k)
            s.wire(*p, p[0] - 7.62, p[1])
            s.label(net, p[0] - 7.62, p[1], rot=180)
    s.section(292, 110, 406, 186, "B", "PRĄD, PROGI I MARGINES (IEC 61131-2 TYP 1)", [
        "24 V: (24 - 0,7 - 2,0 - 1,2) / 4k7 = 4,3 mA przez wejście,",
        "w tym 0,55 mA przez rezystor 2k2, 3,7 mA przez transoptor.",
        "15 V (granica stanu 1): 2,4 mA, transoptor 1,8 mA;",
        "CTR min. 30 % daje 0,55 mA, podciągnięcie wymaga 0,33 mA.",
        "5 V (granica stanu 0): 0,3 mA idzie przez 2k2, na diodzie",
        "transoptora ok. 0,7 V - nie przewodzi: pewne 0.",
        "30 V: 5,6 mA, strata na 4k7: 0,15 W (rezystor 0,25 W).",
        "D617-D632 chronią przy odwrotnej polaryzacji.",
        "Długie linie na zewnątrz budynku: ochronnik",
        "przepięciowy w szafie, nie na płytce."])
    s.section(292, 192, 406, 242, "C", "DLA PROGRAMU", [
        "0 na porcie = napięcie na wejściu.",
        "INT_DI przychodzi przy każdej zmianie: odczyt od razu,",
        "filtr drgań styków 5-20 ms ustawiany dla kanału.",
        "Krótki impuls program zatrzaskuje i trzyma do odczytu",
        "przez CORE (dzwonek nie zginie)."])
    return s, (230, 200, 59, 60, 1)


def root_sheet(uuids_out):
    s = Sheet("ADA01 - baza wejść i wyjść", B.proj, rev=B.rev, date="2026-12-26",
              comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("ADA01 - BAZA 16 WEJŚĆ I 16 WYJŚĆ 24 V DC", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - moduł wykonawczy: baza ADA01 + głowa CPU01, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "16 wyjść +24 V DC, 0,5 A, i 16 wejść 24 V DC, w grupach po 8.",
        "Obciążenia: cewki przekaźników, wejścia SSR, lampki. Bez 230 V na płytce.",
        "Każde wyjście ma odczyt rzeczywistego napięcia i diodę (arkusz 5).",
        "Watchdog sprzętowy głowy wyłącza wyjścia, gdy program stanie.",
        "Impuls i stan po utracie łączności odmierza i pilnuje głowa.",
        "Sterownik, zasilanie, RS-485 i wejście EPM są na głowie CPU01.",
        "Moduł wykonuje, nie decyduje: logika jest w EPW-OS (Logic Runtime)."])
    s.section(20, 114, 200, 282, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 132.08 + i * 18.29, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True)
        s.text(title, x1 + 2.0, y1 + 4.5, bold=True)
        s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 80, 262, 100, "GŁOWA CPU01", "arkusz 2: J201")
    block(282, 80, 336, 100, "KLUCZE 2 x 8", "ark. 3-4: ISO808A")
    block(350, 80, 402, 100, "ZACISKI", "X301, X401, X601, X602")
    block(282, 110, 336, 130, "ODCZYT WYJŚĆ", "arkusz 5")
    s.arrow(262, 90, 282, 90)
    s.text("SPI, EN", 264.0, 88.5)
    s.arrow(336, 90, 350, 90)
    s.text("24 V", 339.0, 88.5)
    s.gline(376, 100, 376, 120, width=0.35, obstacle=False)
    s.arrow(376, 120, 336, 120)
    s.text("napięcie wyjść", 342.0, 118.5)
    s.gline(282, 120, 237, 120, width=0.35, obstacle=False)
    s.arrow(237, 120, 237, 100)
    s.text("I2C, INT", 250.0, 118.5)
    block(282, 134, 336, 147, "WEJŚCIA DI 2 x 8", "arkusz 6")
    s.gline(392, 100, 392, 141, width=0.35, obstacle=False)
    s.arrow(392, 141, 336, 141)
    s.gline(282, 141, 225, 141, width=0.35, obstacle=False)
    s.arrow(225, 141, 225, 100)
    s.section(206, 156, 406, 212, "D", "STREFY I ODSTĘPY NA PCB", [
        "GND: złącze głowy, logika kluczy, odczyt po stronie TCA9555.",
        "GND_A / COM_A, GND_B / COM_B: wyjścia. DI_0V_A, DI_0V_B: wejścia. Pięć osobnych stref z GND.",
        "Wszystkie strefy to obwody SELV - izolacja jest funkcjonalna (zakłócenia, pętle masy).",
        "Odstęp między strefami min. 2,5 mm (układ ISO808A ma 2,6 mm).",
        "R304, R404 (0 Ω) łączą masę grupy z GND przez bezpieczniki F301, F401;",
        "po ich wylutowaniu grupa jest odizolowana i wymaga własnego 0 V.",
        "Ścieżki COM i 0 V na 4 A, wyjść na 0,7 A."])
    s.section(206, 216, 406, 242, "E", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. ISO808A: pole pod układem = VCC (karta ST ma dwa sprzeczne wiersze) - zmierzyć na sztuce.",
        "2. Zgodność złącza J201 z głową: wydruk 1:1 obu płytek, styk 1 na styk 1."])
    s.section(206, 246, 288, 282, "F", "REWIZJA E", [
        "Dodane 16 wejść 24 V DC (dawna ELA),",
        "szerokość 98 mm (6 TE), tor wyjść",
        "bez zmian względem rev. D."])
    return s


def build():
    return B.build(root_sheet, [sheet_stack, lambda p: sheet_outputs(p, 1), lambda p: sheet_outputs(p, 9), sheet_feedback, sheet_inputs])


if __name__ == "__main__":
    build()
