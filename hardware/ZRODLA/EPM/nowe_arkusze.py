def sheet_mpower(page):
    s = B.sheet("Zasilanie części pomiarowej", page)
    s.section(20, 20, 406, 146, "A", "ZASILANIE IZOLOWANE 5 V I 3,3 V", [
        "Część pomiarowa jest połączona z PE (GND_M), więc musi być oddzielona od 24 V i procesora. PS501: ta sama przetwornica co w torze RS-485.",
        "Pobór z karty: 4 x 17 mA (ADE9000) + generator i izolatory ok. 30 mA = ok. 0,1 A z 0,2 A. U501: (5 V - 3,3 V) x 0,1 A = 0,17 W."])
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
    porty(s, mport(M, M) + [("RST_M", "output")], 205.74, 193.04)
    for i, net in enumerate(M):
        tp = part(s, "TP", "TP%d" % (501 + i), 279.4 + 25.4 * i, 205.74, value=net, side="right", rot=180); pin_net(s, tp.pin(1), net, UP, d=2.54)
    s.text("MASA POMIAROWA GND_M NIE JEST MASĄ 0 V", 270.0, 220.0, bold=True)
    return s, BOX


ISO_TAM = [("SCLK", "MSCLK_I"), ("SDI", "MSDI"), ("CS1", "MCS1"), ("CS2", "MCS2"), ("CS3", "MCS3"), ("CS4", "MCS4")]
ISO_WR1 = [("MSCLK", "RSCLK"), ("MD1", "D1"), ("MD2", "D2"), ("MOC1_N", "OC1_N"), ("MOC2_N", "OC2_N"), ("MOC3_N", "OC3_N")]
ISO_WR2 = [("MOC4_N", "OC4_N"), ("MIRQ0_N", "IRQ0_N"), ("RST_M", "M_RST_N"), ("+3V3_M", None), ("+3V3_M", None), ("+3V3_M", None)]


def sheet_iso(page):
    s = B.sheet("Izolacja sygnałów", page)
    s.section(20, 20, 406, 146, "A", "SPI, PRÓG PRĄDU, PRZERWANIA", [
        "Zegar SCLK wraca przez ten sam izolator co dane (RSCLK), więc opóźnienia izolatora i taśmy nie ograniczają odczytu.",
        "MD1: mierniki 1 i 2, MD2: mierniki 3 i 4. W jednej chwili na jednej linii wybrany najwyżej jeden miernik.",
        "Stan domyślny wyjść jest wysoki: zanik zasilania części pomiarowej daje OC1_N-OC4_N = 1, czyli brak rozkazu wyłączenia."])
    for i, (ref, lista, tam) in enumerate((("U601", ISO_TAM, True), ("U602", ISO_WR1, False), ("U603", ISO_WR2, False))):
        x = 78.74 + 106.68 * i
        u = part(s, "ISO7760", ref, x, 93.98, side="bottom")
        z1, z2 = (("+3V3", "GND"), ("+3V3_M", "GND_M")) if tam else (("+3V3_M", "GND_M"), ("+3V3", "GND"))
        m = {"1": z1[0], "8": z1[1], "16": z2[0], "9": z2[1]}
        for k, (a, b) in enumerate(lista):
            m[str(2 + k)] = a; m[str(15 - k)] = b
        uklad(s, u, m)
        vpart(s, "C100n", "C%d" % (601 + 2 * i), x + 38.1, 78.74, z1[0], z1[1]); vpart(s, "C100n", "C%d" % (602 + 2 * i), x + 38.1, 111.76, z2[0], z2[1])
    zasil(s, "+3V3", 373.38, 71.12); zasil(s, "GND", 386.08, 71.12)
    s.section(20, 152, 406, 240, "B", "STANY SPOCZYNKOWE STRONY POMIAROWEJ", ["R601 dopasowuje zegar rozdzielany na cztery mierniki."])
    rzad(s, 35.56, 190.5, 15.24, [("R33", "R601", "MSCLK_I", "MSCLK"), ("R10k", "R602", "+3V3_M", "MD1"), ("R10k", "R603", "+3V3_M", "MD2")] + [("R10k", "R%d" % (603 + k), "+3V3_M", "MOC%d_N" % k) for k in (1, 2, 3, 4)])
    porty(s, [(a, "input") for a, _ in ISO_TAM] + [(b, "output") for _, b in ISO_WR1] + [(b, "output") for _, b in ISO_WR2[:3]] + [("MSCLK", "output")] + [(b, "output") for _, b in ISO_TAM[1:]] + [("MD1", "input"), ("MD2", "input")] + [("MOC%d_N" % k, "input") for k in (1, 2, 3, 4)] + [("MIRQ0_N", "input"), ("RST_M", "input")] + mport(M), 208.28, 172.72, per=12, dx=66.04)
    return s, None


SZ = {1: ("SZYNY GŁÓWNE", 1, "PRZED STYCZNIKIEM"), 2: ("ODPŁYW MH", 2, "ZA STYCZNIKIEM"), 3: ("ODPŁYW WF", 2, "ZA STYCZNIKIEM"), 4: ("OBWODY EG", 2, "ZA STYCZNIKIEM")}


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
        "Miernik liczy różnicę L - N. Wejścia (ok. 165-185 kΩ, trzy mierniki równolegle na U2) obniżają wynik najwyżej o ok. 3 %: usuwa to kalibracja każdej sztuki.",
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
        zacisk(s, "TB9HV", "X%d" % (1100 + z), 332.74, 78.74 + 45.72 * (z - 1), (("GND_M", "U1N", None, "U1L1", None, "U1L2", None, "U1L3", None) if z == 1 else (None, "U2L3", None, "U2L2", None, "U2L1", None, "U2N", "GND_M")), "NAPIĘCIA %d + PE" % z)
    porty(s, [("V%d%s" % (z, w), "output") for z in (1, 2) for w in ("A", "B", "C", "NA", "NB", "NC", "NP")] + mport(("GND_M",)), 335.28, 154.94, per=8, dx=40.64)
    s.lines(304.8, 200.0, ["UWAGA: 230/400 V na zaciskach X1101, X1102 i na rezystorach.", "Odstęp od pozostałych obwodów min. 5,5 mm, między fazami", "min. 4 mm, bez miedzi pod rezystorami.",
                           "PE (X1101-1, X1102-9): osobny przewód ochronny na każdej", "z dwóch listew, żeby zerwanie jednego nie podniosło masy."], step=4.6)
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
    s.section(20, 20, 270, 240, "A", "DWANAŚCIE PRZEKŁADNIKÓW, PO DWA ZACISKI", [
        "Każda listwa: trzy fazy jednego odpływu i jedna faza obwodów EG. Ekrany przewodów: zacisk 1 pierwszej listwy, zacisk 9 dwóch pozostałych.",
        "P: żyła od końcówki wtyku 3,5 mm (zwykle biała), N: od tulei (zwykle czerwona). Odwrócenie zmienia tylko znak mocy, można je poprawić w EPW Studio.",
        "Strzałka na przekładniku w stronę odbiorów."])
    for i in range(3):
        t = ["C%d%d%s" % (i + 1, f, w) for f in (1, 2, 3) for w in "PN"] + ["C4%d%s" % (i + 1, w) for w in "PN"]
        t = ["GND_M"] + t if i == 0 else t + ["GND_M"]
        zacisk(s, "TB9S", "X%d" % (page * 100 + i + 1), 81.28, 78.74 + 48.26 * i, t, "%s L1-L3, EG L%d" % (("SZYNY", "MH", "WF")[i], i + 1))
    porty(s, [("C%d%d%s" % (k, f, w), "output") for k in (1, 2, 3, 4) for f in (1, 2, 3) for w in "PN"] + mport(("GND_M",)), 142.24, 71.12, per=13, dx=55.88)
    s.section(276, 20, 406, 240, "B", "WSPÓLNY ZEGAR", ["Generator i bufor 1:4 taktują cztery mierniki: próbki się", "nie rozjeżdżają. Stałe przesunięcie początku próbkowania", "wyznacza program po każdym starcie z napięcia U2,", "wspólnego dla mierników 2-4 (miernik 1: z napięcia U1", "przy zamkniętym styczniku)."])
    u = part(s, "OSC24", "Y1251", 304.8, 88.9, side="top"); uklad(s, u, {"1": "+3V3_M", "4": "+3V3_M", "2": "GND_M", "3": "CKO"}, 5.08)
    u = part(s, "LVC08", "U1251", 365.76, 88.9, side="top")
    uklad(s, u, {"1": "CKO", "2": "+3V3_M", "3": "CKB1", "4": "CKO", "5": "+3V3_M", "6": "CKB2", "9": "CKO", "10": "+3V3_M", "8": "CKB3", "12": "CKO", "13": "+3V3_M", "11": "CKB4", "14": "+3V3_M", "7": "GND_M"}, 5.08)
    rzad(s, 292.1, 137.16, 14.605, [("C100n", "C1251", "+3V3_M", "GND_M")] + [("R33", "R%d" % (1250 + k), "CKB%d" % k, "MCLK%d" % k) for k in (1, 2, 3, 4)] + [("C100n", "C1252", "+3V3_M", "GND_M"), ("R10k", "R1255", "+3V3_M", "MIRQ0_N")])
    porty(s, [("MCLK%d" % k, "output") for k in (1, 2, 3, 4)] + [("MIRQ0_N", "input")] + mport(("+3V3_M",)), 317.5, 177.8)
    return s, (20, 246, 250, 36, 5)


def sheet_logic(page):
    n0 = page * 100
    s = B.sheet("Logika wyłączania", page)
    s.section(20, 20, 406, 156, "A", "KTÓRY PUNKT WYŁĄCZA KTÓRE WYJŚCIE", [
        "Dwie drogi do każdego wyjścia j: program (TRIPj) oraz próg prądu z miernika k (OCk) z zezwoleniem ENjk: dowolna kombinacja 4 punktów na 3 wyjścia. Każda ma własne ograniczenie czasu, więc zawieszony TRIPj = 1 nie blokuje progu.",
        "Próg liczy sam ADE9000. Raz ustawiony działa przy zawieszonym programie, ale NIE jest niezależny od miernika ani od jego nastaw: po zaniku zasilania trzeba je wpisać od nowa. IRQ1 pozostaje 0, dopóki program go nie skasuje: przy zawieszonym programie próg zadziała raz.",
        "FOj = suma OCk x ENjk.  INj = FOj x OKOj + TRIPj x OKTj."])
    u = part(s, "HC14", "U1301", 50.8, 80.01, side="top")
    uklad(s, u, {"1": "OF1", "2": "OC1", "3": "OF2", "4": "OC2", "5": "OF3", "6": "OC3", "9": "OF4", "8": "OC4", "11": "TA1", "10": "OKO1", "13": "TA2", "12": "OKO2", "14": "+3V3", "7": "GND"})
    u = part(s, "HC14", "U1309", 50.8, 134.62, side="top")
    uklad(s, u, {"1": "TB1", "2": "OKT1", "3": "TB2", "4": "OKT2", "5": "TB3", "6": "OKT3", "9": "TA3", "8": "OKO3", "11": "FN1", "10": "FO1", "13": "FN2", "12": "FO2", "14": "+3V3", "7": "GND"})
    bram = [("OC%d" % k, "EN%d%d" % (j, k), "FN%d" % j) for j in (1, 2, 3) for k in (1, 2, 3, 4)]
    bram += [("FO%d" % j, "OKO%d" % j, "NO%d" % j) for j in (1, 2, 3)] + [("TRIP%d" % j, "OKT%d" % j, "NT%d" % j) for j in (1, 2, 3)] + [("NO%d" % j, "NT%d" % j, "IN%d" % j) for j in (1, 2, 3)] + [("FN3", "FN3", "FO3")] + [("GND", "GND", None)] * 2
    for i, ref in enumerate(("U1302", "U1303", "U1304", "U1307", "U1308", "U1310")):
        u = part(s, "HC03" if i < 3 else "HC00", ref, *((116.84 + 63.5 * i, 80.01) if i < 3 else (116.84 + 63.5 * (i - 3), 134.62)), side="top")
        m = {"14": "+3V3", "7": "GND"}
        for (a, b, c), (x, y, z) in zip((("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), bram[4 * i:4 * i + 4]):
            m[a], m[b], m[c] = x, y, z
        uklad(s, u, m)
    rzad(s, 312.42, 78.74, 15.24, [("R10k", "R%d" % (n0 + 60 + j), "+3V3", "FN%d" % j) for j in (1, 2, 3)])
    s.lines(300.0, 100.0, ["U1302-U1304 mają otwarty dren: wyjścia czterech bramek jednego", "wyjścia j są połączone (FNj = 0, gdy którykolwiek punkt żąda", "wyłączenia). R1361-R1363 podciągają."], step=4.5)
    s.section(20, 160, 406, 244, "B", "SPRZĘTOWE OGRANICZENIE CZASU IMPULSU, OSOBNO DLA PROGRAMU I DLA PROGU", [
        "R x C = 0,7 s: po ok. 0,6 s (rozrzut 0,3-0,9 s) dana droga wyłącza się sama. Krótszy impuls ustala program. Kolejny impuls tą samą drogą po przerwie ok. 0,6-1,2 s.",
        "R1351-R1354, C1351-C1354 (4,7 ms): krótkie IRQ1 = 0 po starcie jednego miernika nie wyłącza, gdy program zdąży je skasować."])
    rzad(s, 33.02, 187.96, 11.43, [q for (a, b, t, d) in (("FO", "TO", "TA", 0), ("TRIP", "TT", "TB", 10)) for j in (1, 2, 3) for q in (("R150k", "R%d" % (n0 + d + j), "%s%d" % (a, j), "%s%d" % (b, j)), ("C4u7L", "C%d" % (n0 + d + j), "%s%d" % (b, j), "GND"), ("R1k", "R%d" % (n0 + 30 + d + j), "%s%d" % (b, j), "%s%d" % (t, j)))])
    rzad(s, 33.02, 222.25, 11.43, [("C100n", "C%d" % (n0 + 20 + i), "+3V3", "GND") for i in range(8)] + [("R10k", "R%d" % (n0 + 20 + j), "IN%d" % j, "GND") for j in (1, 2, 3)] + [q for k in (1, 2, 3, 4) for q in (("R47k", "R%d" % (n0 + 50 + k), "OC%d_N" % k, "OF%d" % k), ("C100n", "C%d" % (n0 + 50 + k), "+3V3", "OF%d" % k))])
    zasil(s, "+3V3", 381.0, 60.96); zasil(s, "GND", 393.7, 60.96)
    porty(s, [("OC%d_N" % k, "input") for k in (1, 2, 3, 4)] + [("TRIP%d" % k, "input") for k in (1, 2, 3)] + [("IN%d" % j, "output") for j in (1, 2, 3)] + [("EN%d%d" % (j, k), "input") for j in (1, 2, 3) for k in (1, 2, 3, 4)], 264.16, 184.15, per=6, dx=39.37)
    return s, BOX


