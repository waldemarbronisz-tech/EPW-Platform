# Stan kontroli, 30.12.2026

Wszystko poniżej to analiza plików, kart katalogowych i obliczenia. **Żadna płytka nie istnieje, nic nie zmierzono.**

## Kontrole automatyczne

| Płytka | Warstwy | Elementy od spodu | Pól zgodnych ze schematem | Niepołączone | ERC błędy / ostrz. | DRC błędy / ostrz. |
|---|---|---|---|---|---|---|
| CORE01 | 4 | 14 | 531 z 531 | 0 | 0 / 1 | 0 / 47 |
| FRONT01 | 2 | 1 | 200 z 200 | 0 | 0 / 2 | 0 / 0 |
| ADA01 | 4 | 0 | 936 z 936 | 0 | 0 / 0 | 0 / 0 |
| FRONT02 | 2 | 1 | 331 z 331 | 0 | 0 / 2 | 0 / 0 |
| KARIS01 | 4 | 6 | 651 z 651 | 0 | 0 / 0 | 0 / 0 |
| FRONT03 | 2 | 1 | 225 z 225 | 0 | 0 / 1 | 0 / 0 |
| SEC01 | 4 | 1 | 1013 z 1013 | 0 | 0 / 10 | 0 / 1 |
| FRONT04 | 2 | 1 | 423 z 423 | 0 | 0 / 2 | 0 / 0 |
| EPM01 | 6 | 273 | 1497 z 1497 | 0 | 0 / 114 | 0 / 106 |
| FRONT05 | 6 | 65 | 574 z 574 | 0 | 0 / 67 | 0 / 9 |

CORE01, ADA01, KARIS01 i SEC01 bez zmian od 29.12; fronty i EPM01 sprawdzone ponownie 30.12. ERC i DRC w KiCad 9.0.3, raporty w `RAPORTY`. Ostrzeżenia, które zostały, dotyczą nadruku, nazw sieci i bibliotek. Kontrole netlisty liczą połączenia nóżka po nóżce; w EPM dodatkowo 12 272 stany logiki wyłączania, 0 złych.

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
| 4 | EPM rev. D | 1 | 2 | poprawione i zmierzone skryptem, recenzent drugi raz nie oglądał |

**Najważniejsze błędy, które to wyłapało:** diody ochronne fałszowały pomiar napięcia o 1-7 %; restart procesora mógł dać fałszywe wyłączenie; diody od spodu EPM nie mieściły się w obudowie; opornik magistrali alarmowej spaliłby się przy 24 V; dzielnik w KARIS-8 psuł dokładność; ustawienie 5 A dla Raspberry Pi przeciążało przetwornicę.

## EPM01 rev. D, odstępy zmierzone na gotowej płytce

Najmniejsza odległość na wszystkich warstwach razem, mm: 230 V do części pomiarowej 5,51; styki K1, K2 do części pomiarowej 5,51; K1 do K2 8,06; między zaciskami jednego styku 3,08; część pomiarowa do 24 V 5,51; przez wolne zaciski 5,62; łeb śruby 6 mm przy H1 do 230 V 5,63.

**Małe diody RGB nie były oglądane przez recenzenta na frontach CORE, ADA, KARIS-8 i ADA Secure.** Porównanie netlist przed i po zamianie: 56 diod, 0 różnic.

## Płytki w obudowie D9MG (model 3D, 30.12)

Cztery urządzenia sprawdzone część po części i pole po polu. Jedna prawdziwa kolizja: F201 i D202 w EPM pod stopką ścianki, poprawione w D.1. Najmniejsze luzy po poprawce: J303 w CORE 0,34 mm, F201 w EPM 0,50 mm, microSD w EPM 0,47 mm. Skrypty: `luzy.py`, `podpory.py`. KARIS-8 (D6MG) nie był tak sprawdzony.

## Historia: rev. C

**Po trzeciej rundzie** zasilanie i tory cewek EPM01 zostały ułożone jeszcze raz. Tej ostatecznej wersji recenzent już nie oglądał. Sprawdziły ją kontrole automatyczne i pomiar w pliku:

| Uwaga z rundy 3 | Przed | Teraz |
|---|---|---|
| węzeł przetwornicy do wejścia pomiarowego (FB) i COMP | 0,16 mm | 0,55 i 0,75 mm |
| przelotki torów W2, W3, TRIP_V | po jednej w przejściu | razem 12, 11 i 7 |
| kondensatory przetwornic PS401, PS501 | 35 i 12 mm | 2,2 i 2,1 mm |
| transil wyjścia W3 od zacisku | 16,5 mm | 3,7 mm |

Zostało z uwag drobnych: tory W i TRIP_V mają przy samym kluczu 0,5 mm (wynika z rozstawu nóżek), linie pomiaru U2 biegną miejscami blisko SPI, a kilka kondensatorów 100 nF jest dalej niż 3 mm. Do sprawdzenia na prototypie.
