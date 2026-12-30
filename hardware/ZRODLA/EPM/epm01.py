"""Generator schematu EPM01 rev. D - EPW EPM na 3 x ADE9000: 2 pomiary napięć, 3 punkty prądowe, 3 wyjścia 24 V i 2 styki, niezależny tor wyłączania. Obudowa Gainta D9MG.
Część pomiarowa (GND_M, +3V3_M) jest odizolowana od logiki (GND, +5V, +3V3)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, porty, pwr, rs485, rzad, sheet_symbol, uklad, vpart, zacisk, zasil
from parts import J_SZYBKA, J_WOLNA

B = Board("EPM01", "D.1", "EPW EPM: pomiar 2 x U, 3 x I i wyłączanie", [
    ("01_zasilanie", "Zasilanie i zaciski", 2), ("02_front_magistrala", "Taśmy do FRONT05", 3), ("03_rs485", "Komunikacja RS-485", 4), ("04_zasilanie_pomiaru", "Zasilanie części pomiarowej", 5), ("05_izolacja", "Izolacja sygnałów", 6),
    ("06_szyny_glowne", "Pomiar 1: szyny główne", 7), ("07_odplyw_MH", "Pomiar 2: odpływ MH", 8), ("08_odplyw_WF", "Pomiar 3: odpływ WF", 9), ("09_styki", "Styki wyłączające K1 i K2", 10),
    ("10_napiecia", "Napięcia przed i za stycznikiem", 11), ("11_zaciski_zegar", "Zaciski przekładników i zegar", 12), ("12_logika_wylaczania", "Logika wyłączania", 13), ("13_wyjscia_wylaczajace", "Wyjścia wyłączające", 14), ("14_pomocnicze", "Pomiary pomocnicze i ekspander", 15)])
M = ("+3V3_M", "GND_M")
BOX = (20, 246, 250, 36, 4)


def mport(sieci=M, zrodlo=()):
    return [(n, "output" if n in zrodlo else "input") for n in sieci]


def sheet_power(page):
    s = B.sheet("Zasilanie i zaciski", page)
    s.section(20, 20, 200, 116, "A", "WEJŚCIE 24 V", [
        "24 V DC (18-28 V) z UPS. F201 T1A, D202 tłumi udary obu biegunowości, D201 blokuje odwrotną polaryzację.",
        "Pobór: 5,1 V x 1,2 A / 0,87 = 7 W, ok. 0,3 A przy 24 V, 0,4 A przy 18 V (szacunek, zmierzyć)."])
    rzad(s, 33.02, 66.04, 17.78, [("FUSE1A", "F201", "V_IN", "V_F"), ("SMAJ30CA", "D202", "V_F", "GND", dict(rot=90)), ("SS34", "D201", "V_F", "+24V", dict(rot=90)),
                                  ("C47u", "C201", "+24V", "GND"), ("C4u7", "C202", "+24V", "GND"), ("C4u7", "C203", "+24V", "GND"), ("R10kP", "R205", "+24V", "F_24V"), ("R4k7P", "R206", "REV_K", "V_REV"), ("BAV21", "D205", "V_REV", "V_IN", dict(rot=90))])
    zasil(s, "+24V", 193.04, 78.74)
    s.lines(26.0, 95.0, ["ZŁA POLARYZACJA: prąd płynie 0 V > dioda na froncie > REV_K > R206 > D205 > V_IN, ok. 4,5 mA, bez programu.",
                         "F_24V zasila diodę 24V na froncie."], step=4.5)
    s.section(20, 122, 270, 240, "B", "PRZETWORNICA 5,1 V", [
        "U201 (TPS54560B, 400 kHz). Uwy = 0,8 V x (1 + 54,9k / 10,2k) = 5,11 V. Start ok. 14 V, wyłączenie ok. 11 V (R201, R202). Układ i dzielniki jak w EPW CORE, dławik i dioda mniejsze (ok. 1,2 A)."])
    u = part(s, "TPS54560", "U201", 60.96, 170.18, side="top")
    uklad(s, u, {"1": "BOOT", "2": "+24V", "3": "EN_5V", "4": "RT", "5": "FB_5V", "6": "COMP", "7": "GND", "8": "SW", "9": "GND"}, 5.08)
    rzad(s, 104.14, 165.1, 15.24, [("C100n", "C204", "BOOT", "SW"), ("B360A", "D203", "SW", "GND", dict(rot=270)), ("L8u2S", "L201", "SW", "+5V"), ("C47uC", "C205", "+5V", "GND"), ("C47uC", "C206", "+5V", "GND"),
                                   ("R54k9", "R207", "+5V", "FB_5V"), ("R10k2", "R208", "FB_5V", "GND"), ("R1k5", "R210", "+5V", "LED5"), ("LED_G", "D204", "LED5", "GND", dict(rot=90)), None])
    rzad(s, 33.02, 213.36, 17.78, [("R887k", "R201", "+24V", "EN_5V"), ("R76k8", "R202", "EN_5V", "GND"), ("R243k", "R203", "RT", "GND"), ("R16k9", "R204", "COMP", "CC"), ("C4n7", "C207", "CC", "GND"), ("C47p", "C208", "COMP", "GND")])
    zasil(s, "GND", 144.78, 208.28); zasil(s, "+24V", 160.02, 208.28); zasil(s, "+5V", 175.26, 208.28); zasil(s, "+3V3", 190.5, 208.28); s.flag(210.82, 208.28); s.wire(210.82, 208.28, 210.82, 213.36); pwr(s, "GND", 210.82, 213.36)
    s.section(206, 20, 406, 116, "C", "3,3 V LOGIKI I PUNKTY POMIAROWE", ["U202 zasila logikę wyłączania i izolatory. Procesor ma własne 3,3 V na FRONT05, więc jego awaria nie gasi toru wyłączania."])
    u = part(s, "AP2112K", "U202", 248.92, 66.04, side="top")
    uklad(s, u, {"1": "+5V", "2": "GND", "3": "+5V", "4": None, "5": "+3V3"}, 10.16)
    rzad(s, 294.64, 66.04, 15.24, [("C1u", "C209", "+5V", "GND"), ("C10u", "C210", "+3V3", "GND"), ("C100n", "C211", "+3V3", "GND")])
    zasil(s, "+3V3", 218.44, 91.44); zasil(s, "+5V", 231.14, 91.44); zasil(s, "GND", 243.84, 91.44)
    for i, (ref, net) in enumerate((("TP201", "+24V"), ("TP202", "+5V"), ("TP203", "+3V3"), ("TP204", "GND"))):
        tp = part(s, "TP", ref, 269.24 + 22.86 * i, 101.6, value=net, side="right", rot=0 if net == "GND" else 180); pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    s.section(276, 122, 406, 240, "D", "ZACISK ZASILANIA, WYŁĄCZANIA I RS-485", ["Patrząc od przodu, od lewej: 24 V, 0 V, plus wyłączania, W1, W2, W3,", "RS-485 A, B, 0 V magistrali (izolowane). 0 V modułu (drugi od lewej, X201-8): DWA osobne przewody w jednej tulejce,", "bo przy jego przerwie prąd modułu płynąłby przez cewki."])
    zacisk(s, "TB9S", "X201", 322.58, 170.18, ("M_0V", "M_B", "M_A", "W3", "W2", "W1", "TRIP_IN", "GND", "V_IN"), "ZASILANIE, WYŁĄCZANIE, RS-485")
    porty(s, [("V_IN", "output"), ("TRIP_IN", "output"), ("W1", "input"), ("W2", "input"), ("W3", "input"), ("M_A", "bidirectional"), ("M_B", "bidirectional"), ("M_0V", "bidirectional")], 378.46, 152.4)
    porty(s, [("F_24V", "output"), ("REV_K", "passive")], 238.76, 223.52)
    return s, BOX


def sheet_front(page):
    s = B.sheet("Taśmy do FRONT05", page)
    s.section(20, 20, 200, 240, "A", "TAŚMA SZYBKA J301", ["SPI do trzech mierników i rozkazy TRIP4, TRIP5 dla styków, z zegarem powrotnym RSCLK. Styk n = styk 21 - n na FRONT05.", "R301-R304 dopasowują linie, R321-R323: usterka frontu nie wymusi progu."])
    s.section(206, 20, 406, 240, "B", "TAŚMA WOLNA J302", ["Zasilanie procesora, I2C, wyłączanie, RS-485. Masa i 5 V leżą symetrycznie: taśma złego typu nie zwiera szyn.", "R311-R313, R318, R319: brak taśmy lub procesora w resecie = brak rozkazu wyłączenia. U301 (ok. 1,1 A) chroni +5 V przy zwarciu frontu lub taśmy."])
    ser = {"RSCLK": "R301", "D1": "R302", "D2": "R303", "IRQ0_N": "R304", "OC1_N": "R321", "OC2_N": "R322", "OC3_N": "R323"}
    for x, ref, m, v in ((99.06, "J301", J_SZYBKA, "FRONT05 J201"), (302.26, "J302", J_WOLNA, "FRONT05 J202")):
        j = part(s, "FFC20", ref, x, 88.9, value=v, side="top")
        for n, net in m.items():
            p = j.pin(n); net = net + "_F" if net in ser else net
            s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=LEFT)
        pin_net(s, j.pin("MP"), "GND", DOWN, d=2.54)
    for i, (n, r) in enumerate(ser.items()):
        vpart(s, "R4k7" if n[:2] == "OC" else "R33", r, 33.02 + 15.24 * i, 149.86, n, n + "_F")
    zasil(s, "GND", 33.02, 200.66)
    porty(s, [(n, "input" if n in ser or n.startswith("OC") else "output") for n in ("SCLK", "SDI", "CS1", "CS2", "CS3", "TRIP4", "TRIP5", "RSCLK", "IRQ0_N", "D1", "D2", "OC1_N")], 144.78, 66.04)
    rzad(s, 228.6, 157.48, 15.24, [("R24k3", "R316", "ILIM", "GND"), ("R10k", "R317", "+3V3", "FLT5"), ("C10u", "C302", "+5V", "GND"), ("C100n", "C303", "+5V", "GND"), ("C22u", "C301", "F_5V", "GND"), ("R10k", "R311", "TRIP1", "GND"), ("R10k", "R312", "TRIP2", "GND"), ("R10k", "R313", "TRIP3", "GND"), ("R10k", "R318", "TRIP4", "GND"), ("R10k", "R319", "TRIP5", "GND"), ("R4k7", "R314", "+3V3", "SCL"), ("R4k7", "R315", "+3V3", "SDA")])
    u = part(s, "TPS2553", "U301", 246.38, 210.82, side="top"); uklad(s, u, {"1": "+5V", "3": "+5V", "6": "F_5V", "4": "FLT5", "5": "ILIM", "2": "GND"}, 7.62); zasil(s, "+5V", 279.4, 203.2)
    zasil(s, "GND", 294.64, 203.2)
    porty(s, [("F_24V", "input"), ("REV_K", "passive"), ("SCL", "bidirectional"), ("SDA", "bidirectional"), ("TRIP1", "output"), ("TRIP2", "output"), ("TRIP3", "output"), ("OC2_N", "input"), ("OC3_N", "input"), ("FLT5", "output"), ("U_TXD", "output"), ("U_RXD", "input"), ("U_DE", "output")], 360.68, 66.04, per=14)
    return s, BOX


def sheet_comm(page):
    s = B.sheet("Komunikacja RS-485", page)
    s.section(20, 20, 270, 160, "A", "MAGISTRALA RS-485 (MODBUS RTU), IZOLOWANA", [
        "Układ wspólny dla wszystkich modułów EPW: U401 izoluje, U403 nadaje i odbiera, PS401 i U402 zasilają stronę magistrali. Pomyłkowe 24 V na A, B lub 0V niczego nie niszczy.",
        "Sterownik w resecie: DE = 0, magistrala wolna. J401: terminator tylko na końcach magistrali."])
    rs485(s, page * 100, "M_", 30.48, 43.18, "U_TXD", "U_RXD", "U_DE", term=None)
    s.section(276, 20, 406, 160, "B", "DO ZACISKU X201", ["Przelot i ekran kabla na listwie w szafie."])
    porty(s, [("M_A", "bidirectional"), ("M_B", "bidirectional"), ("M_0V", "bidirectional")], 325.12, 60.96)
    return s, BOX


def sheet_mpower(page):
    s = B.sheet("Zasilanie części pomiarowej", page)
    s.section(20, 20, 406, 146, "A", "ZASILANIE IZOLOWANE 5 V I 3,3 V", [
        "Część pomiarowa jest połączona z PE (GND_M), więc musi być oddzielona od 24 V i procesora. PS501: ta sama przetwornica co w torze RS-485.",
        "Pobór: 3 x 17 mA (ADE9000) + generator i izolatory ok. 30 mA = ok. 80 mA, a podczas impulsu do 2 x 40 mA na cewki K1 i K2: razem do 0,16 A z 0,2 A. U501: (5 V - 3,3 V) x 0,08 A = 0,14 W."])
    u = part(s, "F0505S", "PS501", 66.04, 76.2, side="top"); uklad(s, u, {"1": "+5V", "2": "GND", "7": "V5_M", "5": "GND_M"})
    u = part(s, "AP2112K", "U501", 137.16, 76.2, side="top"); uklad(s, u, {"1": "V5_M", "2": "GND_M", "3": "V5_M", "4": None, "5": "+3V3_M"})
    rzad(s, 187.96, 73.66, 15.24, [("C10u", "C501", "+5V", "GND"), ("C10u", "C502", "V5_M", "GND_M"), ("C1u", "C503", "V5_M", "GND_M"), ("C10u", "C504", "+3V3_M", "GND_M"), ("C10u", "C505", "+3V3_M", "GND_M"), ("C100n", "C506", "+3V3_M", "GND_M"), ("C1n_Y1", "C507", "GND", "GND_M")])
    s.lines(300.0, 62.0, ["C507: droga powrotna zakłóceń przez barierę (Y1)."], step=4.0)
    zasil(s, "+5V", 335.28, 76.2); zasil(s, "GND", 350.52, 76.2)
    s.section(20, 152, 406, 240, "B", "NADZÓR ZASILANIA: BLOKADA FAŁSZYWEGO WYŁĄCZENIA", [
        "ADE9000 po każdym włączeniu sam ustawia IRQ1 = 0 (koniec zerowania). Bez blokady wyglądałoby to jak przekroczenie prądu.",
        "U502: +3V3_M poniżej 2,93 V daje RST_M = 0 i trzyma je jeszcze ok. 200 ms. RST_M zeruje mierniki, a przez izolator także U1502, czyli kasuje WSZYSTKIE zezwolenia progu. Zezwolenia wracają dopiero, gdy program na nowo ustawi mierniki.",
        "Program przed zerowaniem programowym miernika musi najpierw zdjąć zezwolenia."])
    u = part(s, "MAX809S", "U502", 66.04, 200.66, side="top"); uklad(s, u, {"3": "+3V3_M", "1": "GND_M", "2": "RST_M"}, 7.62)
    rzad(s, 109.22, 198.12, 15.24, [("C100n", "C508", "+3V3_M", "GND_M")])
    porty(s, mport(M, M) + [("RST_M", "output"), ("V5_M", "output")], 205.74, 193.04)
    for i, net in enumerate(M):
        tp = part(s, "TP", "TP%d" % (501 + i), 279.4 + 25.4 * i, 205.74, value=net, side="right", rot=180); pin_net(s, tp.pin(1), net, UP, d=2.54)
    s.text("MASA POMIAROWA GND_M NIE JEST MASĄ 0 V", 270.0, 220.0, bold=True)
    return s, BOX


ISO_TAM = [("SCLK", "MSCLK_I"), ("SDI", "MSDI"), ("CS1", "MCS1"), ("CS2", "MCS2"), ("CS3", "MCS3"), ("GND", None)]
ISO_WR1 = [("MSCLK", "RSCLK"), ("MD1", "D1"), ("MD2", "D2"), ("MOC1_N", "OC1_N"), ("MOC2_N", "OC2_N"), ("MOC3_N", "OC3_N")]
ISO_2W = [("IN4", "MK1"), ("IN5", "MK2"), ("GND", None), ("GND", None), ("IRQ0_N", "MIRQ0_N"), ("M_RST_N", "RST_M")]     # ISO7762F: cztery kanały do części pomiarowej, dwa z powrotem


def sheet_iso(page):
    s = B.sheet("Izolacja sygnałów", page)
    s.section(20, 20, 406, 146, "A", "SPI, PRÓG PRĄDU, PRZERWANIA", [
        "Zegar SCLK wraca przez ten sam izolator co dane (RSCLK), więc opóźnienia izolatora i taśmy nie ograniczają odczytu.",
        "MD1: mierniki 1 i 2, MD2: miernik 3. W jednej chwili na jednej linii wybrany najwyżej jeden miernik.",
        "U602: stan domyślny wysoki, zanik zasilania części pomiarowej daje OC1_N-OC3_N = 1, czyli brak rozkazu. U603: stan domyślny NISKI, zanik dowolnego zasilania nie załącza K1 ani K2 i kasuje zezwolenia progu."])
    for i, (ref, lista, tam) in enumerate((("U601", ISO_TAM, True), ("U602", ISO_WR1, False), ("U603", ISO_2W, True))):
        x = 78.74 + 106.68 * i
        u = part(s, "ISO7762F" if ref == "U603" else "ISO7760", ref, x, 93.98, side="bottom")
        z1, z2 = (("+3V3", "GND"), ("+3V3_M", "GND_M")) if tam else (("+3V3_M", "GND_M"), ("+3V3", "GND"))
        m = {"1": z1[0], "8": z1[1], "16": z2[0], "9": z2[1]}
        for k, (a, b) in enumerate(lista):
            m[str(2 + k)] = a; m[str(15 - k)] = b
        uklad(s, u, m)
        vpart(s, "C100n", "C%d" % (601 + 2 * i), x + 38.1, 78.74, z1[0], z1[1]); vpart(s, "C100n", "C%d" % (602 + 2 * i), x + 38.1, 111.76, z2[0], z2[1])
    zasil(s, "+3V3", 373.38, 71.12); zasil(s, "GND", 386.08, 71.12)
    s.section(20, 152, 406, 240, "B", "STANY SPOCZYNKOWE STRONY POMIAROWEJ", ["R601 dopasowuje zegar rozdzielany na trzy mierniki."])
    rzad(s, 35.56, 190.5, 15.24, [("R33", "R601", "MSCLK_I", "MSCLK"), ("R10k", "R602", "+3V3_M", "MD1"), ("R10k", "R603", "+3V3_M", "MD2")] + [("R10k", "R%d" % (603 + k), "+3V3_M", "MOC%d_N" % k) for k in (1, 2, 3)])
    porty(s, [(a, "input") for a, _ in ISO_TAM[:5]] + [("IN4", "input"), ("IN5", "input")] + [(b, "output") for _, b in ISO_WR1] + [("IRQ0_N", "output"), ("M_RST_N", "output"), ("MSCLK", "output")] + [(b, "output") for _, b in ISO_TAM[1:5]] + [("MK1", "output"), ("MK2", "output"), ("MD1", "input"), ("MD2", "input")] + [("MOC%d_N" % k, "input") for k in (1, 2, 3)] + [("MIRQ0_N", "input"), ("RST_M", "input")] + mport(M), 208.28, 172.72, per=12, dx=66.04)
    return s, None


SZ = {1: ("SZYNY GŁÓWNE", 1, "PRZED STYCZNIKIEM"), 2: ("ODPŁYW MH", 2, "ZA STYCZNIKIEM"), 3: ("ODPŁYW WF", 2, "ZA STYCZNIKIEM")}


def sheet_set(page, k):
    n0 = page * 100; nazwa, z, gdzie = SZ[k]
    s = B.sheet("Pomiar %d: %s" % (k, nazwa.lower()), page)
    s.section(20, 20, 406, 136, "A", "%s: PRZEKŁADNIKI SCT-013-000 (100 A / 50 mA)" % nazwa, [
        "Obciążenie 2 x 5,1 Ω ze środkiem na masie (karta przekładnika: 10 Ω): 25 A daje 12,5 mA i 128 mV, zakres miernika 707 mV sk. odpowiada 139 A. Każda nóżka widzi połowę. Przy zwarciu (kA) rdzeń się nasyca i miernik pokaże za mało: zwarcia wyłączają bezpieczniki, nie EPM.",
        "Filtr 1 kΩ / 22 nF = 7,2 kHz jak w nocie producenta. BAV99 ogranicza nóżki, przy pękniętym oporniku prąd przejmują 100 Ω i BAV99, wyżej transil.",
        "Inne czujniki na tych samych polach: przekładnik .../5 A: 2 x 10 mΩ 2512 zamiast 5,1 Ω. Cewka Rogowskiego: 2 x 4,7 kΩ zamiast 5,1 Ω, zamontować dodatkowe kondensatory 22 nF (teraz przekreślone) i włączyć całkowanie w mierniku."])
    for f in range(3):
        x = 33.02 + 124.46 * f; q = n0 + 10 * (f + 1); P, N = "C%d%dP" % (k, f + 1), "C%d%dN" % (k, f + 1); L = "ABC"[f]
        s.text("FAZA L%d" % (f + 1), x + 38.0, 60.0, bold=True)
        rzad(s, x, 63.5, 13.97, [("SMF5CA", "D%d" % q, P, N, dict(rot=90)), ("RB5", "R%d" % q, P, "GND_M"), ("RB5", "R%d" % (q + 1), "GND_M", N)])
        for w, (a, zn) in enumerate(((P, "P"), (N, "N"))):
            A, I = "F%s%s" % (L, zn), "I%s%s" % (L, zn)
            rzad(s, x + 60.96 * w - (0 if w == 0 else 5.08), 97.79, 12.7, [("R100P", "R%d" % (q + 2 + w), a, A), ("C22nN", "C%d" % (q + w), A, "GND_M", dict(dnp=True)), ("R1kT", "R%d" % (q + 4 + w), A, I), ("C22nN", "C%d" % (q + 2 + w), I, "GND_M")])
            d = part(s, "BAV99", "D%d" % (q + 1 + w), x + 17.78 + 55.88 * w, 128.27, side="top"); uklad(s, d, {"3": A, "1": "GND_M", "2": "GND_M"}, 5.08)
    s.section(20, 139, 406, 242, "B", "MIERNIK ADE9000, NAPIĘCIE %s" % gdzie, [
        "IRQ1: tylko próg prądu (wartość skuteczna z okresu, co pół okresu). IRQ0: bufor przebiegów. TP: impulsy energii do kalibracji." + (" Kanał N mierzy napięcie N-PE." if k < 3 else "")])
    u = part(s, "ADE9000", "U%d" % (n0 + 1), 111.76, 198.12, side="right")
    V = "V%d" % z
    m = {"1": "+3V3_M", "27": "+3V3_M", "3": "DVO", "25": "AVO", "16": "REF", "6": "RST_M", "4": "GND_M", "5": "GND_M", "29": "MCLK%d" % k, "30": None, "31": "IQ0", "32": "MOC%d_N" % k, "33": "CF1", "34": None, "35": None, "36": None, "37": "MSCLK", "38": "MD%d" % ((k + 1) // 2), "39": "MSDI", "40": "MCS%d" % k,
         "7": "IAP", "8": "IAN", "9": "IBP", "10": "IBN", "11": "ICP", "12": "ICN", "13": V + "NP" if k < 3 else "GND_M", "14": "GND_M", "20": V + "A", "19": V + "NA", "22": V + "B", "21": V + "NB", "24": V + "C", "23": V + "NC"}
    m.update({q: "GND_M" for q in ("2", "26", "28", "15", "17", "18", "41")}); uklad(s, u, m)
    rzad(s, 177.8, 187.96, 12.7, [("C100n", "C%d" % (n0 + 1), "+3V3_M", "GND_M"), ("C10u", "C%d" % (n0 + 2), "+3V3_M", "GND_M"), ("C100n", "C%d" % (n0 + 3), "AVO", "GND_M"), ("C4u7L", "C%d" % (n0 + 4), "AVO", "GND_M"), ("C100n", "C%d" % (n0 + 5), "DVO", "GND_M"), ("C4u7L", "C%d" % (n0 + 6), "DVO", "GND_M"), ("C100n", "C%d" % (n0 + 7), "REF", "GND_M"), ("C4u7L", "C%d" % (n0 + 8), "REF", "GND_M")])
    rzad(s, 177.8, 220.98, 15.24, [("BAT54", "D%d" % (n0 + 1), "IQ0", "MIRQ0_N", dict(rot=270))])
    tp = part(s, "TP", "TP%d" % (n0 + 1), 205.74, 223.52, value="CF1", side="right", rot=180); pin_net(s, tp.pin(1), "CF1", UP, d=2.54)
    porty(s, [("C%d%d%s" % (k, f, w), "input") for f in (1, 2, 3) for w in "PN"] + [(V + w, "input") for w in ("A", "B", "C", "NA", "NB", "NC") + (("NP",) if k < 3 else ())] + [("MSCLK", "input"), ("MSDI", "input"), ("MCS%d" % k, "input"), ("MCLK%d" % k, "input"), ("RST_M", "input"), ("MD%d" % ((k + 1) // 2), "tri_state"), ("MOC%d_N" % k, "output"), ("MIRQ0_N", "output")] + mport(), 317.5, 167.64, per=13, dx=43.18)
    return s, BOX


def sheet_volt(page):
    s = B.sheet("Napięcia przed i za stycznikiem", page)
    s.section(20, 20, 406, 240, "A", "DWA POMIARY NAPIĘĆ: U1 PRZED STYCZNIKIEM GŁÓWNYM, U2 ZA NIM", [
        "Faza: 6 x 820 kΩ i 1 kΩ, podział 1:4921. 230 V daje 47 mV, 400 V na fazie przy zerwanym N daje 81 mV. Mały sygnał jest celowy: diody BAV99 przy większym zaczynają przewodzić i fałszują wynik zależnie od temperatury.",
        "Przewód N: 5 x 205 kΩ wspólne, potem cztery gałęzie 820 kΩ i 1 kΩ: po jednej dla każdej fazy i czwarta do pomiaru N-PE. Prąd wejściowy jednej fazy nie zmienia wyniku innej.",
        "Miernik liczy różnicę L - N. Wejścia (ok. 165-185 kΩ, dwa mierniki równolegle na U2) obniżają wynik najwyżej o ok. 3 %: usuwa to kalibracja każdej sztuki.",
        "Prąd do PE przy 230 V: 47 µA na fazę, przy zerwanym PE z ośmiu wejść razem najwyżej ok. 0,6 mA. W szafie bezpiecznik 0,5-1 A na każdą fazę obu pomiarów i ogranicznik przepięć przed EPM (rezystory: 1000 V na sztukę, czyli 6 kV na wejście bez zapasu)."])
    for z in (1, 2):
        for i in range(3):
            nm, V = "U%dL%d" % (z, i + 1), "V%d%s" % (z, "ABC"[i]); x = 30.48 + 25.4 * i + 137.16 * (z - 1); y = 63.5; r0 = n(page, z, i)
            s.text(nm, x + 2.0, 57.0, bold=True)
            lancuch(s, x, y, nm, V, ["R820kH"] * 6, r0)
            dol(s, x, 167.64, V, r0)
        nm = "U%dN" % z; x = 30.48 + 76.2 + 137.16 * (z - 1); r0 = n(page, z, 3)
        s.text(nm, x + 2.0, 57.0, bold=True); lancuch(s, x, 63.5, nm, "W%dN" % z, ["R205kH"] * 5, r0)
        for i in range(4):
            xx = x + 15.24 * i; V = "V%dN%s" % (z, "ABCP"[i]); q = r0 + 10 * (i + 1)
            vpart(s, "R820kH", "R%d" % (r0 + 6 + i), xx + (17.78 if i == 0 else 0) * 0, 144.78, "W%dN" % z, V)
            dol(s, xx, 167.64, V, q)
    for i, (V, q) in enumerate([("V%d%s" % (z, w), n(page, z, 0) + a) for z in (1, 2) for w, a in (("A", 0), ("B", 10), ("C", 20), ("NA", 40), ("NB", 50), ("NC", 60), ("NP", 70))]):
        d = part(s, "BAV99", "D%d" % (q + 7), 36.83 + 38.1 * (i % 7), 213.36 + 17.78 * (i // 7), side="top"); uklad(s, d, {"3": V, "1": "GND_M", "2": "GND_M"}, 2.54)
    for z in (1, 2):
        zacisk(s, "TB9HV", "X%d" % (1100 + z), 332.74, 78.74 + 45.72 * (z - 1), (("GND_M", "U1N", None, "U1L3", None, "U1L2", None, "U1L1", None) if z == 1 else (None, "GND_M", "U2N", None, "U2L3", None, "U2L2", None, "U2L1")), "NAPIĘCIA %d + PE" % z)
    porty(s, [("V%d%s" % (z, w), "output") for z in (1, 2) for w in ("A", "B", "C", "NA", "NB", "NC", "NP")] + mport(("GND_M",)), 335.28, 154.94, per=8, dx=40.64)
    s.lines(304.8, 200.0, ["UWAGA: 230/400 V na zaciskach X1101, X1102 i na rezystorach.", "Odstęp od pozostałych obwodów min. 5,5 mm, między fazami", "min. 4 mm, bez miedzi pod rezystorami.",
                           "PE (X1101-1, X1102-2): osobny przewód ochronny na każdej", "z dwóch listew, żeby zerwanie jednego nie podniosło masy."], step=4.6)
    return s, BOX


def n(page, z, i):
    return page * 100 + 100 * (z - 1) * 0 + (z - 1) * 80 + 10 * i + 1000 * 0


def lancuch(s, x, y, gora, dolna, rez, r0):
    s.label(gora, x, y - 5.08 + 2.54, rot=UP); prev = (x, y - 2.54)
    for j, key in enumerate(rez):
        r = part(s, key, "R%d" % (r0 + j + 1), x, y + 3.81 + 12.7 * j, side="right")
        a, b = sorted((r.pin(1), r.pin(2)), key=lambda q: q[1]); s.wire(*prev, *a); prev = b
    e = (x, prev[1] + 2.54); s.wire(*prev, *e); s.label(dolna, *e, rot=DOWN)


def dol(s, x, y, V, q):
    vpart(s, "R1kT", "R%d" % (q + 9), x, y, V, "GND_M"); vpart(s, "C22nN", "C%d" % (q + 7), x, y + 24.13, V, "GND_M")


def sheet_ct(page):
    s = B.sheet("Zaciski przekładników i zegar", page)
    s.section(20, 20, 270, 240, "A", "DZIEWIĘĆ PRZEKŁADNIKÓW: L1 S1 S2, L2 S1 S2, L3 S1 S2", [
        "Każda listwa to jeden odpływ: SZYNY, MH, WF. Styki K1 i K2 są na końcu pierwszej i początku drugiej listwy, oddzielone wolnym zaciskiem. Ekrany przewodów: trzy ostatnie zaciski trzeciej listwy.",
        "S1: żyła od końcówki wtyku 3,5 mm (zwykle biała), S2: od tulei (zwykle czerwona). Odwrócenie zmienia tylko znak mocy, można je poprawić w EPW Studio. W nazwach sieci P = S1, N = S2.",
        "Strzałka na przekładniku w stronę odbiorów."])
    for i in range(3):
        t = ["C%d%d%s" % (i + 1, f, w) for f in (1, 2, 3) for w in "PN"]
        t = (t + [None, "K1A", "K1B"], ["K2A", "K2B", None] + t, t + ["GND_M"] * 3)[i]
        zacisk(s, "TB9HV" if i < 2 else "TB9S", "X%d" % (page * 100 + i + 1), 81.28, 78.74 + 48.26 * i, t, ("SZYNY L1-L3, STYK K1", "STYK K2, MH L1-L3", "WF L1-L3, EKRANY")[i])
    porty(s, [("C%d%d%s" % (k, f, w), "output") for k in (1, 2, 3) for f in (1, 2, 3) for w in "PN"] + [("K%d%s" % (k, w), "passive") for k in (1, 2) for w in "AB"] + mport(("GND_M",)), 142.24, 71.12, per=13, dx=55.88)
    s.section(276, 20, 406, 240, "B", "WSPÓLNY ZEGAR", ["Generator i bufor taktują trzy mierniki: próbki się", "nie rozjeżdżają. Stałe przesunięcie początku próbkowania", "wyznacza program po każdym starcie z napięcia U2,", "wspólnego dla mierników 2 i 3 (miernik 1: z napięcia U1", "przy zamkniętym styczniku)."])
    u = part(s, "OSC24", "Y1251", 304.8, 88.9, side="top"); uklad(s, u, {"1": "+3V3_M", "4": "+3V3_M", "2": "GND_M", "3": "CKO"}, 5.08)
    u = part(s, "LVC08", "U1251", 365.76, 88.9, side="top")
    uklad(s, u, {"1": "CKO", "2": "+3V3_M", "3": "CKB1", "4": "CKO", "5": "+3V3_M", "6": "CKB2", "9": "CKO", "10": "+3V3_M", "8": "CKB3", "12": "GND_M", "13": "GND_M", "11": None, "14": "+3V3_M", "7": "GND_M"}, 5.08)
    rzad(s, 292.1, 137.16, 14.605, [("C100n", "C1251", "+3V3_M", "GND_M")] + [("R33", "R%d" % (1250 + k), "CKB%d" % k, "MCLK%d" % k) for k in (1, 2, 3)] + [("C100n", "C1252", "+3V3_M", "GND_M"), ("R10k", "R1255", "+3V3_M", "MIRQ0_N")])
    porty(s, [("MCLK%d" % k, "output") for k in (1, 2, 3)] + [("MIRQ0_N", "input")] + mport(("+3V3_M",)), 317.5, 177.8)
    return s, (20, 246, 250, 36, 5)


def sheet_styki(page):
    s = B.sheet("Styki wyłączające K1 i K2", page)
    s.section(20, 20, 270, 240, "A", "DWA STYKI ZWIERNE BEZPOTENCJAŁOWE: PODAJĄ NAPIĘCIE NA CEWKĘ STYCZNIKA", [
        "Styk 5 A / 250 V AC albo 3 A / 30 V DC (obciążenie rezystancyjne). Napięcie z zewnątrz, osobno na K1 i K2: 230 V AC albo 24 V DC.",
        "W szafie: bezpiecznik do 2 A na każdy styk oraz warystor 275 V (dla 230 V AC) albo dioda (dla 24 V DC) przy cewce stycznika.",
        "Impuls: sprzętowo najwyżej ok. 0,6 s (rozrzut 0,3-0,9 s), krótszy ustala program. Cewka, którą trzeba trzymać dłużej, potrzebuje przekaźnika z podtrzymaniem.",
        "Cewki 5 V są zasilane z części pomiarowej (+5V_M), a rozkaz przechodzi przez U603. Zanik dowolnego zasilania: styki otwarte. Bez zasilania części pomiarowej K1 i K2 nie zadziałają: wyjścia W1-W3 od niej nie zależą.",
        "Położenia styku płytka nie sprawdza. Potwierdza je pomiar U2 za stycznikiem."])
    for i in (1, 2):
        y = 91.44 + 71.12 * (i - 1)
        k = part(s, "PRZEK", "K100%d" % i, 137.16, y, side="right")
        uklad(s, k, {"A1": "V5_M", "A2": "KD%d" % i, "13": "K%dA" % i, "14": "K%dB" % i}, 5.08)
        q = part(s, "QBSS", "Q100%d" % i, 76.2, y + 15.24, side="right"); uklad(s, q, {"1": "MK%d" % i, "2": "GND_M", "3": "KD%d" % i}, 5.08)
        rzad(s, 104.14, y + 2.54, 12.7, [("BAT54", "D100%d" % i, "V5_M", "KD%d" % i, dict(rot=270))])
        rzad(s, 38.1, y + 10.16, 12.7, [("R10k", "R100%d" % i, "MK%d" % i, "GND_M")])
    rzad(s, 45.72, 210.82, 15.24, [("C10u", "C1001", "V5_M", "GND_M"), ("C100n", "C1002", "V5_M", "GND_M")])
    porty(s, [("MK1", "input"), ("MK2", "input"), ("V5_M", "input")] + [("K%d%s" % (k, w), "passive") for k in (1, 2) for w in "AB"] + mport(("GND_M",)), 215.9, 91.44, per=12)
    s.section(276, 20, 406, 240, "B", "ODSTĘPY", ["Styki K1 i K2: min. 5,5 mm do części pomiarowej,", "do 24 V i między sobą, na wszystkich warstwach.", "Między zaciskami jednego styku: min. 3 mm.", "NIEBEZPIECZNE NAPIĘCIE na X1201-8, 9 i X1202-1, 2,", "także po wyłączeniu 24 V modułu."])
    return s, BOX


def sheet_logic(page):
    n0 = page * 100
    s = B.sheet("Logika wyłączania", page)
    s.section(20, 20, 406, 156, "A", "KTÓRY PUNKT WYŁĄCZA KTÓRE WYJŚCIE", [
        "Dwie drogi do każdego wyjścia j: program (TRIPj) oraz próg prądu z miernika k (OCk) z zezwoleniem ENjk: dowolna kombinacja 3 punktów na 3 wyjścia 24 V. Każda ma własne ograniczenie czasu, więc zawieszony TRIPj = 1 nie blokuje progu.",
        "Próg liczy sam ADE9000. Raz ustawiony działa przy zawieszonym programie, ale NIE jest niezależny od miernika ani od jego nastaw: po zaniku zasilania trzeba je wpisać od nowa. IRQ1 pozostaje 0, dopóki program go nie skasuje: przy zawieszonym programie próg zadziała raz.",
        "FOj = suma OCk x ENjk.  INj = FOj x OKOj + TRIPj x OKTj.  Styki: IN4 = ENK1 x FO1 x OKO1 + TRIP4 x OKT4, IN5 = ENK2 x FO2 x OKO2 + TRIP5 x OKT5. Próg załącza więc K1 razem z W1, a K2 razem z W2, jeśli ma zezwolenie; program steruje nimi osobno."])
    u = part(s, "HC14", "U1301", 50.8, 80.01, side="top")
    uklad(s, u, {"1": "OF1", "2": "OC1", "3": "OF2", "4": "OC2", "5": "OF3", "6": "OC3", "9": "TB4", "8": "OKT4", "11": "TA1", "10": "OKO1", "13": "TA2", "12": "OKO2", "14": "+3V3", "7": "GND"})
    u = part(s, "HC14", "U1309", 50.8, 134.62, side="top")
    uklad(s, u, {"1": "TB1", "2": "OKT1", "3": "TB2", "4": "OKT2", "5": "TB3", "6": "OKT3", "9": "TA3", "8": "OKO3", "11": "FN1", "10": "FO1", "13": "TB5", "12": "OKT5", "14": "+3V3", "7": "GND"})
    bram = [("OC%d" % k, "EN%d%d" % (j, k), "FN%d" % j) for j in (1, 2, 3) for k in (1, 2, 3)] + [("NO1", "NO1", "PO1"), ("NO2", "NO2", "PO2"), ("FN3", "FN3", "FO3")]
    bram = [bram[q] for q in (0, 1, 2, 9, 3, 4, 5, 10, 6, 7, 8, 11)]      # w każdym układzie jedno wyjście i jedna bramka odwracająca
    bram += [("FO%d" % j, "OKO%d" % j, "NO%d" % j) for j in (1, 2, 3)] + [("TRIP%d" % j, "OKT%d" % j, "NT%d" % j) for j in (1, 2, 3)] + [("NO%d" % j, "NT%d" % j, "IN%d" % j) for j in (1, 2, 3)] + [("FN2", "FN2", "FO2")]
    bram += [("PO1", "ENK1", "NK1"), ("TRIP4", "OKT4", "NT4"), ("NK1", "NT4", "IN4")] + [("PO2", "ENK2", "NK2"), ("TRIP5", "OKT5", "NT5"), ("NK2", "NT5", "IN5")]
    for i, ref in enumerate(("U1302", "U1303", "U1304", "U1307", "U1308", "U1310", "U1311")):
        u = part(s, "HC03" if i < 3 else "HC00", ref, *((116.84 + 63.5 * i, 80.01) if i < 3 else (116.84 + 55.88 * (i - 3), 134.62)), side="top")
        m = {"14": "+3V3", "7": "GND"}
        for (a, b, c), (x, y, z) in zip((("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), bram[4 * i:4 * i + 4]):
            m[a], m[b], m[c] = x, y, z
        m = {**{q: "GND" for q in ("1", "2", "4", "5", "9", "10", "12", "13")}, **{q: None for q in ("3", "6", "8", "11")}, **m}
        uklad(s, u, m)
    rzad(s, 312.42, 78.74, 15.24, [("R10k", "R%d" % (n0 + 60 + j), "+3V3", "FN%d" % j) for j in (1, 2, 3)] + [("R10k", "R%d" % (n0 + 64 + i), "+3V3", q) for i, q in enumerate(("PO1", "PO2", "FO3"))])
    s.lines(300.0, 100.0, ["U1302-U1304 mają otwarty dren: wyjścia trzech bramek jednego", "wyjścia j są połączone (FNj = 0, gdy którykolwiek punkt żąda", "wyłączenia). R1361-R1366 podciągają."], step=4.5)
    s.section(20, 160, 406, 244, "B", "SPRZĘTOWE OGRANICZENIE CZASU IMPULSU, OSOBNO DLA PROGRAMU I DLA PROGU", [
        "R x C = 0,7 s: po ok. 0,6 s (rozrzut 0,3-0,9 s) dana droga wyłącza się sama. Krótszy impuls ustala program. Kolejny impuls tą samą drogą po przerwie ok. 0,6-1,2 s.",
        "R1351-R1353, C1351-C1353 (4,7 ms): krótkie IRQ1 = 0 po starcie jednego miernika nie wyłącza, gdy program zdąży je skasować."])
    rzad(s, 33.02, 187.96, 11.43, [q for (a, b, t, d) in (("FO", "TO", "TA", 0), ("TRIP", "TT", "TB", 10)) for j in ((1, 2, 3) if d == 0 else (1, 2, 3, 4, 5)) for q in (("R150k", "R%d" % (n0 + d + j), "%s%d" % (a, j), "%s%d" % (b, j)), ("C4u7L", "C%d" % (n0 + d + j), "%s%d" % (b, j), "GND"), ("R1k", "R%d" % (n0 + 30 + d + j), "%s%d" % (b, j), "%s%d" % (t, j)))])
    rzad(s, 33.02, 222.25, 11.43, [("C100n", "C%d" % (n0 + 20 + i), "+3V3", "GND") for i in range(9)] + [("R10k", "R%d" % (n0 + 20 + j), "IN%d" % j, "GND") for j in (1, 2, 3, 4, 5)] + [q for k in (1, 2, 3) for q in (("R47k", "R%d" % (n0 + 50 + k), "OC%d_N" % k, "OF%d" % k), ("C100n", "C%d" % (n0 + 50 + k), "+3V3", "OF%d" % k))])
    zasil(s, "+3V3", 381.0, 60.96); zasil(s, "GND", 393.7, 60.96)
    porty(s, [("OC%d_N" % k, "input") for k in (1, 2, 3)] + [("TRIP%d" % k, "input") for k in (1, 2, 3, 4, 5)] + [("IN%d" % j, "output") for j in (1, 2, 3, 4, 5)] + [("EN%d%d" % (j, k), "input") for j in (1, 2, 3) for k in (1, 2, 3)] + [("ENK1", "input"), ("ENK2", "input")], 320.04, 176.53, per=12, dx=43.18)
    return s, BOX


def sheet_trip(page):
    n0 = page * 100
    s = B.sheet("Wyjścia wyłączające", page)
    s.section(20, 20, 406, 136, "A", "TRZY WYJŚCIA: PLUS 24 V NA CEWKĘ WYZWALACZA", [
        "Osobny plus wyłączania TRIP+ z UPS przez własny bezpiecznik 6 A w szafie: zwarcie w zasilaniu modułu nie zabiera energii cewkom. Wspólne 0 V z modułem.",
        "U1401: 0,16 Ω na kanał, ograniczenie prądu 0,8 V x 2500 / 430 Ω = 4,7 A +-15 %. Cewki do 2,5 A na wyjście (zakres z karty): przy 24 V to co najmniej ok. 10 Ω.",
        "Pomiar prądu: I / 300 x 300 Ω, 2,5 A daje 2,5 V (pełny zakres U1501). Awarię klucza rozpoznaje FLT_T. Większa cewka: przez przekaźnik pośredni. Suma trzech wyjść naraz do 5 A. Wolne wyjście: 2,2 kΩ do 0 V, inaczej stale zgłasza przerwę."])
    u = part(s, "TPS4H160", "U1401", 83.82, 88.9, side="bottom")
    uklad(s, u, {"3": "IN1", "4": "IN2", "5": "IN3", "6": "GND", "7": "SEH", "8": "SEL", "14": "+3V3", "13": "GND", "9": "FLT_T", "10": "IS_T", "11": "CL_T", "28": "W1", "27": "W1", "26": "W2", "25": "W2", "18": "W3", "17": "W3", "16": "W4", "15": "W4",
                 "2": None, "19": None, "24": None, "20": "TRIP_V", "21": "TRIP_V", "22": "TRIP_V", "23": "TRIP_V", "1": "GND", "12": "GND", "29": "GND"})
    rzad(s, 134.62, 73.66, 15.24, [("SMCJ30CA", "D1401", "TRIP_IN", "GND", dict(rot=90)), ("SK510", "D1402", "TRIP_IN", "TRIP_V", dict(rot=90)), ("C47u", "C1401", "TRIP_V", "GND"), ("C4u7", "C1402", "TRIP_V", "GND"), ("C100n", "C1403", "TRIP_V", "GND"), ("R430", "R1401", "CL_T", "GND"), ("R300", "R1402", "IS_T", "GND"),
                                   ("R10k", "R1403", "IS_T", "M_IS"), ("C10n", "C1404", "M_IS", "GND"), ("R10k", "R1404", "+3V3", "FLT_T"), ("R10k", "R1405", "W4", "GND"), ("SMF30A", "D1403", "W1", "GND", dict(rot=270)), ("SMF30A", "D1404", "W2", "GND", dict(rot=270)), ("SMF30A", "D1405", "W3", "GND", dict(rot=270))])
    zasil(s, "+3V3", 134.62, 104.14); zasil(s, "GND", 147.32, 104.14)
    s.section(20, 142, 406, 240, "B", "KONTROLA CEWKI I NAPIĘCIA WYŁĄCZANIA", [
        "R1411-R1413 podają ok. 1 mA przez cewkę: cewka sprawna trzyma wyjście blisko 0 V, przerwa podnosi je do 24 V. Prąd 1 mA nie pobudza wyzwalacza; na czułe wejście elektroniczne (przekaźnik, PLC) sprawdzić próg.",
        "Podczas impulsu ten sam pomiar potwierdza, że napięcie na cewkę naprawdę wyszło. Dzielniki 10 / 160: 30 V daje 1,9 V. M_TRIP pilnuje plusa wyłączania."])
    rzad(s, 35.56, 182.88, 15.24, [q for j in (1, 2, 3) for q in (("R22k", "R%d" % (1410 + j), "TRIP_V", "W%d" % j), ("R150k", "R%d" % (1420 + j), "W%d" % j, "O_W%d" % j), ("R10k", "R%d" % (1430 + j), "O_W%d" % j, "GND"), ("C100n", "C%d" % (1410 + j), "O_W%d" % j, "GND"))]
         + [("R150k", "R1424", "TRIP_V", "M_TRIP"), ("R10k", "R1434", "M_TRIP", "GND"), ("C100n", "C1414", "M_TRIP", "GND")])
    porty(s, [("IN1", "input"), ("IN2", "input"), ("IN3", "input"), ("SEL", "input"), ("SEH", "input"), ("FLT_T", "output"), ("TRIP_IN", "input"), ("W1", "output"), ("W2", "output"), ("W3", "output"), ("O_W1", "output"), ("O_W2", "output"), ("O_W3", "output"), ("M_TRIP", "output"), ("M_IS", "output")], 281.94, 175.26, per=8)
    return s, BOX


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
        "ENjk = 1: punkt k wyłącza wyjście Wj. ENK1, ENK2: próg W1, W2 zamyka też styk K1, K2. Po starcie i po zaniku zasilania pomiaru (M_RST_N = 0) linie U1502 są wejściami, a RN trzymają zero:",
        "próg jest wyłączony, dopóki program nie ustawi mierników i zezwoleń.",
        "PROGRAM: po zerowaniu rejestry wyjść U1502 mają same jedynki, więc NAJPIERW zapisać zera do wyjść, POTEM ustawić kierunek.",
        "Kierunek czytać co obieg: same jedynki znaczą, że było zerowanie i ochrona jest wyłączona.",
        "Zawieszenie programu zezwoleń nie kasuje. SEL, SEH: pomiar prądu wyjść, FLT_T: usterka klucza, FLT5 = 0: zwarcie 5 V na froncie."])
    u = part(s, "TCA9539", "U1502", 256.54, 91.44, side="top")
    E = [q for j in (1, 2, 3) for q in ["EN%d%d" % (j, k) for k in (1, 2, 3)] + [("ENK1", "ENK2", "WOLNE")[j - 1]]] + ["SEL", "SEH", "FLT_T", "FLT5"]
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
    porty(s, [("EN%d%d" % (j, k), "output") for j in (1, 2, 3) for k in (1, 2, 3)] + [("ENK1", "output"), ("ENK2", "output")] + [("SEL", "output"), ("SEH", "output"), ("FLT_T", "input"), ("FLT5", "input")], 363.22, 66.04, per=16)
    return s, BOX


def root_sheet(uuids_out):
    s = Sheet("EPM01 - moduł pomiarowy i wyłączający EPW EPM", B.proj, rev=B.rev, date="2026-12-30", comments=B.comments(1, "Spis, schemat blokowy, zasady"), refbase=1)
    s.text("EPW EPM", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - płytka EPM01 rewizja %s: napięcia przed i za stycznikiem, 3 punkty prądowe, 3 wyjścia 24 V i 2 styki; procesor i diody na płytce FRONT05" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "PRZEZNACZENIE I ZASADY", [
        "Miernik i nadzór rozdzielnicy EG: szyny główne, odpływ MH, odpływ WF.",
        "Trzy ADE9000 liczą U, I, P, Q, S, PF, f i energie; przebiegi 8 kS/s do oscyloskopu.",
        "Przekładniki SCT-013-000 100 A / 50 mA, 9 sztuk. Prąd N liczony z sumy faz.",
        "Porównanie U1 i U2 pokazuje, czy stycznik główny naprawdę załączył albo się skleił.",
        "Różnica szyny - MH - WF = pobór obwodów EG.",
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
    block(212, 80, 262, 94, "3 x 3 PRĄDY", "arkusz 12")
    block(280, 68, 328, 82, "3 x ADE9000", "arkusze 7-9")
    block(346, 68, 402, 82, "IZOLACJA, FRONT05", "arkusze 6 i 3")
    block(346, 100, 402, 114, "LOGIKA WYŁĄCZANIA", "arkusz 13")
    block(346, 128, 402, 142, "3 WYJŚCIA + 2 STYKI", "arkusze 14 i 10")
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


def build():
    return B.build(root_sheet, [sheet_power, sheet_front, sheet_comm, sheet_mpower, sheet_iso] + [lambda p, k=k: sheet_set(p, k) for k in (1, 2, 3)] + [sheet_styki, sheet_volt, sheet_ct, sheet_logic, sheet_trip, sheet_aux])


if __name__ == "__main__":
    build()
