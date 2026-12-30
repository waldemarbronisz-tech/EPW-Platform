# EPW ADA Secure: SEC01 rev. B i FRONT04 rev. A.3

Stan na 29.12.2026. **Status: projekt płytek gotowy, ale NIE ZAMAWIAĆ przed pomiarem obudowy D9MG i przymiarką wydruku 1:1.** Nic nie zostało zbudowane ani zmierzone. To nie jest certyfikowana centrala alarmowa.

**Zmiany w rev. B:** **RS-485 znosi trwale 24 V DC na A, B i 0 V** (ISO7731F, THVD2410, NUP3105L, terminator 100 Ω 2 W z bezpiecznikiem samoczynnym). Obliczone, do próby na prototypie. To samo na magistrali alarmowej: terminator R1204 100 Ω 2 W z bezpiecznikiem F1202. Napis przy stykach przekaźników.

Moduł: 24 linie alarmowe, zasilanie czujek z pomiarem, syrena zewnętrzna, sygnalizator wewnętrzny, dwa przekaźniki, magistrala alarmowa dla manipulatora, ekspanderów i modułu GSM, izolowany RS-485 do CORE. Alarmem rządzi ten moduł, także bez CORE. Obudowa Gainta D9MG (9 TE).

| Płytka | Wymiar | Koszt (szacunek) |
|---|---|---|
| SEC01 rev. B, 4 warstwy, miedź wewnętrzna 35 µm | 155,9 x 86,6 mm | ok. 392 zł z obudową, taśmą i płytką |
| FRONT04 rev. A.3, 2 warstwy | 154,8 x 46 mm | ok. 105 zł |

Razem ok. **500 zł** bez montażu i wysyłki. Większość cen to szacunek.

## Stan funkcji

| Funkcja | Stan |
|---|---|
| 24 linie NC / NO / EOL / 2EOL, 4 wyjścia czujek, 3 wyjścia sygnalizatorów z nadzorem, 2 przekaźniki, magistrala alarmowa | IMPLEMENTED — REQUIRES VALIDATION |
| Odcięcie i dioda ZŁA POLARYZACJA, pomiar 24 / 12 / 5 / 3,3 V, punkty pomiarowe | IMPLEMENTED — REQUIRES VALIDATION |
| 24 diody RGB linii, 4 diody RGB ogólne, gaszenie przez watchdog | IMPLEMENTED — REQUIRES VALIDATION |
| Program modułu, rejestry Modbus, protokół magistrali alarmowej | PROPOSED — NOT IMPLEMENTED |

## Zaciski (patrząc od przodu, od lewej)

| Rząd | Lewe pole | Środkowe pole | Prawe pole |
|---|---|---|---|
| Góra | 0V, linie 1-8 | 0V, linie 9-16 | A, B, 0V, A, B, 0V, EKRAN, wolny, wolny (RS-485 do CORE) |
| Dół | 0V, linie 17-24 | czujki +1, +2, +3, +4, 0V, dźwięk, światło, wewnętrzny, 0V | **+24V, 0V**, +12V, A, B (magistrala alarmowa), przekaźnik 1 (2 styki), przekaźnik 2 (2 styki) |

**Rezystory w czujce, na końcu kabla.** 2EOL: 1,1 kΩ równolegle do styku alarmu, drugi 1,1 kΩ w szereg z całością i ze stykiem sabotażu. EOL: 2,2 kΩ w szereg ze stykiem NC. Wszystkie 1 %. NC i NO bez rezystorów.

| Napięcie linii (do V_LIN) | 2EOL | EOL (NC) | NC | NO |
|---|---|---|---|---|
| 0-17 % | zwarcie, sabotaż | zwarcie, sabotaż | spokój | naruszenie |
| 17-42 % | spokój | błąd rezystora | błąd | błąd |
| 42-75 % | naruszenie | spokój | błąd | błąd |
| 75-100 % | sabotaż, przerwa | naruszenie | naruszenie | spokój |

**Syrena:** na końcu kabla opornik 2,2 kΩ 0,5 W równolegle do syreny. Wtedy moduł odróżnia przerwę, zwarcie i stan dobry.

## Napięcie 12 / 24 V

Zworki: J601 = czujki, J602 = syreny i sygnalizator. Góra „12” (fabrycznie), dół „24”. **24 V na czujce 12 V ją niszczy.** Przestawiać bez zasilania i przed złożeniem: pod frontem nie ma do nich dostępu. Magistrala alarmowa ma zawsze 12 V.

| Granica | Wartość |
|---|---|
| Zasilanie | **20-28 V DC** z UPS, przed modułem bezpiecznik zwłoczny **2 A** |
| Czujki | do 0,5 A na wyjście (ograniczenie 0,6 A) |
| Syreny, sygnalizator | do 1 A na wyjście (ograniczenie 1,3 A) |
| Razem z 12 V | **do 2,5 A** |
| +12 V magistrali alarmowej | ok. 11,6 V, do 0,2 A; moduł GSM i ekspandery zasilać z 24 V |
| Styki przekaźników | 1 A, 30 V DC, tylko SELV. **Nigdy 230 V**: przy stykach jest tylko 0,2 mm do cewki |

## Montaż

1. **Przed złożeniem:** zworki J601 i J602, adres S301 (1-7 binarnie, 8 = ustawienia fabryczne), terminatory J501 (CORE) i J1201 (magistrala alarmowa), tylko na końcach magistral.
2. Taśma FFC **20 żył**, raster 1 mm, **typ A**, ok. 15 cm. Front na 4 tulejkach 3,5 mm.
3. Ręcznie lutowane: zaciski, PS501, J301, J501, J601, J602, J1201 i złącze J201 od spodu frontu.
4. SWD J301: 1 = 3,3 V, 2 = SWDIO, 3 = SWCLK, 4 = NRST, 5 = masa.

## Zamówienie w JLCPCB

1. `SEC01_revB.1_gerber.zip` (4 warstwy) i `FRONT04_revA.3_gerber.zip` (2 warstwy).
2. Montaż od góry; od spodu jest tylko R1204 (można przylutować ręcznie). Wgrać BOM i CPL. Numery LCSC ma część pozycji, resztę dobrać po typie i obudowie.
3. **W podglądzie sprawdzić obrót każdego układu, tranzystora, diody, C201 i C601.** Pola SMF30A i SS110 (SOD-123FL) porównać z kartą kupionego typu.
4. Zielone diody 0603: napięcie do 2,2 V, nie 3 V.

## Dla programu

- **Linie:** adres MUX_A, B, C = PB12, PB13, PB15 wspólny dla czterech 74HC4851; odczyt PA0 (linie 1-8), PA1 (9-16), PA4 (17-24), PA6 (pomiary). Po zmianie adresu 5 µs, próbkowanie min. 6 µs.
- Kolejność wejść Y: linie 1-8 i 9-16 = 6, 4, 2, 1, 0, 3, 5, 7; linie 17-24 = 7, 5, 3, 0, 1, 2, 4, 6.
- Stan linii = kod linii / kod M_LIN (ten sam dzielnik 100k / 33k). Pierwszy odczyt po starcie odrzucić, filtr linii ma 2,5 ms.
- PA6: Y0 24 V (150k/10k, za diodą: dodać ok. 0,4 V), Y1 V_LIN, Y2 napięcie czujek, Y3 napięcie syren (oba 100k/10k), Y4 dźwięk, Y5 światło, Y6 wewnętrzny (100k/10k), Y7 5 V (1:2).
- **Ekspander TCA9555 (0x20, PA15, PB7):** P00-P06 adres, P07 CFG (0 = ON), P10-P13 wyjścia czujek 1-4 (1 = włączone), P14 SEL, P15 SEH, P16 i P17 przekaźniki. Rejestry wyjść startują z jedynkami: **najpierw wpisać zera do P16 i P17, dopiero potem ustawić je jako wyjścia**, inaczej przekaźniki zadziałają same. Zapisywać i sprawdzać cyklicznie. Reset procesora nie resetuje ekspandera: zablokowaną magistralę I2C odblokować 9 taktami.
- **Prąd wyjść:** PB0 (czujki), PB1 (syreny). SEH, SEL: 00 = klucz 1, 01 = 2, 10 = 3, 11 = 4. Czujki: klucz 4 = wyjście 1, 3 = 2, 2 = 3, 1 = 4. Syreny: klucz 4 = dźwięk, 3 = światło, 2 = wewnętrzny. U na nóżce: czujki I x 1,59 Ω, syreny I x 1,31 Ω; ponad 2,2 V = awaria wyjścia.
- Awarie: PB9 (czujki), PC14 (syreny), aktywne zero. **PC14 czytać tylko przy włączonym wyjściu**; wyłączoną syrenę nadzorować napięciem z PA6 (ok. 18 % = dobrze, ponad 75 % = przerwa, ok. 0 = zwarcie).
- **Syreny:** PB3 dźwięk, PB5 światło, PB4 wewnętrzny. Działają tylko przy pracującym WD_KICK (PB2, ok. 1 kHz z pętli głównej). Po zatrzymaniu programu cichną po ok. 0,13 s, przekaźniki puszczają. Zasilanie czujek zostaje.
- Magistrala alarmowa: USART3 PB10, PB11, PB14 = nadawanie. CORE: USART1 PA9, PA10, PA12.
- Diody: SPI1 (PA5, PA7), 1568 bitów bez przerwy (DMA, najwyżej 10 MHz), najpierw porcja dla U207 (RGB1-RGB4), potem U206 ... U201 (linie 1-4).
- Po starcie 200 ms bez impulsów WD_KICK: PC13 musi być 0. Włączyć IWDG. Ustawić `UCPD1_DBDIS`, zanim PB4 zacznie sterować. Nie włączać VREFBUF.
- Suma prądów z 12 V ponad 2,5 A: program odłącza najpierw sygnalizator wewnętrzny i światło, nigdy czujki.
- **Stan uzbrojenia i trwający alarm zapisywać w pamięci Flash.** Po restarcie wrócić do nich. Restart ani utrata CORE nigdy nie rozbraja.
- Po włączeniu zasilania czujek odczekać ich rozruch (np. 60 s), zanim naruszenie zacznie się liczyć.

## Czego układ nie wytrzyma

- 24 V na A lub B obu magistral nic nie niszczy, 230 V niszczy.
- **24 V podane z zewnątrz na wyjście czujek lub syren**, gdy zworka stoi na 12 V: napięcie cofa się na wszystkie czujki 12 V. Tych zacisków nie łączyć z obcym zasilaniem.
- F601 (3 A) jest wlutowany. Chroni go bezpiecznik 2 A w szafie; 4 A z poprzedniej wersji nie chronił.

## Kontrole i przegląd

- Netlista: własne kontrole pin po pinie zaliczone, celowo wprowadzone błędy wykryte.
- ERC i DRC w KiCad 9: 0 błędów (29.12.2026, `RAPORTY`).
- Niezależny recenzent: 0 krytycznych, 5 ważnych. Trzy poprawione w sprzęcie: dioda D1206 blokuje cofanie 24 V z zacisku +12 V, R1120 na wolnym wyjściu U1102, znacznik diod RGB. Dwa opisane wyżej i w części dla programu. Rev. B przeszła dwie kolejne recenzje, patrz `STAN_KONTROLI.md`.
- **Diody RGB (28 szt.):** 19-337, 1,6 x 1,6 mm; kreska na nadruku = strona katod. Dioda obrócona o 180 stopni nie świeci. Sprawdzić z kartą i w podglądzie JLCPCB, najpierw na jednej sztuce.
- Niesprawdzone: grzanie D602, D603, U601 przy 2,5 A, stabilność przetwornicy 12 V, pola SMF30A i SOD-123FL kupionych części, wysokość C601 pod frontem, odporność EMC.

**Zmiana 30.12:** diody RGB na froncie 1,6 x 1,6 mm zamiast 5 x 5 mm (Everlight 19-337). Jasność: rejestr 750 (cały moduł) i 751 (diody stanu i kanałów), 0-100 %. Diody zasilane wprost (24 V, zła polaryzacja) nie mają regulacji.
