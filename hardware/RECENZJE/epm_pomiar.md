# EPM01 rev. C: recenzja toru pomiarowego (ADE9000)

Podstawa: netlista `/home/claude/work/revp/EPM01.net` (sprawdzona nóżka po nóżce), arkusze 5, 6, 7, 10, 11, 12 obejrzane; arkusze 8 i 9 tylko z netlisty (układ jak arkusz 7). Płytki rev. C jeszcze nie ma, więc odstępy oceniono z footprintów i reguł w `plytka_epm01.py`.

Oznaczenia: **[K]** potwierdzone z karty lub dokumentu producenta, **[P]** policzone, **[N]** nie dało się potwierdzić.
Uwaga o źródłach: karty czytano przez wyszukiwarkę i streszczenia WebFetch (pobranie PDF zablokowane siecią), nie strona po stronie. Obliczenia: `/tmp/sim.py`.

## KRYTYCZNE

### K1. BAV99 przy 4,7 kΩ zniekształcają pomiar napięcia
Elementy: D1107-D1237 (12 szt.), R1109-R1239, C1107-C1237.
- 230 V daje na nóżce 0,30 V w szczycie. Diody zwierają ten węzeł do masy, a jego rezystancja to 4,7 kΩ, więc prąd diody rzędu mikroamperów już się liczy.
- Obliczenie z modelu SPICE Nexperia (IS = 3,2 nA, N = 1,85, druga gałąź 0,3 pA / 1,1 [K]); błąd wartości skutecznej na samej nóżce, miernik z jednym obciążeniem [P]:

| Napięcie L-N | 25 °C | 40 °C | 60 °C | 3. harmoniczna 25 / 60 °C |
|---|---|---|---|---|
| 207 V | -0,8 % | -1,9 % | -5,0 % | 0,4 / 2,0 % |
| 230 V | -1,3 % | -2,8 % | -6,7 % | 0,6 / 2,8 % |
| 253 V | -1,9 % | -4,0 % | -8,6 % | 1,0 / 3,8 % |
| 400 V | -12 % | -17 % | -23 % | 6,8 / 10,5 % |

- Błąd zależy od napięcia i temperatury, więc jednorazowa kalibracja go nie usunie. Psuje U, P, energię i THD wszystkich czterech mierników.
- Zdanie z arkusza 11 „400 V na fazie przy zerwanym N jeszcze się mierzy” jest nieprawdziwe: nóżka jest w zakresie 0,6 V, ale diody ścinają przebieg.
- Płytka ADI EVAL-ADE9000 ma w torze napięcia 3 x 330 kΩ i **1 kΩ + 22 nF**, a w opisie nie widać diod na napięciu [K].

**Poprawka:** `R4k7T` -> **1 kΩ 0,1 %** (jest: `R1kT`), `C4n7N` -> **22 nF C0G** (jest: `C22nN`). Góra dzielnika bez zmian.
Skutek [P]: podział ok. 1:4921, 230 V = 46,7 mV sk., filtr 7,2 kHz, błąd od diod 0,01 % (25 °C) i 0,12 % (60 °C), przy 400 V 0,2 %. Obciążenie wejściami spada z 13-15 % do 3,1-3,5 %. Sygnał to 6,6 % zakresu; przy 101 dB SNR (gain 1) zostaje ok. 77 dB. Zostawić gain = 1, bo wyższe wzmocnienie obniża impedancję wejścia.
Do poprawy także: opisy arkusza 11, kontrole w `checks.py`, przeliczniki w oprogramowaniu.

## WAŻNE

### W1. Za duże obciążenie przekładników (R710, R711 i pozostałe, 24 x 10 Ω)
- YHDC podaje dla SCT-013-000 rezystor próbkujący **10 Ω** (jedna z kart: maks. 10 Ω) [K]. Tu jest 20 Ω.
- Zakres ADC kończy się na 70,7 A sk., choć przekładnik jest na 100 A. Granica nóżki 0,6 V: 84,9 A [P].
- BAV99 (D711, D712 itd.) wnoszą przy 63 A -0,4 % (25 °C) i -1,9 % (60 °C), przy 70 A -0,9 % / -3,4 % [P]. Do 40 A błąd jest poniżej 0,2 %.
- **Poprawka:** `RB10` -> **5,1 Ω 1 % 50 ppm, 2512**. Pełny zakres 139 A, 100 A = 0,51 V sk., błąd diod przy 63 A poniżej 0,1 % [P]. Raport fabryczny (10 szt.) wykonano właśnie z 5,1 Ω: 0,254-0,257 V przy 100 A [K].

### W2. Próg nadprądowy może nie zadziałać przy zwarciu 1-6 kA
- Rdzeń zaczyna się nasycać ok. 100 A [K, pomiary OpenEnergyMonitor]. Uzwojenie ma 106 Ω [K]. Przy zwarciu na wyjściu są krótkie impulsy, a ADC jest dodatkowo obcięty na +-1 V.
- Uproszczony model [P, strumień nasycenia 30-70 mWb założony, nie z karty]: przy 1-6 kA miernik pokaże równowartość tylko ok. **50-70 A** (obciążenie 2 x 10 Ω) albo ok. **90-140 A** (2 x 5,1 Ω). Próg nastawiony wyżej nie zadziała, mimo ogromnego prądu.
- RMS1/2 to okno jednego okresu odświeżane co pół okresu [K], więc reakcja trwa ok. 10-20 ms plus cewka.
- **Poprawka:** W1; w programie ograniczyć OILVL do maks. ok. 40 A (2 x 10 Ω) albo 70 A (2 x 5,1 Ω) do czasu próby prądowej; dopisać na arkuszach 7-10 i 13, że zwarcia wyłącza wyłącznie bezpiecznik lub wyłącznik.

### W3. Kanał N pokazuje nieistniejące napięcie N-PE (U701, U801, nóżka 13)
- INP jest wpięte w V1NC / V2NC, gdzie wpływa też prąd wejściowy VCP-VCN fazy L3.
- Impedancja 165-185 kΩ jest różnicowa [K]. Przy N = PE powstaje na VNC 5,9 mV (1 miernik) i 16 mV (3 mierniki), czyli pozorne **ok. 6 V na U701 i ok. 17 V na U801** [P].
- **Poprawka:** po K1 zostaje 1,4 V i 4,0 V [P]. Usunąć do zera można czwartą gałęzią 820 kΩ + 1 kΩ + 22 nF + BAV99 tylko dla INP; wtedy łańcuch N zmienić z 5 x 270 kΩ na **5 x 205 kΩ** (ERJP08F2053V), żeby zachować podział 1:4921 [P]. Bez tego: poprawka wektorowa w programie i zmiana opisu na arkuszach 7 i 8.

### W4. Trzy mierniki na jednym dzielniku U2 wpływają na siebie (U801, U901, U1001)
- Wejścia obniżają wynik o 4,8-5,4 % (U1) i 13,2-14,6 % (U2) [P z danych K]. Jeśli jeden miernik jest zerowany, uśpiony albo ma inne PGA, wskazania dwóch pozostałych zmieniają się o ok. 4-5 % [P; zachowanie wejścia w tych stanach N].
- Dryft temperaturowy impedancji wejściowej nie jest podany w przeczytanym tekście [N].
- **Poprawka:** K1 (wpływ jednego miernika spada do ok. 1 %). Kalibrować przy wszystkich trzech pracujących i z tym samym PGA.

### W5. Odstęp N-PE na zaciskach 2,48 mm (X1101 1-2, X1102 8-9)
- Pola 2,6 mm w rastrze 5,08 mm dają 2,48 mm; reguła `N`-`M` dopuszcza 2,4 mm [K z plików].
- Phoenix dla tej rodziny podaje udar 4 kV i minimalny odstęp **3 mm** (III/2) [K].
- **Poprawka:** najprościej układ **PE, -, N, -, L1, -, L2, -, L3** (dokładnie 9 zacisków, X1102 lustrzanie), po sprawdzeniu 5,5 mm od L3 do sąsiedniej listwy. Alternatywa: pola owalne o szerokości 2,0 mm (odstęp 3,08 mm). Podnieść regułę `N`-`M` do 3,0 mm. Zaciski faz mają 7,56 mm miedzi do miedzi: dobrze.

### W6. Generator zegara przeciążony (Y1251, R1251-R1254)
- Karta (wersja 24 MHz tej samej serii): obciążenie **15 pF** [K]. Tu: 4 x 4 pF wejść + pola + gwiazda ścieżek do mierników rozstawionych na ok. 100 mm, razem ok. 40-55 pF [P, szacunek].
- ADE9000 wymaga wypełnienia 45-55 % [K]. Przekroczone obciążenie grozi jego utratą i odbiciami.
- **Poprawka:** bufor zegara 1:4 na 3,3 V z małym rozrzutem (np. klasy CDCLVC1104; nóżki sprawdzić z kartą), 33 Ω przy każdym wyjściu. Minimum: zmierzyć na prototypie wypełnienie i kształt przy nóżkach 29.
- Poziomy są poprawne: VIH min. 1,2 V, VIL maks. 0,5 V, wejście znosi 3,3 V [K].

### W7. Przesunięcie fazy przekładnika
- Pomiary OEM: do ok. 4° przy 18-22 Ω, do 8-10° przy 120 Ω [K]. Przy cos fi = 0,5 daje to do ok. 12 % błędu mocy bez korekcji [P].
- Zakres korekcji ADE9000 (-15° do +2,25° przy 50 Hz [K]) wystarcza, ale błąd zmienia się z prądem.
- **Poprawka:** W1 i kalibracja fazy każdego toru w kilku punktach prądu. Nie obiecywać klasy 1. Filtry I (6,52 kHz) i U (7,21 kHz) różnią się tylko o 0,04° [P]; opis „7,2 kHz” dla prądu poprawić, bo pracuje też 100 Ω + 10 Ω.

## DROBNE

- **D1. Udar 6 kV, zero zapasu.** Przy 6 kV: 999 V na R1101 itd., 997 V na 270 kΩ, **1009 V** na R1136-R1138 i R1206-R1208; granica ERJP08 to 1000 V [K/P]. Przy 4 kV ok. 670 V. Prąd ok. 1,2 mA, diody to zniosą. Zapewnić ogranicznik przepięć przed dzielnikami albo dodać siódmy rezystor. Wariant 5 x 205 kΩ też daje ok. 1000 V.
- **D2. Reguła `HV2`-`M` = 1,5 mm** obejmuje także pierwszy węzeł łańcucha, gdzie jest 5/6 napięcia wejścia. Przy udarze 4 kV to ok. 3,3 kV. Dla dwóch górnych węzłów wymagać 3 mm.
- **D3. Pęknięty opornik 10 Ω.** Do ok. 100 A prąd płynie przez 100 Ω i BAV99, nie przez transil (6,4 V). Przy 100 A na R712 (0603, 0,1 W) wydziela się 0,25 W [P]. Dać 1206 0,25 W i poprawić opis transila. Nóżki pozostają poniżej +-2 V.
- **D4. Cewka Rogowskiego bez 10 Ω** zostaje bez odniesienia stałego do GND_M. Dopisać: wstawić 2 x 1-10 kΩ zamiast samego usunięcia.
- **D5. U603, wejścia 5-7** podłączone do GND_M. Układ ma stan domyślny wysoki, a przy wejściach w 0 pobiera więcej (ICC1 wszystkich kanałów: 8 zamiast 1,6 mA [K]). Podłączyć do +3V3_M, oszczędność ok. 3 mA.
- **D6. Dokładność dzielnika:** ERJP08 ma +-100 ppm/°C [K], więc 25 ppm dolnego rezystora nie wyznacza dryftu całości.
- **D7. Oderwany przekładnik** (przewód albo otwarty rdzeń) daje zero i brak alarmu; próg w tej fazie nie działa. Program: porównywać sumę odpływów z szynami.
- **D8. Zanik N na samym X1101/X1102** nie jest widoczny wprost: miernik pokaże napięcie względem PE. Dopisać w instrukcji.
- **D9. Pobór:** ADE9000 68 mA maks. [K], izolatory ok. 27 mA, generator 5 mA plus przeładowanie linii ok. 5 mA, podciągnięcia ok. 2 mA: **ok. 85 mA typ., 110 mA maks.** z 200 mA [P]. Opis „ok. 0,1 A” jest w porządku. Grzanie U501 przy podwyższonym wyjściu przetwornicy ok. 0,2 W [P].
- **D10. EP:** karta 4,6 mm (4,5-4,7), footprint 4,65 mm: zgodny [K]. Usunąć „potwierdzić” z `parts.py`.

## Zachowanie przy uszkodzeniach

| Stan | Wynik |
|---|---|
| Zanik PE | Prąd do obudowy ograniczają łańcuchy 4,92 MΩ (L) i 1,62 MΩ (N). Najgorszy przypadek, wszystko na 230 V w jednej fazie: ok. **0,56 mA**; symetryczne trzy fazy: blisko 0 [P]. Opis „0,6 mA” poprawny. Dwa osobne przewody PE słuszne. |
| Zerwany N w sieci, 400 V na fazie | 67 V i 5,4 mW na 820 kΩ: bezpiecznie [P]. Pomiar zafałszowany (K1). |
| 253 V | 51 µA, 42 V i 2,2 mW na rezystor 0,66 W / 500 V [P/K]. |
| Zwarcie 6 kA | Idealnie 3 A po stronie wtórnej, transil 6,4-9,2 V, na 10 Ω ok. 4 V / 1,6-2 W przez czas zwarcia [P]. Nóżki chronione. Próg: W2. |
| Wyjęty przekładnik z zacisku | Wejście w zerze przez 10 Ω; sam SCT ma wbudowaną ochronę [K]. |
| Zanik zasilania pomiaru | ISO7760 daje 1, czyli brak rozkazu. RST_M działa od 2,93 V, izolator gaśnie dopiero przy 1,7-1,8 V, więc U1502 zdąży zostać wyzerowany [P z danych K]. |

**Izolacja F0505S-1WR3:** 3000 V DC przez 1 min, 20 pF. Karta nie podaje napięcia roboczego, klasy izolacji ani normy bezpieczeństwa (czytana wersja WR3G) [K]. **Nie wolno opisywać jej jako wzmocnionej.** Jest dopuszczalna jako przegroda funkcjonalna, bo GND_M jest na PE, a od sieci dzielą ją łańcuchy megaomowe. Zdolność całej bariery wyznacza ona, nie ISO7760 (5 kV sk., ponad 8 mm). Jeśli produkt ma być bezpieczny przy zaniku PE bez zastrzeżeń, użyć przetwornicy wzmocnionej (np. rodzina Mornsun H_S-1WR3S, 5 kV AC; zgodność nóżek [N]).

## Parametry potwierdzone

- **ADE9000**, wszystkie nóżki 1-40 i EP zgodne w U701, U801, U901, U1001, w tym 19/20, 21/22, 23/24 (N/P); nóżka 1 do VDD, PM0/PM1 do masy, 17/18 do masy; kondensatory REF, AVDD, DVDD 0,1 + 4,7 µF, VDD 0,1 + 10 µF; nóżki +-0,6 V, granica +-2 V; zakres różnicowy +-1 V; 15/17 mA; SPI 20 MHz: https://www.analog.com/ADE9000/datasheet
- MISO puszczane po SS = 1 (wspólne MD1/MD2 poprawne), RSTDONE na IRQ1, filtr 1 kΩ / 22 nF, RMS1/2: https://wcm-cce.cldnet.analog.com/media/en/technical-documentation/user-guides/ADE9000-UG-1098.pdf
- Płytka ADI, 1 kΩ + 22 nF na napięciu: https://wcm-cce.cldnet.analog.com/media/en/technical-documentation/user-guides/EVAL-ADE9000EBZ-UG-1082.pdf
- **BAV99** 1 = A1, 2 = K2, 3 = wspólna; połączenie 1 i 2 do masy daje parę przeciwsobną: poprawne. Model: https://assets.nexperia.com/documents/spice-model/BAV99.txt
- **ISO7760DW** nóżki, stan domyślny wysoki, UVLO, 5 kV sk.: https://www.ti.com/lit/ds/symlink/iso7760.pdf
- **MAX809S** 1 = GND, 2 = RESET, 3 = VCC, 2,93 V (2,89-2,96), min. 140 ms, do 460 ms; „ok. 200 ms” w opisie to nie wartość gwarantowana: https://www.mouser.com/datasheet/2/308/MAX809S_D-1811035.pdf
- **AP2112K** 1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT: https://cdn.sparkfun.com/assets/2/e/d/f/2/AP2112_datasheet.pdf
- **ERJP08** 0,66 W, 500 V, 1000 V, +-1 % do 1 MΩ: https://docs.rs-online.com/e6c4/0900766b814c1516.pdf
- **SCT-013-000** 100 A / 50 mA, +-3 %: https://cdn.sparkfun.com/assets/d/0/e/9/9/SCT-013-000-2.pdf ; 10 Ω: https://cdn.shopify.com/s/files/1/2723/6858/files/SCT013G_1.pdf ; pomiary: https://docs.openenergymonitor.org/electricity-monitoring/ct-sensors/yhdc-sct-013-000-ct-sensor-report.html ; 106 Ω: https://community.openenergymonitor.org/uploads/default/original/1X/1b3725b9cb8416dffa5efafe6ccfb32f0f58f8e1.pdf
- **SCT, biegunowość:** końcówka wtyku (biała) dodatnia względem tulei (czerwona) przy prądzie zgodnym ze strzałką; oznaczenie P/N na X1201-X1203 zgodne (źródło: raport OEM powyżej).
- **SMBJ5.0CA** 6,4 / 9,2 V, dwukierunkowy: https://uk.rs-online.com/web/p/tvs-diodes/1690734
- **F_S-1WR3G**: https://www.mornsun-power.com/public/uploads/pdf/F_S-1WR3G.pdf
- **Generator** (wersja 24 MHz tej serii) 1,8-3,3 V, 15 pF, 5 mA: https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2312271542_YXC-OT2EL4C4JI-111OLP-24M_C5203548.pdf
- **Zacisk Phoenix 5,08 mm** 400 V, 4 kV, 3 mm: https://www.phoenixcontact.com/us/products/1715789/pdf

## Nie potwierdzono

Nóżki F0505S 1/2/5/7 z rysunku karty (tekst go nie zawiera); nóżki generatora YXC 1-4; dryft impedancji wejściowej ADE9000; strumień nasycenia SCT-013; kompletny schemat wejść EVAL-ADE9000 (rysunek, nie tekst); opór cieplny AP2112K; zachowanie przy 1-6 kA (wymaga próby); odstępy na płytce rev. C (brak pliku PCB).
