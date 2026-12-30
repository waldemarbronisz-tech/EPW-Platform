# Rodzina EPW: recenzja, runda 2

29.12.2026. Pliki `/home/claude/fin2/k` z godz. 15:03-15:06: CORE01, ADA01, KARIS01, SEC01, FRONT01-04. Własne skrypty na kopii: `/home/claude/rec/r2/`. To obliczenia i analiza plików, **nic nie zmierzono ani nie przymierzono**.

**Wynik: KRYTYCZNE 0, WAŻNE 7, DROBNE 12.** Poprawki z rundy 1 są elektrycznie poprawne i nie zepsuły miedzi. Do zrobienia zostały głównie opisy i dokumenty (dla programisty i do szafy) oraz przebudowa paczki.

## 1. Czy poprawki są w schemacie i na płytce

| Poprawka | Schemat | Płytka | Ocena |
|---|---|---|---|
| SEC01 F1202, R1204 | A (X1201-4) > F1202 > J1201-1, J1201-2 > R1204 > B (X1201-5) | sieci KA, KT, KR, KB jak w schemacie; R1204 od spodu (130,25; 53,25) | poprawne |
| KARIS01 dzielniki, 8 kanałów | 20k 0,1 %, 8k06 0,1 %, 470 nF 25 V X7R 0603 | wartości zgodne | wartości poprawne, opisy nie (W1) |
| Obrys | - | 155,90 x 86,60; KARIS 102,50 x 86,60; CORE prawa krawędź 71,85 (było 72,00), 71,65 x 86,60 | poprawne |
| Fronty, otwory | - | 16 otworów 2,5 mm, wylewka 2,74 mm od osi | wykonane, ale patrz W5 |
| Napis przy stykach | - | CORE (58,1; 17,9), SEC (146,1; 60,0), spód | jest, ale niewidoczny po montażu (W6) |

**Netlista z kicad-cli wobec płytki:** różnic sieci, wartości i footprintów 0, połączeń brakujących 0.

| Płytka | Pady z numerem | Elementy w schemacie |
|---|---|---|
| CORE01 | 539 | 174 |
| ADA01 | 985 | 250 |
| KARIS01 | 660 | 222 |
| SEC01 | 1039 | 339 |
| FRONT01 / 02 / 03 / 04 | 203 / 332 / 226 / 424 | 65 / 85 / 49 / 78 |

Tylko na płytce są otwory H1-H4 i znaczniki FID1-FID3 (na frontach same otwory). To prawidłowe.

## 2. Czy poprawki czegoś nie zepsuły

| Kontrola | Wynik |
|---|---|
| Miedź od krawędzi | ADA, KARIS, SEC 0,45 mm; fronty 0,60 mm; CORE 0,40 mm, a ścieżka FE na spodzie **0,35 mm** (D3) |
| Odcięte wyspy | 0 na wszystkich warstwach. Ponowne przelanie wylewek niczego nie zmienia |
| Izolacja | magistrale 2,54-2,80 mm, strefy ADA od 2,50 mm, STAN 2,40 mm, FE 1,50 mm. KR jest 6,75 mm od magistrali izolowanej |
| Wysokość od spodu | poniżej 1,8 mm: najwyższy jest C607 na CORE. Yageo CC1206KKX7RDBB102 ma [maks. 1,45 mm](https://www.digikey.nl/en/products/detail/yageo/CC1206KKX7RDBB102/2833652), 1206L005/60WR [maks. 1,25 mm](https://www.digikey.it/en/products/detail/littelfuse-inc/1206L005-60WR/6234810), rezystor 2512 ok. 0,7 mm (wartość ogólna). Typ C607 jest „dowolny” (D4) |
| Nóżki od spodu | bez zmian, nadal wymagają obcięcia (W4) |
| Grzanie R1204 | 24 V: 4,0-5,4 W do zadziałania F1202, potem 62 mW. Sąsiedzi są po drugiej stronie płytki: D203 2,0 mm, R202 3,9 mm, L201 i C202 4,9 mm (od środka). Krótki impuls nie jest dla nich groźny. Przypadek 12 V: D1 |
| Tor terminatora KR | **78 mm przy 15,6 mm w linii prostej**, 3 przelotki; pętla ok. 530 mm² w rzucie (D2) |
| Szyny +12 V i +24 V w SEC | układ taki sam jak przed poprawkami, problem z rundy 1 nadal istnieje (W3) |

## KRYTYCZNE

Brak.

## WAŻNE

### W1. KARIS01: schemat i README każą liczyć ze starych dzielników
- **Dowód:** arkusz 9: `U = u / 0,2867`, `I = U / 214,8 Ω`. Tak samo README KARIS-8, wiersz 76. Po zmianie: dzielnik 8,06/28,06 = **0,28724**, a bocznik 215,1 Ω równolegle z 28,06 kΩ = **213,46 Ω**.
- Skutek: prąd zaniżony o 0,43 %, z obciążeniem przez przetwornik razem ok. **0,65 %**. Poprawka miała ten błąd usunąć. Napięcie: ok. +0,06 %, bez znaczenia.
- Stare liczby są też w innych miejscach arkuszy 7-9:

| Tekst w pliku | Powinno być |
|---|---|
| „po równoległym dzielniku 214,8 Ω” | 213,5 Ω |
| „przez 100 kΩ płynie najwyżej 0,27 mA” | przez 20 kΩ do 1,2 mA (dopuszczalne 10 mA) |
| „dzielnik 28,7 kΩ: stałe zaniżenie 0,5-0,8 %. Bez kalibracji ok. 1 %” | 5,74 kΩ; 0,13 % (±4,096 V) i 0,21 % (±2,048 V) |
| „wejście 140 kΩ ściąga do zera” | 28 kΩ |
| README, wiersze 46 i 69: 140 kΩ; 100 kΩ i 40,2 kΩ | 28 kΩ; 20 kΩ i 8,06 kΩ |

- **Poprawka:** poprawić teksty w schemacie, README i wymaganiach programu. Dopisać, że nadajnik 0-10 V musi dać 0,36 mA.

### W2. Gotowa paczka zawiera stare płytki
- **Dowód:** `fin2/pkg` i `fin2/EPW_RS485_24V` są z 13:42, poprawki z 15:03. Gerbery mają obrys 156,15 x 86,85, KARIS 102,75 x 86,85, CORE 72,0 x 86,8 mm (z szerokością linii). W BOM są jeszcze R1204 = 120 Ω i R1x06 = 40,2 kΩ. Frontów nie ma.
- Oznaczenia się nie zmieniły (E, H, B, B; fronty B.1, C.1, A.1, A.1), więc **dwóch różnych wersji nie da się odróżnić**.
- **Poprawka:** wygenerować od nowa gerbery, BOM, CPL, PDF, raporty i sumy SHA. Podnieść numer, np. E.1, H.1, B.1, a na frontach B.2, C.2, A.2, A.2, na płytce i w schemacie.
- Usunąć z README paczki zdania „fronty bez zmian” i „ADA Secure jednostronna”: SEC01 ma teraz R1204 od spodu.

### W3. SEC01: +12 V i +24 V do zworek nadal tylko warstwą In2
- **Dowód:** wylewki `P3_MOC_12V` i `P3_MOC_24VP` są tylko na In2, a przy J601 i J602 łączą się przez mostki termiczne po 0,4 mm, najwyżej cztery (razem 1,6 mm). Prąd 2,5 A. Runda 1 policzyła ok. 35 K i 65 K przy miedzi 17,5 um. W plikach płytek nie ma opisu warstw.
- **Poprawka bez zmiany ścieżek:** zamówić miedź wewnętrzną **35 um** i zapisać to w zamówieniu. Lepiej też ustawić połączenie pełne zamiast termicznego na J601-1, J601-3 i J602-1 oraz J602-3.

### W4. Uwagi z rundy 1, które trzeba wpisać do dokumentów
Lista w rozdziale 4. Najważniejsze: bezpiecznik 4 A (SEC), 5 A z CORE, 30 V (SEC), odwrócone sterowanie wentylatorem i obcinanie nóżek.

### W5. Fronty: otwór 2,5 mm nie ma luzu dla śruby M2,5
- **Dowód:** footprint nazywa się `MountingHole_2.7mm_M2.5`, a otwór ma 2,5 mm. Śruba M2,5 ma nominalnie 2,5 mm. Położenie słupków znamy tylko z odczytu z rysunku, ok. ±1 mm. Zmiana zmniejszyła jedyny zapas na ten błąd.
- Laminatu przy krawędzi przybyło mało: z 0,70 do 0,80 mm.
- **Poprawka:** najpierw zmierzyć słupki i dobrać śrubę. Dla M2 lub wkrętu 2,2 mm otwór może zostać. Dla M2,5 wrócić do 2,7 mm i przesunąć otwory do środka. **Nie zamawiać frontów przed pomiarem.**

### W6. Ostrzeżenie „MAX 30 V DC, NIE 230 V” nie dotrze do montera
- **Dowód:** napis jest na spodzie obu płytek, a spód leży 2,4 mm nad dnem obudowy. Przy podłączaniu przewodów nikt go nie zobaczy.
- **Poprawka:** etykieta na osłonie zacisków (CORE: X701; ADA Secure: X1201-6 do 9) i zdanie w instrukcji oraz na schemacie szafy.

### W7. SEC01: styki przekaźników nadal 0,20-0,25 mm od innych sieci
- **Dowód:** R1C do niepodłączonego pola K1101-2 0,20 mm, R1C-R1N 0,23 mm, R2C do KC1 0,20 mm, R2C do R2N 0,20 mm, do wylewek GND i +3V3 0,25 mm. Reguły DRC dla tych sieci nie ma, więc raport bez błędów tego nie pokazuje.
- Dla 30 V DC wystarczy. Dla 230 V nie.
- **Poprawka:** ograniczenie w dokumentach (W6). Przy następnej zmianie ścieżek: klasa STYKI, min. 1,5 mm.

## DROBNE

| Nr | Płytka, element | Dowód | Poprawka |
|---|---|---|---|
| D1 | SEC01, R1204, F1202 | obok A jest +12 V. Przy 12 V między A i B płynie 0,10-0,12 A: więcej niż prąd trzymania 0,05 A, mniej niż prąd zadziałania 0,15 A. F1202 **może nie zadziałać**, wtedy R1204 grzeje się stale 0,9-1,3 W przez pola bez wylewki | nie przekracza 2 W, ale dodać do próby: 12 V na A-B przez 30 min, zmierzyć R1204. Wariant: wylewka przy polach R1204 |
| D2 | SEC01, KR | trasa okrąża prawą stronę płytki: (125,5; 31,3), (153,0; 39,8), (154,0; 49,4), (131,9; 55,8). Pod nią jest ciągła płaszczyzna (In2 96 %, In1 97 %), więc przy magistrali 19,2 kbit/s to nie błąd | może zostać. Przy następnej zmianie obrócić R1204 o 180° i poprowadzić KR wprost, ok. 10-20 mm |
| D3 | CORE01, FE na B.Cu | 0,35 mm od dolnej krawędzi, przy x ok. 56 | wystarcza przy frezowaniu. **Nie rozdzielać CORE przez V-CUT** albo odsunąć ścieżkę do 0,5 mm |
| D4 | CORE01, C607; KARIS01, C503, C504 | typ „dowolny”, a są od spodu | wpisać w BOM „wysokość maks. 1,5 mm”; C607: Yageo CC1206KKX7RDBB102 |
| D5 | CORE01, nadruk J802 | „FRONT, TASMA TYP A” wystaje za krawędź: tekst do x = 72,9, płytka kończy się na 71,85. Zostanie obcięty | przesunąć o ok. 1,5 mm w lewo albo na wolne miejsce |
| D6 | CORE01, nadruk spodu X601 | „0V” (61,96; 77,2) leży na polu R608 | przesunąć |
| D7 | CORE01, nadruk góry | „WENTYLATOR 5V” jest pod korpusem PS501, a nie przy J801, i J801 nie ma opisu styków. „B” stoi 1,8 mm obok zacisków X501-2 i X601-2 | przenieść napis, dodać „0V +5V OBR” |
| D8 | FRONT01, 02, 04, przelotki GND | przelotka 2,41 mm od osi H1: pod łbem śruby. Zakaz obejmuje tylko wylewkę | przesunąć przelotkę albo dać podkładkę z tworzywa |
| D9 | FRONT01-04, biblioteka | wzór otworu w bibliotece ma nadal 2,7 mm. „Aktualizuj footprinty” cofnie poprawkę | zapisać wzór `MountingHole_2.5mm` |
| D10 | wszystkie główne, arkusz RS-485 | „J501 - terminator 120 om” obok „104-120 Ω” | ujednolicić |
| D11 | SEC01, R1111-R1113 | nadal 10 kΩ 0603: 78 mW przy 28 V z dopuszczalnych 100 mW | 47 kΩ 0805 przy następnej zmianie; wtedy przeliczyć progi wykrywania przerwy |
| D12 | ADA, KARIS, SEC, C201 | nadal 50 V za transilem 48,4 V | w BOM 63 V, jeśli mieści się obudowa |

## 3. Ostrzeżenia DRC i ERC

Własny DRC w KiCad 7 potwierdził 0 błędów i 0 brakujących połączeń. Różni się tylko liczbą różnic wobec biblioteki.

| Ostrzeżenie | Liczba | Rzeczywisty problem? |
|---|---|---|
| CORE `silk_edge_clearance` | 1 | **tak**, D5 |
| CORE `silk_over_copper` | 2 | **tak dla „0V”**, D6; drugie („B” na górze, 58,68; 75,2) kosmetyczne |
| CORE `silk_overlap` | 40 | nie: ramki sąsiednich zacisków i opisy na liniach |
| CORE `track_dangling` | 1 | nie: 0,1 mm przy (8,8; 58,8), można usunąć |
| CORE `lib_footprint_mismatch` | 2 | nie: celowe zmiany J301, X901 |
| SEC `lib_footprint_mismatch` | 1 | nie: F1202 ma inny model 3D niż F501, pola takie same |
| FRONT01-04 `lib_footprint_mismatch` | 4 na płytkę | tak, D9 |
| ERC CORE `pin_to_pin` | 1 | nie: U401-14 celowo na masie w trybie SPI |
| ERC `same_local_global_label` | SEC 10, FRONT01 2, FRONT02 2, FRONT03 1, FRONT04 2 | nie: na SEC i FRONT01 sprawdziłem, że sieci są połączone; na FRONT02-04 zgodność netlisty z płytką jest pełna |

DRC **nie wykrywa** W3 i W7, bo nie ma dla nich reguł.

## 4. Uwagi WAŻNE z rundy 1 nienaprawione w plikach

| Runda 1 | Stan w plikach | Co wpisać |
|---|---|---|
| Elektryka W2, SEC F601 | arkusz 2 i README nadal: zwłoczny **4 A** | 2 A zwłoczny, zasilanie od 20 V |
| Elektryka W3, CORE | arkusz 2 i README nadal dopuszczają 5000 | skreślić 5000; ciągle 3000, po próbie cieplnej najwyżej 4000 |
| Elektryka W5, SEC D601 | arkusz 2 nadal 18-30 V | 20-28 V |
| Elektryka W6 | README CORE i EPW OS nie poprawione w sprawdzonych plikach | GPIO12: 1 = kręci, 0 = stoi; J801 ma 3 styki; wentylator 30 x 30 x 10 |
| Wymiary W1 | brak w plikach | obciąć nóżki od spodu do 1,5 mm |
| Wymiary W2 | nienaprawione | patrz W3 |
| Wymiary W4 | tylko napis | patrz W6 i W7 |
| Wymiary W6-W8, CORE | brak w plikach płytki | taśma 10 cm do przymiarki, podpory pod H3 i H4, rysunek frezowania ścianek |

Naprawione: elektryka W1 i W4 (poza opisami) oraz wymiary W3. Wymiary W5: częściowo.

Z uwag drobnych nadal brakuje: KARIS, arkusz 6: „na czujnik 0,1 A” zamiast 0,08 A przy 60 °C; typ R505 i R1204 odporny na impulsy zamiast „dowolny”.

## 5. Wymiary i taśmy, pomiar od nowa

| Płytka | Otwory x; y | Zaciski |
|---|---|---|
| CORE01 (+84,2 mm) | 151,2; 15,0 i 71,9 | 17 styków, odchyłka od siatki Gainty 0,00 mm |
| ADA01, SEC01 | 5,0 i 151,2; 15,0 i 71,9 | po 54 styki, 0,00 mm |
| KARIS01 | 5,0 i 97,8; 15,0 i 71,9 | 36 styków, 0,00 mm |

Rzędy zacisków są na 5,65 i 81,25 mm. Luz do gniazda: 0,15 mm z każdego boku płytki pełnej, CORE 0,15 mm z prawej. Fronty: rozstaw 150,7 x 38,4 i 97,3 x 38,4 mm.

| Para | Styk n = 21 - n | Przesunięcie w osi styków |
|---|---|---|
| CORE01 J802 / FRONT01 J201 | 20 / 20 sygnałów | 0,00 mm |
| ADA01 J401 / FRONT02 J201 | 20 / 20 | 0,00 mm |
| KARIS01 J401 / FRONT03 J201 | 20 / 20 | 0,00 mm |
| SEC01 J401 / FRONT04 J201 | 20 / 20 | 0,00 mm |

Przyjęte położenie frontu względem płytki głównej: (0,3; 20,5) mm w D9MG i (0,7; 20,5) mm w D6MG, z modelu obudowy projektu. Wymaga przymiarki.

## Czego nie sprawdzono

- rzeczywistych obudów, słupków, śrub i grubości kupionych części
- czasu zadziałania F1202 i temperatury R1204: tylko próba
- wersji README w projekcie B-01: czytałem kopie z dysku
- FRONT05 i EPM01: poza zakresem
