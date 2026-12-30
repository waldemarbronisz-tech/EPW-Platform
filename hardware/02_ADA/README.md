# EPW ADA: ADA01 rev. H i FRONT02 rev. C.3

Stan na 29.12.2026. **Status: projekt płytek gotowy, ale NIE ZAMAWIAĆ przed pomiarem obudowy D9MG i przymiarką wydruku 1:1.** Nic nie zostało zbudowane ani zmierzone.

**Zmiany w rev. H:** RS-485 znosi trwale 24 V DC na A, B i 0 V (ISO7731F, THVD2410, NUP3105L, terminator 100 Ω 2 W z bezpiecznikiem samoczynnym). Obliczone, do próby na prototypie. Na tor COM grupy aparat 4 A albo miedź wewnętrzna 35 µm.

Moduł: 16 wejść 24 V DC, 16 wyjść 24 V DC / 0,5 A, izolowany RS-485 (Modbus RTU), wejście wyzwalające z EPM. Obudowa Gainta D9MG z przezroczystą pokrywą. Zastępuje parę ADA01 rev. E + CPU01 rev. B.

| Płytka | Wymiar | Części | Koszt (szacunek) |
|---|---|---|---|
| ADA01 rev. H, 4 warstwy | 155,9 x 86,6 mm | 238 | ok. 394 zł z obudową, taśmą i płytką |
| FRONT02 rev. C.3, 2 warstwy | 154,8 x 46 mm | 82 | ok. 46 zł |

Razem ok. **440 zł** bez montażu i wysyłki (rev. F: 413 zł). Większość cen to szacunek.

## Co nowego od rev. G

| Funkcja | Jak | Stan |
|---|---|---|
| Odwrócone 24 V | dioda D202 odcina, czerwona REV 24V świeci bez programu | IMPLEMENTED — REQUIRES VALIDATION |
| Odwrócony COM grupy wyjść | tranzystor Q601/Q701 odcina, świeci REV COM, program widzi to na PC15 | IMPLEMENTED — REQUIRES VALIDATION |
| 4 diody RGB (RGB1-RGB4) | sterownik TLC59711 na taśmie frontu, dowolnie programowane | płytka: REQUIRES VALIDATION; program: PROPOSED |
| Pomiar 24 V, 5 V i 3,3 V | przetwornik STM32 | jak wyżej |
| Punkty pomiarowe | +24V, +5V, +3V3, GND, TXD, RXD, NRST, DRV_EN, 5V BUS, 0V BUS; na froncie 5V, 3V3, 0V | jak wyżej |
| 8 wejść analogowych | nie mieszczą się na zaciskach; osobny moduł KARIS-8 | PROPOSED — NOT IMPLEMENTED |

Diody RGB gasi sprzętowo watchdog. HEARTBEAT to tylko jeden z gotowych efektów, żadna dioda nie jest do niego przypisana.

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
- Zamiana COM z 0 V: tranzystor odcina grupę i zapala REV COM. **Nie sprawdzono na sprzęcie.**
- **Zabezpieczenie nie działa, gdy odwrócone 24 V dotrze do wyjścia z zewnątrz** (zacisk DO podpięty wprost do plusa innego zasilacza).
- COM zabezpieczyć w szafie aparatem do 6 A na grupę.
- R604 i R704 (0 Ω) łączą zera wyjść z zerem modułu. Po wylutowaniu grupa jest odizolowana.
- Bez 230 V na zaciskach.

## Montaż

1. **Przed złożeniem** ustawić adres (S301, pozycje 1-7 binarnie, 8 = ustawienia fabryczne) i terminator J501 (tylko na końcach magistrali, niska zworka). Po założeniu frontu nie ma do nich dostępu, tak samo do złącza SWD (J301: 1 = 3,3 V, 2 = SWDIO, 3 = SWCLK, 4 = NRST, 5 = masa).
2. Taśma FFC **20 żył**, raster 1 mm, **typ A** (styki po tej samej stronie), ok. 15 cm. Oba złącza otwarte w stronę dolnych zacisków, taśma tworzy literę U.
3. **Płytkę z lampkami przykręcić przez 4 tulejki 3,5 mm.** Bez nich oprze się o szyjkę obudowy (w środku ok. 42 mm, płytka ma 46 mm) i nie dojdzie do słupków. Długość tulejek sprawdzić pomiarem.
4. Ręcznie lutowane: zaciski, PS501, J301, J501 i złącze J201 od spodu frontu.

## Zamówienie w JLCPCB

1. Dodać `ADA01_revH.1_gerber.zip` (4 warstwy) i osobno `FRONT02_revC.3_gerber.zip` (2 warstwy). Dla ADA01 zaznaczyć przelotki zatkane.
2. Montaż od góry, wgrać BOM i CPL.
3. Numer LCSC ma tylko 16 pozycji. Resztę strona dopasuje po typie; wartość i obudowę sprawdzić ręcznie.
4. **ISO808A nie znalazłem w LCSC.** Kupić osobno (RS, Farnell, DigiKey) i przylutować hotairem albo wysłać do JLCPCB. Bez tych dwóch układów moduł nie ma wyjść.
5. **W podglądzie sprawdzić obrót każdego układu, diody i C201.** Kąty są z KiCada, a biblioteka JLCPCB bywa obrócona o 90 lub 180 stopni.
6. Zielone diody: napięcie do 2,2 V, nie 3 V.

## Dla programu

- Klucze, SPI2: bajt grupy B, potem A. **OUT1 (bit 0) to ostatni kanał grupy, OUT8 (bit 7) pierwszy.**
- Odczyt wyjść: I2C 0x20, wejścia: 0x21. Zero = jest napięcie.
- Diody frontu, SPI1, najwyżej 10 MHz, **zawsze 256 bitów bez przerwy (DMA)**: najpierw 224 bity RGB (TLC59711, polecenie 25h), potem 32 bity kanałów: DO 9-16, DO 1-8, DI 9-16, DI 1-8, w bajcie kanał 8 pierwszy; potem impuls PA6. Przerwa dłuższa niż 8 okresów zegara zatrzaskuje RGB za wcześnie.
- 24 V: PB0, dzielnik 150k/10k za diodą D202 (dodać 0,4 V). 5 V: PA1, dzielnik 1:2. 3,3 V: z VREFINT.
- COM_REV_N (PC15): 0 = odwrócony COM; grupę wskazuje DRV_ALARM_A lub B.
- WD_KICK ok. 1 kHz z pętli głównej, przerwa najwyżej 50 ms. Watchdog odcina wyjścia po ok. 60-130 ms.
- Po starcie odczekać 200 ms bez impulsów: PC13 (WD_OK) musi być wtedy 0. Jeśli jest 1, nie załączać wyjść.
- Wyłączyć ściąganie UCPD (`UCPD1_DBDIS`), inaczej adres odczyta się źle.

## Co sprawdzono

- Netlista: kontrola automatyczna i osobny recenzent.
- ERC i DRC w KiCad 9: 0 błędów (29.12.2026, `RAPORTY`).
- Odstęp między strefami: 2,5 mm w warstwie, 2,38 mm w rzucie wszystkich warstw. Wyjątki: pasy zer wyjść przy dolnej krawędzi leżą nad sobą po dwóch stronach laminatu, a EKRAN ma 1,5 mm.
- Styki obu złączy taśmy leżą nad sobą.

## Przegląd rev. G

Osobny recenzent, własny kod, jedno przejście. **Zero błędów krytycznych, dla ADA zero ważnych.**

| Znalezione | Co zrobiono |
|---|---|
| Mało przelotek przy źródłach Q601/Q701 | dodano po 5 |
| Dioda D205 za słaba na udar | BAV21WS, 200 V |
| Transoptory REV COM na granicy wysterowania | R605, R705 = 3,3 kΩ |
| Diody RGB 19-337 (1,6 x 1,6 mm) | **kreska na nadruku = strona katod, porównać z kartą przed zamówieniem** |
| Kondensatory pomiarowe 8-10 mm od nóżek | zostawione, do przyjęcia |

Poprawek po przeglądzie recenzent już nie oglądał. Sprawdziły je kontrole automatyczne i DRC.

## Do sprawdzenia przed zamówieniem

1. Zmierzyć D9MG: ścianki przy zaciskach, szyjkę i występy przy pokrywie, żebra, górne słupki. Wymiary są ze skali rysunku, ±0,5 mm.
2. Wydruk 1:1 włożyć do obudowy, przymierzyć zaciski do osłon.
3. ISO808A: omomierzem sprawdzić, że pole pod układem to VCC.
4. PS501: nóżki 1, 2, 5, 7 porównać z kupioną sztuką.
5. Piny STM32 wczytać do CubeMX.

## Znane ograniczenia

- Ciepło: ok. 7,5 W przy wszystkich kanałach, ok. 25 stopni ponad szafę (szacunek). Otwory w obudowie wskazane.
- Diody kanałów świecą z programu. Gdy program stanie, gasną, a ERR zapala się sprzętowo.
- Klucz uszkodzony na zwarcie trzyma napięcie. Moduł to wykryje, ale odciąć musi aparat w torze COM.
- Nie ma wykrywania przerwy w obciążeniu.
- Wejścia: próg typowo ok. 8 V, w najgorszym razie ok. 13 V.
- EMC, udary i temperatury: tylko na prototypie.

**Zmiana 30.12:** diody RGB na froncie 1,6 x 1,6 mm zamiast 5 x 5 mm (Everlight 19-337). Jasność: rejestr 750 (cały moduł) i 751 (diody stanu i kanałów), 0-100 %. Diody zasilane wprost (24 V, zła polaryzacja) nie mają regulacji.
