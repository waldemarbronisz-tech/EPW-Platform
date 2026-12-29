# EPW: niezależna kontrola wymiarów i płytek

29.12.2026. Recenzent mechaniki i PCB, własne skrypty (`/home/claude/rec/wym/`), praca na kopiach.

**Wynik: CORE, ADA, KARIS-8 i ADA Secure: 0 krytycznych, 8 ważnych. EPM: 1 krytyczny, 2 ważne.** Rozstaw otworów, zaciski i kolejność taśm zgadzają się z rysunkami. Żadna płytka nie była fizycznie przymierzona, więc przed zamówieniem trzeba kupić po jednej D9MG i D6MG i zrobić pomiary z rozdziału 8.

Oznaczenia: **[R]** potwierdzone rysunkiem producenta, **[P]** policzone, **[M]** wymaga pomiaru.

## 1. Co sprawdzono i skąd

| Płytki | Plik |
|---|---|
| CORE01 E, ADA01 H, KARIS01 B, SEC01 B, EPM01, FRONT05 | `/home/claude/fin2/k/` |
| FRONT01-FRONT04 | `/home/claude/fin/k/` (w `fin2/k` ich nie ma; README paczki mówi, że zostają z poprzedniej paczki) |

EPM01 w `fin2/k` to stara wersja na AD7606. Nowa powstaje w `/home/claude/work/revp` i nie ma jeszcze ścieżek: sprawdziłem w niej tylko obrys, otwory, zaciski i części od spodu.

Dokumenty czytałem z kopii na dysku (`/home/claude/obudowy/EPW-obudowy.md`, `/home/claude/fin/src/EPW-standard-sprzetowy.md`), bo narzędzia Projects tu nie ma. Wersja w projekcie może być nowsza.

| Źródło | Adres |
|---|---|
| D9MG, rysunek obudowy | https://www.gainta.com/pdf/d9mg.pdf |
| D9MG i D6MG, rysunki płytki A | https://www.gainta.com/pdf/d9mg-pcb-a.pdf, https://www.gainta.com/pdf/d6mg-pcb-a.pdf |
| Katalog Gainta, przekrój z położeniem płytek A, B, C (strona 4) | https://static.chipdip.ru/lib/920/DOC023920435.pdf |
| Phoenix MKDS 1,5 i MKDS 3 | https://www.phoenixcontact.com/us/products/1715789/pdf, https://www.phoenixcontact.com/us/products/1711738/pdf |
| Molex 200528-0200 | https://www.molex.com/en-us/products/part-detail/2005280200 |
| Omron G6K | https://components.omron.com/eu-en/products/relays/G6K, https://www.farnell.com/datasheets/2914111.pdf |
| Coilcraft XAL1010 | https://www.coilcraft.com/en-us/files/datasheet/xal1010 |
| Mornsun F05_S-1WR3 (strona 4) | https://static.chipdip.ru/lib/386/DOC014386126.pdf |

Kart TI (SOIC-16W, SOIC-8) nie otworzyłem, sieć je blokuje. Te dwa pola porównałem tylko z nominałem obudowy, nie z kartą.

## 2. Obrys, otwory, zaciski

Układ współrzędnych: lewy górny róg płytki Gainta A. CORE01 jest przesunięta o 84,2 mm.

| Wymiar, mm | Rysunek Gainta | CORE01 | ADA01 / SEC01 / EPM01 | KARIS01 | Ocena |
|---|---|---|---|---|---|
| Płytka D9MG | 156,2 x 86,9 (0/-0,1) [R] | 71,8 x 86,7, prawa krawędź 156,20 | 156,1 x 86,8, krawędź 156,15 | - | zgodne, bez zapasu (W3) |
| Płytka D6MG | 102,8 x 86,9 (0/-0,1) [R] | - | - | 102,7 x 86,8 | zgodne, bez zapasu (W3) |
| Grubość | 1,6 [R] | 1,6 | 1,6 | 1,6 | zgodne |
| Warstwy | - | 4 | 4 / 4 / 6 | 4 | - |
| Otwory x | 5 i 151,2; D6MG 5 i 97,8 [R] | 151,2 (H1, H2) | 5,0 i 151,2 | 5,0 i 97,8 | zgodne |
| Otwory y | 15 i 71,9 [R] | 15,0 i 71,9 | 15,0 i 71,9 | 15,0 i 71,9 | zgodne |
| Średnica | 3,0 [R] | 3,2 | 3,2 | 3,2 | większa o 0,2: luz na montaż |
| Rząd zacisków y | 5,65 i 81,25 [R] | 5,65 i 81,25 | jak obok | jak obok | zgodne |
| Pierwszy zacisk | 5,00; D6MG 4,68 [R] | 110,60 (trzecie pole) | 5,00 | 4,68 | zgodne |
| Raster / przerwa | 5,08 / 12,16 [R] | 5,08 | 5,08 / 12,16 | 5,08 / 12,16 | zgodne |

Drugi sposób: suma 5 + 3 x 40,64 + 2 x 12,16 = 151,24 mm, a ostatni zacisk na ADA01, SEC01 i EPM01 jest na 151,24. Dla D6MG: (102,8 - 93,44) / 2 = 4,68. Dla y: (86,9 - 75,6) / 2 = 5,65.

| Front | Wymiar | Otwory 2,7 mm, rozstaw | Środek względem płytki głównej | Od otworu do krawędzi |
|---|---|---|---|---|
| FRONT01, 02, 04 (2 warstwy), 05 (6 warstw) | 154,8 x 46 | 150,7 x 38,4 | x: 78,1 = 78,1; y: 43,55 wobec 43,45 | **0,70 mm** |
| FRONT03 (2 warstwy) | 101,4 x 46 | 97,3 x 38,4 | x: 51,4 = 51,4; y: jak wyżej | **0,70 mm** |

Front i płytka główna wiszą na **różnych** słupkach, więc ich otwory nie mają się pokrywać. Słupki frontu nie są zwymiarowane na rysunku: rozstaw 38,4 mm z przekroju wychodzi ok. 36 mm, dokładność odczytu ok. 1 mm [M].

## 3. Wysokości i odstęp między płytkami

**Nowe ustalenie:** katalog Gainta pokazuje, że płytka A jest przykręcona do **korpusu**, a nie do podstawy. Podaje też 28,4 mm od płytki A do pozycji B i 5 mm między B i C. To zastępuje dwie wartości, które projekt oznaczał jako PRZYJĘTE.

| Wysokość od spodu obudowy, mm | Model projektu | Mój odczyt z przekroju | Ocena |
|---|---|---|---|
| Wierzch płytki głównej | 11,5 | 11,5 | zgodne, 2 sposoby |
| Szczelina pod płytką | 2,6 | 2,4 (+-0,3) | zgodne, za mało na długie nóżki (W1) |
| Koniec słupków frontu | 48,5 | 48,3 | zgodne |
| Spód frontu | 43,4 | 43,0 (11,5 + 28,4 + 1,6 + 5 + 1,6 - 3,5 - 1,6) | zgodne |
| **Odstęp między płytkami** | **31,9** | **31,5** | zgodne, 2 sposoby |

| Część | Wysokość nad płytką | Luz do przeszkody |
|---|---|---|
| CP_Elec 10x10,5 (CORE C201, SEC C601) | 10,5 [P z nazwy] | ok. 21 mm do frontu |
| SIP-7 F0505S | 10,16 [R] | ok. 21 mm |
| XAL1010 (CORE L201) | ok. 10 [R] | ok. 21 mm |
| G6K-2F-Y | 5,2 [R] | ok. 26 mm |
| MKDS 1,5 | 13,8 [R] | 5,6 mm pod osłoną |
| MKDS 3 (stara EPM) | 18,0 [R] | **1,4 mm** pod osłoną [M] |
| 200528 pod frontem | 1,9 [R] | bez znaczenia |

Kolizji wysokości między płytkami nie znalazłem. Wtyk taśmy 40 żył w J301 i przewód J303 trzeba przymierzyć [M].

## 4. Footprinty

| Część | Karta | Na płytce | Ocena |
|---|---|---|---|
| MKDS 1,5/9-5,08 | nóżka 0,9 x 0,9, otwór 1,3, długość 9,8, wysokość 13,8 [R] | otwór 1,3, pole 2,6, obrys 9,9 | zgodne |
| MKDS 3/9-5,08 | otwór 1,3, długość 11,2, wysokość 18, nóżka 5 mm [R] | otwór 1,3, obrys 11,3 | zgodne, nóżki za długie |
| 200528-0200 | 20 styków, raster 1,0, styki od dołu [R] | raster 1,0, 2 pola mocujące co 24,6 | raster zgodny; pól nie porównałem z rysunkiem Molex |
| G6K-2F-Y | odstęp cewka-styk 3,2 [R], 10 x 6,5 | 3,2 / 2,2 / 2,2, rzędy co 7,0 | 3,2 zgodne, reszta z biblioteki KiCada |
| XAL1010 | pola 2,38 x 9,0 co 6,65 [R] | 2,38 x 9,0 co 6,65 | zgodne |
| F0505S-1WR3 | nóżki 1, 2, 5, 7 na 0 / 2,54 / 10,16 / 15,24; otwór 1,0; rząd 0,9 od ścianki [R] | te same, korpus po właściwej stronie | zgodne |
| SOIC-16W ISO7731 | karta niedostępna | raster 1,27, rzędy co 9,3, między polami 7,25 | typowe wartości |
| SOIC-8 THVD2410 | karta niedostępna | raster 1,27, rzędy co 4,95 | typowe wartości |

## 5. Taśmy FFC

Sprawdzone z obu płytek: nazwa sieci i położenie każdego styku.

| Para | Styk n = 21 - n | Przesunięcie styków | Kierunek złączy |
|---|---|---|---|
| CORE01 J802 / FRONT01 J201 | 20 / 20 | 0,00 mm | oba w prawo |
| ADA01 J401 / FRONT02 J201 | 20 / 20 | 0,00 mm | oba w dół |
| KARIS01 J401 / FRONT03 J201 | 20 / 20 | 0,00 mm | oba w dół |
| SEC01 J401 / FRONT04 J201 | 20 / 20 | 0,00 mm | oba w dół |
| EPM01 J301, J302 / FRONT05 J201, J202 | 40 / 40 | 0,00 mm | oba w dół |

**Taśma typu A (styki po tej samej stronie) jest właściwa.** Oba złącza mają styki od strony swojej płytki, a taśma tworzy literę U, więc ta sama strona taśmy trafia na oba.

## 6. Reguły płytki

| Płytka | Najmn. ścieżka | Najmn. odstęp | Przelotki | Pierścień | Otwór-otwór | Miedź od krawędzi |
|---|---|---|---|---|---|---|
| CORE01 | 0,20 | 0,20 | 0,6/0,3; 0,8/0,4 | 0,15 | 0,50 | 0,40 |
| ADA01 | 0,20 | 0,20 | 0,6/0,3; 0,8/0,4 | 0,15 | 0,48 | 0,55 |
| KARIS01 | 0,20 | 0,20 | 0,6/0,3; 0,8/0,4 | 0,15 | 0,50 | 0,55 |
| SEC01 | 0,188 | 0,20 | 0,6/0,3; 0,7/0,35; 0,8/0,4 | 0,15 | 0,30 | 0,55 |
| FRONT01-04 | 0,20 | 0,20 | 0,6/0,3; 0,7/0,3 | 0,15 | 0,41 | 0,60 |
| EPM01 | 0,20 | 0,166 | 0,5/0,3; 0,7/0,35 | 0,10 | 0,24 | 0,45 |
| FRONT05 | 0,20 | 0,197 | 0,5/0,3 | 0,10 | 0,31 | 0,50 |

### Tory prądowe (IPC-2221, przyrost 20 K, miedź zewnętrzna 35 um, wewnętrzna 17,5 um)

Szukałem najwęższego miejsca dwoma sposobami: zwężaniem miedzi i minimalnym przekrojem na siatce 0,2 mm.

| Tor | Prąd | Najwęższe miejsce | Potrzeba | Ocena |
|---|---|---|---|---|
| CORE +5 V do J303 | 5 A chwilowo | 1,8 mm, góra | 1,82 mm | na styk, przy 3 A dobrze |
| CORE wejście 24 V | 3 A (bezpiecznik) | 2,0 mm, góra | 0,90 mm | dobrze |
| CORE +24 V do U201 | 2 A | 0,6 mm, góra, krótko | 0,51 mm | dobrze |
| CORE styki STAN | 1 A | 0,8 mm | 0,20 mm | dobrze |
| ADA COM (X601 do Q601) | 4 A | przekrój 124 um·mm | 121 um·mm wewnątrz | na styk |
| ADA wyjścia DO | 0,7 A | 0,6 mm, 1 przelotka 0,4 | 0,12 mm | dobrze |
| KARIS +24VS | 0,8 A | 0,5 mm, zewn. | 0,14 mm | dobrze |
| SEC wejście | 3 A | 2,0 mm, góra | 0,90 mm | dobrze |
| SEC V_SYG do U1102 | 3 A | 1,4 mm spód, 3 przelotki 0,3 | 0,90 mm | dobrze |
| SEC wyjścia syren | 1,3 A | 0,6 mm, zewn. | 0,28 mm | dobrze |
| **SEC +12 V do zworek** | 2,5 A | **2,6 mm, warstwa In2** | 3,6 mm | **za wąsko, ok. 35 K (W2)** |
| **SEC +24 V do zworek (tryb 24 V)** | 2,5 A | **1,7 mm, warstwa In2** | 3,6 mm | **za wąsko, ok. 65 K (W2)** |

IPC-2221 jest dla warstw wewnętrznych ostrożna, rzeczywiste grzanie będzie mniejsze.

### Odstępy izolacyjne

| Miejsce | Zmierzone | Ocena |
|---|---|---|
| CORE: magistrale do reszty | 3,2 i 5,2 mm; do FE 1,5 | dobrze |
| CORE: styki K701 do cewki | 2,40 mm | dobrze dla 24 V, **nie dla 230 V** |
| ADA: strefy między sobą | 2,48-5,0 mm; EKRAN 1,5 | dobrze |
| KARIS i SEC: RS-485 do reszty | 2,5-2,8 mm; EKRAN 1,5 | dobrze |
| **SEC: styki przekaźników do cewek i między sobą** | **0,20 / 0,23 / 0,30 mm** | tylko dla 24 V (W4) |
| EPM: 230 V do strony 24 V | 5,51 mm | dobrze (zasada 5,5) |
| EPM: faza-faza, zaciski | 7,56 mm | dobrze |
| EPM: N do sąsiedniego GND_M | **2,48 mm** | za mało wobec 3,0 (E3) |

Na CORE, ADA, KARIS i ADA Secure **nie wolno podać 230 V**. Sam G6K ma granicę 125 V AC i 60 V DC [R].

## 7. Lista usterek

### KRYTYCZNE

**E1. EPM: części od spodu nie mieszczą się pod płytką.** Nowa EPM01 ma tam 12 diod SMB i 1 SMC, stara 24 diody SMB. Mają zwykle 2,3-2,6 mm wysokości (wartość ogólna, sprawdzić w karcie), a szczelina to 2,4-2,6 mm.
Poprawka teraz, przed prowadzeniem ścieżek: diody SMB i SMC na górę albo na niższe obudowy. Zasada: **od spodu nic powyżej 1,8 mm**.

### WAŻNE

**W1. Długie nóżki od spodu (wszystkie płytki główne).** SIP-7 ma nóżki 4,10 mm, więc wystaje 2,0-2,5 mm przy szczelinie ok. 2,4 mm. MKDS 1,5 wystaje 1,9 mm.
Poprawka: do instrukcji montażu wpisać „po lutowaniu obciąć nóżki do 1,5 mm”. Dotyczy zacisków, PS501, PS601, J301, J303, J801 i kołków.

**W2. ADA Secure: +12 V i +24 V do zworek J601 i J602 idą tylko warstwą In2.** Grubości miedzi nie ma w plikach płytki ani w paczce.
Poprawka: zamówić **miedź wewnętrzną 35 um** (przyrost spada do ok. 11 i 22 K) i zapisać to w dokumentacji zamówienia. Lepiej dodatkowo dołożyć pas 2 mm na górze lub spodzie.

**W3. Obrys bez zapasu na frezowanie.** Płytki mają 156,1 i 102,7 mm przy gnieździe 156,2 i 102,8 mm. Typowa tolerancja obrysu to +-0,2 mm (sprawdzić u producenta), więc sztuka może mieć 156,3 mm. CORE01 kończy się dokładnie na granicy.
Poprawka: 155,9 x 86,6 mm, KARIS 102,5 x 86,6 mm, CORE prawa krawędź o 0,15 mm w lewo. Otworów i zacisków nie ruszać.

**W4. ADA Secure: styki przekaźników 0,2 mm od cewki.** Na CORE jest 2,4 mm. Nadruk nie ostrzega, że zaciski P1 i P2 są tylko na niskie napięcie.
Poprawka: klasa sieci R1C, R1N, R2C, R2N z odstępem min. 1,5 mm. Miejsca: przelotka R2C (148,30; 65,30), ścieżka KC1 od (154,0; 65,9), przelotka KC1 (139,90; 65,90), przelotka R2N (141,50; 71,90). Na SEC01 i CORE01 nadruk przy stykach: **„MAX 30 V DC, NIE 230 V”**.

**W5. Fronty: tylko 0,7 mm laminatu między otworem a boczną krawędzią.** Róg łatwo odłamać, a miedź masy jest 0,2 mm od otworu, pod łbem śruby.
Poprawka: otwór 2,5 mm zamiast 2,7, miedź odsunąć na 1,5 mm od otworu i dokręcać lekko. Jeśli pomiar słupków pozwoli, przesunąć otwory do środka.

**W6. CORE: mało miejsca na taśmę przy bocznej ściance.** Od złącza J802 do ścianki jest ok. **6,5 mm**, README podaje 8 mm. Taśma 15 cm ma ok. 10 cm nadmiaru, a w pozostałych modułach do ścianki jest ok. 25 mm.
Poprawka: przymierzyć taśmę 10 cm we wszystkich modułach; w CORE nadmiar poprowadzić nad płytką, nie przy ściance.

**W7. CORE: lewa strona płytki nie ma słupków w obudowie.** H1 i H2 trafiają w słupki korpusu, H3 i H4 nie trafiają w nic. Raspberry Pi stoi natomiast na podstawie.
Poprawka: opisać dwie podpory pod H3 i H4, wysokość ok. 2,4 mm po pomiarze, oraz kolejność składania, bo CORE01 wisi na korpusie, a Raspberry Pi na podstawie.

**W8. CORE: obudowa wymaga frezowania ścianek między polami zacisków.** J303 (x 95,4-103,4) wchodzi w ściankę przy x = 104,5. Raspberry Pi przechodzi przez ściankę przy x = 51,7: dół ścianki ok. 12,5 mm, wierzch płytki Pi ok. 12,7 mm.
Poprawka: rysunek frezowania z wymiarami. Górnej ścianki przy x = 51,7 nie ma na liście wycięć w `obudowa.py`.

**E2. EPM (stara): nóżki MKDS 3 wystają 3,4 mm** przy szczelinie 2,4 mm. Nowa wersja używa MKDS 1,5, więc problem znika. Nie wracać do MKDS 3 bez obcięcia nóżek.

**E3. EPM (stara): zacisk N obok GND_M ma 2,48 mm.** Dla 230 V w kategorii III przyjmuje się 3,0 mm. Nowa wersja (X1101, X1102) ma pola 2,0 mm, czyli 3,08 mm: poprawione, nie wymaga zmian.

### DROBNE

| Nr | Uwaga | Poprawka |
|---|---|---|
| D1 | Zaciski sąsiednich pól dzieli 7,08 mm, a ścianka ma 7,0-7,6 mm | zmierzyć; w razie potrzeby spiłować |
| D2 | ADA: tor COM na styk przy 4 A, a README pozwala na aparat 6 A | miedź wewnętrzna 35 um albo aparat 4 A |
| D3 | CORE: +5 V na styk przy 5 A | poszerzyć odcinek 1,8 mm do 2,4 mm |
| D4 | EPM: złącza taśm J301 i J302 są takie same | nadruk 1 i 2 przy złączach i na taśmach |
| D5 | EPM: 0,2 mm miedzi od otworów M3 | odsunąć na min. 1,6 mm, jak na innych płytkach |
| D6 | EPM: odstęp 0,166 mm przy V_IN i 0,24 mm otwór-otwór | podnieść do 0,20 i 0,25 mm |
| D7 | SEC: do 2,5-3 A przez zworkę na kołkach 2,54 mm | kupić zworkę na min. 3 A |
| D8 | FRONT01-04 nie ma w `fin2/k` ani w `pkg` | dołożyć do końcowej paczki |

## 8. Do zmierzenia suwmiarką

1. Od płaszczyzny słupków korpusu (tam opiera się płytka A) do podstawy po złożeniu, **pod płytką i pod rzędem zacisków**. Oczekiwane ok. 4,0 mm z płytką, czyli 2,4 mm wolnego.
2. Gniazdo płytki: długość i szerokość w korpusie D9MG i D6MG, w 3 miejscach.
3. Słupki płytki A: średnica, otwór pod śrubę, rozstaw 146,2 x 56,9 (D6MG 92,8 x 56,9).
4. Słupki frontu: rozstaw (oczekiwane 150,7 x 38,4; D6MG 97,3 x 38,4), średnica, odległość końca od lica (oczekiwane 9,0).
5. Szerokość wnętrza przy froncie: musi być ponad 155,0 mm (D6MG ponad 101,6 mm).
6. Ścianki między polami zacisków: szerokość i wysokość dolnej krawędzi nad płytką.
7. Osłona: środek otworu śruby od krawędzi obudowy (oczekiwane 7,3) i wysokość wnętrza nad płytką (oczekiwane 19,4).
8. CORE: odległość złącza J802 od ścianki, wysokość wtyku J301 z taśmą, wtyku J303 i gniazd USB Raspberry Pi pod osłoną.
9. Kupione sztuki: nóżki F0505S i G6K, wysokość diod SMB, grubość wentylatora.

Najprościej: wydruk 1:1 naklejony na tekturę 1,6 mm, włożony do obudowy przed zamówieniem.

## 9. Czego nie sprawdziłem

- pól 200528 i G6K na rysunku producenta, tylko raster i dane z karty
- SOIC-16W i SOIC-8 z kartą TI
- miejsca wentylatora 30 x 30 x 10 w CORE, bo projekt go nie zaznacza
- ścieżek nowej EPM, bo jeszcze ich nie ma
