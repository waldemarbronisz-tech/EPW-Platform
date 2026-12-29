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
| D — EPW Studio | nietknięte | — | **zakres zmieniony przez rozszerzenie (niżej)**: „Konfiguracja zespołu urządzeń" z zakładkami per model i widokiem frontów, ustawienia modułu, linie SEC, wykrywanie modułów, kontrola projektu |
| E — przyciski w synoptyce | nietknięte | — | uzbrój / rozbrój / zablokuj / odblokuj / test jako żądania |
| F — próba na symulatorze | nietknięte | — | symulator `ADA-SEC`, pełna próba od projektu do panelu |
| G — czarna skrzynka i odtwarzanie | nietknięte | — | stan w chwili T, bufor kołowy, suwak czasu na synoptyce |
| H — widok frontów urządzeń | **runtime zrobiony, Studio czeka na D** | `8feecc0` + `bf9446a` | opis frontów w katalogu prosto z plików KiCada, jedna implementacja rysowania (`shared/front_view.py`), zakładka „Device network" zastąpiła Topologię w EPW OS. **Punkt 2 dokumentu — widok frontów w Studiu — robię w etapie D**, bo to ta sama strona |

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

## Środowisko

Python **3.12.10**, zainstalowany obok 3.13/3.14, z **przypiętymi** wersjami
z `runtime/requirements.txt` (SQLAlchemy 2.0.30, FastAPI 0.111.0). Wszystkie
liczby w raportach pochodzą stamtąd. `requirements.txt` nietknięty.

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

- **Brak README płytek w repozytorium.** SEC01 rev. A i FRONT04 rev. A nie są
  nigdzie w repo ani na gałęziach zdalnych. Fakty o SEC pochodzą z treści
  zadania i na etap B wystarczają. O FRONT04 zadanie nie podaje żadnego faktu —
  jeśli front ma coś znaczyć w katalogu albo w Studio, potrzebny jest jego opis.
- **Cały front CORE jest „nie wiadomo" i taki zostanie.** 18 diod, w tym `RUN`,
  `ALARM`, `NET` i `TEMP`, nie ma dziś żadnego źródła: CORE nie jest
  urządzeniem Modbus, nie ma bloku IDENT ani NAPIĘĆ, więc nie zgłasza o sobie
  niczego. Rysuję je jako „nie wiadomo", bo to prawda — ale front sterownika,
  na którym każda dioda ma znak zapytania, wygląda jak usterka programu.
  Jeśli EPW OS ma te diody napędzać (zna swój stan RUN, stan sieci,
  temperaturę rdzenia), to jest osobna decyzja i osobna robota. Pytam, zamiast
  zgadywać.
- **Dwie diody złej polaryzacji na ADA-16.** Płytka ma `ZŁA POLARYZACJA 24 V`
  i `ZŁA POLARYZACJA COM`; dokument wymieniał jedną. Przyjąłem to, co mówi
  płytka.
- **Sitodruk ADA-16 brzmi „DO 9-16", nie „DQ 9-16"** jak w dokumencie.
  Przyjąłem płytkę.
