"""Katalog części płytek CPU01 i ADA01 - jedyne źródło danych dla schematów i BOM-u.
Ceny 'sprawdzone' pochodzą z dystrybutorów, 'szacunkowe' trzeba potwierdzić w koszyku. 1 USD = 3,65 zł."""

R06, R08, R12 = "Resistor_SMD:R_0603_1608Metric", "Resistor_SMD:R_0805_2012Metric", "Resistor_SMD:R_1206_3216Metric"
R20 = "Resistor_SMD:R_2010_5025Metric"   # przez barierę: odstęp padów > 2,5 mm
C06, C08 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
L06 = "LED_SMD:LED_0603_1608Metric"
MCV = "Connector_Phoenix_MC:PhoenixContact_MCV_1,5_%d-G-3.5_1x%02d_P3.50mm_Vertical"
MC = "Connector_Phoenix_MC:PhoenixContact_MC_1,5_%d-G-3.5_1x%02d_P3.50mm_Horizontal"

PARTS = {
    "R120": dict(value="120R", footprint=R12, mfr="dowolny", mpn="120 Ω 0,25 W 1 %, 1206", desc="Rezystor SMD", price=0.10, src="-", sure="szacunkowa"),
    "R560": dict(value="560R", footprint=R06, mfr="dowolny", mpn="560 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R1k": dict(value="1k", footprint=R06, mfr="dowolny", mpn="1 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R1k5": dict(value="1k5", footprint=R06, mfr="dowolny", mpn="1,5 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R2k2": dict(value="2k2", footprint=R06, mfr="dowolny", mpn="2,2 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R4k7": dict(value="4k7", footprint=R06, mfr="dowolny", mpn="4,7 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R4k7P": dict(value="4k7", footprint=R12, mfr="dowolny", mpn="4,7 kΩ 0,25 W 1 %, 1206", desc="Rezystor SMD", price=0.10, src="-", sure="szacunkowa"),
    "R8k2": dict(value="8k2", footprint=R08, mfr="dowolny", mpn="8,2 kΩ 0,125 W 1 %, 0805", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R10k": dict(value="10k", footprint=R06, mfr="dowolny", mpn="10 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R10kP": dict(value="10k", footprint=R08, mfr="dowolny", mpn="10 kΩ 0,125 W 1 %, 0805", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R22k": dict(value="22k", footprint=R06, mfr="dowolny", mpn="22 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R47k": dict(value="47k", footprint=R06, mfr="dowolny", mpn="47 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R220k": dict(value="220k", footprint=R06, mfr="dowolny", mpn="220 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R470k": dict(value="470k", footprint=R06, mfr="dowolny", mpn="470 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R1M": dict(value="1M", footprint=R20, mfr="dowolny", mpn="1 MΩ 0,5 W 1 %, 2010", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R0": dict(value="0R", footprint=R20, mfr="dowolny", mpn="0 Ω, 2010", desc="Rezystor SMD", price=0.10, src="-", sure="szacunkowa"),
    "RP10k": dict(value="4x10k", footprint="Resistor_SMD:R_Array_Convex_4x0603", mfr="dowolny", mpn="4 x 10 kΩ, 0603x4 (np. CAY16-103J4LF)",
                  desc="Drabinka 4 rezystorów SMD", price=0.20, src="-", sure="szacunkowa"),
    "C100n": dict(value="100nF", footprint=C06, mfr="dowolny", mpn="100 nF 100 V X7R, 0603", desc="Kondensator odsprzęgający", price=0.10, src="-", sure="szacunkowa"),
    "C10n": dict(value="10nF", footprint=C06, mfr="dowolny", mpn="10 nF 50 V X7R, 0603", desc="Kondensator odsprzęgający", price=0.05, src="-", sure="szacunkowa"),
    "C12p": dict(value="12pF", footprint=C06, mfr="dowolny", mpn="12 pF 50 V C0G, 0603", desc="Kondensator kwarcu", price=0.05, src="-", sure="szacunkowa"),
    "C1u": dict(value="1uF", footprint=C08, mfr="dowolny", mpn="1 µF 50 V X7R, 0805", desc="Kondensator ceramiczny", price=0.20, src="-", sure="szacunkowa"),
    "C10u": dict(value="10uF", footprint=C08, mfr="dowolny", mpn="10 µF 16 V X7R, 0805", desc="Kondensator ceramiczny", price=0.40, src="-", sure="szacunkowa"),
    "C2u2": dict(value="2,2uF/100V", footprint="Capacitor_SMD:C_1210_3225Metric", mfr="dowolny", mpn="2,2 µF 100 V X7R, 1210", desc="Kondensator wejściowy przetwornicy", price=1.20, src="-", sure="szacunkowa"),
    "C47u": dict(value="47uF/50V", footprint="Capacitor_SMD:CP_Elec_6.3x7.7", mfr="dowolny", mpn="47 µF 50 V 105 °C, SMD 6,3x7,7",
                 desc="Kondensator elektrolityczny - wejście przetwornicy", price=1.00, src="-", sure="szacunkowa"),
    "STM32G431": dict(value="STM32G431CBT6", footprint="Package_QFP:LQFP-48_7x7mm_P0.5mm", mfr="STMicroelectronics", mpn="STM32G431CBT6",
                      desc="Mikrokontroler Cortex-M4F 170 MHz, 128 kB Flash, LQFP-48", price=round(6.42 * 3.65, 2), usd=6.42,
                      src="TME, 6,42 USD (1 szt., 2026-12)", sure="sprawdzona"),
    "XTAL8": dict(value="8 MHz", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", mfr="dowolny", mpn="8 MHz, CL 8-10 pF, ±30 ppm, 3225",
                  desc="Kwarc mikrokontrolera", price=1.20, src="-", sure="szacunkowa"),
    "FB": dict(value="600R@100MHz", footprint=R06.replace("Resistor", "Inductor").replace("R_", "L_"), mfr="dowolny", mpn="ferryt 600 Ω @ 100 MHz, 0603",
               desc="Dławik ferrytowy zasilania analogowego", price=0.10, src="-", sure="szacunkowa"),
    "FBH": dict(value="2k@100MHz", footprint="Inductor_SMD:L_0603_1608Metric", mfr="Murata / dowolny", mpn="ferryt ok. 2 kΩ w paśmie 100 MHz-1 GHz, min. 200 mA",
                desc="Dławik ferrytowy przy ADM2587E (wymóg karty ADI)", price=0.60, src="-", sure="szacunkowa"),
    "AP2112K": dict(value="AP2112K-3.3", footprint="Package_TO_SOT_SMD:SOT-23-5", mfr="Diodes Inc.", mpn="AP2112K-3.3TRG1",
                    desc="Stabilizator LDO 3,3 V / 600 mA, stabilny z ceramiką 1 µF", price=1.20, src="TME", sure="szacunkowa"),
    "TLP291-4": dict(value="TLP291-4", footprint="Package_SO:SOP-16_4.55x10.3mm_P1.27mm", mfr="Toshiba", mpn="TLP291-4(GB-TP,E)",
                     desc="Transoptor 4-kanałowy, CTR min. 100 %, izolacja 2,5 kV rms, SO16", price=5.00,
                     src="DigiKey UK, 1,04 GBP (2026-12)", sure="sprawdzona"),
    "TLP291": dict(value="TLP291", footprint="Package_SO:SOIC-4_4.55x2.6mm_P1.27mm", mfr="Toshiba", mpn="TLP291(GB-TP,E)",
                   desc="Transoptor 1-kanałowy, SO4", price=1.20, src="TME", sure="szacunkowa"),
    "TCA9555": dict(value="TCA9555PWR", footprint="Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", mfr="Texas Instruments", mpn="TCA9555PWR",
                    desc="Ekspander 16 wejść/wyjść I2C z przerwaniem, TSSOP-24", price=5.00, src="TME", sure="szacunkowa"),
    "DS3231MZ": dict(value="DS3231MZ", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr="Analog Devices (Maxim)", mpn="DS3231MZ+",
                     desc="Zegar czasu rzeczywistego I2C z rezonatorem MEMS, SO-8", price=18.00, src="TME", sure="szacunkowa"),
    "BC857B": dict(value="BC857B", footprint="Package_TO_SOT_SMD:SOT-23", mfr="dowolny", mpn="BC857B", desc="Tranzystor PNP 45 V / 100 mA (watchdog)",
                   price=0.10, src="-", sure="szacunkowa"),
    "1N4148": dict(value="1N4148WS", footprint="Diode_SMD:D_SOD-323", mfr="dowolny", mpn="1N4148WS", desc="Dioda szybka 75 V / 150 mA, SOD-323",
                   price=0.08, src="-", sure="szacunkowa"),
    "MSMF014": dict(value="MF-MSMF014", footprint="Fuse:Fuse_1812_4532Metric", mfr="Bourns", mpn="MF-MSMF014-2",
                    desc="Bezpiecznik polimerowy 60 V / 40 A, Ihold 0,14 A, 1812 - wejście albo zasilanie czujnika", price=1.50, src="LCSC C35455", sure="szacunkowa"),
    "MFSM030": dict(value="MF-SM030", footprint="Fuse:Fuse_2920_7451Metric", mfr="Bourns", mpn="MF-SM030-2",
                    desc="Bezpiecznik polimerowy 60 V / 40 A, Ihold 0,3 A, 2920 - wejście 24 V", price=2.50, src="-", sure="szacunkowa"),
    "LED_G": dict(value="zielona", footprint=L06, mfr="dowolny", mpn="LED 0603 zielona, Vf maks. 2,2 V (GaP, nie InGaN)", desc="Dioda LED", price=0.10, src="-", sure="szacunkowa"),
    "LED_Y": dict(value="żółta", footprint=L06, mfr="dowolny", mpn="LED 0603 żółta", desc="Dioda LED", price=0.10, src="-", sure="szacunkowa"),
    "LED_R": dict(value="czerwona", footprint=L06, mfr="dowolny", mpn="LED 0603 czerwona", desc="Dioda LED", price=0.10, src="-", sure="szacunkowa"),
    "TB2": dict(value="MCV 1,5/2-G-3,5", footprint=MCV % (2, 2), mfr="Phoenix Contact", mpn="MCV 1,5/2-G-3,5", desc="Złącze wtykowe pionowe 2-torowe, 3,5 mm", price=3.00, src="-", sure="szacunkowa"),
    "TB4": dict(value="MCV 1,5/4-G-3,5", footprint=MCV % (4, 4), mfr="Phoenix Contact", mpn="MCV 1,5/4-G-3,5", desc="Złącze wtykowe pionowe 4-torowe, 3,5 mm", price=4.50, src="-", sure="szacunkowa"),
    "TB6": dict(value="MCV 1,5/6-G-3,5", footprint=MCV % (6, 6), mfr="Phoenix Contact", mpn="MCV 1,5/6-G-3,5", desc="Złącze wtykowe pionowe 6-torowe, 3,5 mm", price=6.00, src="-", sure="szacunkowa"),
    "DIP5": dict(value="ADRES", footprint="Button_Switch_SMD:SW_DIP_SPSTx05_Slide_KingTek_DSHP05TS_W7.62mm_P1.27mm", mfr="KingTek", mpn="DSHP05TS",
                 desc="Przełącznik DIP 5-pozycyjny SMD, raster 1,27 mm", price=4.00, src="-", sure="szacunkowa"),
    "SOCK24": dict(value="2x12 żeńskie", footprint="Connector_PinSocket_2.54mm:PinSocket_2x12_P2.54mm_Vertical", mfr="dowolny",
                   mpn="gniazdo 2x12 2,54 mm, wys. 8,5 mm", desc="Złącze głowa-baza, montaż od spodu głowy; otwór 21 zaślepić (klucz)", price=2.50, src="-", sure="szacunkowa"),
    "PIN24": dict(value="2x12 męskie", footprint="Connector_PinHeader_2.54mm:PinHeader_2x12_P2.54mm_Vertical", mfr="dowolny",
                  mpn="listwa kołkowa 2x12 2,54 mm", desc="Złącze głowa-baza, montaż od góry bazy; kołek 21 usunąć (klucz)", price=1.00, src="-", sure="szacunkowa"),
    "SWD5": dict(value="SWD", footprint="Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", mfr="dowolny", mpn="listwa kołkowa 1x5 2,54 mm",
                 desc="Programowanie SWD", price=0.40, src="-", sure="szacunkowa"),
    "BAT1220": dict(value="CR1220", footprint="Battery:BatteryHolder_Keystone_3000_1x12mm", mfr="Keystone", mpn="3000 (uchwyt SMD) + bateria CR1220",
                    desc="Podtrzymanie zegara", price=5.00, src="TME", sure="szacunkowa"),
    "C1n_Y": dict(value="1nF Y2", footprint="EPW:C_1808_4520Metric", mfr="Murata / dowolny", mpn="1 nF Y2 250 V AC, SMD 1808",
                  desc="Kondensator bezpieczeństwa SMD między masami, przy barierze ADM2587E", price=2.00, src="-", sure="szacunkowa"),
    "ISO808A": dict(value="ISO808A", footprint="EPW:ISO808A_PowerSO-36",
                    mfr="STMicroelectronics", mpn="ISO808A",
                    desc="8-kanałowy klucz od plusa 24 V / 0,7 A z izolacją i SPI, PowerSO-36",
                    price=round(10.25 * 3.65, 2), usd=10.25, src="ST eStore, 10,25 USD (2026-12)", sure="sprawdzona"),
    "SMCJ28CA": dict(value="SMCJ28CA", footprint="Diode_SMD:D_SMC", mfr="Littelfuse / dowolny", mpn="SMCJ28CA",
                     desc="Transil dwukierunkowy 28 V / 1500 W, SMC - ochrona szyny COM", price=2.00, src="TME", sure="szacunkowa"),
    "C4u7": dict(value="4,7uF", footprint="Capacitor_SMD:C_1210_3225Metric", mfr="dowolny", mpn="4,7 µF 100 V X7R, 1210",
                 desc="Kondensator ceramiczny 100 V, wejścia przetwornic i tor czujników", price=2.00, src="-", sure="szacunkowa"),
    "TB10": dict(value="MC 1,5/10-G-3,5", footprint="Connector_Phoenix_MC:PhoenixContact_MC_1,5_10-G-3.5_1x10_P3.50mm_Horizontal",
                 mfr="Phoenix Contact", mpn="MC 1,5/10-G-3,5", desc="Złącze wtykowe 10-torowe, raster 3,5 mm, 8 A - wyjścia grupy",
                 price=9.00, src="-", sure="szacunkowa"),
    "ADM2587E": dict(value="ADM2587E", footprint="Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm",
                     mfr="Analog Devices", mpn="ADM2587EBRWZ",
                     desc="Izolowany nadajnik-odbiornik RS-485 z przetwornicą izolowaną, 2,5 kV rms",
                     price=round(17.36 * 3.65, 2), usd=17.36, src="DigiKey / Analog Devices, 17,36 USD", sure="sprawdzona"),
    "TSR48": dict(value="TSR 0.6-4850WI", footprint="EPW:TRACO_TSR_WI_SIP3", mfr="TRACO Power", mpn="TSR 0.6-4850WI",
                 desc="Przetwornica 9-72 V na 5 V / 0,6 A, SIP-3, wyprowadzenia jak 7805", price=46.00, src="RS, 8,99 GBP w tubie 10 szt. (2026-12)", sure="szacunkowa"),
    "SM712": dict(value="SM712", footprint="Package_TO_SOT_SMD:SOT-23", mfr="Semtech / Bourns",
                  mpn="SM712.TCT", desc="Tłumik przepięć RS-485 (asymetryczny -7 V / +12 V), SOT-23",
                  price=1.50, src="TME", sure="szacunkowa"),
    "SS34": dict(value="SS110", footprint="Diode_SMD:D_SMA", mfr="dowolny (np. Taiwan Semi.)", mpn="SS110",
                 desc="Dioda Schottky 100 V / 1 A, SMA - ochrona przed odwrotną polaryzacją (wytrzymuje udar ujemny)",
                 price=0.40, src="TME", sure="szacunkowa"),
    "SMAJ30CA": dict(value="SMAJ30CA", footprint="Diode_SMD:D_SMA", mfr="Littelfuse / dowolny", mpn="SMAJ30CA",
                     desc="Transil dwukierunkowy 30 V / 400 W, SMA - ochrona przepięciowa",
                     price=0.80, src="TME", sure="szacunkowa"),
    "HDR2": dict(value="zworka", footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                 mfr="dowolny", mpn="listwa kołkowa 1x2 2,54 mm + zworka", desc="Zworka terminatora RS-485",
                 price=0.30, src="-", sure="szacunkowa"),
    "R54k9": dict(value='54k9', footprint=R06, mpn='54,9 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R10k2": dict(value='10k2', footprint=R06, mpn='10,2 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R16k9": dict(value='16k9', footprint=R06, mpn='16,9 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R243k": dict(value='243k', footprint=R06, mpn='243 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R887k": dict(value='887k', footprint=R06, mpn='887 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R76k8": dict(value='76k8', footprint=R06, mpn='76,8 kΩ 0,1 W 1 %, 0603', desc='Rezystor SMD', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "R4k7H": dict(value='4k7', footprint=R12, mpn='4,7 kΩ 0,25 W 1 %, 1206 (wejścia DI)', desc='Rezystor SMD', price=0.1, src='-', sure='szacunkowa', mfr='dowolny'),
    "R270H": dict(value='270R', footprint=R12, mpn='270 Ω 0,25 W 1 %, 1206', desc='Rezystor SMD - obciążenie wstępne przetwornicy', price=0.1, src='-', sure='szacunkowa', mfr='dowolny'),
    "C4n7": dict(value='4,7nF', footprint=C06, mpn='4,7 nF 50 V X7R, 0603', desc='Kondensator kompensacji', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "C47p": dict(value='47pF', footprint=C06, mpn='47 pF 50 V C0G, 0603', desc='Kondensator kompensacji', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "C22p": dict(value='22pF', footprint=C06, mpn='22 pF 50 V C0G, 0603', desc='Kondensator kwarcu', price=0.05, src='-', sure='szacunkowa', mfr='dowolny'),
    "C22u": dict(value='22uF', footprint="Capacitor_SMD:C_1210_3225Metric", mpn='22 µF 16 V X7R, 1210', desc='Kondensator wyjściowy przetwornicy', price=1.5, src='-', sure='szacunkowa', mfr='dowolny'),
    "C47uC": dict(value='47uF/10V', footprint="Capacitor_SMD:C_1210_3225Metric", mpn='47 µF 10 V X7R, 1210', desc='Kondensator wyjściowy przetwornicy', price=2.5, src='-', sure='szacunkowa', mfr='dowolny'),
    "C1000u": dict(value='330uF/50V', footprint="Capacitor_SMD:CP_Elec_10x10.5", mpn='EEE-FT1H331GP', desc='Kondensator wejściowy 330 µF 50 V 105 °C, SMD średn. 10 mm; wysokość potwierdzić w karcie', price=5.0, src='-', sure='szacunkowa', mfr='Panasonic'),
    "C1n2k": dict(value='1nF/2kV', footprint=R12.replace("Resistor", "Capacitor").replace("R_", "C_"), mpn='1 nF 2 kV X7R, 1206', desc='Kondensator między 0 V magistrali a uziemieniem', price=0.5, src='-', sure='szacunkowa', mfr='dowolny'),
    "LMR16006": dict(value='LMR16006X', footprint="Package_TO_SOT_SMD:SOT-23-6", mfr='Texas Instruments', mpn='LMR16006XDDCR', desc='Przetwornica obniżająca 4-60 V / 0,6 A, 700 kHz', price=6.0, src='LCSC C87080', sure='szacunkowa'),
    "TPS54560": dict(value='TPS54560B', footprint="Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias", mfr='Texas Instruments', mpn='TPS54560BDDAR', desc='Przetwornica obniżająca 4,5-60 V / 5 A', price=15.0, src='-', sure='szacunkowa'),
    "L33u": dict(value='33uH', footprint="Inductor_SMD:L_Bourns_SRN6045TA", mfr='Bourns', mpn='SRN6045TA-330M', desc='Dławik 33 µH, 6x6 mm, prąd nasycenia min. 1,2 A do potwierdzenia', price=2.0, src='-', sure='szacunkowa'),
    "L8u2": dict(value='8,2uH', footprint="Inductor_SMD:L_Coilcraft_XAL1010-XXX", mfr='Coilcraft / zamiennik', mpn='XAL1010-822ME', desc='Dławik 8,2 µH, 10x11 mm, nasycenie min. 9 A', price=14.0, src='-', sure='szacunkowa'),
    "B560C": dict(value='B560C', footprint="Diode_SMD:D_SMC", mfr='Diodes Inc.', mpn='B560C-13-F', desc='Dioda Schottky 60 V / 5 A, SMC', price=2.0, src='-', sure='szacunkowa'),
    "SK510": dict(value='SK510', footprint="Diode_SMD:D_SMC", mfr='dowolny', mpn='SK510C (100 V / 5 A, SMC)', desc='Dioda Schottky 100 V / 5 A - odwrotna polaryzacja, wytrzymuje udar ujemny', price=1.5, src='-', sure='szacunkowa'),
    "R3k9": dict(value="3k9", footprint=R06, mfr="dowolny", mpn="3,9 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "FUSE3A": dict(value='T3A', footprint="Fuse:Fuse_Littelfuse-NANO2-451_453", mfr='Littelfuse', mpn='0452003.MRL (NANO2 zwłoczny 3 A)', desc='Bezpiecznik topikowy zwłoczny SMD 3 A / 125 V', price=4.0, src='-', sure='szacunkowa'),
    "ISO1410": dict(value='ISO1410B', footprint="Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", mfr='Texas Instruments', mpn='ISO1410BDWR', desc='Izolowany nadajnik-odbiornik RS-485, 500 kbit/s, 256 węzłów', price=24.0, src='DigiKey CA, 9,31 CAD (2026-12)', sure='sprawdzona'),
    "F0505S": dict(value='F0505S-1WR3', footprint="EPW:Mornsun_F_S-1WR3_SIP7", mfr='EVISUN / Mornsun', mpn='F0505S-1WR3', desc='Izolowana przetwornica 5 V / 5 V 1 W, 3 kV DC, SIP-7', price=3.8, src='LCSC C7465182, 1,04 USD (2026-12)', sure='sprawdzona'),
    "SC16IS752": dict(value='SC16IS752IPW', footprint="Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm", mfr='NXP', mpn='SC16IS752IPW', desc='Podwójny UART na SPI, sprzętowe sterowanie RS-485', price=22.4, src='LCSC C57156, 6,14 USD (2026-12)', sure='sprawdzona'),
    "XTAL14": dict(value='14,7456 MHz', footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", mpn='14,7456 MHz, CL 12-18 pF, 3225', desc='Kwarc UART', price=1.5, src='-', sure='szacunkowa', mfr='dowolny'),
    "EE32": dict(value='24LC32', footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr='Microchip', mpn='24LC32A-I/SN', desc='Pamięć identyfikacyjna płytki', price=2.0, src='-', sure='szacunkowa'),
    "AO3401": dict(value="AO3401A", footprint="Package_TO_SOT_SMD:SOT-23", mfr="AOS / dowolny", mpn="AO3401A", desc="Tranzystor P-MOSFET 30 V, próg 0,5-1,3 V", price=0.4, src="-", sure="szacunkowa"),
    "Q7002": dict(value='2N7002', footprint="Package_TO_SOT_SMD:SOT-23", mpn='2N7002', desc='Tranzystor N-MOSFET 60 V', price=0.15, src='-', sure='szacunkowa', mfr='dowolny'),
    "BC847B": dict(value='BC847B', footprint="Package_TO_SOT_SMD:SOT-23", mpn='BC847B', desc='Tranzystor NPN', price=0.1, src='-', sure='szacunkowa', mfr='dowolny'),
    "Z15": dict(value='18V', footprint="Diode_SMD:D_SOD-323", mpn='BZT52B18S', desc='Dioda Zenera 18 V ±2 %', price=0.1, src='-', sure='szacunkowa', mfr='dowolny'),
    "RELAY5": dict(value='G6K-2F-Y 5VDC', footprint="Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y", mfr='Omron', mpn='G6K-2F-Y DC5', desc='Przekaźnik sygnałowy 5 V, 2 styki przełączne 1 A', price=14.0, src='-', sure='szacunkowa'),
    "BTN": dict(value='TEST / WYŁ.', footprint="Button_Switch_THT:SW_PUSH_6mm_H13mm", mpn='przycisk 6x6 mm, wys. 13 mm', desc='Test diod i bezpieczne wyłączenie komputera', price=0.6, src='-', sure='szacunkowa', mfr='dowolny'),
    "TB4S": dict(value="ZACISK 4", footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal", mfr="Phoenix Contact / zamiennik", mpn="MKDS 1,5/4-5,08", desc="Zacisk śrubowy 4-torowy 5,08 mm; wysokość dopasować do osłon D9MG", price=4.0, src="-", sure="szacunkowa"),
    "TB3S": dict(value="ZACISK 3", footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal", mfr="Phoenix Contact / zamiennik", mpn="MKDS 1,5/3-5,08", desc="Zacisk śrubowy 3-torowy 5,08 mm; wysokość dopasować do osłon D9MG", price=3.0, src="-", sure="szacunkowa"),
    "VH2": dict(value="5 V DO RASPBERRY", footprint="Connector_JST:JST_VH_B2P-VH_1x02_P3.96mm_Vertical", mfr="JST", mpn="B2P-VH", desc="Złącze zasilania Raspberry Pi, 3,96 mm, 10 A", price=1.0, src="-", sure="szacunkowa"),
    "IDC40": dict(value="2x20 IDC", footprint="Connector_IDC:IDC-Header_2x20_P2.54mm_Vertical", mfr="dowolny", mpn="gniazdo kołkowe IDC 2x20 2,54 mm, proste", desc="Złącze taśmy do Raspberry Pi", price=2.0, src="-", sure="szacunkowa"),
    "SHT41": dict(value="SHT41", footprint="Sensor_Humidity:Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad", mfr="Sensirion", mpn="SHT41-AD1B-R2", desc="Czujnik temperatury i wilgotności I2C (0x44), DFN-4 1,5x1,5 mm", price=12.0, src="-", sure="szacunkowa"),
    "INA237": dict(value="INA237", footprint="Package_SO:VSSOP-10_3x3mm_P0.5mm", mfr="Texas Instruments", mpn="INA237AIDGSR", desc="Pomiar napięcia do 85 V, prądu, mocy i temperatury, I2C", price=12.0, src="-", sure="szacunkowa"),
    "RSH10m": dict(value="10m", footprint=R12, mfr="dowolny", mpn="10 mΩ 0,5 W 1 %, 1206 (bocznik)", desc="Bocznik pomiarowy", price=1.0, src="-", sure="szacunkowa"),
    "PTC035": dict(value="PTC 0,35A", footprint="Fuse:Fuse_1206_3216Metric", mfr="dowolny", mpn="bezpiecznik polimerowy 0,35 A 6 V, 1206", desc="Ochrona zasilania taśmy frontu (+3,3 V, +5 V)", price=0.8, src="-", sure="szacunkowa"),
    "FAN4": dict(value="WENTYLATOR", footprint="Connector:FanPinHeader_1x04_P2.54mm_Vertical", mfr="Molex / zamiennik", mpn="47053-1000", desc="Złącze wentylatora 4-pin PWM", price=1.5, src="-", sure="szacunkowa"),
    "IDC16": dict(value="FRONT", footprint="Connector_IDC:IDC-Header_2x08_P2.54mm_Vertical", mfr="dowolny", mpn="gniazdo kołkowe IDC 2x8 2,54 mm, proste", desc="Złącze taśmy płytki frontowej", price=1.0, src="-", sure="szacunkowa"),
    "TP": dict(value="PUNKT", footprint="TestPoint:TestPoint_Pad_D1.5mm", mfr="-", mpn="pole pomiarowe na płytce", desc="Punkt pomiarowy (bez elementu)", price=0.0, src="-", sure="sprawdzona"),
    "LVC14": dict(value="74LVC14A", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74LVC14APW", desc="6 bramek odwracających z histerezą", price=1.2, src="-", sure="szacunkowa"),
    "BAT54": dict(value="BAT54WS", footprint="Diode_SMD:D_SOD-323", mfr="dowolny", mpn="BAT54WS", desc="Dioda Schottky 30 V / 200 mA", price=0.15, src="-", sure="szacunkowa"),
    "R3k3P": dict(value="3k3", footprint=R12, mfr="dowolny", mpn="3,3 kΩ 0,25 W 1 %, 1206", desc="Rezystor SMD", price=0.10, src="-", sure="szacunkowa"),
    "BAV21": dict(value="BAV21WS", footprint="Diode_SMD:D_SOD-323", mfr="dowolny", mpn="BAV21WS-7-F", desc="Dioda szybka 200 V / 200 mA, SOD-323", price=0.15, src="-", sure="szacunkowa"),
    "R100k": dict(value="100k", footprint=R06, mfr="dowolny", mpn="100 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R150P": dict(value="150R", footprint=R12, mfr="dowolny", mpn="150 Ω 0,25 W 1 %, 1206", desc="Ogranicza prąd zwarcia żyły 5 V taśmy frontu", price=0.10, src="-", sure="szacunkowa"),
    "R47P": dict(value="47R", footprint=R12, mfr="dowolny", mpn="47 Ω 0,5 W 1 %, 1206", desc="Ogranicza prąd zwarcia żyły 3,3 V taśmy frontu", price=0.10, src="-", sure="szacunkowa"),
    "C47n": dict(value="47nF", footprint=C06, mfr="dowolny", mpn="47 nF 50 V X7R, 0603", desc="Kondensator przedłużania błysku", price=0.05, src="-", sure="szacunkowa"),
    "QBSS": dict(value="BSS138", footprint="Package_TO_SOT_SMD:SOT-23", mfr="onsemi / dowolny", mpn="BSS138", desc="Tranzystor N-MOSFET 50 V, próg maks. 1,5 V", price=0.20, src="-", sure="szacunkowa"),
    "SOCK40": dict(value='2x20 żeńskie', footprint="Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical", mpn='2749 (gniazdo 2x20 podwyższone, odstęp płytek 18,6 mm)', desc='Złącze Raspberry Pi, montaż od spodu; wystające kołki obciąć', price=24.0, src='Pololu, 6,58 USD (2026-12)', sure='sprawdzona', mfr='Pololu'),
    "R220": dict(value="220R", footprint=R06, mfr="dowolny", mpn="220 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R330": dict(value="330R", footprint=R06, mfr="dowolny", mpn="330 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R680": dict(value="680R", footprint=R06, mfr="dowolny", mpn="680 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R1Ms": dict(value="1M", footprint=R06, mfr="dowolny", mpn="1 MΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "TB9S": dict(value="ZACISK 9", footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-9-5.08_1x09_P5.08mm_Horizontal", mfr="Phoenix Contact / zamiennik", mpn="MKDS 1,5/9-5,08", desc="Zacisk śrubowy 9-torowy 5,08 mm; wysokość i śruby dopasować do osłon D9MG", price=9.0, src="-", sure="szacunkowa"),
    "FFC16": dict(value="FFC 16", footprint="Connector_FFC-FPC:Molex_200528-0160_1x16-1MP_P1.00mm_Horizontal", mfr="Molex", mpn="200528-0160", desc="Złącze ZIF taśmy FFC 16 żył, raster 1 mm, styki od dołu (od strony płytki)", price=5.0, src="-", sure="szacunkowa"),
    "HC595": dict(value="74HC595", footprint="Package_SO:TSSOP-16_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74HC595PW", desc="Rejestr przesuwny 8 wyjść z zatrzaskiem", price=1.2, src="-", sure="szacunkowa"),
    "RP1k": dict(value="4x1k", footprint="Resistor_SMD:R_Array_Convex_4x0603", mfr="dowolny", mpn="4 x 1 kΩ, 0603x4 (np. CAY16-102J4LF)", desc="Drabinka 4 rezystorów SMD", price=0.20, src="-", sure="szacunkowa"),
    "R100": dict(value="100R", footprint=R06, mfr="dowolny", mpn="100 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "DMP6023": dict(value="DMP6023", footprint="Package_SON:Diodes_PowerDI3333-8", mfr="Diodes Inc.", mpn="DMP6023LFGQ-7", desc="P-MOSFET 60 V, maks. 25 mΩ przy 10 V - odcina COM przy zlej polaryzacji".replace("zlej", "złej"), price=3.0, src="LCSC C461094", sure="szacunkowa"),
    "Z12": dict(value="12V", footprint="Diode_SMD:D_SOD-323", mfr="dowolny", mpn="BZT52C12S", desc="Dioda Zenera 12 V, ochrona bramki", price=0.1, src="-", sure="szacunkowa"),
    "SS110F": dict(value="SS110 FL", footprint="Diode_SMD:D_SOD-123F", mfr="dowolny", mpn="SS110 (SOD-123FL)", desc="Dioda Schottky 100 V / 1 A w małej obudowie SOD-123FL; pola porównać z kartą", price=0.3, src="-", sure="szacunkowa"),
    "TLC59711": dict(value="TLC59711", footprint="Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.75x3.43mm", mfr="Texas Instruments", mpn="TLC59711PWPR", desc="Sterownik 12 diod, prąd stały, PWM 16 bitów, szeregowy", price=8.0, src="LCSC C116842", sure="szacunkowa"),
    "LP5012": dict(value="LP5012", footprint="Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", mfr="Texas Instruments", mpn="LP5012PWR", desc="Sterownik 12 diod, prąd stały, PWM, I2C (0x14)", price=6.0, src="LCSC C1518705", sure="szacunkowa"),
    "RGB": dict(value="RGB", footprint="EPW:LED_RGB_61-238", mfr="Everlight", mpn="61-238/RSGCBKC-B02/ET", desc="Dioda RGB 5x5 mm, trzy osobne struktury", price=0.8, src="LCSC C111658", sure="szacunkowa"),
    "ADS1015": dict(value="ADS1015", footprint="Package_SO:VSSOP-10_3x3mm_P0.5mm", mfr="Texas Instruments", mpn="ADS1015IDGSR", desc="Przetwornik ADC 12 bitów, 4 wejścia, własne odniesienie, I2C (0x48)", price=8.0, src="LCSC C193969", sure="szacunkowa"),
    "R100A": dict(value="100R 0,1%", footprint=R12, mfr="dowolny", mpn="100 Ω 0,25 W 0,1 % 25 ppm, 1206 cienkowarstwowy", desc="Bocznik pomiarowy 4-20 mA", price=0.6, src="-", sure="szacunkowa"),
    "R15A": dict(value="15R 0,1%", footprint=R12, mfr="dowolny", mpn="15 Ω 0,25 W 0,1 % 25 ppm, 1206 cienkowarstwowy", desc="Bocznik pomiarowy i czujnik ograniczenia prądu", price=0.8, src="-", sure="szacunkowa"),
    "R100kA": dict(value="100k 0,1%", footprint=R06, mfr="dowolny", mpn="100 kΩ 0,1 W 0,1 % 25 ppm, 0603", desc="Dzielnik pomiarowy", price=0.3, src="-", sure="szacunkowa"),
    "R40k2A": dict(value="40k2 0,1%", footprint=R06, mfr="dowolny", mpn="40,2 kΩ 0,1 W 0,1 % 25 ppm, 0603", desc="Dzielnik pomiarowy", price=0.3, src="-", sure="szacunkowa"),
    "DMN6068": dict(value="DMN6068SE", footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2", mfr="Diodes Inc.", mpn="DMN6068SE-13", desc="N-MOSFET 60 V, 100 mΩ przy 4,5 V, SOT-223", price=1.6, src="LCSC C209902", sure="szacunkowa"),
    "SMAJ30A": dict(value="SMAJ30A", footprint="Diode_SMD:D_SMA", mfr="Littelfuse / dowolny", mpn="SMAJ30A", desc="Transil jednokierunkowy 30 V / 400 W, SMA", price=0.7, src="LCSC C148230", sure="szacunkowa"),
    "ADS1115": dict(value="ADS1115", footprint="Package_SO:VSSOP-10_3x3mm_P0.5mm", mfr="Texas Instruments", mpn="ADS1115IDGSR", desc="Przetwornik ADC 16 bitów, 4 wejścia, własne odniesienie, I2C", price=12.0, src="LCSC C37593", sure="szacunkowa"),
    "HCT595": dict(value="74HCT595", footprint="Package_SO:TSSOP-16_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74HCT595PW", desc="Rejestr przesuwny 8 wyjść z zatrzaskiem, progi TTL, zasilanie 5 V", price=1.8, src="-", sure="szacunkowa"),
    "R150k": dict(value="150k", footprint=R06, mfr="dowolny", mpn="150 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "FFC20": dict(value="FFC 20", footprint="Connector_FFC-FPC:Molex_200528-0200_1x20-1MP_P1.00mm_Horizontal", mfr="Molex", mpn="200528-0200", desc="Złącze ZIF taśmy FFC 20 żył, raster 1 mm, styki od dołu (od strony płytki)", price=6.0, src="-", sure="szacunkowa"),
    "TB3": dict(value='MCV 1,5/3-G-3,5', footprint=MCV % (3, 3), mfr='Phoenix Contact', mpn='MCV 1,5/3-G-3,5', desc='Złącze wtykowe pionowe 3-torowe, 3,5 mm', price=3.8, src='-', sure='szacunkowa'),
    "DIP8": dict(value='ADRES', footprint="Button_Switch_SMD:SW_DIP_SPSTx08_Slide_KingTek_DSHP08TS_W7.62mm_P1.27mm", mfr='KingTek', mpn='DSHP08TS', desc='Przełącznik DIP 8-pozycyjny SMD, raster 1,27 mm', price=5.0, src='-', sure='szacunkowa'),
    "MSMF030": dict(value="MF-MSMF030", footprint="Fuse:Fuse_1812_4532Metric", mfr="Bourns", mpn="MF-MSMF030-2", desc="Bezpiecznik polimerowy 30 V, Ihold 0,3 A, 1812 - zasilanie magistrali alarmowej", price=1.5, src="-", sure="szacunkowa"),
    "R820": dict(value="820R", footprint=R06, mfr="dowolny", mpn="820 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R2k2P": dict(value="2k2", footprint=R12, mfr="dowolny", mpn="2,2 kΩ 0,5 W 1 %, 1206", desc="Zasilanie linii czujek", price=0.10, src="-", sure="szacunkowa"),
    "R33k": dict(value="33k", footprint=R06, mfr="dowolny", mpn="33 kΩ 0,1 W 1 %, 0603", desc="Dzielnik pomiarowy linii", price=0.05, src="-", sure="szacunkowa"),
    "R143k": dict(value="143k", footprint=R06, mfr="dowolny", mpn="143 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R20k": dict(value="20k", footprint=R06, mfr="dowolny", mpn="20 kΩ 0,1 W 1 %, 0603", desc="Prąd diod RGB", price=0.05, src="-", sure="szacunkowa"),
    "R3k3": dict(value="3k3", footprint=R06, mfr="dowolny", mpn="3,3 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "C22u25": dict(value="22uF/25V", footprint="Capacitor_SMD:C_1210_3225Metric", mfr="dowolny", mpn="22 µF 25 V X7R, 1210", desc="Kondensator wyjściowy 12 V", price=2.5, src="-", sure="szacunkowa"),
    "L22u": dict(value="22uH", footprint="Inductor_SMD:L_Coilcraft_XAL7070-XXX", mfr="Coilcraft", mpn="XAL7070-223MEC", desc="Dławik 22 µH, 7,5x7,2 mm, nasycenie 5,6 A", price=round(3.25 * 3.65, 2), src="Coilcraft, 3,25 USD (2026-12)", sure="sprawdzona"),
    "SMF30A": dict(value="SMF30A", footprint="Diode_SMD:D_SOD-123F", mfr="Littelfuse / dowolny", mpn="SMF30A", desc="Transil jednokierunkowy 30 V / 200 W, SOD-123FL; pola porównać z kartą", price=0.40, src="-", sure="szacunkowa"),
    "HC4851": dict(value="74HC4851", footprint="Package_SO:TSSOP-16_4.4x5mm_P0.65mm", mfr="Texas Instruments", mpn="SN74HC4851PWR", desc="Przełącznik analogowy 8 na 1, odporny na przepięcie na nieczynnych wejściach", price=2.5, src="-", sure="szacunkowa"),
    "TPS4H160": dict(value="TPS4H160B", footprint="Package_SO:HTSSOP-28-1EP_4.4x9.7mm_P0.65mm_EP2.85x5.4mm_ThermalVias", mfr="Texas Instruments", mpn="TPS4H160BQPWPRQ1", desc="4 klucze od plusa 40 V / 160 mΩ z pomiarem i ograniczeniem prądu", price=round(1.65 * 3.65, 2), src="LCSC C471053, 1,65 USD (2026-12)", sure="sprawdzona"),
    "LVC08": dict(value="74LVC08A", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74LVC08APW", desc="4 bramki AND", price=1.0, src="-", sure="szacunkowa"),
    "AO3400": dict(value="AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", mfr="AOS / dowolny", mpn="AO3400A", desc="Tranzystor N-MOSFET 30 V, próg maks. 1,45 V", price=0.35, src="-", sure="szacunkowa"),
    "THVD2410": dict(value="THVD2410", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr="Texas Instruments", mpn="THVD2410DR", desc="Nadajnik-odbiornik RS-485 3,3 V, odporny na +-70 V na liniach", price=9.0, src="-", sure="szacunkowa"),
    "HDR3": dict(value="zworka 12/24", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", mfr="dowolny", mpn="listwa kołkowa 1x3 2,54 mm + zworka 3 A", desc="Wybór napięcia 12 V / 24 V", price=0.5, src="-", sure="szacunkowa"),
}

SYM = {k: "Device:R" for k in PARTS if k[0] == "R" and k[1].isdigit()}
SYM.update({k: "Device:C" for k in PARTS if k[0] == "C" and k[1].isdigit()})
SYM.update({
    "ISO808A": "EPW:ISO808A", "TCA9555": "Interface_Expansion:TCA9555PWR", "TLP291-4": "Isolator:TLP291-4", "TLP291": "Isolator:TLP291",
    "ADM2587E": "Interface_UART:ADM2587E", "DS3231MZ": "Timer_RTC:DS3231MZ", "TSR48": "Regulator_Switching:TSR_1-2450",
    "BC857B": "Transistor_BJT:BC857", "SMCJ28CA": "Device:D_TVS", "SMAJ30CA": "Device:D_TVS", "SM712": "Diode:SM712_SOT23",
    "STM32G431": "MCU_ST_STM32G4:STM32G431CBTx", "1N4148": "Device:D", "BAV21": "Device:D", "SS34": "Device:D_Schottky",
    "MSMF014": "Device:Polyfuse", "MFSM030": "Device:Polyfuse", "LED_G": "Device:LED", "LED_Y": "Device:LED", "LED_R": "Device:LED",
    "RP10k": "Device:R_Pack04", "C47u": "Device:C_Polarized", "XTAL8": "Device:Crystal_GND24", "FB": "Device:FerriteBead", "FBH": "Device:FerriteBead",
    "AP2112K": "Regulator_Linear:AP2112K-3.3", "TB2": "Connector:Screw_Terminal_01x02", "TB4": "Connector:Screw_Terminal_01x04",
    "TB6": "Connector:Screw_Terminal_01x06", "TB10": "Connector:Screw_Terminal_01x10", "DIP5": "Switch:SW_DIP_x05",
    "SOCK24": "Connector_Generic:Conn_02x12_Odd_Even", "PIN24": "Connector_Generic:Conn_02x12_Odd_Even",
    "SWD5": "Connector_Generic:Conn_01x05", "HDR2": "Connector_Generic:Conn_01x02", "BAT1220": "Device:Battery_Cell"})
SYM.update({"DMP6023": "EPW:PMOS_PDI3333", "Z12": "Device:D_Zener", "SS110F": "Device:D_Schottky", "TLC59711": "EPW:TLC59711", "LP5012": "EPW:LP5012", "RGB": "EPW:LED_RGB_3CH", "ADS1015": "Analog_ADC:ADS1015IDGS", "FFC20": "Connector_Generic_MountingPin:Conn_01x20_MountingPin"})
SYM.update({
    "LMR16006": "Regulator_Switching:LMR16006YQ", "TPS54560": "Regulator_Switching:TPS54560BDDA", "L33u": "Device:L", "L8u2": "Device:L",
    "B560C": "Device:D_Schottky", "SK510": "Device:D_Schottky", "FUSE3A": "Device:Fuse", "ISO1410": "Interface_UART:ISO3082DW", "F0505S": "EPW:DCDC_ISO_SIP7",
    "SC16IS752": "Interface_UART:SC16IS752IPW", "XTAL14": "Device:Crystal_GND24", "EE32": "Memory_EEPROM:24LC32", "Q7002": "Transistor_FET:2N7002", "QBSS": "Transistor_FET:BSS138", "AO3401": "Transistor_FET:AO3401A",
    "SHT41": "Sensor_Humidity:SHT4x", "INA237": "Sensor_Energy:INA226", "RSH10m": "Device:R", "PTC035": "Device:Polyfuse", "FAN4": "Connector_Generic:Conn_01x04",
    "IDC16": "Connector_Generic:Conn_02x08_Odd_Even", "TP": "Connector:TestPoint", "LVC14": "74xx:74HC14", "BAT54": "Device:D_Schottky",
    "BC847B": "Transistor_BJT:BC847", "Z15": "Device:D_Zener", "RELAY5": "Relay:G6K-2", "BTN": "Switch:SW_Push",
    "SOCK40": "Connector_Generic:Conn_02x20_Odd_Even", "IDC40": "Connector_Generic:Conn_02x20_Odd_Even", "TB4S": "Connector:Screw_Terminal_01x04", "TB3S": "Connector:Screw_Terminal_01x03", "VH2": "Connector_Generic:Conn_01x02", "TB3": "Connector:Screw_Terminal_01x03", "DIP8": "Switch:SW_DIP_x08",
    "C1000u": "Device:C_Polarized", "TB9S": "Connector:Screw_Terminal_01x09", "FFC16": "Connector_Generic_MountingPin:Conn_01x16_MountingPin", "HC595": "74xx:74HC595", "RP1k": "Device:R_Pack04"})
SYM.update({"DMN6068": "Device:Q_NMOS_GDS", "SMAJ30A": "Device:D_Zener", "ADS1115": "Analog_ADC:ADS1115IDGS", "HCT595": "74xx:74HCT595"})
SYM.update({"MSMF030": "Device:Polyfuse", "L22u": "Device:L", "SMF30A": "Device:D_Zener", "HC4851": "74xx:74HC4051", "TPS4H160": "EPW:TPS4H160B", "LVC08": "EPW:74LVC08_1", "AO3400": "Transistor_FET:AO3400A", "THVD2410": "Interface_UART:SP3485EN", "HDR3": "Connector_Generic:Conn_01x03"})

MECH = {
    "SEC01": [
        dict(qty=1, mpn="płytka drukowana 4-warstwowa 156,1 x 86,8 mm", desc="cena za sztukę przy 5 szt., bez wysyłki", price=45.00),
        dict(qty=1, mpn="Gainta D9MG", desc="obudowa na szynę TH35, 9 TE", price=31.00),
        dict(qty=1, mpn="Gainta D9MG-COVER-C", desc="pokrywa przezroczysta", price=3.50),
        dict(qty=1, mpn="taśma FFC 20 żył, raster 1 mm, ok. 15 cm, typ A (styki po tej samej stronie)", desc="SEC01 J401 - FRONT04 J201", price=6.00),
        dict(qty=4, mpn="wkręt do słupków obudowy", desc="mocowanie płytki; średnica z pomiaru słupka", price=0.30)],
    "FRONT04": [
        dict(qty=1, mpn="płytka drukowana 2-warstwowa 154,8 x 46 mm", desc="cena za sztukę przy 5 szt., bez wysyłki", price=12.00),
        dict(qty=4, mpn="tulejka dystansowa 3,5 mm, tworzywo, otwór 2,7 mm", desc="między słupkiem obudowy a płytką z diodami; wysokość z pomiaru", price=0.30),
        dict(qty=4, mpn="wkręt do słupków obudowy, dłuższy o tulejkę", desc="mocowanie frontu; średnica z pomiaru słupka", price=0.30)]}

# taśma SEC01 J401 - FRONT04 J201: styk n płytki głównej = styk 21 - n na froncie (złącze frontu od spodu, taśma typu A)
FRONT = {1: ("F_3V3", "+3V3"), 2: ("GND", "GND"), 3: ("FF_SCK", "F_SCK"), 4: ("GND", "GND"), 5: ("FF_SDI", "F_SDI"), 6: ("GND", "GND"), 7: ("FF_OK", "F_OK"), 8: ("FF_RUN", "LED_RUN"),
         9: ("GND", "GND"), 10: ("F_5V", "+5V"), 11: ("F_5V", "+5V"), 12: ("GND", "GND"), 13: ("FF_TX", "LED_TX"), 14: ("FF_RX", "LED_RX"), 15: ("FF_ERR", "LED_ERR"), 16: ("F_24V", "F_24V"),
         17: ("GND", "GND"), 18: ("REV_K", "REV_K"), 19: ("GND", "GND"), 20: ("F_3V3", "+3V3")}

PARTS.update({
    "R1kT": dict(value="1k 0,1%", footprint=R06, mfr="dowolny", mpn="1 kΩ 0,1 % 25 ppm, 0603", desc="Rezystor dokładny, wzmocnienie toru prądu", price=0.3, src="-", sure="szacunkowa"),
    "R15kT": dict(value="15k 0,1%", footprint=R06, mfr="dowolny", mpn="15 kΩ 0,1 % 25 ppm, 0603", desc="Rezystor dokładny, wzmocnienie toru prądu", price=0.3, src="-", sure="szacunkowa"),
    "R10kT": dict(value="10k 0,1%", footprint=R06, mfr="dowolny", mpn="10 kΩ 0,1 % 25 ppm, 0603", desc="Rezystor dokładny, dzielnik napięcia", price=0.3, src="-", sure="szacunkowa"),
    "R680kH": dict(value="680k", footprint=R12, mfr="dowolny", mpn="680 kΩ 0,25 W 0,5 % 50 ppm, 1206, min. 200 V", desc="Rezystor dzielnika 230/400 V", price=0.25, src="-", sure="szacunkowa"),
    "R1kP": dict(value="1k", footprint=R12, mfr="dowolny", mpn="1 kΩ 0,25 W 1 %, 1206", desc="Rezystor SMD", price=0.1, src="-", sure="szacunkowa"),
    "R33": dict(value="33R", footprint=R06, mfr="dowolny", mpn="33 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R49k9x": dict(value="49R9", footprint=R06, mfr="dowolny", mpn="49,9 Ω 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R12k1": dict(value="12k1", footprint=R06, mfr="dowolny", mpn="12,1 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R45k3": dict(value="45k3", footprint=R06, mfr="dowolny", mpn="45,3 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R680k": dict(value="680k", footprint=R06, mfr="dowolny", mpn="680 kΩ 0,1 W 1 %, 0603", desc="Rezystor SMD", price=0.05, src="-", sure="szacunkowa"),
    "R120P": dict(value="120R", footprint=R12, mfr="dowolny", mpn="120 Ω 0,25 W 1 %, 1206 (pomiar prądu cewki)", desc="Rezystor SMD", price=0.1, src="-", sure="szacunkowa"),
    "C220p": dict(value="220pF", footprint=C06, mfr="dowolny", mpn="220 pF 50 V C0G, 0603", desc="Kondensator filtru", price=0.08, src="-", sure="szacunkowa"),
    "C330p": dict(value="330pF", footprint=C06, mfr="dowolny", mpn="330 pF 50 V C0G, 0603", desc="Kondensator filtru", price=0.08, src="-", sure="szacunkowa"),
    "C3n3": dict(value="3,3nF", footprint=C06, mfr="dowolny", mpn="3,3 nF 50 V C0G, 0603", desc="Kondensator filtru", price=0.15, src="-", sure="szacunkowa"),
    "C33n": dict(value="33nF", footprint=C06, mfr="dowolny", mpn="33 nF 50 V X7R, 0603", desc="Kondensator filtru", price=0.08, src="-", sure="szacunkowa"),
    "C470p": dict(value="470pF", footprint=C06, mfr="dowolny", mpn="470 pF 50 V C0G, 0603", desc="Kondensator VDDCR", price=0.08, src="-", sure="szacunkowa"),
    "C2u2L": dict(value="2,2uF", footprint=C08, mfr="dowolny", mpn="2,2 µF 16 V X7R, 0805", desc="Kondensator VCAP procesora", price=0.2, src="-", sure="szacunkowa"),
    "SHUNT1m": dict(value="1mR 4-konc.", footprint="Resistor_SMD:R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm", mfr="Vishay / zamiennik", mpn="WSK2512 1 mΩ 1 %, 4 końcówki; pola i wariant grubości potwierdzić", desc="Bocznik pomiarowy toru prądowego", price=6.0, src="-", sure="szacunkowa"),
    "SMBJ5": dict(value="SMBJ5.0CA", footprint="Diode_SMD:D_SMB", mfr="Littelfuse / dowolny", mpn="SMBJ5.0CA", desc="Transil: droga dla prądu przekładnika, gdy bocznik pęknie", price=0.6, src="-", sure="szacunkowa"),
    "BAV99": dict(value="BAV99", footprint="Package_TO_SOT_SMD:SOT-23", mfr="Nexperia / dowolny", mpn="BAV99", desc="Dwie diody: ograniczenie do szyn +-5 V", price=0.15, src="-", sure="szacunkowa"),
    "AD7606C": dict(value="AD7606C-18", footprint="Package_QFP:LQFP-64_10x10mm_P0.5mm", mfr="Analog Devices", mpn="AD7606C-18BSTZ", desc="Przetwornik 8 kanałów naraz, 18 bitów, do 1 MSPS", price=200.0, src="LCSC, ok. 55 USD (2026-12)", sure="szacunkowa"),
    "OPA4197": dict(value="OPA4197", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Texas Instruments", mpn="OPA4197IPWR", desc="4 wzmacniacze precyzyjne 36 V, 10 MHz", price=14.0, src="-", sure="szacunkowa"),
    "LM339": dict(value="LM339", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="dowolny", mpn="LM339PWR", desc="4 komparatory z otwartym kolektorem", price=0.8, src="-", sure="szacunkowa"),
    "HC00": dict(value="74HC00", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74HC00PW", desc="4 bramki NAND", price=0.7, src="-", sure="szacunkowa"),
    "HC20": dict(value="74HC20", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74HC20PW", desc="2 bramki NAND 4-wejściowe", price=0.9, src="-", sure="szacunkowa"),
    "HC14": dict(value="74HC14", footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", mfr="Nexperia / TI", mpn="74HC14PW", desc="6 inwerterów Schmitta", price=0.7, src="-", sure="szacunkowa"),
    "HCT4053": dict(value="74HCT4053", footprint="Package_SO:TSSOP-16_4.4x5mm_P0.65mm", mfr="Nexperia", mpn="74HCT4053PW", desc="3 przełączniki analogowe +-5 V, sterowanie TTL", price=1.5, src="-", sure="szacunkowa"),
    "MCP4728": dict(value="MCP4728", footprint="Package_SO:MSOP-10_3x3mm_P0.5mm", mfr="Microchip", mpn="MCP4728-E/UN", desc="4 x DAC 12 bitów I2C z pamięcią nastawy", price=12.0, src="-", sure="szacunkowa"),
    "ISO7760": dict(value="ISO7760", footprint="Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", mfr="Texas Instruments", mpn="ISO7760DWR", desc="Izolator 6 kanałów w jedną stronę, 100 Mbit/s, stan domyślny wysoki", price=14.0, src="-", sure="szacunkowa"),
    "ISO1540": dict(value="ISO1540", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr="Texas Instruments", mpn="ISO1540DR", desc="Izolator magistrali I2C", price=14.0, src="-", sure="szacunkowa"),
    "SN6505B": dict(value="SN6505B", footprint="Package_TO_SOT_SMD:SOT-23-6", mfr="Texas Instruments", mpn="SN6505BDBVR", desc="Sterownik transformatora przeciwsobnego 1 A, 420 kHz", price=7.0, src="-", sure="szacunkowa"),
    "TRAFO": dict(value="750313638", footprint="EPW:WE_PPTI_9.1x12.7", mfr="Wurth", mpn="750313638", desc="Transformator 1:1,3, 5 kV rms; wyprowadzenia i pola potwierdzić z kartą", price=16.0, src="Farnell, 3,66 EUR (2026-12)", sure="sprawdzona"),
    "SS14": dict(value="SS14", footprint="Diode_SMD:D_SMA", mfr="dowolny", mpn="SS14", desc="Dioda Schottky 40 V / 1 A, SMA", price=0.3, src="-", sure="szacunkowa"),
    "MIC5219": dict(value="MIC5219-5.0", footprint="Package_TO_SOT_SMD:SOT-23-5", mfr="Microchip", mpn="MIC5219-5.0YM5-TR", desc="Stabilizator 5 V / 500 mA", price=3.0, src="-", sure="szacunkowa"),
    "TPS7A30": dict(value="TPS7A3001", footprint="Package_SO:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm_ThermalVias", mfr="Texas Instruments", mpn="TPS7A3001DGNR", desc="Stabilizator ujemny nastawny -3..-35 V / 200 mA", price=9.0, src="-", sure="szacunkowa"),
    "ADS7828": dict(value="ADS7828", footprint="Package_SO:TSSOP-16_4.4x5mm_P0.65mm", mfr="Texas Instruments", mpn="ADS7828E/2K5", desc="ADC 8 kanałów 12 bitów I2C", price=12.0, src="-", sure="szacunkowa"),
    "FUSE1A": dict(value="T1A", footprint="Fuse:Fuse_Littelfuse-NANO2-451_453", mfr="Littelfuse", mpn="0452001.MRL (NANO2 zwłoczny 1 A)", desc="Bezpiecznik topikowy zwłoczny SMD 1 A / 125 V", price=4.0, src="-", sure="szacunkowa"),
    "PTC110": dict(value="MF-MSMF110", footprint="Fuse:Fuse_1812_4532Metric", mfr="Bourns", mpn="MF-MSMF110/16-2", desc="Bezpiecznik polimerowy 16 V, Ihold 1,1 A, 1812", price=1.5, src="-", sure="szacunkowa"),
    "STM32H723": dict(value="STM32H723VGT6", footprint="Package_QFP:LQFP-100_14x14mm_P0.5mm", mfr="STMicroelectronics", mpn="STM32H723VGT6", desc="Mikrokontroler Cortex-M7 550 MHz, 1 MB Flash, 564 kB RAM, Ethernet", price=60.0, src="-", sure="szacunkowa"),
    "XTAL25": dict(value="25 MHz", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", mfr="dowolny", mpn="25 MHz, CL 8-10 pF, +-30 ppm, 3225", desc="Kwarc", price=1.2, src="-", sure="szacunkowa"),
    "LAN8742": dict(value="LAN8742A", footprint="Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias", mfr="Microchip", mpn="LAN8742A-CZ-TR", desc="Warstwa fizyczna Ethernet 10/100 RMII", price=9.0, src="-", sure="szacunkowa"),
    "RJ45": dict(value="HR911105A", footprint="Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal", mfr="HanRun", mpn="HR911105A", desc="Gniazdo RJ45 z transformatorem i diodami", price=5.0, src="LCSC C12074, 1,24 USD (2026-12)", sure="sprawdzona"),
    "PSRAM": dict(value="APS6404L", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr="AP Memory", mpn="APS6404L-3SQR-SN", desc="Pamięć przebiegów 8 MB, QSPI", price=6.0, src="-", sure="szacunkowa"),
    "USD": dict(value="microSD", footprint="Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5", mfr="Hirose", mpn="DM3AT-SF-PEJM5", desc="Gniazdo microSD na rejestracje", price=9.0, src="-", sure="szacunkowa"),
    "TLV62569": dict(value="TLV62569", footprint="Package_TO_SOT_SMD:SOT-23-5", mfr="Texas Instruments", mpn="TLV62569DBVR", desc="Przetwornica 5 V na 3,3 V / 2 A", price=2.0, src="-", sure="szacunkowa"),
    "L2u2": dict(value="2,2uH", footprint="Inductor_SMD:L_Sunlord_SWPA4030S", mfr="Sunlord", mpn="SWPA4030S2R2MT", desc="Dławik 2,2 µH, 4x4 mm, nasycenie min. 3 A do potwierdzenia", price=1.0, src="-", sure="szacunkowa"),
})
SYM.update({k: "Device:R" for k in PARTS if k[0] == "R" and k[1].isdigit() and k not in SYM})
SYM.update({k: "Device:C" for k in PARTS if k[0] == "C" and k[1].isdigit() and k not in SYM})
SYM.update({"SHUNT1m": "Device:R_Shunt", "SMBJ5": "Device:D_TVS", "BAV99": "EPW:BAV99_1", "AD7606C": "EPW:AD7606C18", "OPA4197": "EPW:OPA4197_1", "LM339": "EPW:LM339_1", "HC00": "EPW:HC00_1", "HC20": "EPW:HC20_1", "HC14": "EPW:HC14_1", "HCT4053": "EPW:HCT4053_1",
            "MCP4728": "Analog_DAC:MCP4728", "ISO7760": "Isolator:ISO7760DW", "ISO1540": "Isolator:ISO1540", "SN6505B": "Power_Management:SN6505BDBV", "TRAFO": "EPW:TRAFO_PP", "SS14": "Device:D_Schottky", "MIC5219": "Regulator_Linear:MIC5219-5.0YM5", "TPS7A30": "EPW:TPS7A30_1",
            "ADS7828": "Analog_ADC:ADS7828", "FUSE1A": "Device:Fuse", "PTC110": "Device:Polyfuse", "STM32H723": "MCU_ST_STM32H7:STM32H723VGTx", "XTAL25": "Device:Crystal_GND24", "LAN8742": "Interface_Ethernet:LAN8742A", "RJ45": "Connector:RJ45_Hanrun_HR911105A_Horizontal", "PSRAM": "EPW:APS6404_1",
            "USD": "Connector:Micro_SD_Card_Det_Hirose_DM3AT", "TLV62569": "Regulator_Switching:TLV62569DBV", "L2u2": "Device:L"})

# taśmy EPM01 - FRONT05: styk n płytki głównej = styk 21 - n na froncie. Układ mas i 5 V symetryczny: taśma złego typu nie zwiera szyn.
J_SZYBKA = {1: "GND", 2: "SCLK", 3: "GND", 4: "SDI", 5: "TRIP4", 6: "GND", 7: "CS1", 8: "CS2", 9: "CS3", 10: "GND", 11: "GND", 12: "RSCLK", 13: "IRQ0_N", 14: "D1", 15: "GND", 16: "D2", 17: "TRIP5", 18: "GND", 19: "OC1_N", 20: "GND"}
J_WOLNA = {1: "F_5V", 2: "F_5V", 3: "GND", 4: "F_24V", 5: "REV_K", 6: "SCL", 7: "SDA", 8: "GND", 9: "TRIP1", 10: "TRIP2", 11: "TRIP3", 12: "OC2_N", 13: "GND", 14: "OC3_N", 15: "U_TXD", 16: "U_RXD", 17: "U_DE", 18: "GND", 19: "F_5V", 20: "F_5V"}

MECH["EPM01"] = [dict(MECH["SEC01"][0], mpn="płytka drukowana 6-warstwowa 156,1 x 86,8 mm, miedź zewnętrzna 70 µm (cena szacunkowa, wycenić)", price=160.0)] + MECH["SEC01"][1:3] + [dict(MECH["SEC01"][3], qty=2, desc="EPM01 J301, J302 - FRONT05 J201, J202")] + MECH["SEC01"][4:]
MECH["FRONT05"] = [dict(MECH["FRONT04"][0], mpn="płytka drukowana 6-warstwowa 154,8 x 46 mm (cena szacunkowa, wycenić)", price=70.0)] + MECH["FRONT04"][1:]
PARTS["MAX809"] = dict(value="MAX809M", footprint="Package_TO_SOT_SMD:SOT-23", mfr="onsemi / Diodes (APX809)", mpn="MAX809MTRG", desc="Nadzór napięcia 4,38 V, wyjście aktywne niskie, opóźnienie ok. 200 ms", price=0.8, src="-", sure="szacunkowa")
SYM["MAX809"] = "EPW:MAX809_1"
_r = lambda v, m, f=R06, c=0.05: dict(value=v, footprint=f, mfr="dowolny", mpn=m, desc="Rezystor SMD", price=c, src="-", sure="szacunkowa")
_u = lambda v, f, mf, m, d, c: dict(value=v, footprint=f, mfr=mf, mpn=m, desc=d, price=c, src="-", sure="szacunkowa")
PARTS.update({
    "R820kH": _r("820k", "820 kΩ 0,25 W 0,5 % 50 ppm, 1206, min. 200 V", R12, 0.25), "R30k9": _r("30k9", "30,9 kΩ 0,1 W 1 %, 0603"), "R300": _r("300R", "300 Ω 0,1 W 1 %, 0603"), "R430": _r("430R", "430 Ω 0,1 W 1 %, 0603"),
    "C3p": dict(value="3-10pF", footprint=C06, mfr="dowolny", mpn="kondensator C0G 0603, dobrać na prototypie", desc="Opóźnienie danych SPI, nie montować", price=0.05, src="-", sure="szacunkowa"),
    "RP100k": _u("4x100k", "Resistor_SMD:R_Array_Convex_4x0603", "dowolny", "4 x 100 kΩ, 0603x4", "Drabinka 4 rezystorów SMD", 0.2),
    "S5M": _u("S5MB", "Diode_SMD:D_SMB", "Taiwan Semiconductor / zamiennik", "S5MB (1000 V / 5 A, SMB)", "Para przeciwsobna: trwała droga prądu przekładnika, gdy bocznik pęknie", 0.6),
    "DS4520": _u("DS4520", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", "Analog Devices (Maxim)", "DS4520E+", "9 wyjść I2C z pamięcią nieulotną: nastawa wraca sama po zaniku zasilania", 22.0),
    "ISO1640DW": _u("ISO1640", "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", "Texas Instruments", "ISO1640BDWR", "Izolator I2C 5 kV rms, odstęp ponad 8 mm", 17.0),
    "ADP7118": _u("ADP7118-5.0", "Package_TO_SOT_SMD:TSOT-23-5", "Analog Devices", "ADP7118AUJZ-5.0-R7", "Stabilizator 5 V / 200 mA, stabilny z ceramiką", 14.0),
    "LM2901": _u("LM2901", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "dowolny", "LM2901PWR", "4 komparatory z otwartym kolektorem, -40..125 st. C", 1.0)})
PARTS["LAN8742"].update(mpn="LAN8742Ai-CZ-TR")
SYM.update({k: "Device:R" for k in ("R820kH", "R30k9", "R300", "R430")}); SYM.update({"C3p": "Device:C", "RP100k": "Device:R_Pack04", "S5M": "Device:D", "DS4520": "EPW:DS4520_1", "ISO1640DW": "EPW:ISO1640DW_1", "ADP7118": "EPW:ADP7118_1", "LM2901": "EPW:LM339_1"})
PARTS["C1n_Y1"] = dict(value="1nF Y1", footprint="Capacitor_THT:C_Disc_D9.0mm_W5.0mm_P10.00mm", mfr="Murata / Vishay", mpn="1 nF Y1 250 V AC, dyskowy, raster 10 mm", desc="Kondensator bezpieczeństwa między masą pomiarową a logiką", price=1.5, src="-", sure="szacunkowa")
SYM["C1n_Y1"] = "Device:C"
PARTS["TB9M"] = dict(value="ZACISK 9", footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-9-5.08_1x09_P5.08mm_Horizontal", mfr="Phoenix Contact", mpn="MKDS 3/9-5,08 (1707331)", desc="Zacisk śrubowy 9-torowy 5,08 mm, 24 A; wysokość i śruby dopasować do osłon D9MG", price=22.0, src="-", sure="szacunkowa")
SYM["TB9M"] = SYM["TB9S"]

from rs485b import czesci as _cz  # noqa: E402
_cz(PARTS, SYM)
PARTS["R820kH"] = dict(value="820k", footprint=R12, mfr="Panasonic", mpn="ERJP08F8203V", desc="Rezystor odporny na udary, 1206, 500 V ciągle, 1000 V przeciążenie", price=0.9, src="-", sure="szacunkowa")
PARTS["SS14"].update(value="SS14 FL", footprint="Diode_SMD:D_SOD-123F", mpn="SS14 w SOD-123FL (np. onsemi SS14FL)", desc="Dioda Schottky 40 V / 1 A w małej obudowie, przy transformatorze")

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
MECH["EPM01"][0].update(mpn="płytka drukowana 6-warstwowa 156,1 x 86,8 mm (cena szacunkowa, wycenić)", price=160.0)
MECH["FRONT05"][0].update(mpn="płytka drukowana 6-warstwowa 154,8 x 46 mm (cena szacunkowa, wycenić)", price=70.0)

PARTS["TPS2553"] = _u("TPS2553", "Package_TO_SOT_SMD:SOT-23-6", "Texas Instruments", "TPS2553DBVR", "Klucz 5 V z ograniczeniem prądu, osłania +5 V przed zwarciem na froncie", 3.0); SYM["TPS2553"] = "EPW:TPS2553_1"
PARTS["R24k3"] = _r("24k3", "24,3 kΩ 0,1 W 1 %, 0603"); SYM["R24k3"] = "Device:R"
PARTS["SMCJ30CA"] = dict(PARTS["SMCJ28CA"], value="SMCJ30CA", mpn="SMCJ30CA"); SYM["SMCJ30CA"] = SYM["SMCJ28CA"]
PARTS["HC03"] = dict(PARTS["HC00"], value="74HC03", mpn="74HC03PW", desc="4 bramki NAND z otwartym drenem"); SYM["HC03"] = "EPW:HC03_1"
PARTS["SMF5CA"] = _u("SMF5.0CA", "Diode_SMD:D_SOD-123F", "Littelfuse / zamiennik", "SMF5.0CA", "Transil dwukierunkowy przy zacisku przekładnika, niski (pod płytką jest ok. 2,5 mm)", 0.4); SYM["SMF5CA"] = "Device:D_TVS"
PARTS["B360A"] = _u("B360A", "Diode_SMD:D_SMA", "Diodes Inc.", "B360A-13-F", "Dioda Schottky 60 V / 3 A, SMA", 0.8); SYM["B360A"] = "Device:D_Schottky"
PARTS["L8u2S"] = dict(PARTS["L8u2"], footprint="Inductor_SMD:L_Coilcraft_XAL6060-XXX", mpn="XAL6060-822MEC", desc="Dławik 8,2 µH, 6,4x6,6 mm"); SYM["L8u2S"] = "Device:L"
PARTS["TB9HV"] = dict(PARTS["TB9S"], footprint="EPW:MKDS-1,5-9_pola_owalne", desc="Zacisk śrubowy 9-torowy 5,08 mm; pola 2,0 mm dla odstępu 3 mm N-PE"); SYM["TB9HV"] = SYM["TB9S"]

# ---- rev. D: styki wyłączające K1, K2
PARTS["ISO7762F"] = dict(PARTS["ISO7760"], value="ISO7762F", mpn="ISO7762FDWR", desc="Izolator 6 kanałów (4 + 2), 5 kV, stan domyślny niski: zanik zasilania nie załącza przekaźnika"); SYM["ISO7762F"] = "Isolator:ISO7762FDW"
PARTS["PRZEK"] = _u("G5NB-1A4-E DC5", "Relay_THT:Relay_SPST_Omron_G5NB", "Omron", "G5NB-1A4-E DC5", "Przekaźnik 1 styk zwierny, wersja -E: 5 A 250 V AC, 3 A 30 V DC (bez -E tylko 3 A), cewka 5 V 40 mA, 10 kV udar cewka-styk", 7.0); SYM["PRZEK"] = "Relay:Relay_SPST-NO"
PARTS["LVC1G08"] = _u("74LVC1G08", "Package_TO_SOT_SMD:SOT-23-5", "TI / Nexperia", "SN74LVC1G08DBVR", "Jedna bramka AND", 0.6); SYM["LVC1G08"] = "74xGxx:74LVC1G08"
