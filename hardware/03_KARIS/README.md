# EPW KARIS-8: KARIS01 rev. B i FRONT03 rev. A.3

Stan na 29.12.2026. Nazwa: **KARIS-8 od Karoliny**. **Status: projekt płytek gotowy, ale NIE ZAMAWIAĆ przed pomiarem obudowy D6MG i przymiarką wydruku 1:1.** Nic nie zostało zbudowane ani zmierzone.

**Zmiany w rev. B:** **RS-485 znosi trwale 24 V DC na A, B i 0 V** (ISO7731F, THVD2410, NUP3105L, terminator 100 Ω 2 W z bezpiecznikiem samoczynnym). Obliczone, do próby na prototypie. Dzielniki wejść 20 kΩ / 8,06 kΩ i 470 nF zamiast 100 kΩ / 40,2 kΩ i 100 nF: przetwornik prawie nie zmienia już wyniku. Kilka elementów od spodu.

Moduł: 8 wejść analogowych, każde programowo 0-10 V albo 4-20 mA (bez zworek), zasilanie czujników 24 V, izolowany RS-485 (Modbus RTU). Obudowa Gainta D6MG (6 TE) z przezroczystą pokrywą.

| Płytka | Wymiar | Części | Koszt (szacunek) |
|---|---|---|---|
| KARIS01 rev. B, 4 warstwy | 102,5 x 86,6 mm | 210 | ok. 295 zł z obudową, taśmą i płytką |
| FRONT03 rev. A.3, 2 warstwy | 101,4 x 46 mm | 46 | ok. 54 zł |

Razem ok. **350 zł** bez montażu i wysyłki. Większość cen to szacunek.

## Stan funkcji

| Funkcja | Stan |
|---|---|
| 8 wejść, wybór trybu, ochrona przed 24 V na wejściu | IMPLEMENTED — REQUIRES VALIDATION |
| Odcięcie i dioda ZŁA POLARYZACJA | IMPLEMENTED — REQUIRES VALIDATION |
| 8 diod RGB kanałów, 4 diody RGB ogólne, gaszenie przez watchdog | IMPLEMENTED — REQUIRES VALIDATION |
| Pomiar 24 V, 24 V czujników, 5 V, 3,3 V i punkty pomiarowe | IMPLEMENTED — REQUIRES VALIDATION |
| Program modułu, rejestry Modbus | PROPOSED — NOT IMPLEMENTED |

## Zaciski (patrząc od przodu, od lewej)

| Rząd | Lewe pole | Prawe pole |
|---|---|---|
| Góra | +24V, AI1, 0V, +24V, AI2, 0V, +24V, AI3, 0V | to samo dla AI4, AI5, AI6 |
| Dół | +24V, AI7, 0V, +24V, AI8, 0V, wolny, **zasilanie +24V, 0V** | A, B, 0V, A, B, 0V, EKRAN, wolny, wolny |

| Czujnik | Podłączenie |
|---|---|
| 4-20 mA dwuprzewodowy | +24V i AI |
| trzyprzewodowy (0-10 V albo 4-20 mA) | +24V, AI, 0V |
| z własnym zasilaniem | AI i 0V |

- Na czujnik najwyżej 0,08 A, razem 0,65 A. **W szafie bezpiecznik zwłoczny 1 A przed modułem.**
- Wejścia nie są izolowane od siebie ani od zasilania. Izolowany jest tylko RS-485.
- Ekrany kabli czujników łączyć z PE szafy przy wejściu kabla.
- Moduł nie ma wyjść analogowych. Bez 230 V na zaciskach.

## Parametry (obliczone)

| Parametr | Wartość |
|---|---|
| Rezystancja wejścia | 0-10 V: 28 kΩ; 4-20 mA: 215 Ω (4,3 V przy 20 mA) |
| Zakres pomiaru | do ok. 11,5 V i ok. 33 mA |
| Krok | ok. 0,44 mV albo 1 µA (samego przetwornika) |
| Dokładność bez kalibracji | ok. 1 % |
| Po kalibracji | ok. 0,1 % |
| Szybkość | ok. 30 pomiarów na sekundę na kanał |
| 24 V na wejściu 4-20 mA | układ ogranicza prąd do ok. 42 mA, program rozłącza |

**Kalibracja każdego kanału w obu trybach jest obowiązkowa.** Bocznik jest połączony równolegle z dzielnikiem 28 kΩ, stąd opór 213,5 Ω w trybie prądowym.

W trybie 0-10 V nie da się odróżnić przerwanego przewodu od 0 V. Tam, gdzie to ważne, brać czujnik 4-20 mA.

## Montaż

1. **Przed złożeniem** ustawić adres (S301, pozycje 1-7 binarnie, 8 = ustawienia fabryczne) i terminator J501 (tylko na końcach magistrali). Pod frontem nie ma do nich dostępu, tak samo do SWD (J301: 1 = 3,3 V, 2 = SWDIO, 3 = SWCLK, 4 = NRST, 5 = masa).
2. Taśma FFC **20 żył**, raster 1 mm, **typ A**, ok. 15 cm.
3. Front na 4 tulejkach 3,5 mm; długość sprawdzić pomiarem.
4. Ręcznie lutowane: zaciski, PS501, J301, J501 i złącze J201 od spodu frontu.

## Zamówienie w JLCPCB

1. `KARIS01_revB.1_gerber.zip` (4 warstwy, przelotki zatkane) i `FRONT03_revA.3_gerber.zip` (2 warstwy).
2. **Montaż z obu stron** (od spodu kilka elementów), wgrać BOM i CPL. Numer LCSC ma 15 pozycji, resztę dobrać po typie i obudowie.
3. Rezystory 100 Ω, 15 Ω, 20 kΩ i 8,06 kΩ w kanałach muszą mieć **0,1 %**.
4. **W podglądzie sprawdzić obrót każdego układu, tranzystora, diody i C201.**
5. Zielone diody: napięcie do 2,2 V, nie 3 V.

## Dla programu

- ADC: U901 (0x48) AI1-AI4, U902 (0x49) AI5-AI8; I2C1 na PA15 i PB7. Gotowość: PB1, PB2. Zakres ±4,096 V dla 0-10 V, ±2,048 V dla 4-20 mA.
- U = u / 0,2872; I = u / (0,2872 x 213,5 Ω); potem kalibracja.
- Tryb: 74HCT595 na SPI2 (PB13, PB15, zatrzask PB12). Bit 0 = AI1, bit 7 = AI8; 1 = 4-20 mA. Najpierw wpisać tryby, potem PB11 = 0.
- **Boczniki działają tylko przy pracującym WD_KICK (PB10, ok. 1 kHz z pętli głównej).** Po zatrzymaniu programu odłączają się po ok. 0,13 s.
- Po starcie 200 ms bez impulsów: PC13 musi być 0. Dodatkowo włączyć IWDG, bo watchdog sprzętowy nie zwalnia nadajnika RS-485.
- Powyżej 24 mA przez 100 ms: odłączyć bocznik, zgłosić błąd, ponowić po 5 s. Po zmianie trybu odrzucić pierwsze 20 ms.
- Diody: SPI1 (PA5, PA7), 672 bity bez przerwy (DMA), najpierw porcja dla U203 (RGB1-RGB4), potem U202 (AI5-AI8), na końcu U201 (AI1-AI4). Kolejność w porcji według karty TLC59711.
- Napięcia: 24 V PB0 i 24 V czujników PA4 (150k/10k, za diodą: dodać ok. 0,4 V), 5 V PA1 (1:2), 3,3 V z VREFINT.
- Ustawić `UCPD1_DBDIS` przed odczytem adresu.

### Rejestry Modbus (PROPOSED)

Zakres 700-729 jak w `EPW-standard-sprzetowy.md`.

| Adres | Funkcja | Znaczenie |
|---|---|---|
| 704 | FC4 | 24 V czujników w mV |
| 800-807 | FC4 | AI1-AI8: mV albo µA |
| 810-817 | FC4 | stan: 0 w porządku, 1 przerwa (poniżej 3,6 mA), 2 powyżej zakresu, 3 przeciążenie, 4 brak kalibracji, 5 błąd przetwornika |
| 820-827 | FC3/6/16 | tryb: 0 = wyłączony, 1 = 0-10 V, 2 = 4-20 mA |
| 830-837 | FC3/6/16 | filtr w ms |

Tagi: `DEV.<karta>.AI1`-`AI8`, `AI1_STATUS`-`AI8_STATUS`, `V24S`. Przeliczenie na bary, stopnie itd. w EPW OS.

Propozycja kolorów: zielony = w normie, niebieski = blisko granicy, żółty = poza zakresem, czerwony = przerwa albo błąd, zgaszona = kanał wyłączony.

## Co sprawdzono

- Netlista pin po pinie. Kontrola wykrywa celowo wprowadzone usterki (zamienione wejścia, odwrócone zaciski).
- ERC i DRC w KiCad 9: 0 błędów (29.12.2026, `RAPORTY`).
- Izolacja RS-485: 2,5 mm na wszystkich warstwach (EKRAN 1,5 mm).
- Styki obu złączy taśmy leżą nad sobą, każdy na właściwym sygnale.

## Przegląd

Osobny recenzent, jedno przejście. **Zero błędów krytycznych, trzy ważne.**

| Znalezione | Co zrobiono |
|---|---|
| Dokładność opisana zbyt optymistycznie | poprawiony opis, kalibracja obowiązkowa |
| Zanik 3,3 V mógł załączyć boczniki | dodany Q901: zezwolenie tylko przy żywym programie |
| Grzanie tranzystora, gdy program stoi, a na wejściu jest 24 V | to samo rozwiązanie: watchdog odłącza bocznik |
| Dioda D206 (1 A) słabsza niż bezpiecznik 2 A | bezpiecznik w szafie zmieniony na 1 A |
| Dioda i kondensator przetwornicy za daleko | przesunięte pod sam układ |
| Zegar diod RGB poza łańcuchem | poprowadzony przez układy, jak w karcie TI |
| 24 V podane na stałe na A/B RS-485 uszkodzi ochronnik | naprawione w rev. B |

Poprawionej wersji recenzent już nie oglądał. Sprawdziły ją kontrole automatyczne i DRC.

## Do sprawdzenia przed zamówieniem

1. Zmierzyć D6MG: otwory, ściankę między zaciskami, żebra i kołki pokrywy. Położenia pod pokrywą są ze skali rysunku, ±0,5 mm.
2. Wydruk 1:1 włożyć do obudowy, przymierzyć zaciski.
3. Diody RGB 19-337 (1,6 x 1,6 mm): kreska na nadruku = strona katod, porównać z kartą.
4. PS501: nóżki 1, 2, 5, 7 porównać z kupioną sztuką.
5. Piny STM32 wczytać do CubeMX.

## Do zmierzenia na prototypie

Dokładność przy zmianie temperatury, ograniczenie prądu przy 24 i 30 V, grzanie tranzystora, wpływ przeciążonego kanału na sąsiednie, udary, EMC.

**Zmiana 30.12:** diody RGB na froncie 1,6 x 1,6 mm zamiast 5 x 5 mm (Everlight 19-337). Jasność: rejestr 750 (cały moduł) i 751 (diody stanu i kanałów), 0-100 %. Diody zasilane wprost (24 V, zła polaryzacja) nie mają regulacji.
