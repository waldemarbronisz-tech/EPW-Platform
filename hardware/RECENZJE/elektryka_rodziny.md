# Recenzja elektryczna rodziny EPW: CORE01 E, ADA01 H, KARIS01 B, SEC01 B, FRONT01-04

29.12.2026. Podstawa: netlisty wygenerowane od nowa z kopii `/home/claude/fin2/k` (fronty 01-04 z `/home/claude/fin/k`, bo w `fin2/k` ich nie ma). To obliczenia i karty katalogowe. **Nic nie zmierzono.**

**Wynik: KRYTYCZNE 0, WAŻNE 6, DROBNE 14.** Nowy tor RS-485 magistrali głównej ma poprawne nóżki, kierunki i stany. Wymaganie „24 V nie niszczy” spełnia obliczeniowo tylko on. Magistrala alarmowa w SEC01 z założoną zworką go nie spełnia (W1).

Na 8 płytkach wszystkie pady z numerem mają na PCB tę samą sieć co w schemacie, połączeń brakujących 0.

## KRYTYCZNE

Brak.

## WAŻNE

### W1. SEC01: terminator magistrali alarmowej spali się przy 24 V (R1204, J1201)
- **Dowód:** R1204 = 120 Ω, 1206, 0,25 W, wpięty wprost między KA i KB przez zworkę, bez bezpiecznika. 24 V: 24²/120 = **4,8 W (19 x za dużo)**. 30 V: 7,5 W. Na X1201 obok A (nóżka 4) jest +12 V (nóżka 3): już 12 V między A i B daje 1,2 W (4,8 x za dużo).
- `EPW-ADA-Secure_README.md`, wiersz 87, twierdzi, że „magistrala alarmowa i linie wytrzymują”. Przy założonej zworce to nieprawda. Bez zworki tak: U1201 wytrzymuje ±70 V, D1201/D1202 nie przewodzą do 33,3 V.
- **Poprawka:** to samo co na magistrali głównej: 100 Ω 2 W 2512 + 1206L005/60WR w szereg.

### W2. SEC01: bezpiecznik 4 A w szafie nie chroni wlutowanego F601 (3 A)
- **Dowód:** README, wiersze 47 i 89: w szafie zwłoczny 4 A i zdanie, że chroni on F601. Przy przeciążeniu 6 A F601 ma 200 % prądu i przepala się w 1-60 s, a bezpiecznik 4 A ma dopiero 150 %. Pierwszy pada element wlutowany.
- Ograniczniki też nie wystarczą: 4 x 0,61 A + 3 x 1,33 A = **6,4 A**, ponad dwa razy więcej niż F601. Wspólne zwarcie przewodów syren i czujek może wyłączyć alarm do czasu lutowania.
- **Poprawka:** w szafie 2 A zwłoczny. Bilans: 12 V x 2,5 A / 0,9 / 18 V + 0,18 A = 2,03 A przy 18 V, 1,5 A przy 24 V, więc podnieść dolną granicę zasilania do 20 V. Lepiej: F601 w oprawce. Selektywność sprawdzić na krzywych obu bezpieczników.

### W3. CORE01: `PSU_MAX_CURRENT=5000` przekracza możliwości przetwornicy U201
- **Dowód:** Raspberry Pi 5,0 A + 2 x F0505S 0,23 A + wentylator ok. 0,2 A + front ok. 0,1 A + przekaźnik 0,02 A = **ok. 5,55 A**. TPS54560B ma 5 A.
- D203 (B560C) przy 5 A: 5 x 0,70 x (1 - 5,1/24) = **2,8 W** w zamkniętej obudowie. Przy 3,6 A: 2,0 W.
- README rev. D, wiersz 99, dopuszcza 5000 po próbie przy 3 A. Ta próba nie dowodzi niczego o 5 A.
- **Poprawka:** skreślić 5000. Ciągle najwyżej 3000, po próbie cieplnej przy 4 A w zamkniętej obudowie najwyżej 4000.

### W4. KARIS01: wejście ADS1115 obciąża dzielnik i psuje deklarowane „ok. 1 % bez kalibracji” (R1x05, R1x06)
- **Dowód:** dzielnik 100 k / 40,2 k ma opór wyjściowy 28,7 kΩ. ADS1115: 6 MΩ do masy i 15 MΩ różnicowo (zakres ±4,096 V) albo 4,9 MΩ (±2,048 V). Traktując oba równolegle: **-0,66 %** i **-1,05 %**. Sam ten błąd zużywa cały budżet, a zmienia się po przełączeniu zakresu.
- **Poprawka:** R1x05 = 20 kΩ, R1x06 = 8,06 kΩ (0,1 %), C1x01 = 470 nF. Błąd spada do -0,13 % / -0,21 %. Przy 24 V na wejściu do ADS1115 popłynie ok. 1 mA (dopuszczalne 10 mA). Opór wejścia 0-10 V spadnie do 28 kΩ. Uwzględnić bocznikowanie 215 Ω przez 28 kΩ (0,8 %, znane).
- Bez zmiany płytki: kalibrować osobno każdy kanał i każdy zakres.

### W5. SEC01: zasilanie do 30 V, a D601 (SMCJ28CA) pracuje do 28 V
- **Dowód:** README: 18-30 V. SMCJ28CA: napięcie pracy 28 V, przebicie od 31,1 V w 25 °C. Na mrozie próg spada (ok. 0,1 %/K, wartość typowa), więc przy 30 V zapas znika.
- Zamiana na SMCJ30CA jest gorsza: ogranicza do 48,4 V, a TPS4H160B znosi 48 V.
- **Poprawka:** w dokumentacji 20-28 V, jak w CORE.

### W6. Dokumenty przeczą nowym płytkom
- **CORE, wentylator:** README rev. D (wiersz 80) i obecny EPW OS: 0 = pełne obroty. Rev. E: Q801 i Q802 dają **1 = kręci, 0 = stoi**. Autor ostrzega o tym w pakiecie, ale stare pliki dalej leżą obok. Ze starym programem wentylator stanie, gdy będzie gorąco.
- **CORE, J801:** README rev. D opisuje 4 styki, płytka ma 3.
- **SEC01:** README, wiersz 87, mówi jeszcze, że 24 V niszczy D501.
- **Poprawka:** poprawić README i EPW OS przed pierwszym uruchomieniem rev. E.

## DROBNE

| Nr | Płytka, element | Dowód | Poprawka |
|---|---|---|---|
| D1 | wszystkie, F501 / F601 terminatora | prąd do 3,3 V / 103,6 Ω = 32 mA; F501 trzyma 33 mA w 60 °C i 28 mA w 70 °C | zmierzyć temperaturę przy F501, granica 60 °C. Większy 1206L010/60 odpada: zadziała od 0,25 A, a przy 24 V płynie najwyżej 0,23 A |
| D2 | wszystkie, U503 | poniżej 25 V układ nie ogranicza prądu do 5 mA. Nadawanie na linię z 24 V: do 0,25 A x 24 V = 6 W i cykle wyłącznika cieplnego | program przestaje nadawać po serii błędów; w próbie dodać nadawanie |
| D3 | wszystkie, R505 | 5,4 W przy 24 V, 8,4 W przy 30 V do zadziałania F501; w BOM „dowolny” | wpisać typ odporny na impulsy, np. Bourns CRM2512 albo Vishay CRCW2512-HP |
| D4 | wszystkie, D501 | ogranicza do 66 V przy 8 A, układ ma 70 V: zapas 4 V. Udar ponad 8 A nieopisany | próba udarowa |
| D5 | SEC01, R1111-R1113 | syrena podłączona i wyłączona: 58 mW przy 24 V, 78 mW przy 28 V, na 0603 0,1 W. Przez wyłączoną syrenę płynie 2,4 mA: dioda może się żarzyć | 47 kΩ 0805 |
| D6 | SEC01, U1102 | przerwa przy 24 V daje 2,0 V różnicy, próg układu 1,6-2,6 V: FLT_SYG przypadkowe | przerwę wykrywać przez MUX4; 47 kΩ z D5 też to usuwa |
| D7 | SEC01, U202 | wszystkie diody białe, oba RS-485 i przekaźniki: ok. 537 mA z 600 mA, zapas 10 % | program ogranicza jasność |
| D8 | KARIS01, F601-F608 | README: 0,1 A na czujnik. MF-MSMF014 trzyma 0,09 A w 60 °C | napisać 0,08 A |
| D9 | KARIS01, R1x01, R1x02 | 24 V na wejściu 4-20 mA: ok. 43 mA, 0,19 W z 0,25 W; na mrozie ok. 50 mA i 0,25 W, zapas 0 | rezystory 0,5 W albo program odłącza kanał |
| D10 | ADA01, R605, R705 | odwrócone 30 V: 28,1²/3300 = 0,24 W z 0,25 W | 4,7 kΩ (0,17 W) |
| D11 | ADA01, U601, U701 | ISO808A znosi 45 V, SMCJ28CA ogranicza do 45,4 V przy 33 A | próba udarowa; nie zwiększać napięcia D602, D702 |
| D12 | ADA01, program | ISO808A po powrocie OUT_EN wymaga ponownego wpisania wyjść; cykl SS krótszy niż 136 µs | wysyłać stan wyjść okresowo, SPI co najmniej 200 kHz |
| D13 | CORE01, U401 | część jąder Linuksa od 6.1 zamieniała RTS_ON_SEND na tryb odwrócony. Na tej płytce DE byłoby 1 podczas odbioru i zablokowałoby magistralę | sprawdzić DE_A i DE_B oscyloskopem na użytym obrazie systemu |
| D14 | ADA, KARIS, SEC: C201 | 47 µF 50 V za transilem 48,4 V: zapas 3 % | kondensator 63 V |

## RS-485 magistrali głównej: przypadki

Numery 5xx, w CORE także 6xx. We wszystkich czterech projektach układ połączeń jest taki sam.

| Przypadek | Wynik |
|---|---|
| 24 V lub 30 V: A-0V albo B-0V | układ znosi ±70 V, D501 nie przewodzi do 32 V. Bez uszkodzeń |
| odwrotnie (0V-A, 0V-B) | tak samo, D501 jest dwukierunkowy |
| A-B, zworka zdjęta | bez drogi dla prądu. Bez uszkodzeń |
| A-B, zworka założona, 24 V | start 0,20-0,23 A, R505 4,0-5,4 W; F501 zadziała (próg 0,15 A w 20 °C). Potem ok. 25 mA, R505 62 mW, F501 0,6 W |
| A-B, zworka założona, 30 V | start 0,25-0,29 A, R505 6,2-8,4 W; potem 20 mA. F501 ma 60 V |
| A-0V, zworka założona | B podciąga się do 24 V przez terminator. Prąd płynie tylko podczas nadawania, F501 go odcina |
| 24 V między 0V a EKRAN | R508 1 MΩ: 24 µA, C507 2 kV. Bez uszkodzeń |

Kierunki i stany:
- TXD → INA (3) → OUTA (14) → D (4). DE → INB (4) → OUTB (13) → DE i /RE (3, 2). R (1) → INC (12) → OUTC (5) → RXD. **Zgodne.**
- Brak 3,3 V logiki: wersja F daje na wyjściach 0, więc DE = 0 i magistrala jest wolna.
- Brak zasilania strony magistrali: RXD = 0 na stałe.
- Podczas nadawania wyjście R jest odłączone, R506 (10 kΩ) trzyma 1.
- CORE po resecie: RTS = 1, Q401/Q402 przewodzą, DE = 0. ADA, KARIS, SEC: R502 do masy.

## Elementy mocy: obliczenie i zapas

| Płytka, element | Obliczenie | Granica | Zapas |
|---|---|---|---|
| R501 270 Ω | 5,64²/270 = 0,12 W | 0,25 W | 53 % |
| F0505S | ok. 95 mA na wyjściu | 200 mA | 52 % |
| U502 AP2112K, wejście | 5 V +10 % +2,5 % = 5,64 V | 6,0 V | 6 % |
| CORE U201, prąd szczytowy przy 5 A | 5 + 1,22/2 = 5,6 A | 6,3 A (min.) | 11 % |
| CORE L201 | 5,6 A | 18,3 A | 69 % |
| CORE D203 przy 3,6 A | 2,0 W | nie ustalono | **do próby** |
| CORE F201, 3,6 A z 5 V przy 20,4 V | 1,0 A | 2,25 A (75 % z 3 A) | 55 % |
| CORE R207 10 mΩ przy 3 A | 0,09 W; 30 mV | 0,5 W; 41 mV | 82 %; 27 % |
| SEC U601 przy 2,5 A | 2,5 + 0,34 = 2,8 A | 5 A ciągle | 43 % |
| SEC L601 | 2,8 A | 5,6 A | 50 % |
| SEC D603 przy 2,5 A | 2,5 x 0,7 x 0,5 = 0,9 W | nie ustalono | do próby |
| SEC U1101, kanał 0,61 A | 0,61² x 0,28 = 0,10 W | wyłącznik cieplny | duży |
| SEC U1102, 3 x 1,33 A | 1,5 W x 32,7 K/W = +49 K | 150 °C | ok. 40 K przy 60 °C |
| U202 LMR16006X (SEC, najgorsza) | 0,54 A; szczyt 0,62 A | 0,6 A; 1,2 A | 10 %; 48 % |
| L201 33 µH | 0,62 A | 1,8 A | 66 % |
| F201 MF-SM030 (SEC, 18 V) | 0,18 A | 0,20 A w 60 °C | 10 % |
| ADA U601, 8 x 0,5 A | 8 x 0,25 x 0,26 = 0,52 W, +9 K | 150 °C | duży |
| ADA Q601, 4 A | 16 x 0,025 x 1,5 = 0,6 W | 1,0 W | 40 % |
| ADA R901-R916 (wejścia) | 24 V: 0,10 W; 30 V: 0,17 W | 0,25 W | 58 %; 33 % |
| ADA R801-R816 (odczyt) | 24 V: 60 mW; 30 V: 96 mW | 125 mW | 52 %; 23 % |
| KARIS Q1x01, 24 V / 30 V na wejściu | 0,64 W / 0,90 W | 2,0 W w 25 °C | 68 % / 55 % |
| R208, R205 (zła polaryzacja, 24 V) | 0,09 W | 0,25 W | 62 % |
| Fronty: F402 w SEC | 84 x 2,48 = 208 mA | 350 mA w 20 °C | 41 % |

## Parametry potwierdzone

| Obszar | Wynik | Źródło |
|---|---|---|
| THVD2410 | nóżki 1-8 zgodne; 3-5,5 V; ±70 V; zwarcie ±250 mA | [TI](https://www.ti.com/lit/ds/symlink/thvd2410.pdf) |
| ISO7731F | nóżki 1-16 zgodne; brak zasilania wejścia = 0 | [TI](https://www.ti.com/lit/ds/symlink/iso7731.pdf) |
| NUP3105L | 32 V, przebicie od 35,6 V, 59 V / 5 A, 66 V / 8 A; 3 = wspólna | [onsemi](https://www.onsemi.com/pdf/datasheet/nup3105l-d.pdf) |
| F0505S-1WR3 | **1 = Vin, 2 = GND, 5 = 0V, 7 = +Vo** (rysunek, str. 7); min. 20 mA, R501 daje 18,5 mA plus odbiory | [Mornsun](https://www.mornsun-power.com/public/uploads/pdf/E_S-1WR3.pdf) |
| 1206L005/60WR | 0,05 / 0,15 A, 60 V, 3,6-20 Ω, 0,6 W, 1,5 s przy 0,25 A | [Littelfuse](https://www.littelfuse.com/products/fuses-overcurrent-protection/polyswitch-resettable-pptc-devices/surface-mount-polyswitch-resettable-pptc-devices/1206l/1206l005-60), [tabela temperatur](https://www.farnell.com/datasheets/2282557.pdf) |
| TPS54560B | nóżki zgodne; CORE 5,11 V (4,97-5,24), SEC 12,02 V; 400 kHz; start 14,0 V (13,5-14,5), stop 11,0 V (9,5-12,6) | [TI](https://www.ti.com/lit/ds/symlink/tps54560b-q1.pdf) |
| LMR16006X | nóżki zgodne; 4,96 V (4,77-5,16); 700 kHz; wolna nóżka SHDN = włączony | [TI](https://www.ti.com/lit/ds/symlink/lmr16006.pdf) |
| Dławiki | XAL7070-223: 5,6 A; XAL1010-822: 18,3 A; SRN6045TA-330M: 1,8 / 2,5 A | [Coilcraft](https://www.coilcraft.com/en-us/files/datasheet/xal7070), [XAL1010](https://e2echina.ti.com/cfs-file/__key/communityserver-discussions-components-files/24/xal1010.pdf), [Bourns](https://www.farnell.com/datasheets/2647414.pdf) |
| Raspberry Pi 5 | bez zgłoszonych 5 A USB ma razem 600 mA | [Raspberry Pi](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf) |
| TPS4H160B | nóżki zgodne; 0,61 A i 1,33 A (±15 %); pomiar 1,59 i 1,31 Ω zgodny z README; THER = 0: sam wraca | [TI](https://www.ti.com/lit/ds/symlink/tps4h160-q1.pdf) |
| ISO808A | nóżki zgodne, spód = VCC; 9,2-36 V; min. 0,7 A; maks. 45 V | [ST / Farnell](https://www.farnell.com/datasheets/3972503.pdf) |
| TLP291, TLP291-4 | nóżki zgodne; dioda: 15 V 1,6 mA, 24 V 3,5 mA, 30 V 4,8 mA; potrzeba ok. 1,1 mA, pewne załączenie od ok. 12,7 V | [Toshiba](https://www.hep.phy.cam.ac.uk/~lester/pv/midi-usb-fix/TLP291_datasheet_en_20190527.pdf), [TLP291-4](https://en.eeworld.com.cn/datasheet/view/22707294.html) |
| G6K-2F-Y | cewka 1 (+) i 8 (-), 3 = wspólny, 2 = NC, 4 = NO (rysunek, str. 5); 21,1 mA; 1 A / 30 V DC | [Omron](https://www.farnell.com/datasheets/2914111.pdf) |
| SN74HC4851 | nóżki zgodne, nóżka 7 niepodłączona | [TI](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/388/SN74HC4851_2D00_Q1.pdf) |
| ADS1115, INA237 | nóżki i adresy zgodne | [ADS1115](https://www.ti.com/lit/ds/symlink/ads1115.pdf), [INA237](https://www.ti.com/lit/ds/symlink/ina237.pdf) |
| SHT41-AD1B | adres 0x44 | [Sensirion](https://sensirion.com/media/documents/33FD6951/6A7C10A0/HT_DS_Datasheet_SHT4x_V7.3.pdf) |
| LP5012 (FRONT01) | nóżki zgodne; 0x14; 7,2 mA na kolor | [TI](https://www.ti.com/lit/ds/symlink/lp5012.pdf) |
| TLC59711 | nóżki zgodne; FRONT02 6,05 mA, FRONT03 4,96 mA, FRONT04 2,48 mA; IREF w zakresie 0,82-24,8 kΩ | [TI](https://www.ti.com/lit/ds/symlink/tlc59711.pdf) |
| Transile | SMCJ28CA 31,1 / 45,4 V; SMAJ30CA i SMF30A 33,3 / 48,4 V | [Diodes](https://www.diodes.com/part/view/3.0SMCJ28CA), [SMAJ30CA](https://www.littelfuse.com/products/tvs-diodes/surface-mount/smaj/smaj30ca.aspx), [SMF30A](https://littelfuse.com/products/tvs-diodes/surface-mount/smf/smf30a.aspx) |
| Bezpieczniki | 0452003: 200 % w 1-60 s; MF-SM030 0,20 A w 60 °C; MF-MSMF014 0,09 A w 60 °C | [452](https://www.farnell.com/datasheets/575738.pdf), [MF-SM](https://device.report/m/286afcb077f3d3ff4237fdefdd545e46a60159965a7d1e2e2e31ac2005082edd.pdf), [MF-MSMF](https://www.bourns.com/pdfs/MF-MSMF.pdf) |
| I2C3 na GPIO14/15 | jest w RP1 | [opis wyprowadzeń](https://github.com/Felipegalind0/RPI5.pinout) |
| Sterownik SC16IS7xx (D13) | opis błędu i poprawki | [lista linux-kernel](https://lkml.iu.edu/hypermail/linux/kernel/2410.0/08660.html) |

**I2C, bez kolizji:**
- CORE: 0x40, 0x44, 0x48 (podciąga Raspberry Pi, 1,8 kΩ); pamięć 0x50 i LP5012 0x14 na osobnych magistralach.
- ADA: 0x20, 0x21. KARIS: 0x48, 0x49. SEC: 0x20. Wszędzie 4,7 kΩ.

**Taśmy FFC:** wszystkie 20 żył w parach CORE-FRONT01, ADA-FRONT02, KARIS-FRONT03 i SEC-FRONT04 zgadza się według zasady 21-n.

**Pomiary:**
- 24 V: 150k/10k, 30 V daje 1,88 V. 5 V: 1:2, daje 2,5 V.
- SEC, linie: 100k/33k, 12 V daje 2,98 V. Obce 24 V: ok. 0,1 mA do multipleksera, ale przez V_LIN podnosi też inne linie.
- KARIS: 20 mA = 1,23 V, 10 V = 2,87 V.

**Wentylator CORE:** Q801 przewodzi od 1,5 V, bramka dostaje ok. 2,7-3,3 V; Q802 pełne -5 V. Tor poprawny, bez szybkiego PWM (R805 10 kΩ).

**Odwrotna polaryzacja:** D202 / D602 (SK510), D201 / D206 (SS110) i Q601 / Q701 blokują; transile są dwukierunkowe.

## Czego nie dało się potwierdzić

- Czas zadziałania F501 przy 0,20-0,23 A (karta podaje tylko 0,25 A) i wytrzymałość impulsowa R505 „dowolnego”.
- Temperatury D203, D603, U201, U601, Q1x01 w zamkniętej D9MG.
- Stabilność obu TPS54560B: wyliczone pasmo ok. 25 kHz, bez symulacji i pomiaru.
- Nóżki diody RGB 61-238: w pobranym tekście karty nie było rysunku.
- Nóżki sprawdzone tylko z pamięci: SC16IS752, STM32G431, TCA9555, SHT41, DMP6023LFG, DMN6068SE, 74LVC08A, 74HCT595.
- Zamiennik EVISUN F0505S: potwierdzono kartę Mornsun, nie EVISUN.
- Prąd kupionego wentylatora i rodzaj jego wyjścia obrotów.
- Strona styków taśm FFC przy złożeniu, odstępy izolacyjne i EMC: poza zakresem.
- FRONT05 i EPM01: pominięte, EPM powstaje od nowa.
