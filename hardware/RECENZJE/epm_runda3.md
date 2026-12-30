# EPM01 rev. C: recenzja, runda 3 (tylko zmiany po rundzie 2)

29.12.2026. Pliki: `fin2/k/EPM01` (16:29), `fin2/k/FRONT05`, netlisty `fin2/rep0`, dokumenty `fin2/dok/05_EPM`. Praca na kopii w `/home/claude/rec/e3/`.

**[M]** zmierzone skryptem w pliku płytki, **[P]** policzone, **[K]** z karty lub strony producenta/dystrybutora, **[O]** ocena, **[Z]** z pamięci. Odległości nóżek: środek do środka pola, w rzucie.

**Wynik: 0 krytycznych, 4 ważne, 12 drobnych.** Naprawione: R1, R2, R9. Częściowo: R3, R4, R5, R6, R7. R8: tylko opis. Nowe ułożenie dodało trzy pogorszenia (W2, W3, D1).

---

## KRYTYCZNE

Nie znalazłem.

## WAŻNE

### W1. TRIP_V, W2 i W3 nadal wąskie (R4 naprawione w połowie)
| Tor | Runda 2 | Teraz [M] | Ocena |
|---|---|---|---|
| TRIP_IN, X201-7 do D1402 | 0,60 mm, 31 mOhm | **2,8 mm**, 3 mOhm | naprawione |
| W1 | 0,45 mm, 1 przelotka | 0,55 mm przy U1401, dalej 1,6 mm; 5 przelotek po ok. 0,5 A | naprawione |
| W2 | 0,40 mm | **0,45 mm na 10 mm**, dwa przejścia **po jednej przelotce** z pełnym 2,5 A: (118,5; 16,3) i (120,2; 16,6) | nie |
| W3 | 0,45 mm | **0,45 mm** (In2 i spód), dwa przejścia po jednej przelotce: (123,6; 22,3) i (114,9; 24,3) | nie |
| TRIP_V, D1402 do U1401 | 0,49 mm, 29 mOhm | **0,49 mm**, 13 mOhm; całe 5 A przez **jedną przelotkę** (120,2; 15,7), 11,8 A/mm na górze obok niej | nie |

- **Metoda [P]:** model rezystancyjny, siatka 0,1 mm, wszystkie warstwy, miedź 35 µm, przelotka 0,3 mm z powłoką 20 µm. Skrypt `prad.py`.
- **Skutek:** zwykły impuls (do 0,9 s) jest do przyjęcia, straty TRIP_V to 0,3 W [P, O]. Problem zostaje przy zwarciu C1402, C1403 lub U1401: odcinek 0,5 mm x 35 µm topi się przy ok. 25 A²s bez oddawania ciepła [P], więc może przepalić się przed bezpiecznikiem 6 A.
- **Poprawka:** TRIP_V między D1402 a U1401-20...23 jako pole miedzi min. 2 mm i min. 4 przelotki przy (120,2; 15,7). W2 i W3 min. 1 mm, w każdym przejściu 2-3 przelotki.

### W2. Nowe: węzeł SW tuż przy FB, COMP i RT przetwornicy
- **Dowód [M]:**

| Sieć | Odstęp od SW | Gdzie |
|---|---|---|
| COMP | 0,157 mm | góra, przelotka (143,4; 43,2) |
| FB_5V | 0,157 mm góra, **0,175 mm spód** | przelotka (140,6; 43,1); pole R208-1 obok SW na spodzie |
| RT | 0,175 mm | spód |
| OC1, OC2, OF2 | 0,157-0,174 mm | góra |

  W rundzie 2 COMP był 0,175 mm od SW, a FB i RT dalej niż 0,35 mm. IRQ0_N jest już daleko. Zalecenie min. 1 mm od SW nie jest spełnione dla OC1, OC2, OF2.
- **Skutek:** SW skacze o 28 V w kilka ns, a FB, COMP i RT mają dużą oporność. Już 0,05 pF daje na FB (kilka pF) impuls rzędu 0,2 V przy odniesieniu 0,8 V [P, szacunek]. Grozi to drżeniem szerokości impulsu i większymi tętnieniami 5 V.
- **Poprawka:** przelotki COMP i FB odsunąć min. 0,5 mm, najlepiej 1 mm, z masą pomiędzy. SW na spodzie (7 mm², dojście do C204) skrócić albo przenieść C204 na górę obok nóżek 1 i 8. R208 i R203 poza obszar SW. W programie układającym dodać klasę „SW” z odstępem 0,5 mm.

### W3. Nowe: przetwornice PS401 i PS501 straciły kondensatory wejściowe
- **Dowód [M]:** C401 (4,7 µF, dla PS401) jest teraz **34,9 mm** od nóżki 1, było 9,6 mm. C501 (dla PS501) **11,6 mm**, było 2,6 mm. Najbliższy inny kondensator +5 V przy PS401 to C205, ok. 12 mm. `C401` nie ma na liście `KOTW` w `plac_epm01.py`. To ten sam błąd co R2.
- **Skutek:** impulsy prądu obu przetwornic płyną po wspólnej szynie +5 V, z której U301 zasila front.
- **Poprawka:** `"C401": [("PS401","1")]` do `KOTW`; C401 i C501 do ok. 3 mm. Dodać automatyczną kontrolę odległości dla **wszystkich** kondensatorów odsprzęgających.

### W4. R8 bez zmiany: jeden zacisk 0 V, a w README brak kolejności
- **Dowód:** netlista: 0 V modułu tylko na X201-8. `OTWARTE_PUNKTY.md` zapisuje to jako świadomą decyzję. README linia 38 podaje dwa przewody w jednej tulejce, ale nie mówi „0 V podłączać pierwsze, odłączać ostatnie”. Próby przerwania 0 V nie ma też w `RYZYKA_I_PROBY.md`.
- **Skutek:** przerwa 0 V może puścić prąd przez cewki. Mniejszy C201 skraca impuls, ale nie usuwa stałego prądu modułu.
- **Poprawka:** dopisać kolejność do README i próbę z prawdziwą cewką do `RYZYKA_I_PROBY.md`, przed pracą z podłączonymi wyzwalaczami.

---

## DROBNE

| Nr | Element | Dowód | Poprawka |
|---|---|---|---|
| D1 | D1405 (W3) | **16,5 mm** od X201-4, było 3,7. D202 12,8 mm od X201-9 (cel 10) | D1405 do `KOTW` przy X201-4, jak D1403 i D1404 |
| D2 | Odstęp 24 V od logiki | klasy „24V” nie dodano: +24V, TRIP_V, W2, V_F mają 0,15 mm do TRIP3, OC1, OF3, TO2, NT3, EN11 | osobna klasa, 0,25 mm |
| D3 | R7, pomiar | z MCS1 i MD2 naprawione. Zostało: V2C obok MCS3 0,15 mm na 16 mm (In2); prądy FCN obok MCS2 0,15 mm na 16 mm (In3), FCP szyn obok MD1 0,15 mm na 13 mm (spód); V2NB pod MD1 12 mm. V2x nadal 90-97 mm. Miejsc na 1 nF przy miernikach brak | odsunąć na 0,5-1 mm; na prototypie zmierzyć szum U2 z SPI i bez |
| D4 | R3, zegar | wejścia B bufora na +3V3_M: jest. Zostaje ok. 18 pF wobec 15 pF [P]. MCLK1 wydłużył się z 52 do 91 mm | zmierzyć wypełnienie na nóżce 29 mierników |
| D5 | Kondensatory 100 nF | C1326 6,5 mm od U1309-14 (było 2,2), C1322 4,6 od U1303-14 (było 1,9), C1506 5,9, C1505 4,5, C1403 4,5. Przy U901: C907 4,7, C908 3,3, C903 3,2 | do 3 mm |
| D6 | C201 47 µF | podtrzymanie do wyłączenia przy 11 V [P]: ok. **1,6 ms** z 24 V i 0,7 ms z 18 V; przy 330 µF było 11 i 5 ms. Krótki zanik kasuje zezwolenia progu | przyjąć świadomie i dopisać do README albo wrócić do 220-330 µF, jeśli jest miejsce |
| D7 | D203 B360A | przy trwałym zwarciu +5 V prąd diody to ok. 7,5 A (ograniczenie U201 [K]) wobec 3 A diody. F201 1 A po stronie 24 V może nie zadziałać | próba zwarcia +5 V na prototypie albo dioda 5 A |
| D8 | Opis arkusza 2 | „Układ i wartości jak w EPW CORE”: już nie. CORE ma 330 µF, XAL1010 i B560C | poprawić zdanie |
| D9 | Numeracja X201 | arkusz mówi „0 V modułu (styk 2)”, a w netliście to nóżka **8**. X1101 i X1102 są w tym samym projekcie opisane numerami nóżek | pisać „drugi od lewej (X201-8)” |
| D10 | Wiszące odcinki | DRC: FBN (93,7; 59,6) 4 sztuki po 0,42 mm, U_TXD (148,2; 36,6) 2 sztuki, FN3 0,1 mm | usunąć |
| D11 | Bez zmian z rundy 2 | 6 wierteł 0,2 mm w U201, brak układu warstw w pliku, J401 3,28 mm od środka H2 (podkładka 7 mm nie wejdzie), reguła odstępu 0,12 mm | jak w rundzie 2 |
| D12 | FRONT05 | DRC jest czysty, bo złagodzono reguły: odstęp 0,19 mm, otwór - miedź 0,20 mm, wiertło 0,2 mm. S501-2 do ADDR0 nadal 0,197 mm; netlista bez zmian | potwierdzić u producenta |

`STAN_KONTROLI.md` linia 21 („poprawione poza tym, co w OTWARTE_PUNKTY”) nie jest prawdą dla W1 i D2-D4: poprawić.

---

## Stan uwag R1-R9 i D1-D12 z rundy 2

| Uwaga | Wynik | Dowód |
|---|---|---|
| R1 U301 | **naprawione** | C302 10 µF 1,9 mm i C303 100 nF 2,9 mm od nóżki 1; 2 przelotki masy do 2 mm od pola nóżki 2 (było 1); C301 6,0 mm od nóżki 6. Do minusów kondensatorów 3,6-3,9 mm: dopuszczalne |
| R2 U401 | **naprawione** | C406 2,0 mm od nóżki 1, C405 0,1 mm od nóżki 16 |
| R3 zegar | **częściowo** | D4 |
| R4 tory mocy | **częściowo** | W1 |
| R5 transile | **częściowo** | D1401 8,4 mm (było 32), D202 12,8 (27), D1403 i D1404 3,7; D1405 gorzej; D1401 ma 4 przelotki masy |
| R6 przetwornica | **częściowo** | L201 6,3 mm od nóżki 8 (było 21); SW 23 + 7 mm² (było 45 + 16), już nie na In3; nowe W2 |
| R7 napięcie U2 | **częściowo** | D3 |
| R8 0 V | **tylko opis** | W4 |
| R9 próg | **naprawione** | 70 A w obu dokumentach |
| D1 FLT5 | **naprawione** | R317 do +3V3, U1502 P17 (nóżka 20) |
| D3 | częściowo | C1320 2,1 mm, C606 0,2 mm; C1403 zostaje |
| D4 | reguły złagodzone | D12 |
| D9 zakres | **naprawione** | 18-28 V na arkuszu i w README |
| D2, D5-D8, D10-D12 | bez zmian | D5, D10, D11 powyżej; D8 i D12 (karty transili, praca SPI od 8 MHz) nadal do sprawdzenia |

## Przetwornica: obliczenia

Dane: Uwy 5,11 V, 1,2 A, 400 kHz (R203 243 kOhm), L 8,2 µH.

| Uwe | Wypełnienie | Tętnienie prądu | Szczyt | Średni prąd D203 | Straty D203 | Prąd zmienny Cwe |
|---|---|---|---|---|---|---|
| 18 V | 0,31 | 1,08 A | 1,74 A | 0,83 A | 0,47 W | 0,55 A |
| 24 V | 0,23 | 1,20 A | 1,80 A | 0,92 A | 0,53 W | 0,51 A |
| 28 V | 0,20 | 1,25 A | 1,83 A | 0,96 A | 0,56 W | 0,48 A |

- **L201 XAL6060-822:** nasycenie 8,4 A, 6 A przy przyroście 20 °C, 24 mOhm [K]. Zapas ponad czterokrotny; przy L mniejszym o 20 % szczyt to ok. 2,0 A. Nasycenie jest też powyżej typowego ograniczenia U201 (7,5 A; maks. 8,8 A [K]). **Dobrze.**
- **D203 B360A:** 60 V, 3 A, spadek do 0,70 V przy 3 A, 100-140 °C/W do otoczenia [K]. Przyrost ok. 55-80 °C, czyli przy 50 °C w obudowie złącze ma ok. 105-130 °C wobec 150 °C. **Dobrze w pracy, bez zapasu przy zwarciu** (D7).
- **Pętla C202 - U201 - D203 - C202:** 40 mm² (było 48), z C203 23 mm² (było 49, ale jego minus wraca przez In1). Od K diody do nóżki 8 jest 6,4 mm (było 4,6), od A do minusa C202 5,3 mm (było 6,7). Zmiana niewielka; pomaga pełna masa In1.
- **Masa D203:** 1 przelotka do 1 mm i 5 do 2 mm od krawędzi pola. Spełnia zalecenie min. 4, lepiej dać 2-3 bliżej. Minus C202: 3 i 5. Nóżka 7 nadal bez własnej, masa idzie przez pole pod układem (6 przelotek).
- **Stabilność:** częstotliwość odcięcia 26-55 kHz, zapas fazy ok. 40-63° dla Cwy rzeczywistego 94-40 µF [P, założone nachylenie wewnętrzne]. Kompensacja R204/C207 jest dobrana jak do większej pojemności. Sprawdzić skokiem obciążenia.

## C201 i C1401, 47 µF/50 V

- **C201 wystarcza dla przetwornicy.** Prąd przełączania niosą C202 i C203: przy ok. 5 µF rzeczywistych tętnienie to 95-127 mV [P]. 47 µF tłumi przewód zasilający. Ceną jest krótkie podtrzymanie (D6).
- **C1401 wystarcza.** Prąd cewek po wyłączeniu zamyka się przez D1403-D1405 do 0 V, nie wraca do TRIP_V. Nagłe 5 A przy przewodzie 5 µH obniża napięcie o ok. 1,6 V [P], a cewka narasta wolniej. C1402 (4,7 µF) jest 3,4 mm od U1401; C1401 16,5 mm, dla elektrolitu dopuszczalne.
- **Napięcie:** 50 V wobec ok. 48 V ograniczania transili [Z] jest na styk, ale udar jest krótki.

## Płytka po nowym ułożeniu

- **Pola i netlista:** 0 różnic na obu płytkach, 0 niepołączonych, wartości i obudowy zgodne [M]. Własne DRC: 0 błędów odstępu i otworów. Logika wyłączania: 2^25 stanów, 0 błędów.
- **Taśmy:** J301/J201 i J302/J202, styk n = 21 - n, wszystkie 40 zgodne.
- **Odstępy w rzucie wszystkich warstw [M]:**

| Między | Runda 2 | Teraz |
|---|---|---|
| zacisk fazy - logika | 5,54 | 5,54 mm |
| dzielnik fazy - logika | 5,52 | 5,52 mm |
| GND_M - logika | 5,51 | 5,51 mm |
| GND_M - magistrala, 230 V - magistrala | > 8 | > 8 mm |
| magistrala - logika | 2,36 | 2,36 mm (funkcjonalna) |
| N - GND_M na zacisku | 3,08 | 3,08 mm |
| faza - faza na łańcuchach | 4,91 | 4,91 mm |
| ostatni węzeł dzielnika - GND_M | 1,51 | 1,51 mm |

  Nowe ułożenie niczego tu nie pogorszyło.
- **Wysokość od spodu:** żadnego SMA, SMB, SMC, 1210 ani elektrolitu. Najwyższy jest U1503 (SOIC-8, do 1,75 mm [Z]) wobec 1,8 mm.

## Dokumenty 05_EPM wobec schematu

- **Zaciski:** X1101, X1102, X201 i X1201-X1203 zgodne z netlistą, kolejność od lewej i ekrany też. Wyjątek w opisie: D9.
- **Nóżki procesora:** MTRIP1 PE15 (45), MTRIP2 PD5 (86), MTRIP3 PD10 (57), RSCLK1 PB3 (89) zgodne. SPI4 PE12/PE14, SPI1 PB3/PD7, SPI2 PD3/PB15 zgodne z opisem, MD1 = mierniki 1 i 2, MD2 = 3 i 4.
- **Adresy:** U1502 0x74, U1503 0x50, U1501 0x48; P17 = FLT5: zgodne.
- **Wartości:** 6 x 820 kOhm / 1 kOhm, 5,1 Ohm, 128 mV przy 25 A, 139 A, 2,2 kOhm na wolne wyjście, 8 MB i ok. 18 s: zgodne.
- **Brakuje:** kolejności 0 V (W4) i krótkiego podtrzymania (D6).

## Czego nie sprawdziłem

- tekstu karty TPS54560B o prowadzeniu ścieżek (strona nie podała treści); wzmocnienia i nachylenia przyjąłem częściowo z pamięci
- grzania symulacją cieplną; rzeczywistego I²t bezpiecznika 6 A, bo typ nie jest podany
- karty generatora Y1251 i transili; numerów AF procesora poza listą wyżej
- elementów niezmienionych od rundy 2
