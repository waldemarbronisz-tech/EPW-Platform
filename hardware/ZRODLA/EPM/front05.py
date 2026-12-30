"""Generator schematu FRONT05 rev. D - procesor, Ethernet, pamięć i diody EPW EPM. Płytka pod pokrywą D9MG, dwie taśmy FFC 20 do EPM01."""
import json
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, porty, pwr, rzad, sheet_symbol, uklad, vpart, zasil
from parts import J_SZYBKA, J_WOLNA

B = Board("FRONT05", "D.1", "EPW EPM: procesor, Ethernet i diody", [
    ("01_tasmy_zasilanie", "Taśmy i zasilanie", 2), ("02_procesor", "Procesor", 3), ("03_ethernet", "Ethernet", 4), ("04_pamieci_nastawy", "Pamięci, adres, watchdog", 5), ("05_diody", "Diody", 6)])
BOX = (20, 246, 250, 36, 5)

# sygnał: (nóżka, kierunek, funkcja z listy KiCada albo GPIO)
PINMAP = {
    "SCLK": ("PE12", "output", "SPI4_SCK"), "SDI": ("PE14", "output", "SPI4_MOSI"), "CS1": ("PE8", "output", "GPIO"), "CS2": ("PE9", "output", "GPIO"), "CS3": ("PE10", "output", "GPIO"),
    "IRQ0_N": ("PC7", "input", "GPIO"),
    "D1": ("PD7", "input", "SPI1_MOSI"), "D2": ("PB15", "input", "SPI2_MOSI"),
    "MTRIP1": ("PE15", "output", "GPIO"), "MTRIP2": ("PD5", "output", "GPIO"), "MTRIP3": ("PD10", "output", "GPIO"), "MTRIP4": ("PC6", "output", "GPIO"), "MTRIP5": ("PD6", "output", "GPIO"),
    "OC1_N": ("PD14", "input", "GPIO"), "OC2_N": ("PD15", "input", "GPIO"), "OC3_N": ("PE13", "input", "GPIO"),
    "SCL": ("PB8", "bidirectional", "I2C1_SCL"), "SDA": ("PB9", "bidirectional", "I2C1_SDA"), "U_TXD": ("PA9", "output", "USART1_TX"), "U_RXD": ("PA10", "input", "USART1_RX"), "U_DE": ("PA12", "output", "USART1_DE"),
    "E_REF": ("PA1", "input", "ETH_REF_CLK"), "E_MDIO": ("PA2", "bidirectional", "ETH_MDIO"), "E_CRS": ("PA7", "input", "ETH_CRS_DV"), "E_MDC": ("PC1", "output", "ETH_MDC"), "E_RX0": ("PC4", "input", "ETH_RXD0"), "E_RX1": ("PC5", "input", "ETH_RXD1"),
    "E_TXEN": ("PB11", "output", "ETH_TX_EN"), "E_TX0": ("PB12", "output", "ETH_TXD0"), "E_TX1": ("PB13", "output", "ETH_TXD1"), "E_RST": ("PD0", "output", "GPIO"),
    "Q_CLK": ("PB2", "output", "OCTOSPIM_P1_CLK"), "Q_CS": ("PE11", "output", "OCTOSPIM_P1_NCS"), "Q_IO0": ("PD11", "bidirectional", "OCTOSPIM_P1_IO0"), "Q_IO1": ("PD12", "bidirectional", "OCTOSPIM_P1_IO1"), "Q_IO2": ("PE2", "bidirectional", "OCTOSPIM_P1_IO2"), "Q_IO3": ("PD13", "bidirectional", "OCTOSPIM_P1_IO3"),
    "SD_D0": ("PC8", "bidirectional", "SDMMC1_D0"), "SD_CK": ("PC12", "output", "SDMMC1_CK"), "SD_CMD": ("PD2", "bidirectional", "SDMMC1_CMD"), "SD_DET": ("PD4", "input", "GPIO"),
    "F_SCK": ("PA5", "output", "SPI6_SCK"), "F_SDI": ("PB5", "output", "SPI6_MOSI"),
    "LED_RUN": ("PE0", "output", "GPIO"), "LED_TX": ("PE1", "output", "GPIO"), "LED_RX": ("PB6", "output", "GPIO"), "LED_ERR": ("PB7", "output", "GPIO"),
    "WD_KICK": ("PE7", "output", "GPIO"), "WD_OK": ("PD1", "input", "GPIO"),
    "ADDR0": ("PC0", "input", "GPIO"), "ADDR1": ("PA0", "input", "GPIO"), "ADDR2": ("PA3", "input", "GPIO"), "ADDR3": ("PA4", "input", "GPIO"), "ADDR4": ("PA6", "input", "GPIO"), "ADDR5": ("PB0", "input", "GPIO"), "ADDR6": ("PB1", "input", "GPIO"), "CFG": ("PB10", "input", "GPIO")}
RSCLK = {"PB3": "SPI1_SCK", "PD3": "SPI2_SCK"}     # zegar powrotny na dwa odbiorniki podrzędne


def sheet_ffc(page):
    s = B.sheet("Taśmy i zasilanie", page)
    s.section(20, 20, 270, 160, "A", "TAŚMY Z EPM01", ["Złącza od spodu, taśma typu A: styk n = styk 21 - n na EPM01 (J201 do J301, J202 do J302).", "R201-R205 dopasowują linie wychodzące."])
    ser = {"SCLK": "R201", "SDI": "R202", "CS1": "R203", "CS2": "R204", "CS3": "R205"}
    zam = {"F_5V": "+5V", "RSCLK": "RSCLK_T"}
    for x, ref, m, v in ((76.2, "J201", J_SZYBKA, "EPM01 J301"), (134.62, "J202", J_WOLNA, "EPM01 J302")):
        j = part(s, "FFC20", ref, x, 78.74, value=v, side="top")
        for n, net in m.items():
            p = j.pin(21 - n); net = net + "_F" if net in ser else zam.get(net, net)
            s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=LEFT)
        pin_net(s, j.pin("MP"), "GND", DOWN, d=2.54)
    rzad(s, 33.02, 137.16, 15.24, [("R33", r, n, n + "_F") for n, r in ser.items()] + [("R33", "R%d" % (207 + i), "RSCLK_T", "RSCLK%d" % (i + 1)) for i in range(2)] + [("R100k", "R210", "U_DE", "GND")])
    zasil(s, "GND", 187.96, 129.54); zasil(s, "+5V", 200.66, 129.54); zasil(s, "+3V3", 213.36, 129.54)
    wej = [(n, "input") for n in ("SCLK", "SDI", "CS1", "CS2", "CS3", "TRIP1", "TRIP2", "TRIP3", "TRIP4", "TRIP5", "U_TXD", "U_DE")] + [("SCL", "bidirectional"), ("SDA", "bidirectional")] + [(n, "output") for n in ("RSCLK1", "RSCLK2", "D1", "D2", "IRQ0_N", "OC1_N", "OC2_N", "OC3_N", "U_RXD", "F_24V")] + [("REV_K", "passive")]
    porty(s, wej, 185.42, 53.34, per=13, dx=45.72)
    s.section(276, 20, 406, 160, "B", "3,3 V DLA PROCESORA", ["U201 (TLV62569, 1,5 MHz): 0,6 V x (1 + 45,3k / 10k) = 3,32 V.", "Pobór ok. 0,6 A (procesor 0,35 A, Ethernet 0,12 A, karta", "0,1 A), dopuszczalne 2 A."])
    u = part(s, "TLV62569", "U201", 332.74, 73.66, side="top"); uklad(s, u, {"1": "+5V", "2": "GND", "3": "SW3", "4": "+5V", "5": "FB3"})
    rzad(s, 287.02, 116.84, 13.97, [("C10u", "C201", "+5V", "GND"), ("C10u", "C202", "+5V", "GND"), ("L2u2", "L201", "SW3", "+3V3"), ("C22u", "C203", "+3V3", "GND"), ("C22u", "C204", "+3V3", "GND"), ("R45k3", "R211", "+3V3", "FB3"), ("R10k", "R212", "FB3", "GND"), ("C22p", "C205", "+3V3", "FB3")])
    for i, (ref, net) in enumerate((("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"))):
        tp = part(s, "TP", ref, 294.64 + 25.4 * i, 147.32, value=net, side="right", rot=0 if net == "GND" else 180); pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    s.section(20, 166, 406, 240, "C", "UWAGI", [
        "Procesor jest na tej płytce, a cały tor wyłączania na EPM01: wyjęta taśma, zawieszony program albo zwarcie 3,3 V procesora nie wyłącza sprzętowego progu prądu.",
        "RSCLK: zegar wracający razem z danymi. SPI4 nadaje zegar i rozkazy; SPI1 odbiera dane mierników 1 i 2, SPI2 miernika 3, jako układy podrzędne z zegarem RSCLK. Dwa mierniki można czytać naraz.",
        "Długość taśmy do 15 cm. Zegar SPI 8-16 MHz (układ dopuszcza 20 MHz), tryb SPI sprawdzić w karcie. Potrzeba: 14 kanałów x 8 kS/s x 32 bity = 3,6 Mb/s na linię. Odbiorniki SPI1 i SPI2 nie mają NSS: program zeruje je przed każdą ramką."])
    return s, BOX


def sheet_mcu(page):
    s = B.sheet("Procesor", page)
    s.section(20, 20, 250, 240, "A", "STM32H723VGT6", ["Cortex-M7 550 MHz, 1 MB Flash, 564 kB RAM. Kwarc 25 MHz. Przebiegi: 21 kanałów x 8 kS/s x 2 bajty = 336 kB/s, okno w PSRAM (ark. 5), ciągły strumień po Ethernecie."])
    u = part(s, "STM32H723", "U301", 137.16, 139.7, side="top")
    gdzie = {v[0]: k for k, v in PINMAP.items()}; gdzie.update({"PB3(JTDO": "RSCLK1", "PD3": "RSCLK2", "PH0": "OSC_IN", "PH1": "OSC_OUT", "PA13(JTMS": "SWDIO", "PA14(JTCK": "SWCLK", "NRST": "NRST", "BOOT0": "BOOT0"})
    zas = {"VDD": "+3V3", "VSS": "GND", "VSSA": "GND", "VBAT": "+3V3", "VDDA": "VDDA", "VREF+": "VDDA"}
    m = {}
    for num, p in u.pins.items():
        nm = p["name"]; kr = nm.split("/")[0].strip()
        if kr in zas:
            m[num] = zas[kr]
        elif nm.startswith("VCAP"):
            m[num] = "VCAP%s" % num
        else:
            m[num] = gdzie.get(kr, gdzie.get(kr.split("(")[0], gdzie.get(kr.replace("_C", ""), None)))
    uklad(s, u, m, 7.62)
    nieuz = set(gdzie.values()) - {v for v in m.values() if v}
    if nieuz:
        raise SystemExit("sygnały bez nóżki: %s" % nieuz)
    s.section(256, 20, 406, 240, "B", "ZASILANIE, ZEGAR, PROGRAMOWANIE", ["100 nF przy każdym VDD i VBAT, C306, C307: rdzeń 1,2 V (VCAP), 2 x 2,2 µF."])
    rzad(s, 266.7, 58.42, 12.7, [("C100n", "C%d" % (301 + i), "+3V3", "GND") for i in range(5)] + [("C2u2L", "C306", "VCAP48", "GND"), ("C2u2L", "C307", "VCAP73", "GND"), ("C10u", "C308", "+3V3", "GND"), ("C10u", "C309", "+3V3", "GND"), ("C100n", "C310", "+3V3", "GND")])
    rzad(s, 266.7, 96.52, 12.7, [("FB", "L301", "+3V3", "VDDA"), ("C1u", "C311", "VDDA", "GND"), ("C100n", "C312", "VDDA", "GND"), ("C100n", "C313", "NRST", "GND"), ("R10k", "R301", "BOOT0", "GND"), ("C12p", "C314", "OSC_IN", "GND"), ("C12p", "C315", "OSC_OUT", "GND")])
    q = part(s, "XTAL25", "Y301", 373.38, 93.98, side="top"); uklad(s, q, {"1": "OSC_IN", "2": "GND", "3": "OSC_OUT", "4": "GND"}, 2.54)
    j = part(s, "SWD5", "J301", 287.02, 124.46, value="SWD", side="right")
    for n, net in ((1, "+3V3"), (2, "SWDIO"), (3, "SWCLK"), (4, "NRST"), (5, "GND")):
        p = j.pin(n); s.wire(*p, p[0] - 7.62, p[1]); s.label(net, p[0] - 7.62, p[1], rot=LEFT)
    zasil(s, "+3V3", 317.5, 121.92); zasil(s, "GND", 332.74, 121.92)
    lst = [(k, v[1]) for k, v in PINMAP.items()] + [("RSCLK%d" % i, "input") for i in (1, 2)]
    porty(s, lst, 279.4, 157.48, per=16, dx=30.48)
    return s, None


def sheet_eth(page):
    s = B.sheet("Ethernet", page)
    s.section(20, 20, 406, 240, "A", "ETHERNET 10/100: PRZEBIEGI, MODBUS TCP, SYNCHRONIZACJA CZASU PTP", [
        "U401 pracuje z własnym kwarcem 25 MHz i podaje procesorowi zegar 50 MHz (REFCLKO; R402 ściąga nINTSEL do zera). REGOFF = 0: wewnętrzny stabilizator 1,2 V włączony. MODE = 111 z wewnętrznych podciągnięć: wszystkie tryby, autonegocjacja.",
        "PTP w procesorze synchronizuje kilka EPM; dokładność sprawdzić na prototypie. Miejsce gniazda w obudowie (bok frontu nad zaciskami) ustalić przy płytce, po pomiarze D9MG."])
    u = part(s, "LAN8742", "U401", 116.84, 101.6, side="top")
    uklad(s, u, {"1": "+3V3E", "2": "E_LED2", "3": "E_LED1", "4": "XO", "5": "XI", "6": "VDDCR", "7": "E_RX1", "8": "E_RX0", "9": "+3V3E", "10": None, "11": "E_CRS", "12": "E_MDIO", "13": "E_MDC", "14": "E_REF_S", "15": "E_RST", "16": "E_TXEN", "17": "E_TX0", "18": "E_TX1", "19": "+3V3E",
                 "20": "TXN", "21": "TXP", "22": "RXN", "23": "RXP", "24": "RBIAS", "25": "GND"})
    q = part(s, "XTAL25", "Y401", 48.26, 137.16, side="top"); uklad(s, q, {"1": "XI", "2": "GND", "3": "XO", "4": "GND"}, 2.54)
    j = part(s, "RJ45", "J401", 238.76, 91.44, side="top")
    uklad(s, j, {"1": "TXP", "2": "TXN", "3": "RXP", "4": "+3V3E", "5": "+3V3E", "6": "RXN", "7": None, "8": "GND", "9": "LG_A", "10": "GND", "12": "LY_A", "11": "GND", "SH": "EKRAN_E"})
    rzad(s, 33.02, 167.64, 13.97, [("FB", "L401", "+3V3", "+3V3E"), ("C10u", "C401", "+3V3E", "GND"), ("C100n", "C402", "+3V3E", "GND"), ("C100n", "C403", "+3V3E", "GND"), ("C100n", "C404", "+3V3E", "GND"), ("C1u", "C405", "VDDCR", "GND"), ("C470p", "C406", "VDDCR", "GND"), ("C12p", "C407", "XI", "GND"), ("C12p", "C408", "XO", "GND"),
                                   ("R12k1", "R401", "RBIAS", "GND"), ("R10k", "R402", "E_LED2", "GND"), ("R1k5", "R403", "+3V3E", "E_MDIO"), ("R10k", "R404", "E_RST", "GND"), ("R33", "R405", "E_REF_S", "E_REF"), ("R330", "R406", "E_LED1", "LG_A"), ("R330", "R407", "E_LED2", "LY_A")])
    rzad(s, 33.02, 208.28, 13.97, [("R49k9x", "R411", "+3V3E", "TXP"), ("R49k9x", "R412", "+3V3E", "TXN"), ("R49k9x", "R413", "+3V3E", "RXP"), ("R49k9x", "R414", "+3V3E", "RXN"), ("C100n", "C411", "+3V3E", "GND"), ("C100n", "C412", "+3V3E", "GND"), ("R1M", "R415", "EKRAN_E", "GND"), ("C1n2k", "C413", "EKRAN_E", "GND")])
    zasil(s, "+3V3", 160.02, 203.2); zasil(s, "GND", 172.72, 203.2)
    porty(s, [(n, "input") for n in ("E_TXEN", "E_TX0", "E_TX1", "E_MDC", "E_RST")] + [("E_MDIO", "bidirectional")] + [(n, "output") for n in ("E_RX0", "E_RX1", "E_CRS", "E_REF")], 340.36, 71.12)
    return s, BOX


def sheet_mem(page):
    s = B.sheet("Pamięci, adres, watchdog", page)
    s.section(20, 20, 200, 130, "A", "PAMIĘĆ PRZEBIEGÓW I KARTA microSD", ["U501: 8 MB, ok. 24 s wszystkich 21 kanałów przy 8 kS/s.", "Karta: rejestracje zakłóceń (COMTRADE) i jakość energii."])
    u = part(s, "PSRAM", "U501", 58.42, 71.12, side="top"); uklad(s, u, {"1": "Q_CS", "6": "Q_CLK", "5": "Q_IO0", "2": "Q_IO1", "3": "Q_IO2", "7": "Q_IO3", "8": "+3V3", "4": "GND"})
    j = part(s, "USD", "J501", 142.24, 76.2, side="top"); uklad(s, j, {"1": "SD_D2", "2": "SD_D3", "3": "SD_CMD", "4": "+3V3", "5": "SD_CK", "6": "GND", "7": "SD_D0", "8": "SD_D1", "9": "GND", "10": "SD_DET", "11": "GND"})
    rzad(s, 27.94, 111.76, 13.97, [("C100n", "C501", "+3V3", "GND"), ("R10k", "R501", "+3V3", "Q_CS"), ("C10u", "C502", "+3V3", "GND"), ("C100n", "C503", "+3V3", "GND"), ("R47k", "R502", "+3V3", "SD_D0"), ("R47k", "R503", "+3V3", "SD_D1"), ("R47k", "R504", "+3V3", "SD_D2"), ("R47k", "R505", "+3V3", "SD_D3"), ("R47k", "R506", "+3V3", "SD_CMD"), ("R47k", "R507", "+3V3", "SD_DET")])
    s.section(206, 20, 406, 130, "B", "ADRES MODBUS", ["Pozycje 1-7: adres 1-127 binarnie, ON = 1. Pozycja 8: ustawienia fabryczne. Podciągnięcia wewnętrzne procesora."])
    sw = part(s, "DIP8", "S501", 254.0, 76.2, side="top"); m = {str(i + 1): ("ADDR%d" % i if i < 7 else "CFG") for i in range(8)}; m.update({str(k): "GND" for k in range(9, 17)}); uklad(s, sw, m)
    zasil(s, "+3V3", 287.02, 60.96); zasil(s, "GND", 299.72, 60.96)
    s.section(20, 136, 406, 240, "C", "WATCHDOG SPRZĘTOWY", ["Ten sam układ co w innych modułach EPW: WD_KICK 1 kHz z pętli głównej. Program stoi: po ok. 60-130 ms F_OK = 0, diody gasną, ERR świeci. Osobno włączyć IWDG (restart). Tor wyłączania na EPM01 działa dalej."])
    rzad(s, 38.1, 170.18, 15.24, [("R1k", "R508", "WD_KICK", "WK1"), ("C100n", "C504", "WK1", "WK2"), ("1N4148", "D501", "+3V3", "WK2", dict(rot=270)), ("1N4148", "D502", "WK2", "WK3", dict(rot=270)), ("C1u", "C505", "+3V3", "WK3"), ("R47k", "R509", "WK3", "WB"), ("R220k", "R510", "+3V3", "WB"), ("R10k", "R511", "F_OK", "GND"), ("R47k", "R512", "F_OK", "WD_OK"), ("R1Ms", "R513", "F_OK", "GND")] + [("R10k", "R51%d" % (3 + i), "MTRIP%d" % i, "GND") for i in (1, 2, 3, 4, 5)])
    u = part(s, "LVC08", "U502", 78.74, 215.9, side="right")
    uklad(s, u, {"1": "MTRIP1", "2": "F_OK", "3": "TRIP1", "4": "MTRIP2", "5": "F_OK", "6": "TRIP2", "9": "MTRIP3", "10": "F_OK", "8": "TRIP3", "12": "MTRIP4", "13": "F_OK", "11": "TRIP4", "14": "+3V3", "7": "GND"})
    u = part(s, "LVC1G08", "U503", 243.84, 215.9, side="top"); uklad(s, u, {"1": "MTRIP5", "2": "F_OK", "3": "GND", "4": "TRIP5", "5": "+3V3"}, 5.08)
    rzad(s, 129.54, 214.63, 15.24, [("C100n", "C506", "+3V3", "GND"), ("C100n", "C507", "+3V3", "GND")])
    s.lines(154.0, 208.0, ["U502, U503: rozkaz programu przechodzi tylko, gdy program żyje.", "Start, wgrywanie i zawieszenie procesora nie dają TRIP."], step=4.2)
    q = part(s, "BC857B", "Q501", 205.74, 170.18, mirror="x", side="right"); uklad(s, q, {"1": "WB", "2": "+3V3", "3": "F_OK"}, 5.08)
    porty(s, [("Q_CLK", "input"), ("Q_CS", "input")] + [("Q_IO%d" % i, "bidirectional") for i in range(4)] + [("SD_CK", "input"), ("SD_CMD", "bidirectional"), ("SD_D0", "bidirectional"), ("SD_DET", "output")] + [("ADDR%d" % i, "output") for i in range(7)] + [("CFG", "output"), ("WD_KICK", "input"), ("WD_OK", "output"), ("F_OK", "output")] + [("MTRIP%d" % i, "input") for i in (1, 2, 3, 4, 5)] + [("TRIP%d" % i, "output") for i in (1, 2, 3, 4, 5)], 279.4, 175.26, per=12, dx=43.18)
    return s, BOX


def sheet_led(page):
    s = B.sheet("Diody", page)
    s.section(20, 20, 270, 240, "A", "OSIEM DIOD RGB SWOBODNIE PROGRAMOWALNYCH", [
        "RGB1-RGB4: ogólne jak w każdym module EPW (np. napięcie przed i za stycznikiem, wyłączanie). RGB5-RGB8: domyślnie szyny główne, MH, WF, wyłączanie. Znaczenie, kolor i miganie ustala EPW Studio.",
        "Prąd 41 x 1,21 V / 20k = 2,5 mA na kolor. F_OK = 0 odcina zasilanie diod (Q605, Q606)."])
    for m in (1, 2):
        x = 66.04 + 119.38 * (m - 1)
        u = part(s, "TLC59711", "U%d" % (600 + m), x, 71.12, side="top")
        w = {"9": "F_SDI" if m == 1 else "SDX", "10": "F_SCK" if m == 1 else "SCX", "11": "SCX" if m == 1 else None, "12": "SDX" if m == 1 else None, "1": "IREF%d" % m, "19": "+3V3", "20": "+3V3", "2": "GND", "21": "GND"}
        for i in range(4):
            for k, c in enumerate("RGB"):
                w[str((3, 6, 13, 16)[i] + k)] = "%s%d" % (c, 4 * (m - 1) + i + 1)
        uklad(s, u, w)
        for i in range(4):
            n = 4 * (m - 1) + i + 1
            d = part(s, "RGB", "D%d" % (600 + n), 48.26 + 60.96 * (i % 2) + 119.38 * (m - 1), 129.54 + 27.94 * (i // 2), value="RGB%d" % n, side="top")
            uklad(s, d, {"4": "LED_5V", "5": "LED_5V", "6": "LED_5V", "2": "R%d" % n, "1": "G%d" % n, "3": "B%d" % n}, 5.08)
        rzad(s, x + 40.64, 71.12, 12.7, [("R20k", "R%d" % (600 + m), "IREF%d" % m, "GND"), ("C1u", "C%d" % (600 + m), "+3V3", "GND")])
    q5 = part(s, "AO3401", "Q605", 45.72, 193.04, side="right", mirror="x"); uklad(s, q5, {"1": "LG5", "2": "+5V", "3": "LED_5V"}, 5.08)
    q6 = part(s, "QBSS", "Q606", 86.36, 193.04, side="right"); uklad(s, q6, {"1": "F_OK", "2": "GND", "3": "LG5"}, 5.08)
    rzad(s, 116.84, 193.04, 15.24, [("R100k", "R603", "+5V", "LG5"), ("C10u", "C603", "LED_5V", "GND"), ("C10u", "C604", "+5V", "GND")])
    zasil(s, "+5V", 170.18, 187.96); zasil(s, "+3V3", 182.88, 187.96); zasil(s, "GND", 195.58, 187.96)
    porty(s, [("F_SDI", "input"), ("F_SCK", "input"), ("F_OK", "input"), ("F_24V", "input"), ("REV_K", "passive"), ("LED_RUN", "input"), ("LED_TX", "input"), ("LED_RX", "input"), ("LED_ERR", "input")], 236.22, 185.42)
    s.section(276, 20, 406, 240, "B", "DIODY STANU, ZŁA POLARYZACJA", ["Układ i kolory jak w FRONT01-FRONT04. Gdy program", "stanie, RUN, TX i RX gasną, a ERR zapala się sam."])
    rzad(s, 287.02, 63.5, 13.97, [("R680", "R611", "LED_RUN", "AR"), ("R680", "R612", "LED_TX", "AT"), ("R680", "R613", "LED_RX", "AX"), ("R1k", "R614", "+3V3", "AE"), ("R10k", "R615", "+3V3", "OE_N"), ("R100k", "R616", "LED_ERR", "GND"), ("R100k", "R617", "GND", "REV_K")])
    rzad(s, 287.02, 104.14, 16.51, [("LED_G", "D611", "F_24V", "GND", dict(rot=90, value="24V")), ("LED_G", "D612", "AR", "K_OK", dict(rot=90, value="RUN")), ("LED_Y", "D613", "AT", "K_OK", dict(rot=90, value="TX")), ("LED_G", "D614", "AX", "K_OK", dict(rot=90, value="RX")), ("LED_R", "D615", "AE", "K_ERR", dict(rot=90, value="ERR")), ("LED_R", "D616", "GND", "REV_K", dict(rot=90, value="ZŁA POL."))])
    for i, (ref, g, dr) in enumerate((("Q601", "F_OK", "OE_N"), ("Q602", "F_OK", "K_OK"), ("Q603", "OE_N", "K_ERR"), ("Q604", "LED_ERR", "K_ERR"))):
        q = part(s, "QBSS", ref, 302.26 + 58.42 * (i % 2), 149.86 + 38.1 * (i // 2), side="right"); uklad(s, q, {"1": g, "2": "GND", "3": dr}, 5.08)
    return s, BOX


def root_sheet(uuids_out):
    s = Sheet("FRONT05 - procesor i diody EPW EPM", B.proj, rev=B.rev, date="2026-12-29", comments=B.comments(1, "Spis i zasady"), refbase=1)
    s.text("FRONT05 - PROCESOR, ETHERNET I DIODY EPW EPM", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - pod przezroczystą pokrywą Gainta D9MG, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "ZASADY", [
        "Płytka liczy, pokazuje i komunikuje. Sprzętowy próg prądu i wyjścia na cewki są na EPM01 i działają bez niej.",
        "Diody, watchdog, adres, ZŁA POLARYZACJA: w jednym stylu z CORE, ADA, ADA Secure i KARIS-8.",
        "Napięcia na tej płytce: 5 V, 3,3 V i 24 V przez 10 kΩ. Brak napięć sieciowych."])
    s.section(20, 114, 200, 240, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 127.0 + 21.59 * i, 160.02, 10.16, str(page)))
    s.section(206, 42, 406, 108, "D", "DO SPRAWDZENIA", [
        "1. Nóżki STM32H723 wczytać do CubeMX; ERC w programie KiCad.",
        "2. Słupki D9MG i miejsce na RJ45 oraz kartę microSD: pomiar i wydruk 1:1.",
        "3. Taśmy FFC typu A, najwyżej 15 cm.",
        "4. Dioda RGB 61-238: kropka oznacza nóżkę 1, ścięty róg porównać z kartą."])
    return s


def build():
    return B.build(root_sheet, [sheet_ffc, sheet_mcu, sheet_eth, sheet_mem, sheet_led])


if __name__ == "__main__":
    build()
