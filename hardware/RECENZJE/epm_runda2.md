# EPM01 rev. C i FRONT05 rev. C: recenzja, runda 2

29.12.2026. Pliki: `fin2/k/EPM01`, `fin2/k/FRONT05` (zapis 15:35), netlisty `work/revp`. Schemat z `fin2/k` wyeksportowany ponownie: zgodny z netlistą węzeł po węźle. Praca na kopii, skrypty w `/home/claude/rec/e2/`.

**[M]** zmierzone skryptem z pliku płytki, **[P]** policzone, **[K]** przeczytane w karcie w tej rundzie, **[O]** ocena inżynierska. Odległości między nóżkami liczone od środka do środka pola, w rzucie.

**Wynik: 0 krytycznych, 9 ważnych, 12 drobnych.** Logika, przypisanie pól i odstępy izolacyjne są poprawne. Słabe punkty to rozmieszczenie kondensatorów przy dwóch układach, bufor zegara, który sam przeciąża generator, i tor 24 V.

---

## KRYTYCZNE

Nie znalazłem.

## WAŻNE

### R1. U301 (TPS2553) nie ma kondensatora na wejściu
- **Dowód [M]:** najbliższy kondensator na +5 V to C209, 33,5 mm od nóżki 1. C205 i C206 są ok. 40 mm dalej. Ścieżka +5 V ma po drodze zwężenie 0,45 mm. Karta wymaga min. 0,1 µF od IN do GND jak najbliżej układu [K].
- **Skutek:** klucz ma w ok. 2 µs odciąć zwarcie frontu. Indukcyjność długiej ścieżki da wtedy przepięcie na IN, a granica to 7 V [K]. Element dodany do ochrony +5 V może sam zostać uszkodzony albo szarpnąć szyną.
- **Poprawka:** 10 µF + 100 nF między nóżkami 1 i 2, do 2 mm od układu, z własną przelotką masy (przy nóżce 2 nie ma żadnej w promieniu 2 mm). C301 (wyjście) przysunąć z 13 mm do kilku mm.

### R2. U401 (ISO7731F) nie ma odsprzęgania po stronie logiki
- **Dowód [M]:** C406, przeznaczony dla U401, leży w (100,75; 49,75), czyli **47 mm** od nóżki 1 w (154,6; 25,6). Najbliższy dowolny kondensator na +3V3 jest 14 mm dalej. W `plac_epm01.py` C406 nie ma na liście `KOTW`, więc program rozmieszczający nie wiedział, gdzie go dać. C405 po stronie magistrali jest 7,5 mm od nóżki 16 (C404 10 µF leży przy nóżce).
- **Skutek:** błędy transmisji i gorsza odporność na zakłócenia akurat na barierze RS-485.
- **Poprawka:** dopisać `C406: [(U401,1)]` i `C405: [(U401,16)]` do `KOTW`, docelowo do 2 mm. Dodać do kontroli odbiorczej regułę: kondensator 100 nF każdego układu najwyżej 3 mm od jego nóżki zasilania.

### R3. Bufor zegara U1251 nadal przeciąża generator
- **Dowód:** wszystkie osiem wejść bramek jest na sieci CKO (netlista). CI jednego wejścia 74LVC08A to typ. 4,0 pF [K], czyli 32 pF, plus ścieżka 15,7 mm, ok. 2 pF. Razem **ok. 34 pF wobec 15 pF** z karty generatora (wartość z rundy 1, wersja 24 MHz).
- **Skutek:** uwaga W6 z rundy 1 naprawiona tylko za buforem. Wypełnienie 45-55 % nie jest zapewnione.
- **Poprawka:** wejścia B (nóżki 2, 5, 10, 13) na +3V3_M. Zostaje ok. 18 pF [P], nadal trochę ponad 15. Do pełnej zgodności: bufor 1:4 z jednym wejściem (klasa CDCLVC1104). Wypełnienie zmierzyć na nóżkach 29 mierników.

### R4. Tor 24 V i cewek: wąskie gardła i okrężna droga
| Sieć | Najwęższe miejsce [M] | Uwaga |
|---|---|---|
| W1 | 0,45 mm (In2, 7 mm) | jedna przelotka 0,3 mm na cały prąd |
| W2 | 0,40 mm (spód, 9 mm) | |
| W3 | 0,45 mm (In3) | |
| TRIP_IN | 0,60 mm | D1402 jest 34 mm od zacisku |
| TRIP_V | 0,49 mm | wraca z powrotem do U1401; suma do 5 A |
| +24V | 0,55 mm | ok. 0,4 A, wystarcza |
| +5V | 0,79 mm; do U301 0,45 mm | wystarcza |

- **Ocena:** przy impulsie do 0,9 s, 2,5 A i miedzi wewnętrznej 35 µm (wpisana w README) grzanie jest do przyjęcia [O]. Przy zwykłych 17 µm zapasu nie ma. Gorszy jest przypadek zwarcia D1401, C1401 lub C1402: bez oddawania ciepła odcinek 0,5 mm x 35 µm topi się przy ok. 26 A²s, a bezpiecznik 6 A może przepuścić więcej [P; zależy od typu]. Spali się ścieżka, a nie bezpiecznik.
- **Poprawka:** W1-W3 min. 1,0 mm i po dwie przelotki. TRIP_IN i TRIP_V min. 2,0 mm albo pole miedzi. D1402 i D1401 przenieść do zacisku X201-7.

### R5. Transile 24 V są za daleko od zacisków
- **Dowód [M]:** D1401 32 mm od X201-7; D202 27 mm od X201-9. D1404 (W2) 21 mm i D1403 (W1) 13,5 mm od swoich zacisków; D1405 dobrze, 3,7 mm.
- **Skutek:** udar biegnie przez środek płytki. TRIP_IN mija wejście czasówki TB2 w odstępie **0,125 mm** w (118,5; 37,4), a przelotki EN12, FN2 i FO2 w 0,15 mm.
- **Poprawka:** D1401 i D202 do ok. 10 mm od X201. Osobna klasa sieci „24V” (V_IN, V_F, +24V, TRIP_IN, TRIP_V, W1-W3) z odstępem min. 0,25 mm od logiki. Teraz reguła płytki to 0,12 mm, więc DRC tego nie pokazuje.

### R6. Przetwornica TPS54560B: długi węzeł SW i duża pętla
- **Dowód [M]:** L201 jest 21 mm od nóżki 8. SW ma 45 mm² na górze i 16 mm² na In3, z przelotkami przez wszystkie warstwy. Pętla C202 - U201 - D203 - C202 obejmuje ok. 48 mm²; do katody D203 jest 4,6 mm, od anody do minusa C202 6,7 mm. Przy anodzie D203 jest tylko **jedna** przelotka masy, przy nóżce 7 żadna (masa przez pole pod układem). IRQ0_N biegnie 0,3 mm od SW, OF1 0,65 mm.
- **Skutek:** zakłócenia promieniowane i przepięcia na SW. Pełna masa na In1 (85 % pod układem) łagodzi problem, ale go nie usuwa.
- **Poprawka:** L201 do 5 mm od D203, SW tylko na górze i do ok. 100 mm² łącznie z polami. C202 z minusem tuż przy anodzie D203, tam min. 4 przelotki. IRQ0_N i OF1 min. 1 mm od SW.

### R7. Napięcie U2 idzie 90-100 mm obok linii SPI
- **Dowód [M]:** V2A, V2B, V2C, V2NA, V2NB, V2NC mają po 91-101 mm. V2NA biegnie do 0,35 mm od MCS1 na 38 mm i od MD2 na 21 mm (In2). V2A leży pod MCS1 na 20 mm (In2/In3, bez masy między warstwami). Kondensatory 22 nF są przy dzielniku: do U901 36-55 mm, do U1001 16-20 mm, do U801 21-35 mm.
- **Skutek:** sygnał ma tylko 47 mV. Zbocze 3,3 V przez ok. 3 pF na 22 nF daje rzędu 0,4 mV [P, szacunek], w rytmie ramek SPI. Uderza to w pomiar U2 trzech mierników.
- **Poprawka:** odsunąć MCS1 i MD2 od V2x na min. 1 mm lub wstawić między nie GND_M. Przy każdym z U801, U901, U1001 dodać miejsca na 1 nF C0G na nóżkach 19-24 (na razie nieobsadzone).

### R8. Przerwa 0 V nadal puszcza prąd przez cewki
- **Dowód:** netlista ma jeden zacisk 0 V modułu (X201-8). Opis każe dać „dwa osobne przewody w jednej tulejce”. Poluzowana śruba odłącza oba.
- **Skutek:** W6 z rundy 1 zostaje: +24 V, C201 (330 µF), GND, D1403-D1405, cewka.
- **Poprawka:** drugi zacisk 0 V (listwa 10-torowa albo osobny zacisk 2-torowy). Jeśli zostaje jeden: dopisać kolejność „0 V pierwsze, odłączane ostatnie” (w README jej nie ma) i próbę na prototypie z prawdziwą cewką.

### R9. Dokumentacja dopuszcza próg 100 A, czyli ponad zalecenie
- **Dowód:** `PROGRAM_WYMAGANIA.md` i `RYZYKA_I_PROBY.md` podają „nie wyżej niż ok. 100 A”. Runda 1 (W2) zaleca **70 A** przy 2 x 5,1 Ω: nasycony przekładnik może pokazać tylko ok. 90 A.
- **Skutek:** próg 100 A może nie zadziałać przy zwarciu.
- **Poprawka:** wpisać 70 A do czasu próby prądowej.

---

## DROBNE

| Nr | Element | Dowód | Poprawka |
|---|---|---|---|
| D1 | U301 nóżka 4 | FLT5 ma podciągnięcie R317 do +5 V i nigdzie nie idzie | podciągnąć do +3V3 i podać na U1502 P17 (nóżka 20, wolna) |
| D2 | U901 (spód) | REF: C907 4,7 mm, C908 3,3 mm; filtry prądu do 5,5 mm. Pozostałe mierniki: 2,1 i 0,6 mm | przysunąć do 2,5 mm |
| D3 | C1320, C606, C1403 | 6,2 / 5,8 / 4,0 mm od swoich nóżek zasilania | do 3 mm |
| D4 | FRONT05, DRC | raport ma błędy: 1 odstęp 0,197 mm (S501-2 / ADDR0), 3 x otwór J401 (0,215-0,230 zamiast 0,25), 9 wierteł 0,2 mm przy regule 0,3, 6 słabych połączeń z masą | poprawić albo świadomie zmienić regułę |
| D5 | EPM01, reguły | brak błędów DRC m.in. dlatego, że próg to 0,12 mm odstępu i 0,2 mm wiertła. Między otworami 0,266 mm | ustawić reguły według wybranego producenta |
| D6 | U201 (EPM01), U401 (FRONT05) | przelotki 0,2 mm w polu termicznym: 6 i 9 sztuk | wiertło 0,3 mm albo dopłata |
| D7 | Pliki płytek | nie zawierają układu warstw; 35 µm jest tylko w README | dodać układ warstw do plików i zamówienia |
| D8 | D1401 SMCJ30CA | napięcie ograniczania ok. 48,4 V [z pamięci] wobec 48 V granicy U1401 [z pamięci] | sprawdzić w kartach; TRIP+ do 28 V zostaje |
| D9 | Zakres zasilania | arkusz 2: 18-30 V, README: 18-28 V | ujednolicić |
| D10 | H2 / J401 | obrys kołków 3,28 mm od środka śruby M3: mieści się łeb (3,0), podkładka 7 mm nie | odsunąć o 1 mm lub zakazać podkładki |
| D11 | V2B w (88,3; 57,8) | 4 wiszące odcinki po 0,5 mm (DRC) | usunąć |
| D12 | MSCLK | 123 mm, cztery odgałęzienia, jeden rezystor R601; MSDI 118 mm | zacząć od 8 MHz, sprawdzić kształt na U701 |

---

## Lista uwag z rundy 1

### epm_pomiar.md
| Uwaga | Wynik |
|---|---|
| K1 BAV99 przy 4,7 kΩ | **naprawione**: 1 kΩ + 22 nF we wszystkich 14 torach, opis zmieniony |
| W1 obciążenie | **naprawione**: 24 x 5,1 Ω, 2512 |
| W2 próg przy zwarciu | **częściowo**: opisy na arkuszach dodane, granica programu za wysoka (R9) |
| W3 kanał N-PE | **naprawione**: czwarta gałąź, 5 x 205 kΩ, podział 1:4921 |
| W4 wzajemny wpływ mierników | **naprawione** przez K1; w wymaganiach programu brak zapisu o tym samym PGA w U801, U901 i U1001 przy kalibracji |
| W5 N-PE 2,48 mm | **naprawione**: 3,08 mm [M] |
| W6 zegar | **częściowo** (R3) |
| W7 faza przekładnika | **przeniesione do opisu**: README, ryzyko 5 |

### epm_wylaczanie.md
| Uwaga | Wynik |
|---|---|
| K1 MTRIP w powietrzu | **naprawione**: R514-R516 10 kΩ, 0,1-1,6 mm od U502; MTRIP1/2 na PE15 i PD5 |
| W1 IRQ1 jako rozkaz | **naprawione** sprzętowo (47 kΩ / 100 nF); zawieszony program: opisane |
| W2 rejestry U1502 | **przeniesione do opisu**: arkusz 15 i wymagania; ~INT nadal niepodłączone |
| W3 OC przez taśmę | **naprawione**: R321-R324 4,7 kΩ przed taśmą |
| W4 brak podciągnięć OC | **naprawione**: kondensatory do +3V3 trzymają 1 |
| W5 zwarcie +5 V | **częściowo**: klucz jest, brak kondensatora wejściowego (R1) |
| W6 przerwa 0 V | **częściowo**: tylko opis (R8) |
| W7 próg działa raz | **przeniesione do opisu**: arkusz 13; brak procedury „zdjąć ENjk na 1,5 s” |
| W8 zanik zasilania pomiaru | **przeniesione do opisu**: kontrola kierunku U1502; brak cyklicznego odczytu identyfikatora ADE9000 |
| W9 czasówki | **naprawione**: 150 kΩ / 4,7 µF + 1 kΩ |
| W10 zezwolenia po restarcie | **częściowo**: kolejność startu opisana, brak odblokowania I2C (9 impulsów) i warunku „bez potwierdzonego ENjk = 0 nie zeruj” |

### wymiary.md, część dotycząca EPM
| Uwaga | Wynik |
|---|---|
| E1 wysokość od spodu | **naprawione**: SMB i SMC zniknęły ze spodu. Najwyższy jest U1503 (SOIC-8, do 1,75 mm [z pamięci]), na styk z 1,8 mm |
| E2 nóżki MKDS 3 | **naprawione**: MKDS 1,5 |
| E3 N-PE | **naprawione** |
| W1 długie nóżki | **przeniesione do opisu**: README „obciąć do 1,5 mm” |
| W3 obrys | **naprawione**: 155,9 x 86,6 mm [M] |
| W5 front przy otworach | **naprawione**: otwór 2,5, miedź 1,49 mm od otworu; laminatu do krawędzi 0,80 mm |

---

## Nowe elementy: sprawdzenie

- **Logika:** własna symulacja bramek z netlisty, 2^25 = 33 554 432 stany (4 OC x 12 EN x 3 TRIP x 6 czasówek naraz). INj = FOj·/TAj + TRIPj·/TBj: **0 błędów** na trzech wyjściach. Tylko 74HC03 mają połączone wyjścia (po 4 na FN1-FN3).
- **TPS2553:** nóżki 1 IN, 2 GND, 3 EN (aktywny stan wysoki), 4 FAULT, 5 ILIM, 6 OUT zgodne [K]. EN na +5 V. 24,3 kΩ daje **0,99 / 1,06 / 1,15 A** (min. / typ. / maks.) [P; wzory z pamięci], front pobiera ok. 0,52 A.
- **Filtr OC:** 47 kΩ x 100 nF, opóźnienie 3,0-8,3 ms, typ. 5,5 ms [P].
- **Czasówki:** impuls 0,27-0,93 s, typ. 0,53 s; przerwa 0,46-1,25 s [P]. Upływ 1 µA na 151 kΩ to 0,15 V, czyli poniżej najniższego progu 0,66 V.
- **Czwarta gałąź N:** cztery gałęzie 820 kΩ + 1 kΩ, każda z 22 nF i BAV99; INP tylko w U701 i U801, w U901 i U1001 na masie.
- **5,1 Ω i SMF5.0CA:** 100 A daje 0,51 V sk., zakres 139 A. Transil między P i N, 10,6 mm od zacisku.

## Płytka: sprawdzenie

- **Pola i netlista:** 0 różnic, 0 niepołączonych, wartości i obudowy zgodne na obu płytkach [M].
- **Odstępy w rzucie wszystkich warstw [M]:**

| Między | Odstęp |
|---|---|
| zacisk fazy - logika | 5,54 mm |
| dzielnik fazy - logika | 5,52 mm |
| GND_M - logika | 5,51 mm |
| GND_M - magistrala, 230 V - magistrala | ponad 8 mm |
| magistrala - logika | 2,36 mm (funkcjonalna) |
| N - GND_M na zacisku | 3,08 mm |
| faza - faza na łańcuchach | 4,91 mm |
| ostatni węzeł dzielnika - GND_M | 1,51 mm (ok. 1/6 napięcia fazy) |

- **Izolatory:** żadna ścieżka nie wchodzi pod barierę. SCLK, D1 i D2 po stronie logiki mają 9-16 mm.
- **Zegar:** MCLK1-MCLK4 mają 52, 13, 55 i 14 mm; płaszczyzna w sąsiedniej warstwie jest wszędzie poza samymi przelotkami. In1 pod miernikami to 88-91 % masy; In2 i In3 są pocięte.
- **ADE9000:** U701, U801, U1001: VDD 0,6 / 2,1 mm, DVDD 0,6 / 2,1, REF 0,6 / 2,1, AVDD 1,3 / 2,6 mm. Dobrze. Pole masy ma 9 przelotek.
- **Otwory:** 146,2 x 56,9 mm i 150,7 x 38,4 mm, zgodne. Miedź EPM01 zaczyna się 3,18 mm od środka śruby M3, łeb ma 3,0 mm.

## Czego nie sprawdziłem

- karty generatora YXC 24,576 MHz: przyjąłem 15 pF z rundy 1
- progu wyższych ścianek obudowy nad rezystorami R910 i R1011 (stykają się z pasem ścianki)
- rzeczywistego I²t bezpiecznika 6 A, bo typ nie jest podany
- grzania ścieżek symulacją; oceny w R4 są szacunkiem
- numerów AF procesora i FRONT05 poza MTRIP, zasilaniem, taśmami i DRC
