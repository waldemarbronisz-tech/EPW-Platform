# Postęp celu „pięć płytek w oprogramowaniu"

Gałąź: `feature/epw-goal`, z `main` (`1edf56d`).

**Ten plik jest aktualizowany w tym samym commicie co praca etapu.** Powód jest
konkretny: w poprzednim podejściu z sześciu etapów powstał jeden, a gałąź
została scalona pod nazwą obiecującą więcej. Niedokończona robota ma być widoczna
od razu, a nie po przejrzeniu commitów.

Jeśli etap stoi na `nietknięte` i nie ma commita — to znaczy, że go nie ma.
Nie ma drugiego dna.

Numer commita etapu wpisuję w **następnym** commicie: commit nie może zawierać
własnego skrótu, a `--amend` zmienia skrót i rejestr zaczyna wskazywać na coś,
czego nie ma. Jeden raz tak zrobiłem i tak to wyszło.

| etap | status | commit | co w nim jest |
|---|---|---|---|
| A — dokończenie sprzątania | **zrobione** (A3 jako PROPOSED) | `4e08d52` | płótno bierze węzły z tej samej `Topology` co drzewko; lista urządzeń budowana z projektu, status nigdy z literału; A3 opisane, nie wdrożone |
| B — katalog modułów | **zrobione** | `965890e` | `ADA-SEC` typ 3 w katalogu, nastawy i obraz SEC, deklaracje karty w formacie projektu (schemat 4), trzy kontrole magistrali w Studiu, mapa rejestrów SEC i EPM jako BLOCKED |
| C — alarm: moduł rządzi | **zrobione** | `48dae33` | autorytet w module, żądania przez `CommandManager`, zero zapisu uzbrojenia i blokad w `runtime_state.json`, lista blokad i stan modułu widoczne stale, rozbieżność = alarm |
| D — EPW Studio | **zrobione** (profile Connect prawdziwych urządzeń: BLOCKED — MISSING SOURCE) | `2b827d6` | „Konfiguracja zespołu urządzeń" z frontami na żywo i zakładkami ADA-16 / KARIS-8 / ADA-SEC, nastawy modułu, wartości z aparatów jako wyliczone, linie SEC, dwie magistrale, wykrywanie modułów z rozjazdem, gałęzie „Płyta CORE", „EPW Connect", „Energia" z podglądem na żywo, sześć nowych kontroli projektu, pomoc i tłumaczenia; dwa małe dodatki REST w runtime (`/core-board`, pole `front` w `/modules`) |
| E — przyciski w synoptyce | **zrobione** | `7ef59b1` | przycisk synoptyki z działaniem alarmowym (uzbrój / uzbrój nocą / rozbrój / zablokuj / odblokuj / test start / test stop / wycisz) na strefie lub linii; kliknięcie = pytanie + żądanie przez `IntrusionManager.request_action()` → z `ADA-SEC` przez `CommandManager`; każda odmowa z powodem; edytor synoptyki i kontrola projektu w Studiu; słownik wspólny `shared/alarm_buttons.py` |
| F — próba na symulatorze | **zrobione** | `c20ab94` | zapis żądań 400–402 jednym FC16 i odczyt odpowiedzi 403 w sterowniku Modbus; obraz i linie `ADA-SEC` jako tagi co obieg; `SecEmulator` w `tools/device_emulation.py`, `modbus_sim.py --emulate 3:ADA-SEC` z `contact` i `local`; pełna próba projekt → EPWCore → przycisk synoptyki → moduł → tagi, z odmowami modułu i restartem sterownika |
| G — czarna skrzynka i odtwarzanie | **zrobione** | `766b033` | `core/black_box.py`: linia bazowa + bufor kołowy 100 000 zmian z `tag_changed`, `state_at(T)` → `TagSnapshot` (jeden mechanizm), zrzut JSON atomowo (ręcznie, z API, sam przy alarmie), 20 plików; suwak czasu na synoptyce przez ten sam `TagReader`, sterowanie nieaktywne, żółty pasek; REST `/api/v1/blackbox`, `/state`, `/dump` |
| H — widok frontów urządzeń | **runtime zrobiony, Studio czeka na D** | `8feecc0` + `bf9446a` | opis frontów w katalogu prosto z plików KiCada, jedna implementacja rysowania (`shared/front_view.py`), zakładka „Device network" zastąpiła Topologię w EPW OS. **Punkt 2 dokumentu — widok frontów w Studiu — robię w etapie D**, bo to ta sama strona |
| H+ — diody świecą naprawdę (rozszerzenie, 2026-12-30) | **zrobione** (runtime; Studio w D) | `051618f` | kolor diody RGB ODCZYTANY z modułu (nowy blok OBRAZ DIOD 1300+, PROPOSED — NOT IMPLEMENTED), nigdy z reguły; kolor bez odczytu = „nie wiadomo"; front CORE z odczytu pinów i LP5012 z powrotem; TX/RX, 24V, zła polaryzacja jako stany wnioskowane i tak rysowane; opis frontów sprawdzony z renderami; gałąź sprzętowa scalona |

## Etap B — co dokładnie powstało

**IMPLEMENTED — REQUIRES VALIDATION.** Niczego nie sprawdzono na sprzęcie:
płytki SEC01 rev. A ani firmware nie ma. Mapa rejestrów jest **kontraktem dla
firmware, którego nie ma**, opisanym z tym samym zastrzeżeniem co ADA-16
i KARIS-8.

- `shared/module_catalog.py` — `ADA-SEC` jako typ 3 (rejestr 902), 24 linie
  jako `{"DI": 24}`, bloki nastaw 300–303 / 340–387 / 388–396, blok obrazu
  1000–1040, diody linii od 1100. `sec_line_type()`, `sec_zone_number()`
  i gałąź SEC w `settings_words()`.
- `shared/project_format.py` — **schemat 4**: `Card.sec_detector_supply`,
  `sec_sounders`, `sec_detector_warmup_s`, `sec_detector_volts`,
  `sec_sounder_volts`. Projekt, który ich nie używa, nadal zapisuje się jako
  schemat 2 lub 3 i nie niesie pól, których starszy czytnik nie zna.
- `studio/shell/project_panels.py` — kontrole 13, 14 i 15: adres zdublowany na
  jednej magistrali, adres ADA Secure poza 1–7, więcej kanałów niż ma model.
  Nowy cel nawigacji raportu `"cards"` + `CardsPanel.select_card()`.
- `shared/docs/MODULE_REGISTER_MAP.md` — rozdział ADA Secure i rozdział
  EPM jako **BLOCKED — MISSING SOURCE**.
- Tłumaczenia `pl` i `en` czterech nowych komunikatów kontroli.

### Czym udowodnione

- `shared/tests/test_ada_secure_catalog.py` — **32 testy**, w tym cztery
  wymagane przez zadanie: projekt z kartą `ADA-SEC` otwiera się i zapisuje bez
  strat (dwa obiegi), dwa `ADA-SEC` z jednym adresem na jednej magistrali są
  zgłoszone jako kolizja, adres 8 i wyższy odrzucony, stary projekt z kartą
  `ADA` nadal znaczy to, co znaczył (brak wpisu w katalogu, schemat 2, zero
  nastaw modułu, ta sama suma kontrolna).
- `studio/shell/tests/test_sec_project_checks.py` — **11 testów** kontroli
  projektu, z przypadkiem jednego języka (`pl` i `en`, bez surowych kluczy
  i nierozwiniętych pól).

### Co zmieniłem w istniejącym teście i dlaczego

`shared/tests/test_module_catalog.py::test_the_catalogue_knows_exactly_the_two_new_modules_and_not_the_old_ada`
twierdził `set(mc.MODELS) == {"ADA-16", "KARIS-8"}`. Zbiór urósł o `ADA-SEC`
z decyzji zadania, więc test musiał to przyjąć. Nazwa straciła słowo „two",
a liczby się zmieniły — **druga połowa testu, ta ważniejsza, została co do
znaku**: `ADA`, `ADA01`, `ELA01` i `EPM` nadal nie są w katalogu. Dołożyłem
`SPEC_BY_TYPE[3]` i bloki SEC do testu kolizji z istniejącymi mapami.

### Co zostało otwarte

- **Numer strefy w rejestrze to pozycja `Zone` w `project.zones`.** Nazwa
  zmieniona zachowuje numer, kolejność zmieniona — nie. To jest decyzja, nie
  fakt ze sprzętu: rejestr potrzebuje liczby, projekt ma nazwy. Jedyne miejsce,
  gdzie się je wiąże, to `sec_zone_number()` — Studio, sterownik i symulator
  czytają stamtąd.
- **Czas rozgrzewania czujek:** `SEC_DETECTOR_WARMUP_DEFAULT_S = 60` jest
  oznaczony w kodzie jako **do potwierdzenia** — to rząd wielkości, nie wartość
  fabryczna firmware.
- **Rewizja płytki KARIS i SEC w rejestrze 903** — do potwierdzenia, tak samo
  jak było.
- **FRONT04 rev. A** nie ma w katalogu i nie wchodzi: zadanie nie podaje
  o nim żadnego faktu (patrz pytania niżej).
- Deklaracje zworek 12 V / 24 V nie mają rejestru, bo moduł ich nie odczytuje.
  Pola istnieją w projekcie; **ostrzeżenie o czujce 12 V na szynie 24 V to
  etap D**, nie ten.

## Etap C — co dokładnie powstało

**IMPLEMENTED — REQUIRES VALIDATION.** Sprawdzone na oprogramowaniu, nie na
sprzęcie: płytki SEC01 rev. A ani firmware nie ma.

- `shared/module_catalog.py` — blok poleceń SEC, FC16, **400–403**: kod
  polecenia, argument (strefa albo linia), **numer sekwencji** i wynik.
  Sekwencja jest tym, co czyni powtórzone identyczne żądanie NOWYM żądaniem
  — „rozbrój strefę 2" wysłane dwa razy to dwie prośby, a moduł porównujący
  tylko 400/401 po cichu zgubiłby drugą. `sec_command_words()` odrzuca kod,
  którego katalog nie zna, i argument spoza zakresu danego polecenia.
  `sec_bypassed_lines()` czyta blokady z dwóch słów obrazu.
- `runtime/epw_os/core/sec_module_authority.py` — nowy. Wykrywa `ADA-SEC`
  w projekcie (z `config["devices"]`, tego samego źródła co drzewko i płótno
  etapu A — nie trzecia lista), czyta obraz modułu do tagów, wysyła żądania
  przez `CommandManager` i ocenia rozbieżność.
- `runtime/epw_os/core/intrusion_manager.py` — `module_is_authority()`.
  Przy obecnym `ADA-SEC`: `_persist_operation_state()` nie zapisuje nic,
  `_restore_operation_state()` nie przywraca nic, a `arm_zone`,
  `disarm_zone` i `bypass_line` zamieniają się w żądania. **Gdy modułu nie
  ma, wszystko działa dokładnie jak dotąd** — i to też jest sprawdzone testem.
- `runtime/epw_os/gui/pages/page_intrusion.py` — dwa paski widoczne **stale**:
  stan modułu (z czasem rozruchu czujek i rozbieżnością) oraz lista blokad.
- `pl` + `en` dla nowych napisów.

### Czym udowodnione

`runtime/epw_os/tests/test_sec_module_authority.py` — **23 testy**, w tym
cztery wymagane wprost:

1. przy obecnym `ADA-SEC` nic nie idzie do `runtime_state.json` — ani przy
   uzbrojeniu, ani przy rozbrojeniu, ani przy blokadzie; sterownik nawet nie
   **pyta** dysku o uzbrojenie przy starcie;
2. żądanie rozbrojenia idzie przez `CommandManager` i **nie zmienia żadnego
   taga** — test nasłuchuje `tag_changed` i wymaga pustej listy, więc łapie
   też drogę na skróty przez inny tag, nie tylko przez wyjście;
3. utrata łączności daje **złą jakość** wszystkich tagów modułu, wartości
   zostają (ostatnie, co wiemy, to `ARMED`), żadna z 24 linii nie przechodzi
   w `SECURE`;
4. blokada ustawiona z runtime jest widoczna dopiero wtedy, gdy **moduł** ją
   zgłosi — do tego czasu `bypassed_lines()` jest puste i nie ma lokalnego
   zapisu, z którego dałoby się ją wziąć.

`runtime/gui_smoke/test_intrusion_module_strip.py` — **7 testów** ekranu
operatorskiego, w tym ten, że utrata łączności **nie wygasza** paska (ukrycie
zamieniłoby „nie widzę systemu" w puste miejsce) i że ostatnio znane blokady
są jawnie opisane jako nieaktualne.

### Co zostało otwarte

- **Zapis Modbus do rejestrów 400–403 nie istnieje.** Definicje komend są
  prawdziwe i przechodzą przez Safety Kernel, blokadę logiki, LOCAL/REMOTE
  i tryb szkoleniowy jak każda inna komenda, ale sterownik nie ma jeszcze
  drogi, którą zapis trafia na magistralę — to **etap F** razem z symulatorem
  SEC. Komenda zakończona `SUCCESS` znaczy dziś „żądanie wyszło", nigdy
  „alarm jest uzbrojony"; stan bierze się wyłącznie z raportu modułu.
- **`apply_module_image()` nikt jeszcze nie woła cyklicznie** — pętla
  odpytywania SEC to też etap F.
- **Okres karencji rozbieżności: 120 s**, dobrany tak, żeby uzbrojenie zdążyło
  przejść przez czas na wyjście. Fałszywy alarm rozbieżności uczy operatorów
  ignorować prawdziwy, więc wolę za długo niż za krótko — **do potwierdzenia**
  przy prawdziwym firmware.
- **Kilka modułów `ADA-SEC` w jednym projekcie:** żądanie bez wskazanego
  modułu idzie do pierwszego, z ostrzeżeniem w logu. Który moduł obsługuje
  którą strefę, to pytanie do Studia — zapisane, nie zgadnięte.
- Przyciski uzbrój / rozbrój / zablokuj / test w **synoptyce** to etap E.

## Rozszerzenie celu — widok frontów urządzeń (2026-12-29)

Waldek dorzucił do celu dokument „Widok frontów urządzeń — runtime i Studio".
Nie jest to osobne zadanie ani osobna gałąź: **zmienia etap D i dokłada etap H**,
na tej samej gałęzi i w tym samym rejestrze. Powód, dla którego nie dzielimy
gałęzi: etap D przebudowuje dokładnie tę stronę Studia, której dotyczy widok
frontów — dwie gałęzie przepisywałyby ten sam ekran.

Co z tego wynika dla kolejności: **etap H idzie razem z D albo tuż po nim**,
nie przed, bo dzielą jedną stronę Studia.

### Skąd wziąłem fronty — nie z podglądów, z płytek

Pierwotnie zapisałem tu **BLOCKED — MISSING SOURCE**: 16 plików
`podglad/L-FRONT0*-*.png`, o których mówi dokument, nie ma w repozytorium ani
w historii gita (sprawdzone po nazwie i po historii dodawania plików).
**To już nieaktualne.** Znalazłem źródło mocniejsze od podglądów: pełne
**źródła KiCada wszystkich pięciu płytek frontowych** leżą w `hardware/`
na gałęzi `origin/feature/sprzet-i-mapa-rejestrow` (932 pliki; na `main`
i na tej gałęzi ich nie ma).

Opis frontu jest z nich **wyliczony**, nie przepisany: pozycje diod wprost
z plików `.kicad_pcb`, numery kanałów z pola `Value` footprintu albo z numeru
oznaczenia, a cyfra z sitodruku SPRAWDZA numer wyliczony z oznaczenia zamiast
go zastępować. Generator ma własne asercje i dwa razy złapał na nich mój błąd
— oba przesuwały cały rząd o jedną diodę i oba przeszłyby niezauważone na oko.

**Żaden plik sprzętowy nie wszedł do `feature/epw-goal`** — wszedł wyciągnięty
z nich opis, jako dane w `shared/module_catalog.py`.

Co z tego wyszło bogatsze, niż mówił dokument:

| moduł | dokument mówił | płytka mówi |
|---|---|---|
| CORE / FRONT01 rev. A | lista z nazwami | 18 diod, 154,8 × 46,0 mm, grupy ZASILANIE / SYSTEM / MAGISTRALA A / MAGISTRALA B |
| ADA-16 / FRONT02 rev. C | „zła polaryzacja" (jedna) | **dwie** diody złej polaryzacji: 24 V i COM; sitodruk „DO 9-16", nie „DQ 9-16"; 43 diody |
| KARIS-8 / FRONT03 rev. A | „8 + 4" | 18 diod: 8 AI + 24V, RUN, TX, RX, ERR, zła polaryzacja, 4 RGB; 101,4 × 46,0 mm |
| ADA-SEC / FRONT04 rev. A | „24 + 4" | 34 diody: 24 linie + 5 stanu + zła polaryzacja + 4 RGB |
| EPM / FRONT05 | — | bez wpisu, zgodnie z decyzją 5 |

Podglądy nadal się przydadzą — do porównania letteringu — ale nie są już niczym
blokującym. Żadnego PNG nie wstawiam do programu: powód jest w dokumencie
i zgadza się z etapem A, bo obrazek frontu nie potrafi powiedzieć, że jest
nieaktualny, a opis w katalogu da się sprawdzić testem przeciwko liczbie
kanałów — i jest sprawdzany (`shared/tests/test_module_fronts.py`).

## Etap H — co dokładnie powstało

### Opis frontów (commit `8feecc0`)

`shared/module_catalog.py`: `FrontLed`, `FrontPanel`, literał `FRONTS`
(113 diod na czterech frontach), `front_panel()`, `led_source_kind()`,
`led_source_index()`. `shared/tests/test_module_fronts.py` — 17 testów.

**Dowód, że test pilnuje, a nie tylko przechodzi:** po tymczasowej zmianie
`SEC_LINE_COUNT` z 24 na 32 pada
`test_ada_secure_has_one_led_per_line_and_the_count_follows_the_module`,
a pozostałych 16 przechodzi. Po przywróceniu — znów 17 zielonych.

### Rysowanie i zakładka w EPW OS

- `shared/front_view.py` — **jedna implementacja dla Studia i runtime**.
  `LedState` z trzema stanami i obowiązkowym powodem przy „nie wiadomo";
  `ModuleFrontWidget` rysujący front w skali z opisu; `device_rows()`
  układające moduły w rzędy magistral rosnąco po adresie;
  `led_states_from_module()` tłumaczące obraz modułu na stany diod.
  `set_states()` **rzuca wyjątek** przy `bool` zamiast `LedState`, przy
  nieznanej diodzie i przy ustawieniu ON/OFF na diodzie bez źródła — bez
  tego jedno `states.get(ref, LedState(LED_OFF))` u wołającego wyłączyłoby
  całą zasadę trzech stanów i nikt by tego nie zauważył.
- `runtime/epw_os/gui/pages/page_device_network.py` — zakładka „Device
  network". **Zastąpiła Topologię systemu**: identyfikator funkcji
  `system_topology` i slot nawigacji ZOSTAŁY (siedzą w zapisanych plikach
  `controller.local.json`), zmieniła się nazwa i strona.
- **Usunięte**, nie zostawione jako martwy kod: `page_system_topology.py`,
  `topology_canvas.py` i `test_topology_one_source.py`. Niewpięta strona
  z przechodzącymi testami to fasada.
- `topology_model.py` **zostaje i jest używany**: nowa strona czyta projekt
  przez `build_topology()`, ten sam czytnik, z którego korzystało drzewko po
  etapie A. Drugi parser `config["devices"]` to dokładnie ta rozjeżdżająca
  się para ścieżek, którą etap A tam zlikwidował.
- `runtime/epw_os/tests/test_device_network_page.py` — **21 testów**,
  w tym wszystkie asercje przeniesione z usuniętego `test_topology_one_source.py`.
  Usunięcie pliku, który pilnował kodu, którego już nie ma, nie zdejmuje
  reguły — reguła obowiązuje nowy ekran i jest tam sprawdzana.
- Tłumaczenia `nav.device_network` i blok `pages.device_network` we
  **wszystkich siedmiu językach** runtime. Stary klucz `nav.system_topology`
  zostawiony, bo nazywa pozycję w zapisanych konfiguracjach.

### Czego dziś nie da się zapalić i dlaczego

Diody DI i DO mają prawdziwe źródło **już teraz** — sterownik odpytuje
i zapisuje tagi `ADA1.DI.5`. Tag, którego nie ma, albo o jakości innej niż
GOOD, zostawia diodę w stanie „nie wiadomo"; `LED_OFF` byłoby twierdzeniem,
że prawdziwa dioda jest zgaszona.

Diody kanałów analogowych, linii SEC, napięć i RGB czekają na **obraz modułu**
(blok 1000+) i na pętlę, która go czyta — to etap F. Do tego czasu są „nie
wiadomo", i to jest prawda o dzisiejszym firmware, nie usterka programu.

**Cały front CORE (18 diod) jest „nie wiadomo"** i taki zostanie: CORE nie jest
urządzeniem Modbus, nie ma bloku IDENT ani NAPIĘĆ, więc nie ma czym powiedzieć
o sobie niczego. Pytanie do Waldka niżej.

### Czytelność — poprawki po obejrzeniu zrzutów

Pierwszy zrzut, który zrobiłem, był nieczytelny: napisy przy diodach rzędu DI
nachodziły na siebie (rozstaw 3,8 mm, napis 86 px), napis BRAK POŁĄCZENIA leżał
na środku płytki i zasłaniał dokładnie te diody, o których miał powiedzieć, że
są nieznane, a podpis modułu bez łączności wychodził GRUBSZY niż podpis modułu,
który odpowiada. Poprawione i obejrzane ponownie:

- dioda kanałowa ma pod sobą sam numer, jak cyfra na sitodruku, a rodzaj mówi
  napis grupy nad rzędem — **policzony z płytki** („DI 1-8" nad rzędem, który
  naprawdę niesie kanały 1-8), nie przepisany;
- przerwa w rzędzie dzieli grupę, bo front SEC ma linie 1-12 po lewej i 13-24
  po prawej w tych samych rzędach;
- napis, który nie mieści się obok diody stanu, schodzi pod płytkę do legendy,
  a przy diodzie zostaje numer. Przycięte „ZŁ..." przy diodzie USTERKI nie mówi,
  czego usterka dotyczy, i jeszcze leżało na rzędzie wejść;
- BRAK POŁĄCZENIA to plakietka w prawym górnym rogu, moduł bez łączności ma
  przerywaną obwódkę i ciemniejsze tło.

## Etap D — EPW Studio (2026-12-30, druga maszyna)

Jedna nowa gałąź drzewa zastąpiła „Karty wejść/wyjść" i trzy doszły obok;
wszystko w `studio/shell/hardware_panels.py`, z tych samych dwóch źródeł co
reszta Studia: obiekt projektu (co SKONFIGUROWANE) i REST sterownika (co SIĘ
DZIEJE). Studio tu konfiguruje i podgląda — żaden przycisk niczego nie
przełącza; jedyne zapisy na sterownik to wykrywanie (odczyt IDENT, nic do
modułów) i projekt przez gałąź Sterownik.

### Konfiguracja zespołu urządzeń (`_open_io_cards`, klucz drzewa bez zmian)

- **Fronty u góry** — `FrontsStrip`: CORE pierwszy, potem moduły magistrali
  w kolejności adresów, tym samym `shared/front_view.py` co strona EPW OS.
  Z podglądem na żywo stan diod pochodzi z pola `front` w `GET /api/v1/modules`
  (= `ModbusDriver.led_image()`: obraz, napięcia, OBRAZ DIOD odczytany,
  ruch) i z `GET /api/v1/core-board`; bez podglądu wszystko „nie wiadomo".
- **Rejestr kart** — dotychczasowy `CardsPanel`, osadzony (`embedded=True`
  chowa formularz jednej magistrali, bo magistrale mają swoją zakładkę).
  Nowa kolumna **Magistrala** (A/B); zakres adresu po modelu
  (`card_unit_id_range`: ADA-SEC 1–7, katalog 1–127, stare karty 1–247);
  duplikat sprawdzany **na jednej magistrali**; model z katalogu
  normalizowany do pisowni katalogu.
- **Zakładki ADA-16 / KARIS-8 / ADA-SEC** (`ModelTab`): lista modułów modelu,
  adres, magistrala, rewizja z katalogu, czas utraty łączności z wartością
  rejestru (`link_loss_register`), wydłużanie DI, cztery diody RGB
  (`RgbRulesEditor`), obraz nastaw 900+ z CRC — dokładnie `settings_words()`.
  Tabela kanałów: ADA-16 impuls i stan po utracie **z aparatu**, tylko do
  odczytu; KARIS-8 typ sygnału i filtr edytowalne (są polem punktu), tryb
  w module wyliczony, **kanał bez typu sygnału na czerwono z listą pod
  tabelą**; ADA-SEC typ zacisku z linii, strefa z numerem, deklaracja zworek
  12/24 V, zasilanie czujek, sygnalizatory, rozgrzewanie.
- **Magistrale** — A i B (`_BusForm`): transport, port, prędkość, parzystość,
  bity danych i stopu, host, port TCP; to, co `ModbusBusConfig` niesie, nic
  więcej. Nowy projekt ma 115200 8E1 z formatu.
- **Wykrywanie** — `POST /api/v1/modules/discover` (Engineer) i `GET`
  co sekundę; `discovery_verdicts()` czysto z (projekt, status): `ok`,
  `silent` (tylko po ZAKOŃCZENIU i tylko w przeszukanym zakresie),
  `foreign`, `type_mismatch`, `legacy`. „Dodaj zaznaczony do projektu" robi
  kartę z kanałami z katalogu pod adresem i magistralą z wyniku; karta
  starej generacji nie ma IDENT, więc nie ma z czego — dodaje się ją
  ręcznie.

### Płyta CORE, EPW Connect, Energia

- **Płyta CORE** (`CoreBoardPanel`): `CoreBoardConfig` w formularzu
  (płyta, progi, wentylator, zakresy szyn, akumulator, cztery RGB) i na
  żywo `GET /api/v1/core-board` — front z `led_states_for_core()` z tego,
  co piny i LP5012 ODCZYTAŁY, tabela pomiarów (brak = „brak odczytu", nie
  zero), alarmy, błędy czujników, pilnowane pętle. Sterownik bez płyty
  mówi to wprost.
- **EPW Connect** (`ConnectPanel`): urządzenia z profili. Profile czytane
  **po ścieżce z runtime** (`studio/shell/runtime_contracts.py`:
  `runtime/epw_os/connect/profiles/*.json`) i dokładane z `GET
  /connect/profiles` sterownika. Adres zależny od protokołu profilu
  (Modbus TCP/RTU, REST, MQTT). Na żywo stan z `/connect` i odczyty
  z `/connect/devices/<id>/values`; uwagi sterownika (np. `connect.local.json`
  przykrywa projekt) pokazane. **Profile prawdziwych urządzeń: BLOCKED —
  MISSING SOURCE**, napisane na stronie; są tylko profile symulatora
  i ogólny SunSpec, żaden nie jest „zweryfikowany na sprzęcie".
- **Energia** (`EnergyPanel`): źródła, limity, odbiory. Nazwy źródeł,
  nazwy i zakresy limitów oraz domyślne pola odbioru pochodzą z
  `runtime/epw_os/energy/config.py` **ładowanego po ścieżce** — w Studiu
  nie ma drugiej tabeli. Każda zmiana sprawdzana `normalize()` runtime;
  odmowa pokazana jego słowami. Na żywo `GET /energy`: tryb, sieć, wyspa,
  wartości (wyliczone podpisane), każdy odbiór z powodem silnika. Żadnego
  przełączania.

### Kontrole projektu (`validate_project`, nowe numery 16–21)

16 adres modułu katalogowego poza 1–127 (`module_unit_id_issues`);
17 **wejście KARIS-8 bez typu sygnału — błąd** (kanał w module wyłączony);
18 karta na magistrali B przy nieskonfigurowanej B — cel nawigacji „buses"
(zakładka Magistrale, bo to magistralę trzeba naprawić); 19 ten sam port
szeregowy magistrali kart i urządzenia RTU EPW Connect; 20 nieznany profil
Connect (ostrzeżenie, tylko gdy profile runtime są czytelne); 21 sekcja
Energia odrzucana przez `normalize()` runtime (tylko gdy włączona).
Istniejące 13–15 bez zmian. Dwa moduły z jednym adresem na magistrali
i za dużo kanałów dla modelu były już z etapu B.

### Runtime — dwa małe dodatki tylko do odczytu

- `GET /api/v1/core-board` (`backend/core_board_api.py`): `{present, board,
  status: CoreBoardService.status(), leds: led_image()}`; login czytelnika
  jak każdy GET; bez płyty `present: false`.
- `GET /api/v1/modules`: każdy moduł dostał `front` = `driver.led_image(id)`.
  Nic w tych polach nie pochodzi z reguł wysłanych do modułu.

### Pomoc i tłumaczenia

Temat `io_cards` napisany od nowa (zespół urządzeń), nowe tematy
`core_board`, `connect`, `energy` (rozdział „project", po polsku i po
angielsku, każdy > 700 znaków), krok 4 i „co jeszcze warto zrobić"
w `workflow` uzupełnione, `_HELP_TOPIC_BY_TREE_KEY` dla trzech nowych
gałęzi. 348 nowych kluczy `pl` + 348 `en` (parzystość sprawdzona
skryptem), wszystko przez `tr()`.

### Czym udowodnione

- `test_device_assembly.py` (8): wartości z aparatów jako wyliczone i
  nieedytowalne; **kanał KARIS-8 bez typu sygnału = czerwona komórka,
  lista pod tabelą i błąd Sprawdź projekt**, naprawa w zakładce zdejmuje
  błąd; zakres adresów modelu w rejestrze kart i w kontroli; kolizja na
  jednej magistrali odrzucona, na dwóch dozwolona, karta na B bez B →
  nawigacja do zakładki Magistrale, skonfigurowanie B zdejmuje błąd;
  reguły RGB na karcie i w `module_rgb` widoku projektu; zakładka SEC;
  **moduł dodany w Studiu → zapis → `load_project` → `build_project_view`
  → `ModbusDriver.configure` → emulator ADA-16 pod adresem 21 na
  wirtualnej magistrali dostaje nastawy** (`accepted`, `applied` równe
  obrazowi nastaw); fronty z `front` modułu (niebieska RGB1 z odczytu),
  moduł bez odczytu cały „nie wiadomo".
- `test_module_discovery.py` (5): `silent` dopiero po zakończeniu
  i tylko w zakresie; `foreign` i `legacy`; `type_mismatch` słowami;
  zakładka renderuje wynik i dodaje znaleziony moduł jednym ruchem
  (karta KARIS-8 @7 z ośmioma punktami), nie dodaje dwa razy ani karty
  bez IDENT; **od końca do końca**: prawdziwy `ModbusDriver` na
  `VirtualBus` z emulatorami za wirtualnym sterownikiem HTTP
  (`tests/_virtual_controller.py`), Studio startuje sweep przez REST
  i odpytuje status — `ok` 1, `silent` 3, `foreign` 7, `ok` 9 (stara
  karta).
- `test_core_board_panel.py` (6): nastawy do `project.core`; reguły RGB
  CORE konfigurowalne; bez odczytu wszystko „nie wiadomo" i puste;
  **obraz na żywo z prawdziwego `CoreBoardService` na `FakeBackend`**
  (RUN = D203 świeci, „kopany: tak", temperatura z odczytu), LP5012 bez
  odczytu → RGB „nie wiadomo”, reszta zostaje; błąd czujnika jako wiersz
  alarmów, brak wartości = „brak odczytu"; sondowanie tylko przy
  podglądzie na żywo.
- `test_connect_panel.py` (5): profile = profile runtime, BLOCKED —
  MISSING SOURCE na stronie, żadnego wymyślonego profilu; urządzenie
  z adresem wg protokołu (TCP i RTU) w `connect_section`; nieznany profil
  i wspólny port szeregowy jako kontrole z nawigacją; **hasła i tokeny
  (także w URL) nie trafiają do pliku**; stan i odczyty ze sterownika
  z uwagą o `connect.local.json`, profile sterownika dołożone, nie
  zamienione.
- `test_energy_panel.py` (5): limity = `LIMITS` runtime (zakresy spinów
  i podpowiedzi); **nastawa zapisana w Studiu → plik → `energy_section`
  → `normalize()` runtime → `EnergyManager.configure()` ma tę wartość**
  (rezerwa 35 %, limit poboru 8000 W, odbiór z harmonogramem i warunkiem);
  odmowa runtime pokazana jego słowami i jako błąd Sprawdź projekt, sekcja
  wyłączona = nic; odbiory z domyślnymi runtime; podgląd na żywo
  z powodami silnika, Studio nie wysyła żadnego POST poza heartbeatem
  wymuszeń.
- `runtime/epw_os/tests/test_core_board_api.py` (2) i rozszerzony test API
  w `test_two_buses_and_modules.py` (pole `front`).
- Zrzuty (obejrzane): `docs/screenshots/stage_d/assembly_modules.png`
  (fronty na żywo, zakładka ADA-16 z impulsem 300 ms z Q1 i ON po utracie
  z KM1), `assembly_karis_missing_signal_type.png` (siedem czerwonych
  kanałów), `discovery_mismatch.png` (ADA1 zgodny, SEC1 i K1 NIE
  ODPOWIADAJĄ, KARIS-8 @7 obcy, ELA1 @9 stara karta zgodna),
  `core_board_live.png` (front CORE z odczytu, pomiary, brak alarmów),
  `connect.png` (PV1 ONLINE, MET1 OFFLINE, BLOCKED na stronie, 3450 W),
  `energy.png` (limity z runtime, sekcja przechodzi sprawdzenie).

### Pełne zestawy po D (z korzenia repo, Python 3.12.10, przypięte wersje)

| zestaw | wynik |
|---|---|
| `shared/tests` | 257 passed |
| `studio/shell` (cały katalog) | 372 passed (343 + 29 nowych) |
| `studio/logic` | 2319 passed, 1 skipped |
| `runtime/epw_os/tests` | 2019 passed, 334 skipped, 3 failed — te same trzy tylko-Windows (`pty`, `comm_signals`, `safety_kernel`), patrz „Znane tło" |
| `runtime/gui_smoke` | 158 passed |
| `test_pinned_versions_are_what_is_installed.py` | 6 passed |

### Zmienione istniejące testy i dlaczego

Żaden istniejący test nie został zmieniony ani osłabiony. Kontrola 18
dostała cel „buses" zamiast „cards" właśnie dlatego, żeby
`test_sec_project_checks::test_the_same_address_on_the_other_bus_is_not_reported`
(karty na B bez skonfigurowanej B, `target == "cards"` puste) został
prawdziwy bez dotykania — i dlatego, że to magistrala jest do naprawy.

### Czego nie zrobiłem w D i dlaczego

- **Profile EPW Connect prawdziwych urządzeń** — BLOCKED — MISSING SOURCE,
  brak dokumentacji producentów; strona mówi to wprost.
- **Kalibracja KARIS-8 jako procedura na sprzęcie** — BLOCKED, wymaga
  modułu i firmware; stan AI „nieskalibrowany" (4) jest pokazywany jako
  odczyt (podpowiedź diody kanału), nie ustawiany.
- Brak `GOAL_EPW_do_konca.md` w repozytorium (patrz „Otwarte pytania").

## Rozszerzenie H — diody świecą naprawdę (2026-12-30, druga maszyna)

Wymaganie: *to, co widzę fizycznie w szafie, ma być na monitorze w tym
samym czasie i w tym samym kolorze.* Dotąd `front_view.py` rysował każdą
diodę RGB jednym stałym kolorem (`_LIT["RGB"]`) — trzy stany były dobre,
koloru nie było.

**Dlaczego kolor nie jest liczony u nas.** Rejestry diod (710+, 1100+) niosą
*regułę*; kolor w danej chwili wylicza moduł z reguły, stanu taga i własnej
fazy migania. Odtwarzanie tego po naszej stronie rozjechałoby fazę w kilka
sekund i ekran mrugałby w swoim rytmie — podróbka. Dlatego:

- **Kontrakt dla firmware** (`shared/docs/MODULE_REGISTER_MAP.md`, rozdział
  „OBRAZ DIOD, FC4, 1300+", **PROPOSED — NOT IMPLEMENTED**): słowo diod
  RUN/ERR, liczba diod, po dwa słowa koloru i poziomu na każdą diodę
  kolorową (4 ogólne, potem AI1–8 KARIS / linie 1–24 SEC). Czytany co
  obieg, po wysłaniu reguł. Kod: `LEDS_*`, `ModuleSpec.leds_block`,
  `decode_led_image()`, `led_image_slot()`.
- **Sterownik** (`ModbusDriver._read_leds()`) czyta blok i raportuje go
  (`led_image()`, `GET /api/v1/modules`: `leds`, `traffic`); moduł bez
  bloku → `leds = None` i ponowne pytanie po 30 s.
- **Ekran** (`front_view.led_states_from_module()`): `LedState.colour`
  z odczytu; reguła **nie jest argumentem** tej funkcji (test sprawdza
  sygnaturę). Poziom 0 = zgaszona. Dioda RGB w stanie ON bez koloru jest
  odrzucana przez `set_states()`. `_LIT["RGB"]` nie istnieje.
- **CORE**: usługa płyty czyta co sekundę piny diod i rejestry LP5012
  **z powrotem** (`HardwareBackend.read_leds()/read_rgb()`,
  `CoreBoardService.led_image()`), ekran rysuje odczyt, nie zamiar; pin
  mówiący co innego niż zamiar jest widoczny. Nieudany odczyt = cały
  front „nie wiadomo" (poprawka znaleziona testem: pierwszy szkic zostawiał
  stary kolor LP5012 po nieudanym odczycie pinów). Bez kopania WD_KICK —
  „nie wiadomo", bo płytka przejmuje diody. To zamyka pytanie
  „cały front CORE jest nie wiadomo" z listy niżej.
- **Wnioskowane, nie odczytane** (`LedState.inferred`, przerywana obwódka,
  dopisek w legendzie, tłumaczenia w 7 językach): TX/RX jako „ruch na
  magistrali według odpytywania" (prawdziwe mruganie w milisekundach jest
  nie do odwzorowania i nie jest udawane); 24V / zła polaryzacja — świecą
  wprost z szyny (README renderów), więc z pomiaru napięcia, z faktu
  odpowiedzi modułu i z bitów COM; na CORE RUN z faktu kopania, 24V/5V
  z pomiarów szyn. Każda dioda na każdym froncie ma teraz źródło —
  test pilnuje, żeby lista wnioskowanych była dokładnie ta i nie rosła.
- **Emulatory** (`tools/device_emulation.py`) publikują obraz diod
  z własną fazą migania (`effect_level()`); kolory diod kanałowych
  (zielony/bursztyn/czerwony/ciemny) są **założeniem atrapy**, nie
  kontraktem.

### Opis frontów przeciwko renderom

Gałąź `origin/feature/sprzet-i-mapa-rejestrow` **scalona do tej**
(`git merge`, bez konfliktów; poza `hardware/` dokłada tylko
`shared/docs/generate_register_table.py`, `MAPA_REJESTROW_EPW.xlsx`,
wiersz README i wpis CHANGELOG — żadnego kodu programów). Rendery:
`hardware/PODGLAD/FRONTY/`. Różnice między opisem a renderami —
**poprawiony opis, nie render**:

| co | opis mówił | render / płytka mówi | zrobione |
|---|---|---|---|
| rewizje frontów | A / C / A / A | FRONT01 **B.2**, FRONT02 **C.2**, FRONT03 **A.2**, FRONT04 **A.2** (`hardware/README.md`) | poprawione; test wymaga dokładnie tych |
| diody AI1–AI8 KARIS-8 | kolor „UNKNOWN", stan z rejestru stanu AI | **diody RGB** (`diody.json`, rodzaj „RGB") | kolor z obrazu diod, stan AI tylko w podpowiedzi |
| diody linii 1–24 SEC | kolor „UNKNOWN", ON = linia dozorowana | **diody RGB** | jak wyżej |
| 24V, ZŁA POLARYZACJA | odczyt z bloku NAPIĘCIA (jak zmierzone) | świecą sprzętowo, firmware ich nie widzi (README renderów) | wnioskowane, tak rysowane |
| RUN / ERR | bity 0 i 7 słowa stanu | dioda sterowana przez firmware — co ją zapala, wie moduł | słowo diod 1300 w kontrakcie |
| CORE: 18 diod bez źródła | „nie wiadomo na zawsze" | diody sterowane z EPW OS (NET, STUDIO, TEMP, ALARM, BUS A/B, RGB) | odczyt z powrotem |

Zgodne z renderami (sprawdzone testem przeciwko `diody.json`): oznaczenia
D2xx, liczby diod (18 / 43 / 18 / 34), kolory diod jednokolorowych,
kolejność lewo-prawo w rzędach i góra-dół rzędów, numery płytek. Napisy
grup (`DI 1-8`, `DO 9-16`, `LINIE 1-12`) są liczone z płytki, jak dotąd.
EPM: bez wpisu, zgodnie z decyzją; na renderze ma 8 diod RGB + 5 stanu +
polaryzację — zapisane tu na później.

### Czym udowodnione

- `shared/tests/test_led_colours_from_module.py` — 17 testów: dioda bez
  odczytanego koloru jest „nie wiadomo", nie w kolorze domyślnym; kolor
  na ekranie pochodzi z odczytu, nie z reguły (sygnatura + wartość);
  poziom 0 = zgaszona; ON bez koloru odrzucone; TX/RX i diody zasilane
  z szyny wnioskowane i tak oznaczone; CORE z odczytu, nie zamiaru; bez
  kopania i po nieudanym odczycie — nie wiadomo; opis frontu = render
  (oznaczenia, rodzaje, kolejność) dla czterech modułów; liczba diod
  kanałowych = liczba kanałów.
- `runtime/epw_os/tests/test_led_colours_runtime.py` — 8 testów na
  wirtualnej magistrali i atrapie płyty: sterownik raportuje kolor, który
  moduł pokazuje, także gdy moduł pokazuje CO INNEGO niż reguła; dioda
  BLINK czytana w obu połowach okresu modułu; moduł bez bloku 1300+ →
  „nie wiadomo", nie kolor reguły; wskaźnik ruchu gaśnie dla milczącego
  modułu; strona rysuje z odczytów; CORE z pinów czytanych z powrotem
  (pin ≠ zamiar → ekran = pin); bez kopania / po nieudanym odczycie —
  nie wiadomo; bez usługi płyty — cały front nie wiadomo.
- Zrzuty, obejrzane: `docs/screenshots/stage_h/device_network_readings.png`
  (ADA1 z czterema różnymi kolorami z modułu, K1 z zielonym i bursztynowym
  AI, ADA2 bez bloku diod — RGB/RUN/ERR ze znakiem zapytania, CORE
  z odczytu, obwódki wnioskowanych) i `device_network_silent_and_mismatch.png`
  (K1 milczy — BRAK POŁĄCZENIA i wszystko „nie wiadomo"; na CORE pin BUS A
  czyta się jako zgaszony, a ALARM jako zapalony wbrew zamiarowi — ekran
  pokazuje pin). Widok w Studiu — etap D, z tej samej implementacji.

### Zmienione istniejące testy i dlaczego

- `test_front_view.py`: „dioda bez źródła" — w katalogu nie ma już takiej,
  więc test buduje ją ręcznie (reguła obowiązuje); dochodzi „wnioskowanej
  nie da się ustawić jak odczytu"; lampy stanu z słowa diod, nie słowa
  stanu; linie SEC z koloru; 24V jako wnioskowane; nowa sygnatura
  `led_states_from_module(model, image, voltages, leds, traffic)`.
- `test_module_fronts.py`: zbiór diod bez źródła = pusty, zbiór
  wnioskowanych dokładnie wyliczony; źródła z `LED_SOURCES`; sloty obrazu
  diod; rewizje B.2/C.2/A.2/A.2.
- `test_device_network_page.py`: TX/RX bez odczytu „nie wiadomo", z odczytem
  wnioskowane; CORE „bez usługi płyty" zamiast „na zawsze".
- `test_core_board.py` bez zmian (12 zielonych) — atrapa zwraca to, co
  zapisano, dopóki test nie każe inaczej.

## Etap E — przyciski w synoptyce (2026-12-30, druga maszyna)

Przycisk na ekranie synoptycznym (`scada.push_button`) dostał drugą rolę.
Do tej pory pisał jeden bit WE logiki. Teraz może zamiast tego nieść
**działanie alarmowe** na strefie albo linii: uzbrój, uzbrój nocą, rozbrój,
zablokuj linię, odblokuj linię, rozpocznij test, zakończ test, wycisz
sygnalizator. Jeden przycisk robi jedno z dwojga; gdy ma i bit, i
działanie, wykonuje działanie, a „Sprawdź projekt” to zgłasza.

Słownik jest jeden dla Studia i panelu: `shared/alarm_buttons.py`. Nazwy
działań to nazwy komend ADA Secure z `module_catalog.SEC_CMD_NAMES`
(ARM_FULL, ARM_NIGHT, DISARM, BYPASS_LINE, UNBYPASS_LINE, WALK_TEST_START,
WALK_TEST_STOP, SILENCE), więc z modułem `ADA-SEC` w projekcie przycisk prosi
dokładnie o to, co moduł umie wykonać.

### Droga kliknięcia (runtime)

`SynopticScreenWidget` → `PageSynoptic.press_alarm_button()` →
`IntrusionManager.request_action()` → metoda, którą od zawsze woła strona
alarmu (`arm_zone` / `disarm_zone` / `bypass_line` / `start_walk_test` /
`stop_walk_test` / `silence`) → z modułem `ADA-SEC`:
`_delegate_to_module()` → `SecModuleAuthority.request()` →
**`CommandManager.request_command_ex("<karta>.SEC", "<działanie>")`**.
Panel nie zmienia stanu alarmu ani nie pisze żadnego wyjścia. Bez modułu
decyduje system alarmowy w oprogramowaniu, tą samą ścieżką co ze strony
alarmu, z tymi samymi poziomami, użytkownikami i wpisami do dziennika.

Co jest nowe, to **odpowiedź**: `request_action()` zwraca `ActionResult`
z powodem każdej odmowy. Dotąd `disarm_zone()`, `bypass_line()` i reszta
oddawały samo `False`; powód modułu (`_delegate_to_module`) ginął. Teraz
`_delegate_to_module()` zapamiętuje ostatnią odpowiedź modułu, a ścieżka
programowa nazywa swoje odmowy wprost („Zone 'Parter' is already disarmed”,
„Line 'Drzwi' is already bypassed”, „No zone is in alarm”, „Unknown zone”,
„Access denied - Engineer level or higher required.”). Odmowa bez słów nie
istnieje.

Zasady przycisku na panelu:
- poziom jak na stronie alarmu: Operator uzbraja, rozbraja i wycisza,
  Engineer blokuje linię i prowadzi test; za niski poziom = `deny_access`
  bez żadnego żądania;
- najpierw pytanie „Uzbrój: Parter?” (`QMessageBox`), potem żądanie;
- uzbrojenie przy otwartej linii: `arm_zone()` odpowiada
  `needs_confirmation` z listą linii → ten sam `ArmConfirmPopup` co na
  stronie alarmu → `force=True` dopiero po „tak”;
- odmowa: okno „Żądanie alarmowe odrzucone” z działaniem, celem i powodem;
- kto: `access_manager.current_actor()` / `current_user_id()` jak na stronie
  alarmu, więc dziennik i `CommandManager` dostają osobę, nie poziom;
- nasadka świeci z tagu stanu (`Security.Zone.<id>.State` dla uzbrój /
  rozbrój, `WalkTestActive` dla testu, `Security.System.SirenActive` dla
  wycisz). Blokada linii nie ma tagu w systemie programowym, więc jej
  nasadka pozostaje ciemna i nie jest „na żywo” — ta sama zasada co przy
  diodach frontów: bez źródła nie ma światła.

### Studio

- `project_panels.push_button_action()` i rozszerzenie kontroli 12:
  działanie, którego panel nie zna (błąd, z listą dozwolonych); strefa /
  linia, której nie ma w dziale Alarm (błąd); przycisk alarmowy z bitem
  (ostrzeżenie: bit nie zostanie zapisany). Przycisk alarmowy nie jest już
  „przyciskiem bez bitu”.
- Edytor synoptyki (TypeScript): w grupie „Przycisk” pole „Działanie”
  (bit albo jedno z ośmiu działań), pole „Strefa (id)” / „Linia (id)”
  wg rodzaju działania, nota, że na panelu kliknięcie pyta i idzie jako
  żądanie. `bindings.command.action` / `.target` w typie obiektu. Podgląd
  panelu w Studiu **nie przekazuje** przycisku alarmowego do sterownika
  (`pushButtonCommands` → `[]`): Studio konfiguruje i podgląda, nie
  uzbraja. Nasadka w podglądzie nie udaje stanu.
- Tłumaczenia pl/en: 17 kluczy `pages.synoptic.alarm_*` w runtime,
  4 komunikaty `validation.msg_alarm_button_*` w Studiu, 16 kluczy
  `push_button.*` w edytorze. Pomoc panelu `mv_synoptic.md` (pl/en):
  rozdział „Przyciski alarmowe”.
- Format projektu: żadnego nowego pola w `projekt.epw` — przycisk to
  obiekt ekranu w osadzonym dokumencie synoptyki, a dwa nowe klucze w
  `bindings.command` stary czytnik pomija. `shared/addressing.py`
  nietknięty, `safety_kernel.py` nietknięty.

### Czym udowodnione

`runtime/epw_os/tests/test_synoptic_alarm_buttons.py` (9 testów):
- `test_a_click_with_an_ada_sec_module_is_a_request_through_the_command_manager_and_writes_nothing`
  — kliknięcie „UZBRÓJ” z kartą ADA-SEC daje dokładnie jedno
  `request_command_ex("SEC1.SEC", "ARM_FULL", user="Jan Kowalski", source="GUI")`,
  stan strefy lokalnie bez zmian, wpis `SEC_MODULE_REQUEST` w dzienniku;
  blokada linii od Engineera tą samą drogą.
- `test_a_request_the_command_manager_blocks_is_shown_with_the_managers_reason`
  — `CommandManager` odpowiada BLOCKED „Platform Safety: training mode”,
  żądanie zostało złożone (nie odrzucone przed nim), okno odmowy zawiera
  ten powód, działanie i nazwę strefy. **To jest dowód etapu.**
- `test_a_user_level_session_is_denied_before_any_request_and_a_bypass_needs_an_engineer`
  — poziom User: `deny_access(Operator, …)`, zero żądań; Operator przy
  blokadzie linii: `deny_access(Engineer, …)`; `request_action()` sam
  odmawia z powodem poziomu.
- `test_without_a_module_the_software_path_arms_asks_about_an_open_line_and_names_its_refusals`
  — otwarte drzwi (`SEC1.DI.1 = False`): `needs_confirmation` z `["L1"]`,
  nic nie uzbrojone przed odpowiedzią, `ArmConfirmPopup` dostaje nazwę
  strefy i linii; potem każda odmowa ścieżki programowej ma słowa
  (drugie rozbrojenie, druga blokada, test bez testu, wyciszenie bez
  alarmu, nieznana strefa / linia / działanie).
- `test_present_object_reads_the_action_and_lights_the_cap_from_the_zone_state_tag`
  — nasadka z tagu stanu, ciemna bez tagu i przy złej jakości, blokada
  linii nigdy „na żywo”, działanie wygrywa z bitem.
- `test_the_widget_hands_the_click_to_the_page_with_the_action`,
  `test_a_declined_confirmation_sends_nothing`,
  `test_a_project_without_an_alarm_system_tells_the_button_so`,
  `test_the_vocabulary_is_one_for_studio_and_the_panel_and_the_texts_exist_in_both_languages`.

`studio/shell/tests/test_alarm_buttons_studio.py` (6 testów): komunikaty
kontroli projektu słowo w słowo po polsku i po angielsku dla nieznanego
działania, nieznanej strefy, nieznanej linii i bitu na przycisku
alarmowym; poprawne przyciski milczą, przycisk bitowy zachowuje własne
kontrole; projekt bez stref zgłasza każdy przycisk strefowy, „wycisz” bez
celu nie; słowniki edytora mają osiem działań w obu językach, a
`previewSlice.ts` tę samą listę.

`studio/synoptic/src/tests/push-button.test.ts` (+3): osiem działań z
rodzajem celu i etykietą w obu językach, odczyt `action`/`target`,
podgląd nie przekazuje nic.

Zrzuty (obejrzane): `docs/screenshots/stage_e/synoptic_alarm_buttons.png`
(cztery przyciski alarmowe i jeden bitowy, nasadka „UZBRÓJ PARTER” świeci
po uzbrojeniu), `alarm_request_refused.png` (okno odmowy z powodem z
`CommandManager`), `alarm_confirm.png` (pytanie przed żądaniem).

### Pełne zestawy po E (z korzenia repo, Python 3.12.10, przypięte wersje)

| zestaw | wynik |
|---|---|
| `runtime/epw_os/tests` | 2028 passed, 334 skipped, 3 failed — te same trzy co zawsze na Windows (`pty`, dwa od rozdzielczości zegara), opisane w „Znane tło” |
| `runtime/gui_smoke` | 158 passed |
| `shared` | 257 passed |
| `studio/shell` (cały katalog) | 378 passed (372 + 6 nowych) |
| `studio/logic` | 2319 passed, 1 skipped |
| Synoptic `npm run lint` / `npm test` / `npm run build` | lint czysty, 1466 testów (1463 + 3), build czysty |
| `test_pinned_versions_are_what_is_installed.py` | 6 passed |

### Zmienione istniejące testy i dlaczego

Żadnego. Nowe zachowanie siedzi obok starego: przycisk bez `action` jest
dokładnie tym, czym był.

### Czego nie zrobiłem w E i dlaczego

- Potwierdzenie z panelu dotykowego używa `QMessageBox.question`, nie
  `ConfirmationPopup` aparatów — tamten popup mówi o stanach OPEN/CLOSED
  aparatu, które dla strefy nie mają sensu. Jeśli ma być jeden wygląd,
  to osobne, małe zadanie.
- Przycisk alarmowy w panelu przeglądarkowym (etap 4) — nie ruszałem;
  panel webowy nie rysuje ekranów synoptycznych.
- Nic nie jest sprawdzone na sprzęcie: moduł `ADA-SEC` odpowiada tylko
  w teście atrapą `CommandManager`; zapis Modbus do rejestrów 400–403 i
  symulator `ADA-SEC` to etap F.

## Etap F — próba na symulatorze (2026-12-30, druga maszyna)

Etap C zostawił dwie dziury, nazwane wtedy wprost: żądanie do modułu
`ADA-SEC` kończyło się w `CommandManager`, bo **nie było zapisu Modbus do
rejestrów 400–403**, a `apply_module_image()` nikt nie wołał cyklicznie.
Etap F je zamyka i dokłada symulator, żeby cała droga — projekt ze Studia,
sterownik, przycisk na synoptyce, moduł — dała się przejść bez sprzętu.

### Co powstało

**Sterownik Modbus** (`drivers/modbus_driver.py`):
- karta `ADA-SEC` jest odpytywana jak każdy moduł (IDENT, nastawy z CRC,
  OBRAZ 1000–1040), a do tego czyta **blok żądań 400–403** co obieg
  i oddaje cały obraz zdarzeniem `sec_module_image(karta, słowa)`;
- 24 linie stają się tagami `<karta>.DI.<n>`: styk z typu linii i stanu
  (NC: SECURE = zamknięty; NO: VIOLATED = zamknięty); TAMPER / SHORT /
  PRZERWA = zła jakość, bo to nie jest odczyt styku;
- zapis tagu `Security.Module.<karta>.CommandRequest` to **jeden FC16
  400–402** ze słowami, o które sterownik pyta `sec_request_reader(karta)`
  (kod, argument, sekwencja). Sterownik nie zna treści żądania — przenosi
  to, co `SecModuleAuthority` przygotował po przejściu przez
  `CommandManager`;
- milczenie karty `ADA-SEC` = zdarzenie `sec_module_link_lost`, pełny
  powrót z pierwszym obrazem.

**`SecModuleAuthority`**: `request()` odkłada `(kod, argument, sekwencja)`
jako `outgoing_request()` zanim zawoła `request_command_ex()` — żadnych
tagów pomocniczych na magistrali; `apply_module_image()` czyta słowa 402
i 403 i kończy żądanie według odpowiedzi modułu: ACCEPTED → tag
`LastRequestResult`, każda odmowa (`REFUSED_NOT_READY`,
`REFUSED_UNKNOWN`, `REFUSED_LOCAL`) → wpis `SEC_MODULE_REFUSED` w dzienniku,
tag z nazwą odmowy, **zero zmian lokalnych i żadnego alarmu rozbieżności**.
Stan systemu nadal wyłącznie z 1003.

**`EPWCore`**: subskrybuje oba zdarzenia, podaje sterownikom
`sec_request_reader`, a definicje komend `<karta>.SEC` kieruje do
sterownika tej magistrali, na której karta siedzi (`_driver_id_for_card`).
`IntrusionManager.request_action()`: z modułem jako autorytetem także
WALK_TEST_START / WALK_TEST_STOP / SILENCE idą prosto do modułu (dotąd
ścieżka programowa odmawiała „No zone is in alarm”, bo lokalnie alarmu
nie ma — alarm jest w module).

**Symulator** (`tools/device_emulation.SecEmulator`, `tools/modbus_sim.py
--emulate 3:ADA-SEC`): 24 styki (domyślnie zamknięte), typ i strefa
linii z nastaw, strefy z 364–387, żądania wykonywane **przy zmianie
sekwencji** w 402, odpowiedź w 403, uzbrojenie odmówione przy otwartej
niezablokowanej linii albo w rozgrzewaniu, blokada linii gaśnie z
rozbrojeniem, alarm i sygnalizator z pilnowania linii, `local <unit>
on|off` = klawiatura trzyma system (każde żądanie REFUSED_LOCAL),
`contact <unit> <linia> open|close`. Obraz 1003–1040 włącznie z diodami
linii.

**Dokument**: `MODULE_REGISTER_MAP.md` — blok 400–403 opisany jako
kontrakt (PROPOSED — NOT IMPLEMENTED), trzy wiersze „Co robi EPW OS” dla
`ADA-SEC`, polecenia symulatora, i nowa pozycja „Do potwierdzenia” —
sprzeczność bitów flag 1004 (niżej).

### Czym udowodnione

`runtime/epw_os/tests/test_sec_simulator_trial.py` (4 testy, wirtualna
magistrala TCP z `SecEmulator`):
- `test_the_project_is_one_studio_accepts` — projekt próby (karta `SEC1`
  `ADA-SEC` adres 3, 24 punkty, strefy PARTER / GARAŻ, linie NC / NC / NO,
  ekran z przyciskami UZBRÓJ / ROZBRÓJ) przechodzi czytnik formatu bez
  ostrzeżeń i kontrolę projektu Studia bez błędów. **DOWÓD 1**.
- `test_settings_reach_the_module_and_its_image_comes_back_as_tags` —
  nastawy wyliczone z projektu lądują w module (typy linii, strefy,
  `link_loss` = 6 × 100 ms), obraz wraca jako tagi: linia NO z zamkniętym
  stykiem to VIOLATED (mówi moduł, nie sterownik), otwarte drzwi → VIOLATED,
  sabotaż → `Line.2.State = TAMPER`, DI złej jakości, flaga alarmu; cisza
  modułu → każdy tag BAD, `LinkOk = False`, `SEC_MODULE_LINK_LOST`
  w dzienniku; powrót → GOOD. **DOWÓD 4**.
- `test_the_controller_asks_the_module_and_reads_what_it_decided` — pełny
  `EPWCore` z pliku projektu: UZBRÓJ to dokładnie jeden FC16 401–403
  (adresy 1-based na magistrali) z kodem 1, strefą 1 i sekwencją; moduł
  uzbraja, `SystemState = ARMED`, `LastRequestResult = ACCEPTED`,
  `Discrepancy = False`, a **stan strefy w oprogramowaniu zostaje
  DISARMED** — autorytetem jest moduł. Otwarte drzwi na uzbrojonej strefie:
  alarm i sygnalizator w module, EPW OS to czyta; WYCISZ i ROZBRÓJ przez
  moduł. **DOWÓD 3**: uzbrojenie przy otwartych drzwiach — `CommandManager`
  przepuszcza, moduł odmawia `REFUSED_NOT_READY`, tag mówi to samo,
  `_pending` pusty, nic nie uzbrojone; po BYPASS linii 1 uzbrojenie
  przyjęte, `BypassedLines = "1"`; klawiatura trzyma system →
  `REFUSED_LOCAL`, stan bez zmian. **DOWÓD 6**: kliknięcie przycisku
  ROZBRÓJ na `PageSynoptic` zbudowanej na prawdziwym rdzeniu kończy się
  komendą DISARM w module i stanem DISARMED w tagach; blokada linii
  zgasła z rozbrojeniem, więc kolejne UZBRÓJ przy wciąż otwartych drzwiach
  moduł znowu odmawia (to był błąd pierwszej wersji testu, nie emulatora).
  **DOWÓD 5**: restart sterownika przy uzbrojonym module — zero żądań,
  zero drugiego zatwierdzenia nastaw, `ARMED` odczytane z modułu.
- `test_the_simulator_cli_knows_the_module_and_its_prompt_commands` —
  `--emulate 3:ADA-SEC` buduje `SecEmulator`, polecenia `contact` i `local`
  działają z wiersza poleceń, pomoc je wymienia.

Istniejące zestawy modułu i przycisków (`test_sec_module_authority`,
`test_two_buses_and_modules`, `test_led_colours_runtime`,
`test_synoptic_alarm_buttons`, `test_intrusion_manager`) przechodzą bez
zmian — w szczególności test etapu C, że żądanie rozbrojenia nie dotyka
żadnego wyjścia, przeszedł **nietknięty** po przeprojektowaniu na
`outgoing_request()` (pierwsza wersja publikowała słowa żądania jako tagi
i ten test ją odrzucił).

### Pełne zestawy po F (z korzenia repo, Python 3.12.10, przypięte wersje)

| zestaw | wynik |
|---|---|
| `runtime/epw_os/tests` | 2032 passed, 334 skipped, 3 failed: `pty` i `safety_kernel` (Windows, „Znane tło”) oraz `test_software_commissioning…studio_sends_the_project` — **mój wyciek**: pierwsza wersja `test_the_project_is_one_studio_accepts` przestawiała język Studia na polski i go nie oddawała; poprawione w tym samym commicie (`try/finally` przywraca język), para testów przechodzi razem (5 passed) |
| `runtime/gui_smoke` | 158 passed |
| `shared` | 257 passed |
| `studio/shell` (cały katalog) | 378 passed |
| `studio/logic` | 2319 passed, 1 skipped |
| Synoptic (TypeScript) | nietknięty w F — stan z E (lint czysty, 1466 testów, build czysty) |
| `test_pinned_versions_are_what_is_installed.py` | 6 passed |

### Zmienione istniejące testy i dlaczego

Żadnego.

### Czego nie zrobiłem w F i dlaczego

- **Nic na sprzęcie.** `SecEmulator` odpowiada tak, jak mapa rejestrów
  każe; firmware nie istnieje. Blok 400–403 to kontrakt
  PROPOSED — NOT IMPLEMENTED.
- **Bity flag alarmu 1004 (2–6) są sprzeczne** między
  `MODULE_REGISTER_MAP.md` a `module_catalog.SEC_ALARM_*`. Emulator używa
  tylko bitów 0 i 1, które się zgadzają. Nie rozstrzygałem — pytanie niżej.
- Emulator czyta linie EOL / 2EOL jak NC (zwarcie i przerwa tylko przez
  `set_line_state`), rozgrzewanie jest statyczne (`warmup_remaining`
  ustawiane ręcznie). Wystarcza na próbę, nie udaje modułu.
- Zrzutów dla F nie ma: próba jest w logu testu, a ekrany są te same co
  w E (`docs/screenshots/stage_e/`).

## Etap G — czarna skrzynka i odtwarzanie (2026-12-30, druga maszyna)

Jeden mechanizm na „stan wszystkich tagów w chwili T”, trzy wyjścia z
niego: suwak czasu na synoptyce, REST API i plik zrzutu.

### Co powstało

**`core/black_box.py`** — `BlackBox` na rdzeniu (`EPWCore.black_box`,
start po historianie, stop przed nim):
- przy starcie **linia bazowa**: wartość, jakość i znacznik czasu każdego
  tagu, jaki `TagManager` wtedy trzyma; dalej każda zmiana z tego samego
  zdarzenia `tag_changed`, które czyta historian — **bufor kołowy** na
  100 000 zmian. Gdy się zapełni, najstarsze zmiany są składane do linii
  bazowej, więc początek dostępnego czasu przesuwa się, a odpowiedź
  zostaje dokładna dla każdej chwili wciąż w zakresie;
- `state_at(T)` → `TagSnapshot`: obiekt z `get_tag()` / `get_value()` /
  `list_tags()` jak `TagManager`, tylko do odczytu (nie ma `update_tag`,
  nie ma `publish_*`). Chwila sprzed zakresu = linia bazowa, po zakresie
  = stan najnowszy, nigdy wyjątek;
- `Recording` to wspólna podstawa bufora i pliku: `dump()` zapisuje linię
  bazową i zdarzenia jako jeden JSON (`EPW_BLACKBOX`, schemat 1) **atomowo**
  (plik tymczasowy + `os.replace`), do `<repo>/blackbox/` (gitignore),
  zachowując 20 ostatnich plików; `BlackBox.load(path)` daje `Recording`
  z tym samym `state_at()`;
- **alarm zrzuca sam**: `alarm_triggered` → zrzut w osobnym wątku, nie
  częściej niż raz na 60 s (pominięte liczone w `status()`), nigdy nie
  przerywa ścieżki alarmu; każdy zrzut to wpis `BLACKBOX_DUMP` w dzienniku
  z osobą albo `SYSTEM`.

**Synoptyka** (`gui/synoptic/page_synoptic.py`, `screen_widget.py`):
- pasek „Odtwarzanie” pod wyborem ekranu: przycisk przełączany, suwak
  co 1 s po zakresie czarnej skrzynki, czas, przycisk „Zrzut czarnej
  skrzynki”; ukryty na rdzeniu bez skrzynki; pusty zakres = komunikat,
  nie suwak;
- w odtwarzaniu `SynopticScreenWidget.set_replay(snapshot)` podmienia
  **źródło tego samego `TagReader`** — `present_object()` rysuje
  przeszłość dokładnie tą drogą, którą rysuje teraźniejszość (te same
  symbole, kolory, jakości), żadnej drugiej implementacji;
- **sterowanie nieaktywne**: każda prezentacja ma `commandable = False`,
  widget nie emituje kliknięcia, strona odrzuca je raz jeszcze na wejściu
  `_on_object_clicked()`; żółty pasek „ODTWARZANIE <czas> - sterowanie
  nieaktywne” rysowany nad wszystkim, w pikselach okna, więc żaden ekran
  go nie zakryje; komunikat w pasku stanu;
- „Na żywo” (to samo naciśnięcie) wraca do `TagManager`; przeładowanie
  projektu także wychodzi z odtwarzania;
- zrzut z panelu: Operator (`deny_access` poniżej), wpis do dziennika
  z nazwą osoby, okno z liczbą zdarzeń i ścieżką.

**REST** (`backend/blackbox_api.py`, zamontowany w `api.py`):
`GET /api/v1/blackbox` (stan: zakres, zdarzenia, tagi, pliki),
`GET /api/v1/blackbox/state?at=` (każdy tag w chwili `at`, bez `at` —
najnowsza; **ten sam `TagSnapshot`, który rysuje suwak**),
`POST /api/v1/blackbox/dump` (Operator, dziennik z nazwą). Czytelnik na
odczytach jak wszędzie od etapu 4; test „każda trasa 401 bez logowania”
objął trzy nowe trasy, a lista routerów, które muszą być zamontowane,
dostała `blackbox_api.py`.

**Teksty**: 10 kluczy `pages.synoptic.replay_*` pl/en, rozdział
„Odtwarzanie (czarna skrzynka)” w pomocy `mv_synoptic.md` pl/en.
`.gitignore`: `/blackbox/`, `runtime/blackbox/`.

Format `projekt.epw` nietknięty (skrzynka to dane runtime, nie
projektu), `shared/addressing.py` i `safety_kernel.py` nietknięte,
żadnej nowej zależności. `CommandManager` nie ma tu nic do roboty, bo
odtwarzanie **niczego nie wysyła** — i to jest test, nie deklaracja.

### Czym udowodnione

`runtime/epw_os/tests/test_black_box.py` (8 testów):
- `test_state_at_gives_the_value_and_quality_a_tag_had_at_that_moment`
  — przed pierwszą zmianą linia bazowa; w środku dokładnie wartość,
  jakość BAD i znacznik tamtej zmiany; zmiana po T nie wchodzi, zmiana
  dokładnie w T wchodzi; migawka nie ma `update_tag`; poza zakresem
  przycięcie; po `stop()` nic nie przybywa.
- `test_the_ring_buffer_folds_the_oldest_changes_into_the_baseline_and_stays_exact`
  — pojemność 100, 255 zmian: w buforze ≤ 100, początek zakresu
  przesunięty, a dla początku, środka i końca zakresu wartości obu tagów
  zgadzają się co do zmiany.
- `test_a_dump_is_one_atomic_json_file_that_loads_into_the_same_state`
  — jeden plik, bez `.tmp`, nagłówek, linia bazowa i zdarzenia słowo
  w słowo, wpis `BLACKBOX_DUMP` z nazwą; `load()` daje identyczne
  `as_dict()` dla pięciu chwil; `keep_files = 2` usuwa najstarszy; obcy
  plik odrzucony po nazwie formatu; zrzut bez nagrania = `RuntimeError`.
- `test_an_alarm_dumps_the_box_by_itself_at_most_once_per_interval`
  — alarm → plik `..._alarm_K1_OVERLOAD.json` i wpis `SYSTEM`; drugi
  alarm po 10 s pominięty i policzony; po 61 s znowu zrzut, z wartością
  tagu w pliku.
- `test_the_slider_draws_the_past_through_the_same_reader_and_every_control_is_inactive`
  — **dowód etapu**: strefa była UZBROJONA między 30. a 60. sekundą,
  teraz jest ROZBROJONA; suwak na 45. sekundzie: nasadka UZBRÓJ
  `PRESSED`/`live` (ten sam `present_object`), `commandable = False`,
  pasek „ODTWARZANIE <czas> - sterowanie nieaktywne”, komunikat stanu;
  kliknięcie myszą w przycisk i wywołanie `_on_object_clicked` wprost:
  zero wpisów w dzienniku, strefa nadal ROZBROJONA, żadnego okna; krańce
  suwaka = linia bazowa i teraźniejszość; „Na żywo”: `commandable`
  z powrotem, kliknięcie uzbraja; zrzut z panelu jako „Jan Kowalski”,
  User dostaje `deny_access(Operator, …)`.
- `test_a_page_without_a_black_box_hides_the_slider_and_an_empty_box_says_so`.
- `test_the_api_answers_with_the_same_snapshot_and_refuses_the_anonymous_and_the_unprivileged`
  — 401 bez tokenu na trzech trasach; stan z `events`, `span`, katalogiem;
  `state?at=` równe `black_box.state_at(at).as_dict()`; bez `at` najnowsza
  chwila ze znacznikiem; zrzut z dziennikiem `API:Operator`; z tablicy tras:
  `dump` zależy od `_require_operator`, odczyty od `_require_reader`;
  rdzeń bez skrzynki = 404.
- `test_the_texts_exist_in_both_languages_and_the_help_explains_the_replay`.

Zrzuty (obejrzane): `docs/screenshots/stage_g/synoptic_live.png` (strefa
rozbrojona, nasadka ROZBRÓJ świeci, pasek z przyciskiem „Odtwarzanie”)
i `synoptic_replay.png` (suwak 5 minut wstecz: nasadka UZBRÓJ świeci, żółty
pasek „ODTWARZANIE 2026-12-30 12:25:17 - sterowanie nieaktywne”, komunikat
stanu, przycisk „Na żywo”).

### Pełne zestawy po G (z korzenia repo, Python 3.12.10, przypięte wersje)

| zestaw | wynik |
|---|---|
| `runtime/epw_os/tests` | 2041 passed, 334 skipped, 2 failed: `pty` i `comm_signals…error_accounting` (Windows, „Znane tło”); `safety_kernel…latch` tym razem przeszedł |
| `runtime/gui_smoke` | 158 passed |
| `shared` | 257 passed |
| `studio/shell` (cały katalog) | 378 passed |
| `studio/logic` | 2319 passed, 1 skipped |
| Synoptic (TypeScript) | nietknięty w F i G — stan z E (lint czysty, 1466 testów, build czysty) |
| `test_pinned_versions_are_what_is_installed.py` | 6 passed |

### Zmienione istniejące testy i dlaczego

- `test_stage4_accounts_web.py`: lista routerów, które muszą być
  zamontowane, dostała `blackbox_api.py` — zaostrzenie, nie poluzowanie.

### Czego nie zrobiłem w G i dlaczego

- **Otwieranie pliku zrzutu w panelu.** `BlackBox.load()` odtwarza plik
  tym samym mechanizmem (test), ale suwak synoptyki chodzi tylko po
  buforze w pamięci. Plik jest do zabrania ze sterownika i analizy poza
  nim; przeglądarka zrzutów (w panelu albo w Studiu) to osobne zadanie.
- **Panel przeglądarkowy** (etap 4) nie ma suwaka — nie rysuje ekranów
  synoptycznych; API daje mu wszystko, czego by potrzebował.
- Rozdzielczość suwaka to 1 s (zakres w sekundach); `state_at()` przyjmuje
  dowolny czas, więc drobniejszy suwak to zmiana jednej linii.
- Pojemność (100 000 zmian), odstęp zrzutów (60 s) i liczba plików (20)
  to stałe w `black_box.py`, nie nastawy projektu — format `projekt.epw`
  nie rósł bez potrzeby. Jeśli mają być nastawami, to w sekcji `core`.
- Nic na sprzęcie.

## Poprawka po zgłoszeniu (2026-12-30): źródła nadzoru zasilania (commit `480ada1`)

Zgłoszenie: lista „Nadzór zasilania” w Strefach podawała wejścia KARIS-8
(punkty AI). Sterownik (`intrusion_manager._recompute_power_state`) czyta
`bool(wartość) == stan OK` z **tagu**, więc źródłem jest stan logiczny.
Teraz `project_panels.power_source_candidates()` podaje: wejścia DI każdej
karty (ADA-16, linie ADA-SEC, stare ELA/ADA), tagi płyty CORE
(`Cabinet.Core.PowerOk`, `Cabinet.Core.OnBattery` — nazwy sprawdzane
testem z plikiem `hardware/core_board.py`), bity wewnętrzne BOOL (IN i
OUT) i dowolny tag wpisany ręcznie (pole edytowalne, tekst zachowany jak
wpisano). Sygnały rejestru `PWR.*` (EPM, rola punktu) nie są tagami —
podpowiedź i pomoc mówią: przepisz na bit w Logic Studio. Kontrola
projektu 21a: punkt AI = błąd, tag spoza projektu = ostrzeżenie.
Podpowiedź pod tabelą „Rejestr kart”, co przyjmuje pole Model (EPM).
Pomoc `zones.md` pl/en z tabelą źródeł (z generatora).

Testy: `studio/shell/tests/test_power_supervision_sources.py` (6) —
kandydaci bez AI i DO, z linią SEC, tagami CORE tylko z płytą, bitami
BOOL; nazwy CORE wobec runtime; panel zapisuje linię SEC, tag CORE i bit;
tag ręczny zachowany i pokazany jako „inny tag”; komunikaty kontroli
słowo w słowo pl/en; teksty. `runtime/epw_os/tests/
test_power_supervision_sources.py` (2) — linia ADA-SEC i `OnBattery`
(OK = niski) sterują alarmem technicznym; bit M.* też; nieznany tag =
OK bez fałszywego alarmu. Zrzuty (obejrzane):
`docs/screenshots/stage_d/zones_power_sources.png`, `…_list.png`.

Pełne zestawy po poprawce (korzeń repo, Python 3.12.10): runtime
`epw_os/tests` 2042 passed, 334 skipped, 3 failed (`pty`, `comm_signals`,
`safety_kernel` — Windows, „Znane tło”); `gui_smoke` + przypięcia 164 passed;
`shared` + `studio/logic` 2576 passed, 1 skipped; `studio/shell` 384 passed
(378 + 6), powtórzony po regeneracji pomocy.

## Poprawka CI po otwarciu PR (2026-12-30): dwa zadania czerwone na GitHubie

PR gałęzi pokazał trzy czerwone zadania: „Runtime (push)” po 6 min oraz
„Studio — Shell” (push i pull_request) po ~25 s. Dostępu do logów
GitHuba z tej maszyny nie było (brak zalogowanego `gh`), więc oba
zadania odtworzyłem **dokładnie jak w `ci.yml`**: powłoka w czystym
venv z samym `studio/shell/requirements.txt` + pytest, runtime w
kontenerze `python:3.12` (Linux, te same pakiety apt, `pytest -q
epw_os/tests/` i `pytest -q gui_smoke/` z katalogu `runtime/`,
`PYTHONPATH=.`). Obie porażki odtworzone jeden do jednego.

- **Studio — Shell**: pięć modułów etapu D (`test_connect_panel`,
  `test_core_board_panel`, `test_device_assembly`, `test_energy_panel`,
  `test_module_discovery`) padało przy zbieraniu na `import fastapi` —
  `tests/_virtual_controller.py` uruchamia prawdziwy runtime
  (`ModbusDriver` na symulatorze, `CoreBoardService`, `core_board_api`),
  a zadanie CI instalowało tylko PySide6. Poprawka: zadanie `studio-shell`
  w `ci.yml` instaluje też `runtime/requirements.txt` (tak jak zadanie
  `cross-platform` od zawsze); helper robi `pytest.importorskip("fastapi")`
  z nazwanym powodem, więc venv z samym PySide6 dostaje **5 pominiętych**,
  nie 5 błędów zbierania. Nic nie osłabione: w CI zależności są i testy
  chodzą (384 passed w kontenerze Linux).
- **Runtime**: `pytest -q gui_smoke/` z katalogu `runtime/` padało przy
  zbieraniu `test_intrusion_module_strip` i `test_intrusion_night_arming`:
  `intrusion_manager` importuje `from shared import alarm_buttons`
  (etap E), a pakiet `shared` trafia na `sys.path` dopiero, gdy ktoś
  zaimportuje `epw_os/core/logic_runtime.py` (tak jest w sterowniku —
  `epw_core` ładuje silnik logiki wcześnie — i tak było w
  `epw_os/tests`, ale nie dla modułu zbieranego jako pierwszy w
  `gui_smoke`). Poprawka: `runtime/conftest.py` **dopisuje** (nigdy nie
  wstawia na początek) korzeń repozytorium, tą samą regułą co
  `logic_runtime`. Sterownik bez zmian; `test_headless.py` z `runtime/`
  przechodził przed i po.

Przebiegi po poprawce — kontener Linux `python:3.12` jak CI:
`test_headless.py` OK; `epw_os/tests` **2045 passed, 334 skipped, 0 failed**
(na Linuksie trzy „windowsowe” testy przechodzą); `gui_smoke` **158 passed**;
`studio/shell/tests` **384 passed**. Windows (korzeń repo, Python 3.12.10):
`gui_smoke` z `runtime/` CI-style 158 passed; `studio/shell` 384 passed
(pełny venv) i 355 passed + 5 skipped (venv z samym PySide6);
`epw_os/tests` 2042 passed, 334 skipped, 3 failed (te same trzy z „Znanego tła”:
`pty`, `comm_signals`, `safety_kernel`).

## Środowisko

Druga maszyna (2026-12-30): Python **3.12.10** zainstalowany przez
`winget` (było 3.11 i 3.14), `.venv312` z **przypiętymi** wersjami
z `runtime/requirements.txt` (SQLAlchemy 2.0.30, FastAPI 0.111.0, PySide6
6.11.2); `test_pinned_versions_are_what_is_installed.py` **6 zielonych**
jako pierwszy przebieg. `requirements.txt` nietknięty. Na tej maszynie
zrzuty w trybie `offscreen` potrzebują `QT_QPA_FONTDIR=C:/Windows/Fonts`
i jawnej czcionki, inaczej napisy są kwadratami (sprawa narzędzia do
zrzutów, nie programu).

Pierwsza maszyna: Python **3.12.10**, zainstalowany obok 3.13/3.14, z
przypiętymi wersjami z `runtime/requirements.txt`. Wszystkie liczby
w raportach pochodzą z przypiętego zestawu.

## Znane tło tej maszyny (nie moje zmiany)

Testy padające z powodu Windows albo niestabilne czasowo, potwierdzone na
odłożonym drzewie przed rozpoczęciem pracy:

- `runtime/epw_os/tests/test_connect.py::test_modbus_rtu_frames_over_a_pty` —
  gołe `import pty`, moduł nie istnieje na Windows.
- `runtime/epw_os/tests/test_comm_signals.py::test_timeout_and_degraded_come_from_the_drivers_own_error_accounting`
  — pada także przed zmianami.
- `test_permissions_2026_09_24` — niestabilny czasowo: ten sam wybór
  puszczony trzy razy dał 1, 0 i 1 błąd.
- `test_safety_kernel.py::test_recovered_comm_clears_current_state_but_not_the_latch`
  — **pada na nietkniętym HEAD tej gałęzi**, sprawdzone w osobnym drzewie
  roboczym (`git worktree` na HEAD, ten sam interpreter). Nie moja zmiana,
  ale też nie niestabilność: pada za każdym razem. Zgłaszam osobno.
- `test_logic_visibility.py::test_the_reload_is_audited` — padł raz w pełnym
  przebiegu, przechodzi sam i przechodzi cały swój plik. Zależny od kolejności
  albo od czasu; nie dotyka niczego, co zmieniam.
- `test_connect_integration.py::test_core_reads_devices_guards_writes_and_reloads`
  — padł raz w pełnym przebiegu runtime po H+ (wiele `wait(...)` w jednym
  teście), przeszedł sam cztery razy i w drugim pełnym przebiegu. Niestabilny
  pod obciążeniem, nie dotyka moich zmian.

## A3 — PROPOSED, NOT IMPLEMENTED

`SIMULATED_DEMO_DEVICES = ("OrangePi", "ELA01", "ADA01", "Modbus")` dalej jest
rejestrowane bezwarunkowo. **Zbadałem i nie da się tego rozciąć w granicach
etapu sprzątania** — obie połowy są sprzężone:

- Gdybym przestał rejestrować urządzenia demo, tagi `Device.*.Status` nadal
  powstają (`tag_manager.init_simulation_and_cabinet_tags`, wołane
  bezwarunkowo) i zostają na zawsze `OFFLINE`.
- `protection_verifier.py:273` bramkuje testy zabezpieczeń na
  `Device.Modbus.Status == "ONLINE"`. Przy martwym tagu **testy zabezpieczeń
  byłyby zablokowane na prawdziwym sprzęcie** — wprowadziłbym regresję gorszą
  od problemu.

Co trzeba zmienić, dokładnie:

1. `runtime/epw_os/core/protection_verifier.py:273` — zamiast
   `Device.Modbus.Status` bramkować na czymś, co istnieje bez symulatora.
   Gotowe źródło jest: `core/comm_signals.py:220`, `CommSignals.read("COMM.ALL_OK")`
   liczy z prawdziwego `DeviceManager` i działa z symulatorem i bez.
2. Problem w tym, że `ProtectionVerifier.__init__` (linia 50) dostaje tylko
   `tag_manager`, a `CommSignals` jest tworzone w `epw_core.py:1171` wewnątrz
   listy źródeł sygnałów i **nigdzie nie jest trzymane**. Trzeba je zachować
   jako atrybut core i przeprowadzić przez cztery warstwy:
   `epw_core` → `gui/main_window.py:566` → `gui/pages/page_engineer_mode.py:26`
   → `ProtectionVerifier`. Najmniej inwazyjnie: opcjonalny parametr
   `comm_ok` (wywoływalny), domyślnie dzisiejsze sprawdzenie taga — wtedy
   zmiana jest wstecznie zgodna i obie konstrukcje w
   `tests/test_protection_verifier.py` (linie 119 i 155) działają dalej.
3. Dopiero po tym rejestrację `SIMULATED_DEMO_DEVICES` w `epw_core.py`
   (dwa miejsca) można uzależnić od tego, czy symulator faktycznie pracuje.

**Dlaczego tego nie zrobiłem:** to zmiana warunku dopuszczenia testu
zabezpieczeń, przeprowadzona przez cztery warstwy wiązania. Zadanie mówi
„bez nowych mechanizmów na zapas" i pozwala zostawić to jako PROPOSED, jeśli
wykracza poza etap A. Wykracza.

## Otwarte pytania do właściciela

- **EPM w Studiu (zgłoszenie 2026-12-30: „brak możliwości dodania EPM”).**
  Katalog modułów wyklucza EPM świadomie (`module_catalog.EPM_BLOCKED`:
  „schematics only, no PCB, no register schema”) — ta przesłanka jest
  **nieaktualna**: w `hardware/05_EPM/` jest EPM01 rev. C z płytką,
  BOM-em, `MAPA_REJESTROW.md` (PROPOZYCJA) i gotowym zadaniem
  `PROMPT_CLAUDE_CODE.md` (analizator sieci, oscyloskop, emulator, CORE
  rev. E, 16 dowodów). Nie zrobiłem go w ramach zgłoszenia, bo to osobne,
  duże zadanie, a proponowana mapa **koliduje z rodziną modułów**: napięcia
  U1/U2 leżą pod 1000–1040, czyli w bloku OBRAZ (`IMAGE_BASE = 1000`)
  wspólnym dla ADA-16 / KARIS-8 / ADA-SEC, nastawy pod 2000+ zamiast
  300+, i nie ma kodu typu dla bloku IDENT (900+). Do rozstrzygnięcia
  przed wpisaniem EPM do katalogu: czy EPM rev. C ma wspólne bloki
  rodziny (IDENT, nastawy z CRC, OBRAZ, diody) i gdzie wtedy leżą jego
  pomiary. Dziś: EPM starej generacji (blok POWER 0–10,
  `EPM_REGISTER_MAP.md`) dodaje się w zakładce „Rejestr kart” wpisując
  model `EPM` — podpowiedź pod tabelą mówi to wprost.
- **Bity flag alarmu ADA Secure (rejestr 1004), bity 2–6 — sprzeczność**
  (etap F, 2026-12-30). `MODULE_REGISTER_MAP.md`: 2 napad, 3 usterka linii,
  4 usterka zasilania, 5 usterka sygnalizatora, 6 utracone nastawy.
  `module_catalog.SEC_ALARM_*`: 2 techniczny, 3 pamięć alarmu, 4 usterka
  linii, 5 przeciążenie zasilania, 6 test. Bity 0 (włamanie) i 1 (sabotaż)
  zgadzają się i tylko ich używa emulator; runtime czyta flagi jako liczbę
  i „Alarm” = dowolny bit. Które znaczenie obowiązuje — decyzja przed
  firmware. Wpisane też w „Do potwierdzenia” mapy rejestrów.
- **Brak `GOAL_EPW_do_konca.md` w repozytorium** (2026-12-30). Prompt
  wznowienia odsyła do niego po szczegóły etapów D–G; nie ma go na żadnej
  gałęzi zdalnej ani lokalnie. Etap D zrobiłem według masterpromptu
  i rozstrzygnięć z rozmowy (kolejność: masterprompt wygrywa). Jeśli plik
  zawiera coś ponad to — potrzebuję go przed E.
- **Brak README płytek w repozytorium.** SEC01 rev. A i FRONT04 rev. A nie są
  nigdzie w repo ani na gałęziach zdalnych. Fakty o SEC pochodzą z treści
  zadania i na etap B wystarczają. O FRONT04 zadanie nie podaje żadnego faktu —
  jeśli front ma coś znaczyć w katalogu albo w Studio, potrzebny jest jego opis.
- ~~**Cały front CORE jest „nie wiadomo" i taki zostanie.**~~ **Zamknięte
  rozszerzeniem H** (2026-12-30): diody CORE sterowane z EPW OS są czytane
  z powrotem z pinów i z LP5012, reszta wnioskowana i tak oznaczona.
  Otwarte zostaje tylko to, co wymaga sprzętu: czy `gpiod` zwraca poziom
  pinu także przy zwarciu diody i czy LP5012 oddaje rejestry koloru po
  zapisie z auto-increment (`CORE01_BOARD.md`).
- **Obraz diod (1300+) to kontrakt bez firmware.** Układ bloku, bity
  RUN/ERR i kolory diod kanałowych (założenie emulatora: zielony /
  bursztyn / czerwony / ciemny) wymagają decyzji przy pisaniu firmware.
- **Dwie diody złej polaryzacji na ADA-16.** Płytka ma `ZŁA POLARYZACJA 24 V`
  i `ZŁA POLARYZACJA COM`; dokument wymieniał jedną. Przyjąłem to, co mówi
  płytka.
- **Sitodruk ADA-16 brzmi „DO 9-16", nie „DQ 9-16"** jak w dokumencie.
  Przyjąłem płytkę.
