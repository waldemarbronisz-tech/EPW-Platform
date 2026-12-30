# ADA-16, KARIS-8 i ADA Secure — mapa rejestrów modułów (kontrakt, PROPOZYCJA)

**Kontrakt dla firmware, którego jeszcze nie ma.** Płytek ADA01 rev. G
(ADA-16), KARIS01 rev. A (KARIS-8) i SEC01 rev. A (ADA Secure) też jeszcze
nie ma. Wszystko poniżej jest sprawdzone
wyłącznie na symulatorze (`runtime/tools/modbus_sim.py`), niczego nie
sprawdzono na sprzęcie. Wersja wykonywalna mapy: `shared/module_catalog.py`
— jedno źródło prawdy dla Studia, EPW OS i symulatora. Ten dokument i tamten
plik muszą się zgadzać; przy rozjeździe decyduje kod, a dokument trzeba
poprawić.

Adresy są adresami rejestrów Modbus (od 0, jak w ramce PDU). Istniejące mapy
kart ELA01/ADA01/EPM (**0–131, 200–202, 500–504, 600**:
`ADA01_REGISTER_MAP.md`, `CARD_DIAGNOSTIC_REGISTER_MAP.md`,
`EPM_REGISTER_MAP.md`) pozostają bez zmian; nowe bloki leżą od 300 wzwyż.
Moduł, który nie zna bloku, odpowiada wyjątkiem Modbus 2 (illegal address) —
sterownik oznacza blok jako nieobsługiwany na 30 s i wraca do obecnego
sposobu odczytu (osobne zapytania DI/DO/AI).

## Nazwy modeli

| model w projekcie | moduł | kanały | typ (rej. 902) |
|---|---|---:|---:|
| `ADA-16` | ADA01 rev. G, 16 DI + 16 DO | `{"DI": 16, "DO": 16}` | 1 |
| `KARIS-8` | KARIS01 rev. A, 8 wejść analogowych | `{"AI": 8}` | 2 |
| `ADA-SEC` | SEC01 rev. A, 24 linie dozorowe | `{"DI": 24}` | 3 |

`ADA` (bez przyrostka) to **stara karta 16 DO + 8 AO** z istniejących
projektów — to inny moduł i nie jest w katalogu; nazwa `ADA-SEC` jest osobna
właśnie po to, żeby stare projekty dalej znaczyły to, co znaczyły. EPM ma
schematy, ale nie ma płytki drukowanej, więc nie ma potwierdzonego
rozmieszczenia rejestrów i **nie wchodzi do katalogu** — `module_spec("EPM")`
zwraca `None` i ma zwracać. Szczegóły na końcu tego dokumentu.

## IDENT, FC4, 900–911

| adres | zawartość |
|---:|---|
| 900 | znacznik `0x4550` („EP") |
| 901 | wersja mapy = 1 |
| 902 | typ modułu: 1 = ADA-16, 2 = KARIS-8, 3 = ADA-SEC |
| 903 | rewizja płytki: 1 = A … 7 = G (KARIS: do potwierdzenia) |
| 904 | firmware `główna << 8 \| poboczna` |
| 905–908 | liczba DI, DO, AI, AO |
| 909–911 | numer seryjny, 48 bitów, starsze słowo pierwsze |

Sterownik czyta IDENT przy połączeniu i przy wykrywaniu modułów. Typ inny niż
w projekcie = alarm (zły moduł pod tym adresem), moduł nie jest konfigurowany.

## OBRAZ, FC4, 1000–1007 (ADA-16) / 1000–1023 (KARIS-8)

Jeden odczyt na obieg. Wszystko, czego sterownik potrzebuje co cykl.

| adres | zawartość |
|---:|---|
| 1000 | słowo stanu (bity niżej) |
| 1001 | CRC-16 przyjętych nastaw (algorytm niżej) |
| 1002 | czas pracy w sekundach od włączenia (przewija się przy 65535) |
| 1003 | DI 1–16, bit 0 = DI 1 |
| 1004 | DO zmierzone (stan stopni wyjściowych) |
| 1005 | DO zadane |
| 1006 | usterki DO, bit n = wyjście n+1 (zwarcie, przerwa, przegrzanie) |
| 1007 | rezerwa |
| 1008–1015 | AI1–AI8: **mV** w trybie 0–10 V, **µA** w trybie 4–20 mA (KARIS) |
| 1016–1023 | stan AI1–AI8 (tabela niżej) |

### Bity słowa stanu (1000)

| bit | znaczenie |
|---:|---|
| 0 | gotowy |
| 1 | nastawy przyjęte (po ZATWIERDZENIU i poprawnym sprawdzeniu) |
| 2 | watchdog w porządku |
| 3 | moduł jest w stanie po utracie łączności (trzyma stany z 320–335) |
| 4 | odwrócony COM grupy wyjść A |
| 5 | odwrócony COM grupy wyjść B |
| 6 | zasilanie poza normą |
| 7 | usterka we/wy |

### Stan wejścia analogowego (1016–1023, 810–817)

| wartość | znaczenie | wartość w tagu |
|---:|---|---|
| 0 | w porządku | dobra |
| 1 | przerwa pętli (poniżej 3,6 mA; tylko tryb 4–20 mA) | **zła jakość, nigdy zero** |
| 2 | powyżej zakresu | zła jakość |
| 3 | przeciążenie | zła jakość |
| 4 | brak kalibracji | wartość z ostrzeżeniem |
| 5 | błąd przetwornika | zła jakość |

W trybie 0–10 V przerwanego przewodu nie da się odróżnić od 0 V — moduł nie
zgłasza stanu 1 w tym trybie.

## NAPIĘCIA, FC4, 700–704

| adres | zawartość |
|---:|---|
| 700 | 24 V w mV |
| 701 | 5 V w mV |
| 702 | 3,3 V w mV |
| 703 | bity usterek: 0 = 24 V, 1 = 5 V, 2 = 3,3 V, 3 = COM A, 4 = COM B |
| 704 | 24 V czujników w mV (KARIS-8) |

Czytane rzadziej niż OBRAZ (co kilka sekund). Tagi modułu: 24 V, 5 V, 3,3 V,
odwrócony COM A i B, stan nastaw, stan każdego AI (etap 2).

## RGB 1–4, FC3/FC16, 710 + 5·(n−1)

| przesunięcie | zawartość |
|---:|---|
| +0 | tryb: 0 zgaszona, 1 ciągle, 2 miganie, 3 puls, 4 wzór, 5 heartbeat |
| +1 | `R << 8 \| G` |
| +2 | `B << 8 \| jasność` |
| +3 | okres w ms |
| +4 | stan (tylko odczyt, FC4) |

W projekcie: `Card.rgb[n-1]` to reguła diody — efekt stały (`tag` pusty,
obowiązuje `on_true`) albo zależny od tagu BOOL (`on_true` gdy TRUE,
`on_false` w przeciwnym razie; nieodczytany tag liczy się jako FALSE).
Sterownik wysyła rejestry diody tylko przy zmianie efektu.

## NASTAWY ADA-16, FC3/FC16, 300–335

| adres | zawartość | skąd w projekcie |
|---:|---|---|
| 300 | wersja układu nastaw = 1 | stała |
| 301 | czas utraty łączności × 100 ms, 0 = wyłączony | `Card.link_loss_ms` (zaokrąglone do 100 ms) |
| 302 | wydłużanie krótkich impulsów DI w ms, 0 = wyłączone | `Card.di_stretch_ms` |
| 303 | rezerwa = 0 | — |
| 304–319 | czas impulsu DO1–DO16 w ms, 0 = stan trwały | `pulse_ms` aparatu, którego `command` zawiera to wyjście; 0 dla MAINTAINED i wyjść bez aparatu |
| 320–335 | stan DO1–DO16 po utracie łączności: 0 OFF, 1 HOLD, 2 ON | tabela niżej |

### Stan wyjścia po utracie łączności — wyliczenie

| wyjście | reguła |
|---|---|
| pod aparatem PULSE / PULSE_TOGGLE | **zawsze 0 OFF** — impuls nie ma stanu, który można by trzymać |
| pod aparatem MAINTAINED, `onLinkLoss = NO_CHANGE` (lub brak) | 1 HOLD dla każdego wyjścia aparatu |
| pod aparatem MAINTAINED, `onLinkLoss = CLOSE` | `command[0]` (ZAŁĄCZ) → 2 ON, `command[1]` (WYŁĄCZ) → 0 OFF |
| pod aparatem MAINTAINED, `onLinkLoss = OPEN` | `command[0]` → 0 OFF, `command[1]` → 2 ON |
| bez aparatu | `Point.on_link_loss`: `OFF` / `HOLD` / `ON`, brak = OFF |
| kanał bez punktu w projekcie | 0 OFF |

Funkcja: `shared.module_catalog.do_output_settings()`.

## NASTAWY KARIS-8, FC3/FC16, 300–303, 820–827, 830–837

| adres | zawartość | skąd w projekcie |
|---:|---|---|
| 300 | wersja układu nastaw = 1 | stała |
| 301 | czas utraty łączności × 100 ms | `Card.link_loss_ms` |
| 302–303 | rezerwa = 0 | — |
| 820–827 | tryb AI1–AI8: 0 wyłączone, 1 = 0–10 V, 2 = 4–20 mA | `Point.signal_type`: `0-10V` → 1, `4-20mA` → 2, inny lub brak → 0 |
| 830–837 | filtr AI1–AI8 w ms, 0 = brak | `Point.filter_ms` |

Wejście KARIS bez typu sygnału to błąd sprawdzania projektu w Studiu
(etap 5); moduł dostaje wtedy tryb 0.

## ADA Secure (SEC01 rev. A)

Moduł alarmowy: **24 linie dozorowe**, 4 wyjścia zasilania czujek,
3 nadzorowane wyjścia sygnalizatorów, 2 przekaźniki. Adres z trzech
mikroprzełączników (S301), więc **tylko 1–7**; 8 to adres fabryczny/serwisowy
i nie wolno go wpisać w projekcie. Sprawdza to
`shared.module_catalog.valid_sec_unit_id()`, nie porównanie liczb w UI.

### Czyje jest zdanie o alarmie

**Autorytetem systemu alarmowego jest moduł.** EPW OS czyta jego stan i prosi
o uzbrojenie, rozbrojenie, blokadę i test — nigdy sam nie decyduje, czy
alarmować, i nigdy nie trzyma stanu uzbrojenia jako własnego zapisu.
To ta sama zasada co „ekran informuje, sprzęt chroni" w zabezpieczeniach.

### NASTAWY ADA Secure, FC3/FC16, 300–303, 340–387, 388–396

| adres | zawartość | skąd w projekcie |
|---:|---|---|
| 300 | wersja układu nastaw = 1 | stała |
| 301 | czas utraty łączności × 100 ms | `Card.link_loss_ms` |
| 302–303 | rezerwa = 0 | — |
| 340–363 | typ linii 1–24: 0 NC, 1 NO, 2 EOL, 3 2EOL | linia projektu wskazująca `<karta>.DI.<n>` — `sec_line_type()` |
| 364–387 | numer strefy linii 1–24, 0 = brak | pozycja `Zone` w `project.zones`, licząc od 1 — `sec_zone_number()` |
| 388–391 | zasilanie czujek 1–4: 1 = załączone | `Card.sec_detector_supply[n-1]` |
| 392–394 | sygnalizatory 1–3: 1 = używany | `Card.sec_sounders[n-1]` |
| 395 | czas rozgrzewania czujek w s, 0 = wyłączone | `Card.sec_detector_warmup_s` |
| 396 | rezerwa = 0 | — |

Typ linii bierze się z opisu linii w projekcie, nie z osobnego pola:
`CONTACT` + `NC` → NC, `CONTACT` + `NO` → NO, `PARAMETRIZED` + `EOL` → EOL,
`PARAMETRIZED` + `DEOL` → 2EOL. Linia parametryczna bez podanej
parametryzacji schodzi do NC (przecięty kabel nadal czyta się jako
naruszenie) — to jest błąd sprawdzania projektu, nie zgadywanie rezystancji.

Zacisk, do którego nie przypisano żadnej linii, dostaje typ NC i strefę 0.
Nie jest „wyłączony": moduł nadzoruje wszystkie 24 obwody niezależnie od
projektu, a pusty zacisk czyta się jako FAULT_OPEN. To prawda o nieużywanym
zacisku, nie usterka do schowania.

**Zworki 12 V / 24 V (J601 czujki, J602 sygnalizatory) to zworki fizyczne** —
moduł ich nie odczytuje, więc nie ma dla nich rejestru.
`Card.sec_detector_volts` i `Card.sec_sounder_volts` to **deklaracja** tego,
jak płytkę zworkowano; `None` = nie zadeklarowano i nigdy nie znaczy żadnego
z napięć.

CRC-16 nastaw liczy się z rejestrów 300–303, 340–387 i 388–396 w kolejności
rosnących adresów, tak samo jak dla pozostałych modułów.

### OBRAZ ADA Secure, FC4, 1000–1040

| adres | zawartość |
|---:|---|
| 1000 | słowo stanu (wspólne, tabela wyżej) |
| 1001 | CRC-16 przyjętych nastaw |
| 1002 | czas pracy w sekundach |
| 1003 | stan systemu: 0 rozbrojony, 1 uzbrojony, 2 odliczanie wejścia, 3 odliczanie wyjścia, 4 alarm |
| 1004 | flagi alarmu (bity niżej) |
| 1005 | blokady linii 1–16, bit 0 = linia 1 |
| 1006 | blokady linii 17–24, bit 0 = linia 17 |
| 1007 | pozostały czas rozgrzewania czujek w s |
| 1008–1031 | stan linii 1–24 (tabela niżej) |
| 1032–1034 | nadzór sygnalizatorów 1–3: 0 w porządku, 1 przerwa, 2 zwarcie, 3 przeciążenie |
| 1035–1038 | nadzór zasilania czujek 1–4, te same kody |
| 1039–1040 | stan przekaźników 1–2 |

### Stan linii (1008–1031)

| wartość | znaczenie | wartość w tagu |
|---:|---|---|
| 0 | dozorowana | dobra |
| 1 | naruszona | dobra |
| 2 | sabotaż | dobra |
| 3 | zwarcie linii | dobra |
| 4 | przerwa linii | dobra |
| 5 | nieokreślony | **zła jakość, nigdy „dozorowana"** |

Nazwy stanów są dosłownie te, których używa
`runtime/epw_os/core/intrusion_manager.py` (`LineState`) — mapa i runtime
mówią o tym samym jednym słownikiem. Przy utracie łączności z modułem stan
linii staje się **złej jakości**, nie „dozorowana": ekran nie ma prawa pokazać
spokojnego obiektu tam, gdzie leży komunikacja.

### Flagi alarmu (1004)

| bit | znaczenie |
|---:|---|
| 0 | alarm włamaniowy |
| 1 | sabotaż |
| 2 | napad |
| 3 | usterka linii |
| 4 | usterka zasilania |
| 5 | usterka sygnalizatora |
| 6 | utracone nastawy |

### Blokady linii

**Blokada spada przy rozbrojeniu** — obowiązuje jeden cykl uzbrojenia. Decyzja
projektowa Waldka, nie wybór modułu: blokada, która przeżywa rozbrojenie, to
linia cicho wyłączona z dozoru na zawsze, o której nikt już nie pamięta.
Lista blokad ma być **widoczna zawsze**, nie schowana pod zakładką.

### Kolejność zrzucania obciążenia

Przy zbyt niskim napięciu moduł wyłącza odbiory w kolejności
`sygnalizator wewnętrzny`, potem `sygnalizator optyczny`
(`SEC_LOAD_SHED_ORDER`) — syrena zewnętrzna gaśnie ostatnia.

### ŻĄDANIA ADA Secure, FC16, 400–402, odpowiedź FC3 403 (etap F, 2026-12-30)

| adres | zawartość |
|---:|---|
| 400 | kod żądania: 1 uzbrój, 2 uzbrój nocą, 3 rozbrój, 4 zablokuj linię, 5 odblokuj linię, 6 test start, 7 test stop, 8 wycisz, 9 skasuj pamięć alarmu (`SEC_CMD_*`) |
| 401 | argument: numer strefy z 364–387 (0 = cały system) albo numer linii 1–24 |
| 402 | numer sekwencji; **moduł działa przy ZMIANIE tego słowa**, dwa identyczne żądania pod rząd to dwa żądania |
| 403 | odpowiedź dla sekwencji z 402: 0 w toku, 1 przyjęte, 2 odrzucone — nie gotowy (otwarta linia, rozgrzewanie), 3 odrzucone — nieznana strefa/linia/kod, 4 odrzucone — klawiatura trzyma system |

EPW OS pisze 400–402 **jednym FC16** (`sec_command_words()`), zawsze po
przejściu żądania przez `CommandManager`, i czyta 400–403 co obieg. Odmowa
z 403 kończy żądanie po stronie EPW OS: wpis `SEC_MODULE_REFUSED` w dzienniku,
tag `Security.Module.<karta>.LastRequestResult`, **żadnej lokalnej zmiany**
i żadnego alarmu rozbieżności — moduł powiedział „nie”, to jego prawo.
Przyjęcie nie znaczy „uzbrojone”: stan ocenia się z 1003 jak dotąd.

**Status: PROPOSED — NOT IMPLEMENTED** (firmware nie ma; emulator
`tools/device_emulation.SecEmulator` odpowiada tak, jak opisano wyżej).

### Diody linii, FC3/FC16, 1100 + 5·(n−1)

24 diody, ten sam układ pięciu rejestrów co diody modułu (710). Baza jest
1100, a nie 710 + 5·24, bo tamten zakres wchodziłby na filtry AI KARIS-8
(830–837).

## OBRAZ DIOD, FC4, 1300+ — **PROPOSED — NOT IMPLEMENTED** (rozszerzenie etapu H, 2026-12-30)

**Nowy dodatek do kontraktu.** Firmware nie istnieje; żaden moduł tego dziś
nie publikuje. Wszystko sprawdzone wyłącznie na emulatorach
(`runtime/tools/device_emulation.py`), które ten blok wystawiają.

Po co: to, co widać fizycznie w szafie, ma być na ekranie **w tym samym
czasie i w tym samym kolorze**. Sterownik wysyła do modułu *regułę* efektu
(710+, 1100+), a kolor w danej chwili wylicza **moduł** — z reguły, ze stanu
taga i z **własnej fazy migania**. Gdyby EPW OS odtwarzał kolor po swojej
stronie, faza rozjechałaby się z modułem w kilka sekund i ekran mrugałby
w swoim rytmie: podróbka, która wygląda przekonująco. Dlatego moduł
**publikuje kolor, który w tej chwili wyświetla**, a ekran pokazuje
**wyłącznie odczyt** — ten sam wzorzec co przy nastawach: wyślij, odczytaj
z powrotem, porównaj. Rozjazd między regułą a raportowanym kolorem jest
informacją, nie rzeczą do wygładzenia.

| adres | zawartość |
|---:|---|
| 1300 | słowo diod jednokolorowych sterowanych przez firmware: bit 0 = RUN świeci, bit 1 = ERR świeci |
| 1301 | liczba diod kolorowych w bloku (N; sprawdzenie zgodności z katalogiem) |
| 1302 + 2·(k−1) | dioda kolorowa k: `R << 8 \| G` |
| 1303 + 2·(k−1) | dioda kolorowa k: `B << 8 \| poziom` — poziom 0–255, z jakim dioda jest **w tej chwili** wysterowana; 0 = ciemna, niezależnie od słów koloru |

Sloty k: najpierw cztery diody ogólne RGB (k = 1–4, te same co 710+),
potem diody kanałowe, które są diodami RGB: KARIS-8 AI1–AI8 (k = 5–12),
ADA Secure linie 1–24 (k = 5–28). ADA-16 ma tylko cztery (DI/DO to diody
jednokolorowe, ich stan jest w OBRAZIE 1003/1004).

| model | blok | N |
|---|---|---:|
| ADA-16 | 1300–1309 | 4 |
| KARIS-8 | 1300–1325 | 12 |
| ADA Secure | 1300–1357 | 28 |

Czytany **co obieg, po wysłaniu reguł**. Moduł bez bloku (wyjątek 2) jest
pytany ponownie po 30 s; do tego czasu każda jego dioda kolorowa, RUN i ERR
są na ekranie „nie wiadomo" — **nie** w kolorze reguły.
Kod: `module_catalog.LEDS_*`, `ModuleSpec.leds_block`,
`decode_led_image()`, `led_image_slot()`; sterownik
`ModbusDriver._read_leds()`, raport w `GET /api/v1/modules` (`leds`,
`traffic`).

**Czego w tym bloku celowo nie ma i dlaczego:**

- **24V, ZŁA POLARYZACJA 24 V, ZŁA POLARYZACJA COM** świecą wprost z szyny
  — firmware ich nie widzi (`hardware/PODGLAD/FRONTY/README.md`). Ekran
  **nie pokazuje ich jako zmierzonych**: są *wnioskowane* (24V z pomiaru
  w bloku NAPIĘCIA; polaryzacja 24 V z faktu, że moduł odpowiada; COM
  z bitów 4–5 słowa stanu), rysowane z przerywaną obwódką i opisane
  w legendzie jako wnioskowane.
- **TX i RX** migają w rytmie ramek, czyli w milisekundach; odpytywanie
  idzie 2–3 razy na sekundę. **Wiernego odwzorowania tego mrugania nie da
  się zrobić** i widok tego nie udaje: pokazuje „był ruch na magistrali
  według odpytywania" (sterownik wysłał ramkę / dostał odpowiedź w ostatnim
  obiegu), nazwany tak na ekranie i oznaczony jako wnioskowany. Własnego
  mrugania nie rysuje — wyglądałoby na wierne, a nie byłoby.

Kolory, jakie emulatory przyjmują dla diod kanałowych (kanał pracuje =
zielony, bez kalibracji = bursztyn, usterka = czerwony, wyłączony = ciemny),
są **założeniem atrapy**, nie kontraktem — firmware może przyjąć inne.
Sterownik ich nie zna i znać nie musi: czyta wynik.

## ZATWIERDZENIE, FC6, 399

Zapis `0xA55A` do rejestru 399: moduł sprawdza nastawy, zapisuje je w pamięci
nieulotnej, ustawia bit 1 słowa stanu i podaje ich CRC w rejestrze 1001.
Nastawy niesprawdzone (bez zatwierdzenia) nie obowiązują.

### CRC-16 nastaw

CRC-16 Modbus (wielomian odbity `0xA001`, start `0xFFFF`, bez końcowego XOR)
z **wszystkich rejestrów nastaw w kolejności rosnących adresów** (ADA-16:
300–335; KARIS-8: 300–303, 820–827, 830–837), każdy rejestr jako dwa bajty,
**starszy bajt pierwszy**. Rejestry zarezerwowane liczą się jako 0.
Implementacja: `shared.module_catalog.settings_crc(settings_words(project, card))`.
Wektor kontrolny algorytmu: CRC(`"123456789"`) = `0x4B37`.

Cykl nastaw w sterowniku (etap 2): przy połączeniu i przy każdej różnicy
między 1001 a CRC z projektu — wyślij (FC16), zatwierdź (FC6 399), odczytaj
(FC3) i porównaj. Niezgodność = alarm i ponowienie z rosnącym odstępem, nie w
kółko.

## Odczyt pojedynczy KARIS-8, FC4, 800–807 i 810–817

To samo co 1008–1015 i 1016–1023 w OBRAZIE — dla narzędzi (sonda) i dla
sterownika, gdy moduł nie zna bloku OBRAZ.

## Wyjścia

Jak dotąd: cewki FC5, tylko przy zmianie. Obrazu wyjść nie wysyła się
cyklicznie — restart sterownika nie może niczego przełączyć. O stanie po
utracie łączności decyduje moduł według 320–335, nie sterownik.

## Ustawienia fabryczne firmware (propozycja)

Zanim sterownik prześle nastawy — także pod starszym EPW OS, który tej mapy
nie zna — moduł ma działać bezpiecznie: czas utraty łączności 5 s, każde
wyjście stan trwały z 0 OFF po utracie, DI bez wydłużania, AI wyłączone,
diody zgaszone.

## Jednostki w tagach (etap 2)

KARIS podaje mV i µA; sterownik dzieli przez 1000 i wystawia do tagu **V**
albo **mA**, żeby obecne skalowanie (`analog_scaling`, zakresy surowe
4,0–20,0 mA i 0,0–10,0 V) działało bez zmian.
`shared.module_catalog.ai_engineering_raw()`. Dopóki moduł nie potwierdzi
nastaw (bit 1 słowa stanu), wartości AI nie są publikowane wcale — 0 mA nie
jest pomiarem.

## Co robi EPW OS (etap 2, `runtime/epw_os/drivers/modbus_driver.py`)

| kiedy | co |
|---|---|
| moduł pojawia się na magistrali (pierwsza odpowiedź, powrót po ciszy) | IDENT 900–911; typ inny niż w projekcie = alarm `MODULE_TYPE_<karta>`, nastaw nie wysyła; brak znacznika `0x4550` = czyta jak kartę pierwszej generacji |
| każdy obieg | OBRAZ 1000+ (jeden odczyt); DI, DO zmierzone, AI ze stanem, słowo stanu, CRC nastaw |
| CRC w 1001 ≠ CRC z projektu albo bit 1 = 0 | FC16 bloki nastaw → FC6 399 = `0xA55A` → FC3 odczyt i porównanie; niezgodność = alarm `MODULE_SETTINGS_<karta>` i ponowienie co 2, 4, 8 … `settings_retry_max_s` s |
| co `diag_interval_s` | NAPIĘCIA 700–704 |
| zmiana efektu diody (reguła lub tag) albo powrót modułu | FC16 cztery rejestry diody; inaczej nic |
| moduł milczy | kolejna próba po przerwie podwajanej do `silent_retry_max_s`; powrót wykryty przy pierwszej udanej |
| wyjątek Modbus na bloku | blok nieobsługiwany na 30 s; OBRAZ/IDENT nieobsługiwany = odczyt po staremu (FC2/FC1/FC4 od adresu 0) |
| ADA Secure, każdy obieg (etap F) | OBRAZ 1000–1040 → `SecModuleAuthority` (stan systemu, flagi, blokady, stan linii jako tagi `Security.Module.<karta>.*`), 24 linie jako `<karta>.DI.<n>` (styk z typu linii i stanu; TAMPER/SHORT/PRZERWA = zła jakość), ŻĄDANIA 400–403 (odpowiedź modułu) |
| ADA Secure, żądanie z `CommandManager` | jeden FC16 400–402 ze słowami przygotowanymi przez `SecModuleAuthority` (kod, argument, sekwencja); nic więcej o alarmie nie jest zapisywane |
| ADA Secure milczy | każdy tag modułu zła jakość, alarm `SEC_LINK_<karta>`; powrót = dobra jakość z pierwszym obrazem |

Tagi modułu: `Device.<karta>.Supply24V`, `Supply5V`, `Supply3V3` (V),
`ComAReversed`, `ComBReversed`, `LinkLossState`, `SettingsOk` (BOOL),
`Device.<karta>.AI<n>.Status` (INT, kody z tabeli stanu AI).

Wykrywanie modułów: `POST /api/v1/modules/discover {"bus": "A", "first": 1,
"last": 247}` (token Engineer; tylko odczyt IDENT, nic nie zapisuje, zwykłe
odpytywanie trwa dalej), `GET /api/v1/modules/discover` (postęp i wynik:
moduły z IDENT, karty bez IDENT, które odpowiadają), `GET /api/v1/modules`
(każda karta: tożsamość, stan nastaw, CRC, napięcia, stan AI).

Symulator: `python tools/modbus_sim.py --emulate 1:ADA-16 --emulate 2:KARIS-8
--emulate 3:ADA-SEC` albo `--project projekt.epw` (karty katalogowe dostają
emulatory same); polecenia `silence`, `forget` (zgubione nastawy), `loop <unit>
<ch> open` (przerwa pętli 4–20 mA), `ai` w µA/mV, `contact <unit> <linia>
open|close` (styk linii ADA Secure), `local <unit> on|off` (klawiatura trzyma
system: każde żądanie odrzucone jako LOCAL). Kod: `tools/device_emulation.py`
(`Ada16Emulator`, `Karis8Emulator`, `SecEmulator`).

## Do potwierdzenia

- **OBRAZ DIOD (1300+)**: układ bloku, znaczenie bitów RUN/ERR, czy
  diody kanałowe KARIS-8 i SEC publikują kolor tak jak diody ogólne —
  z firmware, którego nie ma;
- rewizja płytki KARIS-8 (rejestr 903);
- domyślny czas utraty łączności 5 s i zasada „impuls zawsze OFF";
- czy nastawy modułu (czas utraty łączności, wydłużanie DI, filtr AI) mają
  być nastawami zmienialnymi z panelu (dziś: struktura, tylko Studio);
- **flagi alarmu ADA Secure (1004), bity 2–6 — sprzeczność** (etap F,
  2026-12-30): tabela wyżej mówi 2 napad, 3 usterka linii, 4 usterka
  zasilania, 5 usterka sygnalizatora, 6 utracone nastawy;
  `module_catalog.SEC_ALARM_*` mówi 2 techniczny, 3 pamięć alarmu, 4 usterka
  linii, 5 przeciążenie zasilania, 6 test. Bity 0 (włamanie) i 1 (sabotaż)
  zgadzają się i tylko ich używa emulator. Które znaczenie obowiązuje —
  decyzja właściciela przed firmware; do tego czasu runtime czyta flagi jako
  liczbę (`AlarmFlags`) i „Alarm” = dowolny bit.

## EPM — BLOCKED, MISSING SOURCE

EPM01 rev. A **nie wchodzi do katalogu modułów**. Powód jest konkretny: są
schematy, nie ma płytki drukowanej. Bez płytki nie ma potwierdzonego
rozmieszczenia wejść pomiarowych ani tego, co moduł naprawdę wystawia, a mapa
rejestrów zmyślona na podstawie samego schematu utrwaliłaby zgadywanie
w plikach projektów, w nastawach i w sumach kontrolnych.

- `shared.module_catalog.module_spec("EPM")` zwraca `None` i ma zwracać.
- `MODEL_EPM` i `EPM_BLOCKED` istnieją tylko po to, żeby kod mógł nazwać ten
  stan wprost, zamiast milczeć.
- Istniejące karty `EPM` w starych projektach **działają jak dotąd** — czyta
  je `EPM_REGISTER_MAP.md` (rejestry 500–504, 600), nietknięty.
- Protokołu przesyłania przebiegów EPM nikt nie projektuje. To osobne
  zadanie, poza tym celem.

Czego brakuje, żeby to odblokować: płytka SEC01-podobnego rodzaju, czyli
rewizja z rozprowadzonymi ścieżkami, plus README modułu z blokiem rejestrów.
Dopóki ich nie ma, status zostaje **BLOCKED — MISSING SOURCE**.
