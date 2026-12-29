# Recenzja EPM01 rev. C i FRONT05 rev. C: tor wyłączania, stany przejściowe, zasilanie

Data: 2026-12-29. Podstawa: netlisty `/home/claude/work/revp/EPM01.net` i `FRONT05.net` (stan z 14:07), generatory w `/home/claude/revp/gen`. Rysunki PDF obejrzane tylko wyrywkowo (EPM01 str. 13), bo powstają z tych samych generatorów co netlisty. Ścieżek na płytce nie oceniałem.

**Uwaga o wersji:** w trakcie recenzji netlisty wygenerowano ponownie (14:16). Porównałem węzeł po węźle: FRONT05 bez zmian; w EPM01 zmieniły się dzielniki napięć (1 kΩ, 22 nF, osobne V1NP/V2NP), bufor zegara U1251, kolejność X1201 i niewykorzystane wejścia U603 (teraz na +3V3_M). Tor wyłączania, zasilanie i wszystkie punkty tego raportu są w nowej wersji takie same. Zmienionej części pomiarowej nie recenzowałem; U1251 zwiększa pobór z +3V3_M (szacunkowo o kilka-kilkanaście mA, mieści się w zapasie PS501).

Oznaczenia: **[karta]** = wartość przeczytana w tej sesji w karcie lub nocie (linki na końcu). **[obl.]** = moje obliczenie z wartości z netlisty. **[ocena]** = wniosek inżynierski bez pomiaru.

Ocena ogólna: schemat logiki jest poprawny (symulacja bramek z netlisty, 200 000 losowych stanów, 0 błędów względem INj = FOj·/TOj + TRIPj·/TTj). Jest jeden błąd krytyczny: 3 brakujące rezystory. Druga słaba strona to IRQ1 miernika użyte wprost jako rozkaz wyłączenia. Obie rzeczy da się poprawić kilkoma elementami RC.

---

## KRYTYCZNE

### K1. FRONT05: wejścia MTRIP1-MTRIP3 bramki U502 wiszą w powietrzu, gdy procesor jest w resecie, a F_OK jeszcze trwa

- **Elementy:** U502 (74LVC08A) nóżki 1, 4, 9; U301 PD8, PD9, PD10.
- **Dowód:** w netliście każda z sieci ma tylko dwa węzły: `MTRIP1 = U301.55, U502.1`, `MTRIP2 = U301.56, U502.4`, `MTRIP3 = U301.57, U502.9`. Nie ma żadnego rezystora do masy. R311-R313 na EPM01 trzymają dopiero WYJŚCIA bramki, więc nie pomagają.
- **Mechanizm:** po resecie STM32H7 nóżki są w stanie wysokiej impedancji. F_OK nie znika od razu: C505 podtrzymuje Q501 ok. 60-130 ms (wartość z arkusza 5). W tym oknie U502 przepuszcza to, co jest na pływającym wejściu. Prąd wejściowy 74LVC08A to typ. 0,1 µA, maks. 5 µA [karta]. Przy ok. 10 pF wejście przejdzie próg w czasie poniżej 1 ms [obl.], czyli wielokrotnie szybciej, niż zgaśnie F_OK.
- **Skutek:** przy każdym restarcie działającego procesora (IWDG, reset programowy, NRST, programator, spadek 3,3 V) możliwy jest fałszywy impuls TRIPj do ok. 0,1 s na dowolnym wyjściu. To wystarcza, żeby wyzwalacz zadziałał. Opis „Start, wgrywanie i zawieszenie procesora nie dają TRIP" jest dziś nieprawdziwy.
- **Dodatkowo:** PD8/PD9 to USART3 programu ładującego ST. AN2606 podaje dla PD8 „alternate push-pull, pull-down", a na wersji 0x93 wejście do chwili wykrycia USART3 [karta]. Skok programowy do bootloadera, gdy F_OK jeszcze trwa, jest więc kolejnym ryzykiem.
- **Poprawka:** 3 x 10 kΩ z MTRIP1-MTRIP3 do GND, blisko U502. Zalecane też przeniesienie MTRIP1/2 z PD8/PD9 na nóżki nieużywane przez bootloader, np. PE3 i PE4 (wolne w netliście).

---

## WAŻNE

### W1. IRQ1 miernika jest wprost rozkazem wyłączenia, a ADE9000 ma przerwania na IRQ1, których nie da się zamaskować

- **Elementy:** U701, U801, U901, U1001 nóżka 32; U602, U603; U1301.
- **Dowód:** RSTDONE (STATUS1 bit 16) nie ma bitu maski. ERROR0 i ERROR1 (bity 28, 29) są opisane w karcie jako niemaskowalne; UG-1098 wymienia RSTDONE i ERROR0 [karta]. IRQ1 pozostaje na zerze, aż program skasuje bit w STATUS1 [karta].
- **Co działa dobrze:** zanik +3V3_M jest zabezpieczony, bo MAX809S (2,93 V) działa przed wewnętrznym progiem ADE9000 (2,4-2,6 V) [karta] i zeruje U1502.
- **Czego RST_M NIE obejmuje:** (a) reset jednego ADE9000 od zakłócenia lub ESD, (b) błąd wewnętrzny ERROR0/1, (c) SWRST wysłany przez program po restarcie procesora, gdy ENjk nadal są ustawione. W (c) program nie ma innej drogi zerowania mierników, bo RST_M nie jest sterowane z procesora.
- **Skutek:** pełny impuls na wszystkich wyjściach z ENjk = 1 dla tego miernika.
- **Poprawka sprzętowa (usuwa też W3 i większość W4):** na każdym OCk_N, między wyjściem izolatora a wejściem HC14, wstawić R = 47 kΩ i C = 100 nF do GND. Opóźnienie do progu VT- ok. 4 ms [obl.: 0,86 RC przy VT- = 1,4 V]. Wejście jest już Schmitta. Gałąź do taśmy odprowadzić sprzed 47 kΩ. Procesor widzi zbocze od razu (EXTI), czyta STATUS1 i przy RSTDONE/ERROR kasuje ENjk, zanim minie opóźnienie (zapis I2C 400 kHz trwa ok. 0,1 ms). Program zawieszony: próg działa dalej, tylko 4 ms później.
- **Ograniczenie tej poprawki:** przy zawieszonym programie samoczynny reset miernika nadal wyłączy. Tego bez drugiego, niezależnego kryterium (komparator prądu) usunąć się nie da. Trzeba to jawnie zapisać w instrukcji.
- **Program:** po starcie najpierw ENjk = 0, odczyt zwrotny z U1502, dopiero potem SWRST.

### W2. Rejestr wyjść TCA9539 po każdym zerowaniu ma same jedynki: zła kolejność zapisu włącza WSZYSTKIE zezwolenia

- **Element:** U1502.
- **Dowód:** domyślnie rejestry wyjść 0x02 i 0x03 = 1111 1111, konfiguracji 0x06 i 0x07 = 1111 1111 (wejścia) [karta].
- **Skutek:** jeśli po zerowaniu przez RST_M program zapisze najpierw konfigurację „wyjścia", wszystkie 12 linii ENjk staje się 1. W tej samej chwili IRQ1 = 0 po RSTDONE, więc zadziałają wszystkie trzy wyjścia. To samo zrobi pętla, która „odświeża" tylko rejestry konfiguracji. U1502 zeruje się bez wiedzy programu, bo M_RST_N nie dochodzi do procesora.
- **Poprawka:** opisać na arkuszu 15 i w specyfikacji programu stałą kolejność: 1) 0x02 = 0x03 = 0x00, 2) odczyt zwrotny, 3) 0x06/0x07, 4) sprawdzić OC1_N-OC4_N = 1 na nóżkach procesora, 5) dopiero ustawić ENjk. Sprzętowo: M_RST_N lub ~INT doprowadzić do procesora. Teraz nóżka 1 (~INT) wisi, a procesor ma wolne nóżki; w taśmie trzeba znaleźć żyłę (np. jedna z dwóch sąsiednich mas J301.10/11).

### W3. OC1_N-OC4_N idą taśmą do procesora bez rezystorów: usterka frontu wyłącza rozdzielnicę

- **Elementy:** U602.10-12, U603.15, J301.17/19, J302.12/14, U301 PD14, PD15, PE13, PD6.
- **Dowód:** netlista, np. `OC1_N = J301.19, U1301.1, U602.12`. Taśma jest odczepem bez separacji od wejścia HC14, które powoduje wyłączenie.
- **Skutek:** zwarcie żyły do masy (OC1_N i OC4_N sąsiadują z masami; krzywo wsunięta taśma), ESD na taśmie albo nóżka procesora ustawiona jako wyjście 0 daje OCk = 1. Przy ENjk = 1 to fałszywe wyłączenie. PE13 jest też MISO układu SPI4 w bootloaderze ST [karta: AN2606]. Teza „awaria frontu nie dotyka toru wyłączania" nie jest więc spełniona.
- **Poprawka:** 4 x 4,7 kΩ szeregowo w gałęzi do J301/J302, przy izolatorach. Obciążenie wyjścia przy zwarciu: 0,7 mA wobec dopuszczalnych 2 mA [karta: IOH przy 3,3 V].

### W4. Wyjścia izolatora OCk_N nie mają podciągnięć po stronie logiki

- **Elementy:** U602, U603 strona GND. R604-R607 są tylko po stronie pomiarowej, przed izolatorem.
- **Dowód:** dla VCCO w zakresie 1,7-2,25 V i poniżej wyjście ISO7760 jest nieokreślone [karta]. TCA9539 pracuje do 1,65 V, a rejestry traci dopiero przy 0,75-1 V [karta], więc ENjk nadal są ustawione, gdy OCk_N jest już nieokreślone.
- **Czy to realnie wyłączy?** Raczej nie. Strefa +3V3 = 2,2-1,2 V trwa przy zwykłym zaniku poniżej ok. 1 ms [obl.: ok. 12 µF, 20 mA], a wyzwalacz potrzebuje zwykle kilku ms [ocena]. Groźne jest powolne lub „wiszące" zasilanie (przysiad +5 V, patrz W5).
- **Poprawka:** RC z W1 to załatwia, bo kondensator trzyma 1. Bez RC dać 4 x 10 kΩ OCk_N do +3V3.

### W5. Zwarcie +5 V na froncie lub w taśmie gasi także sprzętowy próg prądu

- **Element:** F301 (MF-MSMF110/16).
- **Dowód:** Ihold 1,1 A, Itrip 2,2 A, zadziałanie do 0,3 s przy 8 A, rezystancja 0,04-0,21 Ω [karta]. Przetwornica U201 ogranicza szczyt do 6,3-8,8 A [karta], więc do zadziałania F301 szyna +5 V siada do ok. 0,5-1,8 V [obl.]. Gasną U202, PS501, logika i mierniki.
- **Skutek:** przez ok. 0,3 s lub dłużej nie działa żadna droga wyłączania. Potem U1502 jest wyzerowany, front martwy i nikt nie ustawi ENjk. Próg pozostaje wyłączony aż do naprawy. Uwaga na arkuszu 3 („F301 chroni +5 V przy zwarciu taśmy") i zdanie na arkuszu 2 o awarii procesora są zbyt optymistyczne. Zwarcie samego 3,3 V na froncie jest łagodniejsze, bo ogranicza je U201 frontu.
- **Poprawka:** zamiast F301 klucz z szybkim ograniczeniem prądu, np. TPS2553DBV (odpowiedź na zwarcie typ. 2 µs; 20 kΩ na ILIM daje ok. 1,3 A [karta]). Wyjście ~FAULT można odczytać przez P17 U1502 (wolne).

### W6. Przerwany przewód 0 V (X201-8) puszcza prąd modułu przez cewki wyzwalaczy

- **Elementy:** D1403-D1405 (SMF30A, anoda do GND, katoda do W1-W3), C201, C1401, X201.8.
- **Dowód:** cewki wracają do 0 V szafy, a moduł ma tylko jeden zacisk 0 V. Gdy jest luźny albo podłączony jako ostatni, prąd płynie: +24 V > moduł (ładowanie C201 i C1401, po 330 µF) > GND modułu > D1403-D1405 w kierunku przewodzenia > cewka > 0 V. RS-485 i pomiary są izolowane, więc innej drogi powrotu nie ma.
- **Wielkość:** przy załączeniu cewka dostaje na początku ok. 22 V, malejące ze stałą czasową R x 660 µF. Dla cewki 58 Ω napięcie powyżej 50 % Un trwa ok. 24 ms, dla 10 Ω ok. 4 ms [obl.]. To może zwolnić wyłącznik. Jednocześnie moduł nie ma masy, więc prawidłowe wyłączenie nie działa.
- **Poprawka:** dwa zaciski 0 V z dwoma osobnymi przewodami (zacisk 10-torowy albo przeniesienie RS-485), minus cewek na jeden z nich. W instrukcji: 0 V podłączać pierwsze, odłączać ostatnie. Nie zamieniać SMF30A na dwukierunkowe bez liczenia energii, bo klucz znosi tylko 40 mJ na impuls [karta].

### W7. IRQ1 jest zatrzaśnięte: przy zawieszonym programie próg działa tylko RAZ i blokuje pozostałe punkty tego samego wyjścia

- **Elementy:** U1305/U1306, R1301-R1303, C1301-C1303.
- **Dowód:** OCk zostaje 1 do skasowania STATUS1. FOj = suma OCk·ENjk stoi wtedy na 1, TOj jest naładowane, OKOj = 0. Nowe przekroczenie w innym punkcie nie daje zmiany FOj, więc nie daje impulsu.
- **Skutek:** brak drugiej próby, gdy pierwsza zawiodła, i brak reakcji na inny odpływ przypisany do tego samego wyjścia. Tak samo, gdy program żyje, ale kasuje OI, a prąd dalej jest za duży: OI wraca, zanim C1301 się rozładuje.
- **Poprawka:** opisać to na arkuszu 13 jako właściwość. Program po wyłączeniu ma zdjąć ENjk na co najmniej 1,5 s, skasować STATUS1 i ustawić ENjk ponownie. Jeżeli potrzebne są powtórzenia bez programu, trzeba osobnego układu czasowego na każde OCk.

### W8. Zanik zasilania części pomiarowej jest niewidoczny i cicho wyłącza ochronę

- **Elementy:** U603, U1502, PS501, U501.
- **Dowód:** wyjścia ISO7760 bez zasilania strony wejściowej przechodzą na 1 [karta]. Poniżej ok. 1,7-2,25 V na +3V3_M wracają więc do 1: M_RST_N, IRQ0_N, OC1_N-OC4_N, D1, D2. Wszystkie linie wyglądają „zdrowo", a zezwolenia są skasowane.
- **Skutek:** brak fałszywego wyłączenia (dobrze), ale też brak ochrony i brak sygnału. Gdy program jest zawieszony, nikt tego nie pokaże.
- **Poprawka:** program cyklicznie, np. co 100 ms: odczyt ENjk z rejestrów WEJŚCIOWYCH U1502 (stan nóżek), identyfikator każdego ADE9000 (0xFFFF = brak zasilania), alarm przy różnicy. Uwaga: po zaniku +3V3_M M_RST_N = 1, więc program MOŻE ustawić ENjk przy martwych miernikach. Wtedy powrót zasilania daje wyścig opisany niżej. ENjk ustawiać dopiero po poprawnym odczycie mierników.

### W9. Układy R680k/1 µF: upływ wejścia HC14 psuje czas w najgorszym przypadku

- **Elementy:** R1301-R1303, R1311-R1313, C1301-C1303, C1311-C1313.
- **Obliczenie dla 3,3 V** (progi przeskalowane z 4,5 V: VT+ 1,25/1,75/2,31 V, VT- 0,66/1,03/1,47 V):

| | min. | typ. | maks. (C +10 %) |
|---|---|---|---|
| długość impulsu | 0,26 s (C -20 %) | 0,51 s | 0,90 s |
| przerwa do ponownej gotowości | 0,44 s | 0,79 s | 1,20 s |

- **Problem:** upływ wejścia do ±1 µA w całym zakresie temperatur [karta] na 680 kΩ to ±0,68 V. Impuls wydłuża się wtedy do ok. 1,6 s, a rozładowany kondensator zatrzymuje się na 0,68 V, czyli powyżej najniższego VT- = 0,66 V: droga może się nigdy nie odblokować. W 25 °C (±0,1 µA) problemu nie ma. To przypadek skrajny, ale oznacza „brak wyłączenia".
- **Poprawka:** 150 kΩ i 4,7 µF X7R (ta sama stała czasowa, błąd od upływu 0,15 V) albo 74LVC14A po sprawdzeniu progów. Na arkuszu podać 0,26-0,9 s zamiast 0,3-0,9 s.

### W10. Zezwolenia ENjk przeżywają restart procesora

- **Element:** U1502 (zerowany tylko z RST_M).
- **Dowód:** netlista: `M_RST_N = R1507, U1502.3, U603.13`. Procesor nie ma sprzętowej możliwości skasowania zezwoleń.
- **Skutek:** to zamierzone przy zawieszeniu, ale zablokowana magistrala I2C (np. SDA trzymane przez U1501 lub U1503 po przerwanym odczycie) nie pozwala ich zdjąć przed SWRST mierników. Efekt jak w W1(c).
- **Poprawka:** w programie odblokowanie I2C (9 impulsów SCL) i twardy warunek „bez potwierdzonego ENjk = 0 nie zeruj mierników".

---

## DROBNE

- **D1. R501 (10 kΩ na RST_M) usunąć.** MAX809S ma wyjście przeciwsobne. Przy VCC ok. 1 V gwarantuje zero tylko dla 50 µA [karta: rodzina x809], a R501 wymusza ok. 100 µA.
- **D2. TCA9539 nóżka 1 (~INT)** jest niepodłączona; karta zaleca podciągnięcie, gdy jest używana. Patrz W2.
- **D3. F_OK opada powoli na wejścia U502.** Karta dopuszcza 10 ns/V przy 3,3 V [karta], choć producent deklaruje też działanie Schmitta. Przy MTRIPj = 1 możliwa seria krótkich impulsów na końcu. Można przepuścić F_OK przez bufor Schmitta.
- **D4. PB3 (RSCLK1)** ma po resecie funkcję JTDO/TRACESWO [karta]. Włączenie SWO w programatorze zwiera wyjście z RSCLK przez 33 Ω. Zapisać: SWO wyłączone.
- **D5. ISO7731F: U_RXD.** Bez zasilania magistrali wyjście jest na 0, więc UART widzi ciągłe „break"; R404 nic nie zmienia. Obsłużyć w programie.
- **D6. TPS4H160B: FLT_T jest wspólne.** W spoczynku z DIAG_EN = 1 wyjście bez cewki jest podciągane przez R1411-R1413 do TRIP_V i układ zgłasza otwarte obciążenie (VS - VOUT < 1,6-2,6 V [karta]). Nieużywane wyjście daje stałe FLT_T = 0 i zasłania inne usterki. Zalecenie: na nieużywane wyjście rezystor ok. 2,2 kΩ do 0 V albo pominąć w programie i rozróżniać przez SEL/SEH.
- **D7. Trzy cewki naraz po 2,5 A = 7,5 A** przez D1402 (5 A) i bezpiecznik 6 A. Przez 0,3-0,9 s przejdzie [ocena], ale opis powinien ograniczyć sumę do 5 A.
- **D8. D1401 SMCJ28CA** ma napięcie pracy 28 V, a arkusz dopuszcza 30 V. Zmienić na SMCJ30CA albo zapisać TRIP+ do 28 V.
- **D9. Zasilanie wsteczne +3V3 przez dzielniki.** Gdy jest TRIP+, a moduł bez zasilania, R1424 i R1421-R1423 wpuszczają łącznie najwyżej ok. 0,6 mA przez wejścia U1501 na szynę +3V3 [obl.]. Szyna może podnieść się do ok. 1 V. Pewne zero klucza jest do 0,8 V [karta], pewna jedynka od 2 V [z pamięci], więc 1 V raczej nie włączy wyjścia, ale zmierzyć na prototypie. Pomocny rezystor 1 kΩ z +3V3 do GND.
- **D10. C1301-C1313 wprost na wejściach HC14.** Przy szybkim zaniku +3V3 kondensator rozładowuje się diodą wejściową do VCC. Dopuszczalne ±20 mA [karta]; zwykły zanik (ok. 1 ms) daje 3 mA, zwarcie +3V3 więcej. Dodać 1 kΩ między kondensatorem a wejściem.
- **D11. APS6404L:** odświeżanie wymaga krótkich dostępów (tCEM). W OCTOSPI trzeba ustawić podział serii. Zegar do 84 MHz przy odczycie przez granicę strony [karta].
- **D12. VDDA/VREF+ i VBAT:** VREF+ (nóżka 20) nie ma własnych 1 µF i 100 nF. Przy połączeniu wprost z VDDA dopuszczalne; AN5419 zaleca osobne kondensatory lub ok. 47 Ω. VBAT: AN5419 zaleca dodatkowo 1 µF.
- **D13. TLV62569:** karta podaje 6,8 pF dla R2 = 100 kΩ. Przy R212 = 10 kΩ równoważna wartość to ok. 68 pF, więc 22 pF działa słabo, lecz nie szkodzi. C203 + C204 mieszczą się w tabeli karty.

---

## Stany przejściowe: przegląd

| Zdarzenie | Przebieg | Wynik |
|---|---|---|
| Start: TRIP+ przed modułem | IN1-IN3 trzymane przez R1321-R1323, DIAG_EN = 0 | bezpiecznie |
| Start: +3V3 przed +3V3_M | izolatory dają 1, OC = 0; U1502 po własnym POR ma wejścia, RN trzymają EN = 0 | bezpiecznie |
| Start: +3V3_M przed +3V3 | RST_M = 0 co najmniej 140 ms; U1502 startuje z POR | bezpiecznie |
| Koniec RST_M, ADE9000 ustawia IRQ1 = 0 po ok. 26 ms od startu | EN = 0 do czasu działania programu | bezpiecznie, o ile program zachowa W2 |
| Zanik +3V3_M | przy 2,93 V RST_M = 0, U1502 zeruje się do 0,4 µs; ADE9000 traci zasilanie dopiero przy 2,4-2,6 V | bezpiecznie, ale W8 |
| Wyścig RST_M / IRQ1 przy zerowaniu | różnica dróg do ok. 0,5 µs; klucz TPS4H160B ma opóźnienie rzędu dziesiątek µs (rodzina) | bezpiecznie |
| Zanik +3V3 przy sprawnym +3V3_M | HC poniżej 2 V i ISO nieokreślone, EN trwa do ok. 1 V; poniżej ok. 1 ms | W4, realnie bez skutku |
| Zanik +5 V | +3V3 i +3V3_M opadają w ciągu kilkuset µs, kolejność niepewna | jak wyżej |
| Zanik +24 V | U201 wyłącza się przy ok. 11 V, dalej jak +5 V | bezpiecznie |
| Reset samego ADE9000 | IRQ1 = 0 przy EN = 1 | **fałszywe wyłączenie, W1** |
| Restart procesora | MTRIPj pływa przy F_OK = 1 | **fałszywe wyłączenie, K1** |
| Zawieszenie z MTRIPj = 1 | F_OK gaśnie po ok. 60-130 ms, dodatkowo TTj po 0,26-0,9 s | bezpiecznie |
| Zawieszenie bez rozkazu | próg działa raz | W7 |
| Taśma J302 wyjęta | TRIPj = 0 (R311-R313), SCL/SDA = 1 (R314, R315), U_DE = 0 | próg działa, dopóki trwa +3V3_M |
| Taśma J301 wyjęta | wejścia U601 otwarte dają 1, CS = 1 | próg działa |
| Taśma krzywo lub zwarta | OCk_N = 0 lub zwarte +5 V | **W3, W5** |
| Ujemne napięcia na wejściach HC | układy RC są całkujące, kondensator jednym końcem na GND; nie ma różniczkujących | nie występują. WK3 na froncie schodzi do ok. -2 V, ale dotyka tylko D502, R509 i Q501 |

---

## Bilans mocy i grzanie [obl.]

- **Front, 3,3 V:** procesor 360 mA maks. w 85 °C, 430 mA w 105 °C (550 MHz, wszystkie peryferia) [karta]; z Ethernetem, PSRAM i kartą ok. 0,6-0,65 A. Na 5 V: ok. 0,46 A plus diody RGB 24 x 2,5 mA = ok. 0,52 A. F301 trzyma 1,1 A w 23 °C, w 60 °C szacunkowo ok. 0,8 A: wystarcza.
- **Szyna 5,1 V razem:** front 0,52 + PS501 0,13 + PS401 0,10 + U202 0,04 = ok. 0,8 A, ok. 4 W. Przyjęte na arkuszu 1,2 A ma zapas.
- **24 V:** ok. 4,6 W, czyli 0,19 A przy 24 V i 0,26 A przy 18 V. T1A i SS110 wystarczają.
- **Udar przy załączeniu:** 0,27 A²s przy 330 µF i ok. 0,35 Ω wobec 1,98 A²s bezpiecznika: w porządku.
- **PS501:** ok. 0,1 A z 0,2 A, powyżej minimum 20 mA. Wyjście nieregulowane; przy małym obciążeniu rośnie do 15 %, czyli ok. 5,9 V, blisko granicy AP2112K. Sprawdzić przy wyjętych miernikach.
- **U501:** ok. 0,2 W w SOT-23-5, przyrost szacunkowo 35-40 K. Dać pole miedzi. U201 ok. 0,6 W, U202 poniżej 0,1 W: w porządku.
- **U1401:** 2,5 A x 0,28 Ω (150 °C) = 1,75 W na kanał, przez najwyżej 0,9 s: w porządku. Zwarcie: ok. 4,65 A ± 15 % i wyłączenie termiczne z ponawianiem (THER = 0), kończy je RC.

---

## Parametry potwierdzone

1. **Taśmy:** wszystkie 40 żył zgodne z regułą n na 21 - n (skrypt na obu netlistach). Złącza od spodu po obu stronach i taśma typu A dają to odwrócenie [ocena geometryczna].
2. **TCA9539PW:** nóżki 1-24, adres 0x74, ~RESET min. 6 ns, zerowanie do 400 ns, VPORF 0,75-1 V, upływ ±1 µA (RN 100 kΩ: 0,1 V). https://ti.com/lit/gpn/tca9539
3. **TPS4H160B:** nóżki wersji B; 0,8 V x 2500 / 430 Ω = 4,65 A ± 15 %; KCS = 300; 2,5 A na kanał; THER = 0 ponawianie; VS 4-40 V; energia 40 mJ. https://www.ti.com/lit/gpn/TPS4H160-Q1
4. **ISO7760DW:** stan domyślny wysoki (bez F), UVLO 1,7-2,25 V, progi 0,3/0,7 VCC. https://ti.com/document-viewer/ISO7760/datasheet/GUID-9E4F4A13-9E21-4F3F-B094-869E7300D520 , https://ti.com/lit/gpn/ISO7761
5. **ADE9000:** VDD 2,97-3,63 V, POR 2,4-2,6 V, 15/17 mA, IRQ1 na nóżce 32, STATUS1, MASK1; OI tylko w STATUS1. https://www-cce.cldnet.analog.com/media/en/technical-documentation/data-sheets/ADE9000.pdf , https://wcm-cce.cldnet.analog.com/media/en/technical-documentation/user-guides/ADE9000-UG-1098.pdf
6. **MAX809S SOT-23:** 1 GND, 2 RESET, 3 VCC; 2,93 V; 140-460 ms (onsemi). https://www.mouser.com/datasheet/2/308/MAX809S_D-1811035.pdf , https://datasheet.ciiva.com/18435/70100458-18435931.pdf
7. **74HC14PW:** nóżki, progi, upływ, prąd diod. https://assets.nexperia.com/documents/data-sheet/74HC_HCT14.pdf . Funkcja połączeń HC00/HC20/HC14 sprawdzona symulacją netlisty.
8. **74LVC08A:** upływ i szybkość zboczy. https://datasheet.eeworld.com.cn/view/10806946.html , https://store.comet.bg/download-file.php?id=14759
9. **STM32H723VGT6 LQFP100:** VCAP 48 i 73, VDD 11/27/50/75/100, VSS 10/26/49/74/99, VBAT 6, VREF+ 20, VDDA 21; brak PDR_ON i VDD33USB; VCAP 2 x 2,2 µF, ESR < 100 mΩ; każda funkcja z PINMAP dla SPI1/2/4/6, OCTOSPIM_P1, ETH RMII, SDMMC1 i USART1_DE występuje na przypisanej nóżce. https://cdn.eicom.ru/media/PDF/8013652.pdf (DS13313 Rev 3), AN5419: https://www.st.com.cn/resource/en/application_note/an5419-getting-started-with-stm32h723733-stm32h725735-and-stm32h730-mcu-hardware-development-stmicroelectronics.pdf
10. **Bootloader:** AN2606 tab. 143. https://www.st.com/resource/en/application_note/cd00167594-stm32-microcontroler-system-memory%20-Boot-mode-stmicroelectronics.pdf
11. **TPS54560B:** 5,11 V; ok. 401 kHz; start 14,0 V i wyłączenie 11,0 V [obl. z 1,2 V, 1,2 µA, 3,4 µA]; EN 2,4 V przy 30 V (dop. 8,4 V); tętnienie 1,2 A; częstotliwość graniczna pętli ok. 40 kHz przy ok. 60 µF czynnych, zero 2 kHz: stabilne. https://ti.com/document-viewer/TPS54560/datasheet , https://ti.com/document-viewer/TPS54560B/datasheet/enable-and-adjusting-undervoltage-lockout-slvsez91705
12. **TLV62569DBV:** nóżki, 0,6 V, wynik 3,32 V, 2,2 µH i 2 x 22 µF. https://www.ti.com/lit/pdf/slvsdg1
13. **LAN8742A:** nóżki pasków konfiguracji, REGOFF ściągnięte w dół, nINTSEL podciągnięte (R402 przestawia na REFCLKO), MODE = 111, RBIAS 12,1 kΩ, VDDCR 1 µF + 470 pF. https://www.zeuthen.desy.de/~sulanke/Projects/ICECUBE/mDOM/mainboard/datasheets/eth_phy_LAN8742a.pdf
14. **HR911105A:** 9 zielona +, 10 zielona -, 11 żółta -, 12 żółta + (schemat z tym złączem). https://e2echina.ti.com/cfs-file/__key/telligent-evolution-components-attachments/00-59-01-00-00-40-67-98/DP83848IVV.pdf
15. **APS6404L-3SQR-SN:** nóżki, 2,7-3,6 V. https://www.pjrc.com/store/APS6404L_3SQR.pdf
16. **ADS7828:** nóżki, odniesienie 2,5 V, adres 0x48; dzielniki 1,5 V przy 24 V, 1,19 V przy 5,1 V, 1,65 V przy 3,3 V. https://ti.com/lit/gpn/ADS7828
17. **24LC32A:** nóżki SOIC-8, 0x50, 2,5-5,5 V. https://www.farnell.com/datasheets/3630569.pdf
18. **ISO7731F DW:** nóżki 3/4/5/7/10/12/13/14, F = stan niski (DE = 0). https://ti.com/lit/gpn/ISO7731
19. **THVD2410D:** nóżki, 3-5,5 V, ±70 V. https://ti.com/lit/gpn/thvd2410
20. **NUP3105L:** 32 V pracy, przebicie min. 35,6 V, nóżka 3 wspólna. https://www.onsemi.com/pdf/datasheet/nup3105l-d.pdf
21. **F0505S-1WR3:** 5 V, 200 mA (min. 20 mA), 2400 µF, 3 kV DC, nieregulowana. https://static.chipdip.ru/lib/136/DOC004136081.pdf
22. **F301:** https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/MF-MSMF_Polyswitch_(Bourns).pdf ; **F201:** https://littelfuse.com/products/fuses/surface-mount-fuses/nano-2-fuses/452/452001.aspx ; **TPS2553 (propozycja):** https://ti.com/document-viewer/lit/html/SLVS841

## Czego nie dało się potwierdzić

- **Numery AF** nóżek STM32: tekst karty gubi kolumny tabeli 8. Potwierdzona jest obecność funkcji na nóżce, nie numer AF. Wczytać do CubeMX.
- **Opóźnienie td(on) TPS4H160B:** wartości liczbowej nie udało się odczytać. Oparłem się na układzie pokrewnym TPS1H000 (20-90 µs). Na VIH/VIL potwierdzone jest tylko VIL = 0,8 V; VIH = 2 V przyjąłem z pamięci.
- **Stan nóżki IRQ1 podczas RESET = 0** (0, 1 czy wysoka impedancja): brak w przeczytanych fragmentach. Nieistotny przy EN = 0. Zmierzyć.
- **Prąd STM32 i Ethernetu razem, θJA AP2112K, granica napięcia AP2112K, tCEM pamięci PSRAM:** przyjęte z pamięci lub szacunku.
- **Czas podtrzymania F_OK (60-130 ms):** przepisany z arkusza, nie zmierzony.
- **Zachowanie wyzwalacza przy impulsach kilku i kilkunastu ms (W4, W6):** zależy od typu cewki. Potrzebna próba z docelowym wyzwalaczem.
- **HC00 i HC20:** nóżki zgodne ze standardem 74xx znanym z pamięci, kart w tej sesji nie otwierałem.
- **Kolejność nóżek F0505S (1, 2, 5, 7):** z pamięci; karta producenta w przeczytanym fragmencie nie pokazała numerów.

## Próby na prototypie

1. 100 resetów procesora (NRST, IWDG, programator) z oscyloskopem na IN1-IN3, ENjk = 1, przed i po K1.
2. SWRST i krótkie zwarcie zasilania jednego ADE9000 przy ENjk = 1.
3. Zwarcie +5 V na froncie: czas powrotu logiki i stan ENjk.
4. Odłączenie 0 V i podłączanie w złej kolejności z prawdziwą cewką.
5. Powolne opadanie +5 V (zasilacz z ograniczeniem prądu) z rejestracją IN1-IN3.
