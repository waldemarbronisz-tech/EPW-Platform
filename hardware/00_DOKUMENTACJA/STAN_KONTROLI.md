# Stan kontroli, 29.12.2026

Wszystko poniżej to analiza plików, kart katalogowych i obliczenia. **Żadna płytka nie istnieje, nic nie zmierzono.**

## Kontrole automatyczne

| Płytka | Warstwy | Elementy od spodu | Pól zgodnych ze schematem | Niepołączone | ERC błędy / ostrz. | DRC błędy / ostrz. |
|---|---|---|---|---|---|---|
| CORE01 | 4 | 14 | 539 z 539 | 0 | 0 / 1 | 0 / 47 |
| FRONT01 | 2 | 1 | 203 z 203 | 0 | 0 / 2 | 0 / 0 |
| ADA01 | 4 | 0 | 985 z 985 | 0 | 0 / 0 | 0 / 0 |
| FRONT02 | 2 | 1 | 332 z 332 | 0 | 0 / 2 | 0 / 0 |
| KARIS01 | 4 | 6 | 660 z 660 | 0 | 0 / 0 | 0 / 0 |
| FRONT03 | 2 | 1 | 226 z 226 | 0 | 0 / 1 | 0 / 0 |
| SEC01 | 4 | 1 | 1039 z 1039 | 0 | 0 / 10 | 0 / 1 |
| FRONT04 | 2 | 1 | 424 z 424 | 0 | 0 / 2 | 0 / 0 |
| EPM01 | 6 | 270 | 1641 z 1641 | 0 | 0 / 115 | 0 / 113 |
| FRONT05 | 6 | 65 | 581 z 581 | 0 | 0 / 65 | 0 / 9 |

ERC i DRC w KiCad 9.0.3, raporty w `RAPORTY`. Ostrzeżenia, które zostały, dotyczą nadruku, nazw sieci i bibliotek. Kontrole netlisty liczą połączenia nóżka po nóżce; w EPM dodatkowo 6144 stany logiki wyłączania.

**EPM01, granice płytki:** najmniejszy odstęp 0,12 mm, wiertło 0,2 mm w polach termicznych. Sprawdzić u producenta przed zamówieniem.

## Niezależne recenzje

| Runda | Zakres | Krytyczne | Ważne | Co dalej |
|---|---|---|---|---|
| 1 | EPM, pomiary | 1 | 7 | poprawione albo opisane |
| 1 | EPM, wyłączanie i procesor | 1 | 10 | poprawione albo opisane |
| 1 | CORE, ADA, KARIS-8, ADA Secure: elektryka | 0 | 6 | poprawione |
| 1 | wymiary całej rodziny | 1 (EPM) | 8 + 2 | poprawione albo na liście pomiarów |
| 2 | EPM, gotowa płytka | 0 | 9 | poprawione, reszta w rundzie 3 |
| 2 | pozostałe osiem płytek | 0 | 7 | poprawione albo opisane |
| 3 | EPM, zmiany po rundzie 2 | 0 | 4 | trzy poprawione na płytce, jedna (zacisk 0 V) opisana |

**Najważniejsze błędy, które to wyłapało:** diody ochronne fałszowały pomiar napięcia o 1-7 %; restart procesora mógł dać fałszywe wyłączenie; diody od spodu EPM nie mieściły się w obudowie; opornik magistrali alarmowej spaliłby się przy 24 V; dzielnik w KARIS-8 psuł dokładność; ustawienie 5 A dla Raspberry Pi przeciążało przetwornicę.

**Po trzeciej rundzie** zasilanie i tory cewek EPM01 zostały ułożone jeszcze raz. Tej ostatecznej wersji recenzent już nie oglądał. Sprawdziły ją kontrole automatyczne i pomiar w pliku:

| Uwaga z rundy 3 | Przed | Teraz |
|---|---|---|
| węzeł przetwornicy do wejścia pomiarowego (FB) i COMP | 0,16 mm | 0,55 i 0,75 mm |
| przelotki torów W2, W3, TRIP_V | po jednej w przejściu | razem 12, 11 i 7 |
| kondensatory przetwornic PS401, PS501 | 35 i 12 mm | 2,2 i 2,1 mm |
| transil wyjścia W3 od zacisku | 16,5 mm | 3,7 mm |

Zostało z uwag drobnych: tory W i TRIP_V mają przy samym kluczu 0,5 mm (wynika z rozstawu nóżek), linie pomiaru U2 biegną miejscami blisko SPI, a kilka kondensatorów 100 nF jest dalej niż 3 mm. Do sprawdzenia na prototypie.
