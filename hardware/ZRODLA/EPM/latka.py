# rev. C: 4 x ADE9000, części i symbole
p=open('parts.py').read()
p=p.replace('5: "CONVST"','5: "CS4"').replace('13: "BUSY"','13: "IRQ0_N"').replace('17: "D3"','17: "OC4_N"')
p+='''
# ---- rev. C: ADE9000
PARTS.update({
    "ADE9000": _u("ADE9000", "Package_CSP:LFCSP-40-1EP_6x6mm_P0.5mm_EP4.65x4.65mm_ThermalVias", "Analog Devices", "ADE9000ACPZ", "Miernik energii 3 fazy, 7 przetworników 24 bit, bufor przebiegów", 62.0),
    "OSC24": _u("24,576 MHz", "Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm", "YXC", "OT2EL4C4JI-111OLP-24.576M", "Generator CMOS 3,3 V, wspólny zegar czterech mierników", 1.5),
    "RB5": _r("5R1", "5,1 Ω 1 % 50 ppm 1 W, 2512", "Resistor_SMD:R_2512_6332Metric", 0.4),
    "R4k7T": _r("4k7 0,1%", "4,7 kΩ 0,1 % 25 ppm, 0603", R06, 0.3), "R100P": _r("100R", "100 Ω 0,25 W 1 %, 1206", R12, 0.1), "R205kH": dict(value="205k", footprint=R12, mfr="Panasonic", mpn="ERJP08F2053V", desc="Rezystor odporny na udary, 1206, 500 V", price=0.9, src="-", sure="szacunkowa"),
    "C22nN": _u("22nF C0G", C06, "dowolny", "22 nF 25 V C0G, 0603", "Kondensator filtru", 0.4), "C4n7N": _u("4,7nF C0G", C06, "dowolny", "4,7 nF 50 V C0G, 0603", "Kondensator filtru", 0.15),
    "C4u7L": _u("4,7uF", C08, "dowolny", "4,7 µF 16 V X7R, 0805", "Kondensator SMD", 0.3),
    "MAX809S": _u("MAX809S", "Package_TO_SOT_SMD:SOT-23", "onsemi / Diodes (APX809)", "MAX809STRG", "Nadzór napięcia 2,93 V, wyjście aktywne niskie, ok. 200 ms", 0.8),
    "TCA9539": _u("TCA9539", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "Texas Instruments", "TCA9539PWR", "Ekspander I2C 16 linii z wejściem zerującym", 5.0)})
SYM.update({"ADE9000": "EPW:ADE9000_1", "OSC24": "EPW:OSC4_1", "RB5": "Device:R", "R100P": "Device:R", "R205kH": "Device:R", "R4k7T": "Device:R", "C22nN": "Device:C", "C4n7N": "Device:C", "C4u7L": "Device:C", "MAX809S": "EPW:MAX809_1", "TCA9539": "EPW:TCA9539_1"})
PARTS["TB9S"].update(desc="Zacisk śrubowy 9-torowy 5,08 mm; wysokość i śruby dopasować do osłon D9MG")
MECH["EPM01"][0].update(mpn="płytka drukowana 4-warstwowa 156,1 x 86,8 mm (cena szacunkowa, wycenić)", price=60.0)
MECH["FRONT05"][0].update(mpn="płytka drukowana 4-warstwowa 154,8 x 46 mm (cena szacunkowa, wycenić)", price=40.0)
'''
p+='''
PARTS["TPS2553"] = _u("TPS2553", "Package_TO_SOT_SMD:SOT-23-6", "Texas Instruments", "TPS2553DBVR", "Klucz 5 V z ograniczeniem prądu, osłania +5 V przed zwarciem na froncie", 3.0); SYM["TPS2553"] = "EPW:TPS2553_1"
PARTS["R24k3"] = _r("24k3", "24,3 kΩ 0,1 W 1 %, 0603"); SYM["R24k3"] = "Device:R"
PARTS["SMCJ30CA"] = dict(PARTS["SMCJ28CA"], value="SMCJ30CA", mpn="SMCJ30CA"); SYM["SMCJ30CA"] = SYM["SMCJ28CA"]
PARTS["HC03"] = dict(PARTS["HC00"], value="74HC03", mpn="74HC03PW", desc="4 bramki NAND z otwartym drenem"); SYM["HC03"] = "EPW:HC03_1"
PARTS["SMF5CA"] = _u("SMF5.0CA", "Diode_SMD:D_SOD-123F", "Littelfuse / zamiennik", "SMF5.0CA", "Transil dwukierunkowy przy zacisku przekładnika, niski (pod płytką jest ok. 2,5 mm)", 0.4); SYM["SMF5CA"] = "Device:D_TVS"
PARTS["B360A"] = _u("B360A", "Diode_SMD:D_SMA", "Diodes Inc.", "B360A-13-F", "Dioda Schottky 60 V / 3 A, SMA", 0.8); SYM["B360A"] = "Device:D_Schottky"
PARTS["L8u2S"] = dict(PARTS["L8u2"], footprint="Inductor_SMD:L_Coilcraft_XAL6060-XXX", mpn="XAL6060-822MEC", desc="Dławik 8,2 µH, 6,4x6,6 mm"); SYM["L8u2S"] = "Device:L"
PARTS["TB9HV"] = dict(PARTS["TB9S"], footprint="EPW:MKDS-1,5-9_pola_owalne", desc="Zacisk śrubowy 9-torowy 5,08 mm; pola 2,0 mm dla odstępu 3 mm N-PE"); SYM["TB9HV"] = SYM["TB9S"]
'''
open('parts.py','w').write(p)
m=open('make_lib.py').read()
i=m.index('def fp_trafo'); j=m.rindex('    return o',0,i)
m=m[:j]+'''    P, I, O, W, B, V = "passive", "input", "output", "power_in", "bidirectional", "power_out"
    # ADI ADE9000, LFCSP-40, nozki z tabeli 5 karty
    o += _u("ADE9000_1", "U", "Miernik energii 3 fazy",
            [("7", "IAP", I), ("8", "IAN", I), ("9", "IBP", I), ("10", "IBN", I), ("11", "ICP", I), ("12", "ICN", I), ("13", "INP", I), ("14", "INN", I), None, ("20", "VAP", I), ("19", "VAN", I), ("22", "VBP", I), ("21", "VBN", I), ("24", "VCP", I), ("23", "VCN", I), None, ("16", "REF", P), ("25", "AVDDOUT", P), ("3", "DVDDOUT", P), None, None, None],
            [("37", "SCLK", I), ("39", "MOSI", I), ("38", "MISO", "tri_state"), ("40", "~{SS}", I), None, ("31", "~{IRQ0}", O), ("32", "~{IRQ1}", O), None, ("33", "CF1", O), ("34", "CF2", O), ("35", "CF3/ZX", O), ("36", "CF4/EVENT", O), None, ("29", "CLKIN", I), ("30", "CLKOUT", O), ("6", "~{RESET}", I), ("4", "PM0", I), ("5", "PM1", I)],
            [("27", "VDD", W), ("1", "PULL_HIGH", P)], [("2", "DGND", W), ("26", "AGND", W), ("28", "GND", W), ("15", "REFGND", W), ("17", "NC1", P), ("18", "NC2", P), ("41", "EP", W)], 17.78)
    o += _u("OSC4_1", "Y", "Generator CMOS", [("1", "EN", I)], [("3", "OUT", O)], [("4", "VDD", W)], [("2", "GND", W)], 7.62)
    o += _u("TCA9539_1", "U", "Ekspander I2C z zerowaniem", [("22", "SCL", I), ("23", "SDA", B), ("1", "~{INT}", "open_collector"), ("3", "~{RESET}", I), ("21", "A0", I), ("2", "A1", I)],
            [(str(n), "P%d%d" % (k // 8, k % 8), B) for k, n in enumerate(list(range(4, 12)) + list(range(13, 21)))], [("24", "VCC", W)], [("12", "GND", W)], 12.7)
'''+m[j:]
m=m.replace('def build(libname, libdir):',r'''def fp_tb9hv(d):
    n = "TerminalBlock_Phoenix_MKDS-1,5-9-5.08_1x09_P5.08mm_Horizontal"; t = open("/usr/share/kicad/footprints/TerminalBlock_Phoenix.pretty/%s.kicad_mod" % n, encoding="utf-8").read().replace('"' + n + '"', '"MKDS-1,5-9_pola_owalne"')
    t, k = re.subn(r"\(pad \"(\d)\" thru_hole \w+ \(at ([-\d. ]+)\) \(size [\d. ]+\)", r'(pad "\1" thru_hole oval (at \2) (size 2.0 3.0)', t); assert k == 9, k
    open(os.path.join(d, "MKDS-1,5-9_pola_owalne.kicad_mod"), "w", encoding="utf-8").write(t)


def build(libname, libdir):''').replace('    build_footprints(libname, libdir)\n','    build_footprints(libname, libdir)\n    fp_tb9hv(os.path.join(libdir, "%s.pretty" % libname))\n')
m=m.replace('    o += _u("OSC4_1"','    o += _u("TPS2553_1", "U", "Klucz 5 V z ograniczeniem pradu", [("1", "IN", W), ("3", "EN", I)], [("6", "OUT", V), ("4", "~{FAULT}", "open_collector"), ("5", "ILIM", P)], (), [("2", "GND", W)], 10.16)\n    o += _u("OSC4_1"')
i_=m.index('    o += _u("HC00_1"'); j_=m.index('\n    o += ',i_+10); m=m[:j_]+'\n'+m[i_:j_].replace("HC00_1","HC03_1").replace("4 bramki NAND","4 bramki NAND, otwarty dren").replace('Y", O)','Y", "open_collector")')+m[j_:]
open('make_lib.py','w').write(m)

e=open('epm01.py').read()
a=e.index('def sheet_mpower'); b=e.index('def sheet_logic'); c=e.index('def sheet_trip'); d=e.index('def sheet_aux')
head,trip=e[:a],e[c:d]
i=head.index('B = Board('); j=head.index('def mport')
head=head[:i]+'''B = Board("EPM01", "C", "EPW EPM: pomiar 2 x U, 4 x I i wyłączanie", [
    ("01_zasilanie", "Zasilanie i zaciski", 2), ("02_front_magistrala", "Taśmy do FRONT05", 3), ("03_rs485", "Komunikacja RS-485", 4), ("04_zasilanie_pomiaru", "Zasilanie części pomiarowej", 5), ("05_izolacja", "Izolacja sygnałów", 6),
    ("06_szyny_glowne", "Pomiar 1: szyny główne", 7), ("07_odplyw_MH", "Pomiar 2: odpływ MH", 8), ("08_odplyw_WF", "Pomiar 3: odpływ WF", 9), ("09_obwody_EG", "Pomiar 4: obwody EG", 10),
    ("10_napiecia", "Napięcia przed i za stycznikiem", 11), ("11_zaciski_zegar", "Zaciski przekładników i zegar", 12), ("12_logika_wylaczania", "Logika wyłączania", 13), ("13_wyjscia_wylaczajace", "Wyjścia wyłączające", 14), ("14_pomocnicze", "Pomiary pomocnicze i ekspander", 15)])
M = ("+3V3_M", "GND_M")
BOX = (20, 246, 250, 36, 4)


'''+head[j:]
head=head.replace('rev. B - EPW EPM: 2 punkty napięcia, 3 punkty prądowe','rev. C - EPW EPM na 4 x ADE9000: 2 pomiary napięć, 4 punkty prądowe').replace('(GND_M, +5V_M, -5V_M, +3V3_M)','(GND_M, +3V3_M)')
head=head.replace('zacisk(s, "TB9M", "X201"','zacisk(s, "TB9S", "X201"').replace('5,1 V x 1,2 A / 0,87 = 7 W, ok. 0,3 A przy 24 V, 0,4 A przy 18 V','5,1 V x 1,2 A / 0,87 = 7 W, ok. 0,3 A przy 24 V, 0,4 A przy 18 V')
i=head.index('def sheet_front'); f=head[i:]
f=f.replace('Pomiar: zegar SPI 40 MHz z zegarem powrotnym RSCLK, przeplatany masą. Styk n = styk 21 - n na FRONT05.','SPI do czterech mierników z zegarem powrotnym RSCLK. Styk n = styk 21 - n na FRONT05.').replace('R301-R305 dopasowują','R301-R304 dopasowują')
f=f.replace('"D3": "R304", "BUSY": "R305"','"IRQ0_N": "R304"')
k1=f.index('    rzad(s, 109.22, 149.86'); k2=f.index('    zasil(s, "GND", 33.02, 200.66)'); f=f[:k1]+f[k2:]
f=f.replace('n in ser or n == "OC1_N"','n in ser or n.startswith("OC")').replace('"CONVST", "CS1", "CS2", "CS3", "RSCLK", "BUSY", "D1", "D2", "D3", "OC1_N"','"CS1", "CS2", "CS3", "CS4", "RSCLK", "IRQ0_N", "D1", "D2", "OC1_N", "OC4_N"')
head=head[:i]+f
def z(x,y):
    global head
    assert x in head,x
    head=head.replace(x,y)
z('"IRQ0_N": "R304"','"IRQ0_N": "R304", "OC1_N": "R321", "OC2_N": "R322", "OC3_N": "R323", "OC4_N": "R324"')
z('vpart(s, "R33", r, 33.02','vpart(s, "R4k7" if n[:2] == "OC" else "R33", r, 33.02')
z('net = net + "_F" if net in ser else net','net = net + "_F" if net in ser else net')
z('("PTC110", "F301", "+5V", "F_5V"), ','("R24k3", "R316", "ILIM", "GND"), ("R10k", "R317", "+3V3", "FLT5"), ("C10u", "C302", "+5V", "GND"), ("C100n", "C303", "+5V", "GND"), ')
z('    zasil(s, "GND", 228.6, 200.66)','    u = part(s, "TPS2553", "U301", 246.38, 210.82, side="top"); uklad(s, u, {"1": "+5V", "3": "+5V", "6": "F_5V", "4": "FLT5", "5": "ILIM", "2": "GND"}, 7.62); zasil(s, "+5V", 279.4, 203.2)\n    zasil(s, "GND", 294.64, 203.2)')
z('("OC3_N", "input"), ("U_TXD"','("OC3_N", "input"), ("FLT5", "output"), ("U_TXD"')
z('("U_DE", "output")], 360.68, 66.04)','("U_DE", "output")], 360.68, 66.04, per=14)')
z('Układ i wartości jak w EPW CORE.','Układ i dzielniki jak w EPW CORE, dławik i dioda mniejsze (ok. 1,2 A).')
z('F301 chroni +5 V przy zwarciu taśmy.','U301 (ok. 1,1 A) chroni +5 V przy zwarciu frontu lub taśmy.')
z('R301-R304 dopasowują linie.','R301-R304 dopasowują linie, R321-R324: usterka frontu nie wymusi progu.')
z('0 V magistrali (izolowane).','0 V magistrali (izolowane). 0 V modułu (drugi od lewej, X201-8): DWA osobne przewody w jednej tulejce,", "bo przy jego przerwie prąd modułu płynąłby przez cewki.')
z('("C1000u", "C201"','("C47u", "C201"'); z('("B560C", "D203"','("B360A", "D203"'); z('("L8u2", "L201"','("L8u2S", "L201"'); z('24 V DC (18-30 V)','24 V DC (18-28 V)')
new=open('nowe_arkusze.py').read()
def zt(x,y):
    global trip
    assert x in trip,x
    trip=trip.replace(x,y)
zt('("C1000u", "C1401"','("C47u", "C1401"'); zt('"SMCJ28CA"','"SMCJ30CA"'); zt('Większa cewka: przez przekaźnik pośredni.','Większa cewka: przez przekaźnik pośredni. Suma trzech wyjść naraz do 5 A. Wolne wyjście: 2,2 kΩ do 0 V, inaczej stale zgłasza przerwę.')
trip=trip
tail='''
def build():
    return B.build(root_sheet, [sheet_power, sheet_front, sheet_comm, sheet_mpower, sheet_iso] + [lambda p, k=k: sheet_set(p, k) for k in (1, 2, 3, 4)] + [sheet_volt, sheet_ct, sheet_logic, sheet_trip, sheet_aux])


if __name__ == "__main__":
    build()
'''
open('epm01.py','w').write(head+new+trip+open('nowe_aux.py').read()+tail)

f=open('front05.py').read()
f=f.replace('FRONT05 rev. B','FRONT05 rev. C').replace('Board("FRONT05", "B"','Board("FRONT05", "C"')
f=f.replace('"CONVST": ("PC6", "output", "TIM8_CH1"), "BUSY": ("PC7", "input", "GPIO")','"CS4": ("PC6", "output", "GPIO"), "IRQ0_N": ("PC7", "input", "GPIO")')
f=f.replace(' "D3": ("PD6", "input", "SPI3_MOSI"),','').replace('"OC3_N": ("PE13", "input", "GPIO"),','"OC3_N": ("PE13", "input", "GPIO"), "OC4_N": ("PD6", "input", "GPIO"),')
f=f.replace(', "PC10": "SPI3_SCK"}     # zegar powrotny na trzy','}     # zegar powrotny na dwa').replace(', "PC10": "RSCLK3"','')
f=f.replace('"CONVST": "R206"','"CS4": "R206"').replace('"CS3", "CONVST"','"CS3", "CS4"').replace('for i in range(3)] + [("R100k", "R210"','for i in range(2)] + [("R100k", "R210"')
f=f.replace('"RSCLK1", "RSCLK2", "RSCLK3", "D1", "D2", "D3", "BUSY", "OC1_N", "OC2_N", "OC3_N"','"RSCLK1", "RSCLK2", "D1", "D2", "IRQ0_N", "OC1_N", "OC2_N", "OC3_N", "OC4_N"').replace('for i in (1, 2, 3)]\n    porty(s, lst, 279.4','for i in (1, 2)]\n    porty(s, lst, 279.4')
f=f.replace('SPI4 nadaje zegar i zapis rejestrów, SPI1, SPI2 i SPI3 odbierają dane trzech przetworników jako układy podrzędne z zegarem RSCLK.','SPI4 nadaje zegar i rozkazy; SPI1 odbiera dane mierników 1 i 2, SPI2 mierników 3 i 4, jako układy podrzędne z zegarem RSCLK. Dwa mierniki można czytać naraz.')
f=f.replace('Długość taśmy do 15 cm. SPI: CPOL = 1, CPHA = 1; pewne ok. 18 MHz (110 kS/s), 40 MHz (200 kS/s) potwierdzić pomiarem. Odbiorniki SPI1-SPI3 nie mają NSS: program zeruje je przed każdą ramką.','Długość taśmy do 15 cm. Zegar SPI 8-16 MHz (układ dopuszcza 20 MHz), tryb SPI sprawdzić w karcie. Potrzeba: 14 kanałów x 8 kS/s x 32 bity = 3,6 Mb/s na linię. Odbiorniki SPI1 i SPI2 nie mają NSS: program zeruje je przed każdą ramką.')
f=f.replace('Przebiegi: 24 kanały x 200 kS/s x 3 bajty = 14 MB/s, okno w PSRAM (ark. 5), ciągły strumień po Ethernecie z decymacją.','Przebiegi: 28 kanałów x 8 kS/s x 2 bajty = 448 kB/s, okno w PSRAM (ark. 5), ciągły strumień po Ethernecie.')
f=f.replace('ok. 0,58 s wszystkich 24 kanałów przy 200 kS/s, dłużej przy mniejszej liczbie kanałów.','ok. 18 s wszystkich 28 kanałów przy 8 kS/s.').replace('RGB5-RGB7: domyślnie stan punktów prądowych 1-3, RGB8: domyślnie wyłączanie.','RGB5-RGB8: domyślnie szyny główne, MH, WF, obwody EG.').replace('RGB1-RGB4: ogólne jak w każdym module EPW.','RGB1-RGB4: ogólne jak w każdym module EPW (np. napięcie przed i za stycznikiem, wyłączanie).')
assert '"MTRIP1": ("PD8"' in f and '("R1Ms", "R513", "F_OK", "GND")' in f
f=f.replace('"MTRIP1": ("PD8"','"MTRIP1": ("PE15"').replace('"MTRIP2": ("PD9"','"MTRIP2": ("PD5"').replace('("R1Ms", "R513", "F_OK", "GND")','("R1Ms", "R513", "F_OK", "GND")] + [("R10k", "R51%d" % (3 + i), "MTRIP%d" % i, "GND") for i in (1, 2, 3)] + [')
open('front05.py','w').write(f)
