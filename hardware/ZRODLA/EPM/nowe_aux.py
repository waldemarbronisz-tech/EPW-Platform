def sheet_aux(page):
    s = B.sheet("Pomiary pomocnicze i ekspander", page)
    s.section(20, 20, 200, 240, "A", "POMIAR ZASILANIA I TORU WYŁĄCZANIA (I2C 0x48), PAMIĘĆ KALIBRACJI (0x50)", ["U1501, odniesienie wewnętrzne 2,5 V (włączyć w programie). M_24V = 24 V x 10 / 160.", "U1503: kalibracja i nastawy tej płytki, zostają po wymianie frontu."])
    u = part(s, "ADS7828", "U1501", 71.12, 76.2, side="top")
    uklad(s, u, {"1": "M_24V", "2": "M_5V", "3": "M_TRIP", "4": "O_W1", "5": "O_W2", "6": "O_W3", "7": "M_IS", "8": "M_3V3", "9": "GND", "10": "REF_A", "11": "GND", "12": "GND", "13": "GND", "14": "SCL", "15": "SDA", "16": "+3V3"})
    rzad(s, 35.56, 134.62, 15.24, [("R150k", "R1501", "+24V", "M_24V"), ("R10k", "R1502", "M_24V", "GND"), ("C100n", "C1501", "M_24V", "GND"), ("R33k", "R1503", "+5V", "M_5V"), ("R10k", "R1504", "M_5V", "GND"), ("C100n", "C1502", "M_5V", "GND"), ("R10k", "R1505", "+3V3", "M_3V3"), ("R10k", "R1506", "M_3V3", "GND"), ("C100n", "C1503", "M_3V3", "GND"), ("C10u", "C1504", "REF_A", "GND")])
    rzad(s, 35.56, 170.18, 15.24, [("C100n", "C1505", "+3V3", "GND"), ("C100n", "C1506", "+3V3", "GND"), ("C100n", "C1507", "+3V3", "GND"), ("R10k", "R1507", "+3V3", "M_RST_N"), ("R1k", "R1508", "+3V3", "GND")])
    zasil(s, "+3V3", 119.38, 165.1); zasil(s, "GND", 132.08, 165.1)
    u = part(s, "EE32", "U1503", 63.5, 210.82, side="top"); uklad(s, u, {"1": "GND", "2": "GND", "3": "GND", "4": "GND", "5": "SDA", "6": "SCL", "7": "GND", "8": "+3V3"})
    s.section(206, 20, 406, 240, "B", "EKSPANDER (I2C 0x74) I ZEZWOLENIA PROGU PRĄDU", [
        "ENjk = 1: punkt k wyłącza wyjście j. Po starcie i po zaniku zasilania pomiaru (M_RST_N = 0) linie U1502 są wejściami, a RN trzymają zero:",
        "próg jest wyłączony, dopóki program nie ustawi mierników i zezwoleń.",
        "PROGRAM: po zerowaniu rejestry wyjść U1502 mają same jedynki, więc NAJPIERW zapisać zera do wyjść, POTEM ustawić kierunek.",
        "Kierunek czytać co obieg: same jedynki znaczą, że było zerowanie i ochrona jest wyłączona.",
        "Zawieszenie programu zezwoleń nie kasuje. SEL, SEH: pomiar prądu wyjść, FLT_T: usterka klucza, FLT5 = 0: zwarcie 5 V na froncie."])
    u = part(s, "TCA9539", "U1502", 256.54, 91.44, side="top")
    E = ["EN%d%d" % (j, k) for j in (1, 2, 3) for k in (1, 2, 3, 4)] + ["SEL", "SEH", "FLT_T", "FLT5"]
    m = dict(zip([str(k) for k in range(4, 12)] + [str(k) for k in range(13, 21)], E)); m.update({"1": None, "21": "GND", "2": "GND", "3": "M_RST_N", "22": "SCL", "23": "SDA", "24": "+3V3", "12": "GND"}); uklad(s, u, m)

    def drab(ref, x, y, sieci, masa):
        rn = part(s, "RP100k", ref, x, y, side="right")
        for k in range(4):
            a = rn.pin(str(8 - k)); b = rn.pin(str(k + 1))
            s.wire(*a, a[0], a[1] - 2.54); s.label(sieci[k], a[0], a[1] - 2.54, rot=UP); s.wire(*b, b[0], b[1] + 2.54); s.label(masa, b[0], b[1] + 2.54, rot=DOWN)
    for i in range(3):
        drab("RN150%d" % (i + 1), 226.06 + 25.4 * i, 170.18, E[4 * i:4 * i + 4], "GND")
    drab("RN1504", 302.26, 170.18, ("SEL", "SEH", "GND", "GND"), "GND")
    porty(s, [("SCL", "bidirectional"), ("SDA", "bidirectional"), ("M_TRIP", "input"), ("O_W1", "input"), ("O_W2", "input"), ("O_W3", "input"), ("M_IS", "input"), ("M_RST_N", "input")], 139.7, 182.88, per=8)
    porty(s, [("EN%d%d" % (j, k), "output") for j in (1, 2, 3) for k in (1, 2, 3, 4)] + [("SEL", "output"), ("SEH", "output"), ("FLT_T", "input"), ("FLT5", "input")], 363.22, 66.04, per=16)
    return s, BOX


def root_sheet(uuids_out):
    s = Sheet("EPM01 - moduł pomiarowy i wyłączający EPW EPM", B.proj, rev=B.rev, date="2026-12-29", comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("EPW EPM", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - płytka EPM01 rewizja %s: napięcia przed i za stycznikiem, 4 punkty prądowe, 3 wyjścia wyłączające; procesor i diody na płytce FRONT05" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "Miernik i nadzór rozdzielnicy EG: szyny główne, odpływ MH, odpływ WF, obwody EG.",
        "Cztery ADE9000 liczą U, I, P, Q, S, PF, f i energie; przebiegi 8 kS/s do oscyloskopu.",
        "Przekładniki SCT-013-000 100 A / 50 mA, 12 sztuk. Prąd N liczony z sumy faz.",
        "Porównanie U1 i U2 pokazuje, czy stycznik główny naprawdę załączył albo się skleił.",
        "Bilans: szyny główne = MH + WF + obwody EG.",
        "Wyłączanie dwiema drogami: program oraz próg prądu w mierniku.",
        "EPM nie zastępuje wyłączników nadprądowych ani RCD.",
        "Część pomiarowa jest połączona z PE i odizolowana od 24 V, procesora i magistral."])
    s.section(20, 114, 200, 284, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 27.94 + 86.36 * (i // 7), 129.54 + (i % 7) * 21.59, 76.2, 10.16, str(page)))
    s.section(206, 42, 406, 150, "B", "SCHEMAT BLOKOWY", [])

    def block(x1, y1, x2, y2, title, sub):
        s.rect(x1, y1, x2, y2, width=0.35, obstacle=True); s.text(title, x1 + 2.0, y1 + 4.5, bold=True); s.text(sub, x1 + 2.0, y1 + 8.5)
    block(212, 56, 262, 70, "2 x 3 NAPIĘCIA + N", "arkusz 11")
    block(212, 80, 262, 94, "4 x 3 PRĄDY", "arkusz 12")
    block(280, 68, 328, 82, "4 x ADE9000", "arkusze 7-10")
    block(346, 68, 402, 82, "IZOLACJA, FRONT05", "arkusze 6 i 3")
    block(346, 100, 402, 114, "LOGIKA WYŁĄCZANIA", "arkusz 13")
    block(346, 128, 402, 142, "3 WYJŚCIA NA CEWKI", "arkusz 14")
    block(212, 128, 262, 142, "24 V Z UPS", "arkusze 2 i 5")
    s.arrow(262, 63, 280, 72); s.arrow(262, 87, 280, 78); s.arrow(328, 75, 346, 75); s.arrow(374, 82, 374, 100); s.arrow(374, 114, 374, 128)
    s.section(206, 156, 406, 246, "D", "DO SPRAWDZENIA PRZED PŁYTKĄ I NA PROTOTYPIE", [
        "1. ADE9000: tryb SPI, praca liczników podczas czytania bufora.",
        "2. Y1251: wyprowadzenia i poziomy generatora z karty.",
        "3. SCT-013-000: błąd fazy (do ok. 4 st., kalibrować w kilku punktach) i liniowość 0,5-25 A.",
        "4. Izolacja PS501 (przetwornica 1 W): odstępy i próba napięciem.",
        "5. Próg prądu: czas zadziałania, zachowanie po zaniku zasilania pomiaru.",
        "6. Przesunięcie próbkowania między miernikami po każdym starcie."])
    return s

