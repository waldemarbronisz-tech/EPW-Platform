# EPW ADA: ADA01 rev. F i FRONT02 rev. B

Stan na 27.12.2026. **Status: projekt płytek gotowy, ale NIE ZAMAWIAĆ przed pomiarem obudowy D9MG i przymiarką wydruku 1:1.** Nic nie zostało zbudowane ani zmierzone.

Moduł: 16 wejść 24 V DC, 16 wyjść 24 V DC / 0,5 A, izolowany RS-485 (Modbus RTU), wejście wyzwalające z EPM. Obudowa Gainta D9MG z przezroczystą pokrywą. Zastępuje parę ADA01 rev. E + CPU01 rev. B.

| Płytka | Wymiar | Części | Koszt (szacunek) |
|---|---|---|---|
| ADA01 rev. F, 4 warstwy | 156,1 x 86,8 mm | 221 | ok. 382 zł z obudową i płytką |
| FRONT02 rev. B, 2 warstwy | 154,8 x 46 mm | 66 | ok. 31 zł |

Razem ok. **413 zł** bez montażu i wysyłki (poprzednia wersja: 471 zł). Większość cen to szacunek.

## Zawartość

| Plik | Co to jest |
|---|---|
| `*_schemat_*.pdf` | schematy A3 z obliczeniami |
| `ADA01/`, `FRONT02/` | projekty KiCad 7 |
| `JLCPCB/` | gerbery, lista części, plik rozmieszczenia, spis do lutowania ręcznego |
| `*_BOM_*` | zestawienia xlsx i csv |
| `ADA01_FRONT02_wydruk.pdf` | strona 1: wydruk 1:1; strony 2 i 3 (A3): rysunki montażowe |
| `gen/` | generator, kontrole, router |

## Zaciski (patrząc od przodu, od lewej)

| Rząd | Pole 1 | Pole 2 | Pole 3 |
|---|---|---|---|
| Góra | 0V, DI 1-8 | 0V, DI 9-16 | A, B, 0V, A, B, 0V, EKRAN, EPM+, EPM- |
| Dół | COM, DO 1-8 | COM, DO 9-16 | +24V, +24V, 0V, 0V, wolny, 0V wyjść 1-8, wolny, 0V wyjść 9-16, wolny |

- **COM to plus 24 V dla obciążeń.** Zera cewek i plusy czujników zbierać na listwach w szafie.
- Zamiana COM z 0 V załącza obciążenia, a przy cewkach z diodą robi zwarcie.
- COM zabezpieczyć w szafie aparatem do 6 A na grupę.
- R604 i R704 (0 Ω) łączą zera wyjść z zerem modułu. Po wylutowaniu grupa jest odizolowana.
- Bez 230 V na zaciskach.

## Montaż

1. **Przed złożeniem** ustawić adres (S301, pozycje 1-7 binarnie, 8 = ustawienia fabryczne) i terminator J501 (tylko na końcach magistrali, niska zworka). Po założeniu frontu nie ma do nich dostępu, tak samo do złącza SWD (J301: 1 = 3,3 V, 2 = SWDIO, 3 = SWCLK, 4 = NRST, 5 = masa).
2. Taśma FFC 16 żył, raster 1 mm, **typ A** (styki po tej samej stronie), ok. 15 cm. Oba złącza otwarte w stronę dolnych zacisków, taśma tworzy literę U.
3. **Płytkę z lampkami przykręcić przez 4 tulejki 3,5 mm.** Bez nich oprze się o szyjkę obudowy (w środku ok. 42 mm, płytka ma 46 mm) i nie dojdzie do słupków. Długość tulejek sprawdzić pomiarem.
4. Ręcznie lutowane: zaciski, PS501, J301, J501 i złącze J201 od spodu frontu.

## Zamówienie w JLCPCB

1. Dodać `ADA01_gerber.zip` (4 warstwy) i osobno `FRONT02_gerber.zip` (2 warstwy). Dla ADA01 zaznaczyć przelotki zatkane.
2. Montaż od góry, wgrać BOM i CPL.
3. Numer LCSC ma tylko 11 typów części. Resztę strona dopasuje po typie; wartość i obudowę sprawdzić ręcznie.
4. **ISO808A nie znalazłem w LCSC.** Kupić osobno (RS, Farnell, DigiKey) i przylutować hotairem albo wysłać do JLCPCB. Bez tych dwóch układów moduł nie ma wyjść.
5. **W podglądzie sprawdzić obrót każdego układu, diody i C201.** Kąty są z KiCada, a biblioteka JLCPCB bywa obrócona o 90 lub 180 stopni.
6. Zielone diody: napięcie do 2,2 V, nie 3 V.

## Dla programu

- Klucze, SPI2: bajt grupy B, potem A. **OUT1 (bit 0) to ostatni kanał grupy, OUT8 (bit 7) pierwszy.**
- Odczyt wyjść: I2C 0x20, wejścia: 0x21. Zero = jest napięcie.
- Diody frontu, SPI1, 32 bity: DO 9-16, DO 1-8, DI 9-16, DI 1-8, w bajcie kanał 8 pierwszy; potem impuls PA6.
- WD_KICK ok. 1 kHz z pętli głównej, przerwa najwyżej 50 ms. Watchdog odcina wyjścia po ok. 60-130 ms.
- Po starcie odczekać 200 ms bez impulsów: PC13 (WD_OK) musi być wtedy 0. Jeśli jest 1, nie załączać wyjść.
- Wyłączyć ściąganie UCPD (`UCPD1_DBDIS`), inaczej adres odczyta się źle.

## Co sprawdzono

- Netlista: kontrola automatyczna i osobny recenzent.
- DRC KiCada: 0 błędów, 0 niepodłączonych na obu płytkach. Raport zgłasza tylko brak bibliotek w konfiguracji.
- Odstęp między strefami: 2,5 mm w warstwie, 2,38 mm w rzucie wszystkich warstw. Wyjątki: pasy zer wyjść przy dolnej krawędzi leżą nad sobą po dwóch stronach laminatu, a EKRAN ma 1,5 mm.
- Styki obu złączy taśmy leżą nad sobą.

## Przegląd

Osobny recenzent, dwa przejścia, własny kod. **Zero błędów krytycznych.**

| Znalezione | Co zrobiono |
|---|---|
| **Ważne:** zwarcie sąsiednich żył taśmy mogło obejść watchdog | R406 = 100 kΩ, najwyżej 0,3 V na linii zezwolenia |
| **Ważne:** opisy R603/R604 i R703/R704 na cudzych elementach | poprawione, na płytce napisy 0R i 1M |
| **Ważne:** kąty w pliku rozmieszczenia prosto z KiCada | **zostaje do sprawdzenia w podglądzie JLCPCB** |
| Procesor nie widział stanu watchdoga | odczyt na PC13 |
| Drobne: przelotki transili, kwarc, pasta pod kluczami, obrys, teksty | poprawione |

Zostawione drobiazgi: po jednej przelotce masy przy C207, C208, U202 i C309; 64 małe elementy bez opisu na płytce (są na rysunku montażowym).

## Zmiany po audycie wstępnym REV01 (27.12.2026)

- FRONT02 rev. A -> rev. B: długość 155,6 -> 154,8 mm (wnętrze przy pokrywie ma 155,7 mm), mocowanie na tulejkach 3,5 mm.
- Usunięty wiszący odcinek 0,1 mm (DRV_SS_N). Poza tym układ bez zmian. Tych zmian nie oglądał recenzent.
- Płytka główna 156,1 x 86,8 mm bez zmian: rysunek producenta D9MG-PCB-A podaje 156,2 x 86,9 mm (0 / -0,1). Wymiar 155,7 mm z audytu dotyczy miejsca przy pokrywie.

## Do sprawdzenia przed zamówieniem

1. Zmierzyć D9MG: ścianki przy zaciskach, szyjkę i występy przy pokrywie, żebra, górne słupki. Wymiary są ze skali rysunku, ±0,5 mm.
2. Wydruk 1:1 włożyć do obudowy, przymierzyć zaciski do osłon.
3. ISO808A: omomierzem sprawdzić, że pole pod układem to VCC.
4. PS501: nóżki 1, 2, 5, 7 porównać z kupioną sztuką.
5. Piny STM32 wczytać do CubeMX.

## Znane ograniczenia

- Ciepło: ok. 6,3 W przy wszystkich kanałach, ok. 21 stopni ponad szafę (szacunek). Otwory w obudowie wskazane.
- Diody kanałów świecą z programu. Gdy program stanie, gasną, a ERR zapala się sprzętowo.
- Klucz uszkodzony na zwarcie trzyma napięcie. Moduł to wykryje, ale odciąć musi aparat w torze COM.
- Nie ma wykrywania przerwy w obciążeniu.
- Wejścia: próg typowo ok. 8 V, w najgorszym razie ok. 13 V.
- EMC, udary i temperatury: tylko na prototypie.
