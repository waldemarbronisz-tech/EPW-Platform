# EPW CORE01 rev. E i płytka frontowa FRONT01 rev. B.3

Stan na 29.12.2026. **Status: schematy i obie płytki ze ścieżkami gotowe do przymiarki. Zamawiać dopiero po liście „Przed zamówieniem".** Nic nie było zbudowane ani zmierzone. Zastępuje rev. D.

**Zmiany w rev. E:** **RS-485 znosi trwale 24 V DC na A, B i 0 V** (ISO7731F, THVD2410, NUP3105L, terminator 100 Ω 2 W z bezpiecznikiem samoczynnym). Obliczone, do próby na prototypie. Wentylator 5 V na J801, obrys o 0,15 mm węższy, otwory frontu 2,5 mm. Elementy także od spodu.

> **Zanim włączysz rev. E: EPW OS musi mieć nowe sterowanie wentylatorem. Ze starym programem wentylator stanie, gdy będzie gorąco.**

| Cecha | CORE01 | FRONT01 |
|---|---|---|
| Płytka | 71,65 x 86,6 mm, 4 warstwy, montaż dwustronny | 154,8 x 46 mm, 2 warstwy, 62 elementy |
| Miejsce | obok Raspberry Pi 5 w Gainta D9MG | pod przezroczystą pokrywą, na 4 tulejkach 3,5 mm |
| Zasilanie | 20,4-28 V DC, na płytce 5,1 V: 3 A ciągle (do potwierdzenia), 4 A po próbie cieplnej | z CORE01 taśmą 20 żył |
| DRC | 0 błędów, 0 brakujących połączeń | 0 błędów, 0 brakujących połączeń |
| Koszt | ok. 1000 zł z Raspberry Pi 5 4 GB (555 zł), wentylatorem i obudową | ok. 44 zł |

Ceny w większości szacunkowe. DRC zostawia tylko ostrzeżenia o opisach i bibliotekach.

## Co nowego w rev. D

| Funkcja | Jak | Stan |
|---|---|---|
| Odwrócone 24 V | dioda D202 odcina, czerwona REV 24V świeci bez programu | IMPLEMENTED — REQUIRES VALIDATION |
| 4 diody RGB (RGB1-RGB4) | LP5012, dowolnie programowane z EPW OS, gaszone watchdogiem | płytka: REQUIRES VALIDATION; program: PROPOSED |
| Pomiar 5 V i 3,3 V | ADS1015; 24 V nadal INA237 | jak wyżej |
| Wejście „praca z akumulatora” | X901, styk bezpotencjałowy zasilacza | jak wyżej |
| Punkty OK, RST, TXA, RXA | TP901-TP904 | jak wyżej |
| Front na całą szerokość, taśma FFC 20 żył | mechanika jak w ADA | przymiarka |

## Diody na froncie

| Dioda | Kiedy świeci | Kto steruje |
|---|---|---|
| 24V, 5V | jest napięcie | sprzęt |
| RUN | EPW OS żyje (watchdog) | sprzęt |
| TX A, RX A, TX B, RX B | ruch na magistrali | sprzęt |
| BUS A, BUS B | wszystkie moduły magistrali odpowiadają | EPW OS |
| NET | jest sieć | EPW OS |
| STUDIO | połączone EPW Studio | EPW OS |
| TEMP | temperatura lub skraplanie poza zakresem | EPW OS |
| ALARM | awaria z EPW OS albo system nie działa | EPW OS i sprzęt |

„Healthy Connection" to BUS A, BUS B, NET i STUDIO. Gdy system stanie, te diody gasną sprzętowo, a zapala się ALARM, także bez 3,3 V z Raspberry Pi. ALARM świeci też podczas startu.

Przycisk: krótko = test diod sterowanych z systemu, 3 s = bezpieczne wyłączenie. Jedno i drugie robi EPW OS.

## Podłączenie

| Złącze | Styki |
|---|---|
| X201 | 1 = +24 V, 2 = 0 V, 3 i 4 = FE |
| X501, X601 | 1 = A, 2 = B, 3 = 0 V magistrali, 4 = FE (ekran) |
| X701 | 1 = wspólny, 2 = zwarty gdy CORE działa, 3 = zwarty przy awarii; do 1 A / 30 V DC |
| J303 | 1 = +5 V, 2 = 0 V; przewód do USB-C Raspberry Pi |
| J301 | taśma 40 żył do Raspberry Pi, styk 1 do styku 1 |
| J801 | wentylator 5 V, 3 styki JST XH 2,5 mm: 1 = masa, 2 = +5 V, 3 = obroty. Kolejność żył we wtyczce sprawdzić |
| X901 | styk bezpotencjałowy: zwarty = praca z akumulatora. Bez obcego napięcia |
| J802 | taśma FFC 20 żył, 1 mm, typ A, ok. 15 cm, do J201 od spodu frontu |

**Uwaga na J303:** zamiana żył niszczy Raspberry Pi. Zabezpieczenia nie ma.

## Wymagania dla EPW OS

| Funkcja | GPIO (styk J301) | Uwagi |
|---|---|---|
| I2C | 2, 3 (3, 5) | SHT41 0x44, INA237 0x40, ADS1015 0x48 |
| I2C3 (RGB) | 14, 15 (8, 10) | LP5012 0x14; `dtoverlay=i2c3-pi5,pins_14_15`, bez uart0 na tych pinach |
| Akumulator | 4 (7) | 0 = praca z akumulatora |
| NET, ALARM | 22 (15), 23 (16) | 1 = świeci |
| STUDIO, TEMP | 5 (29), 6 (31) | 1 = świeci |
| BUS A, BUS B | 13 (33), 19 (35) | 1 = świeci |
| Załączanie wentylatora | 12 (32) | **1 = kręci, 0 = stoi**; bez PWM, przełączać rzadko |
| Obroty wentylatora | 16 (36) | 2 impulsy na obrót; brak impulsów = alarm |
| Przycisk | 26 (37) | 0 = wciśnięty |

INA237: ustawić zakres 40,96 mV i uśrednianie co najmniej 64 próbek. SHT41: poprawka temperatury z pomiaru, bo płytka się grzeje.

## Przed zamówieniem

1. Wydruki 1:1 przymierzyć w kupionej D9MG: słupki, zaciski, J303, J801, J802 z wtykami, front pod pokrywą, trzpień przycisku, miejsce na wentylator 30 x 30 x 10.
2. Obie taśmy ułożyć na sucho.
3. Kupić F0505S-1WR3, G6K-2F-Y i SHT41, porównać nóżki z kartami.
4. Wybrać wtyk USB-C na 5 A (obsadzone 4 x VBUS i 4 x GND).
5. Tuleje i podkładki pod śruby z tworzywa, średnica do 6 mm.
6. Montaż CORE01 jest z obu stron. ERC i DRC w KiCad 9: 0 błędów (29.12.2026, `RAPORTY`).

## Pierwsze uruchomienie

1. 24 V **bez** Raspberry Pi. Zmierzyć 5,1 V i biegunowość na końcu przewodu USB-C. Mają świecić 24V, 5V i ALARM, wentylator kręci na maksa.
2. W EEPROM Raspberry Pi: `PSU_MAX_CURRENT=3000`. Urządzenia USB mają wtedy łącznie 0,6 A.
3. Temperatura D203 i U201 przy 3 A w zamkniętej obudowie. Potem próba przy 4 A i dopiero po dobrym wyniku najwyżej `PSU_MAX_CURRENT=4000`. **Nigdy 5000:** z resztą płytki byłoby ok. 5,55 A przy przetwornicy 5 A.
4. SHT41 nie myć i nie lakierować.

Zielone diody tylko zwykłe (napięcie do 2,2 V), nie InGaN: tamte świeciłyby słabo.

## Niezależny przegląd rev. D

Osobny recenzent, własny kod, jedno przejście. **Zero błędów krytycznych, cztery ważne.**

| Znalezione | Co zrobiono |
|---|---|
| **Ważne:** zwarcie sąsiednich żył taśmy mogło utrzymać przekaźnik STAN CORE przy zawieszonym programie | R810 = 100 kΩ, R202 frontu = 1 MΩ; zostaje ok. 0,3 V |
| **Ważne:** tylko 3,5 mm na łuk taśmy przy ściance | złącza przesunięte; po nowym pomiarze modelu ok. 6,5 mm, przymierzyć taśmę 10 cm |
| **Ważne:** front 155,6 mm, za ciasny | 154,8 mm |
| **Ważne:** dioda 24V dostawała wstecz 24 V przy odwróconym zasilaniu | zasilana za D202 |
| Spadek na zasilaniu frontu 3,3 V | bezpiecznik polimerowy F803 zamiast 47 Ω |
| Linie diod szły z GPIO wprost na taśmę | R816-R821, 330 Ω |
| Obce 24 V na X901-2 niszczyło transoptor | R905 i R908 po 2,7 kΩ |
| D204 za słaba na udar | BAV21WS, 200 V |
| Diody RGB 19-337 (1,6 x 1,6 mm) | **kreska na nadruku = strona katod, porównać z kartą przed zamówieniem** |

Po poprawkach obie płytki trasowano od nowa. Recenzent tej wersji nie oglądał: sprawdziły ją kontrole automatyczne i DRC.

## Znane ograniczenia

- H3 i H4 nie mają słupków w obudowie: potrzebne dwie podpory, wysokość po pomiarze (ok. 2,4 mm).
- Ścianki obudowy między polami zacisków trzeba wyfrezować przy x = 51,7 mm (Raspberry Pi, dół i góra) i x = 104,5 mm (J303).
- Kierunek nadawania (RTS) na użytym obrazie Linuksa sprawdzić oscyloskopem: niektóre jądra odwracają go i magistrala by stanęła.
- Styki X701 tylko do 30 V DC, nigdy 230 V.
- INA237 bez filtra wejściowego: odczyt prądu może szumieć, stąd uśrednianie.
- Pas FE biegnie dookoła płytki i przy C205 leży nad masą. Poprawić przed badaniami EMC.
- Ścieżki sygnałowe ułożył autorouter. Tory prądowe, kwarc, pomiar prądu, RS-485 przy zaciskach, FE i styk stanu są zadane ręcznie.
- Ponad 80 oznaczeń na CORE01 nie zmieściło się na płytce, są na rysunku montażowym.
- Odstęp cewka-styk K701 wynosi 2,40 mm (zasada 2,5 mm): dopuszczone, tylko obwody SELV.
- Obudowa wymaga otworów na powietrze.

**Zmiana 30.12:** diody RGB na froncie 1,6 x 1,6 mm zamiast 5 x 5 mm (Everlight 19-337). Jasność ustawia bezpośrednio EPW OS (sterownik RGB i PWM na wyjściach Raspberry Pi). Diody zasilane wprost (24 V, zła polaryzacja) nie mają regulacji.
