# Historia zmian

Wersje trzech programów są niezależne, ale 1.0 osiągają razem — bo
razem tworzą platformę, którą da się zainstalować u kogoś w domu i
zostawić.

---

## Niewydane

- **Diody świecą naprawdę** (rozszerzenie etapu H) — dioda na ekranie
  pokazuje kolor **odczytany z modułu** (nowy blok OBRAZ DIOD 1300+,
  `shared/docs/MODULE_REGISTER_MAP.md`, PROPOSED — NOT IMPLEMENTED), nigdy
  kolor z reguły wysłanej do modułu; kolor bez odczytu to „nie wiadomo".
  Front CORE z odczytu pinów i układu LP5012 z powrotem, nie z zamiaru.
  TX/RX, 24V i zła polaryzacja jako stany **wnioskowane** (przerywana
  obwódka, legenda), bo nie da się ich odczytać. Opis frontów sprawdzony
  z renderami płytek: diody AI KARIS-8 i linii SEC są RGB, rewizje
  płytek B.2 / C.2 / A.2 / A.2 (`hardware/README.md`). Emulatory
  publikują obraz diod z własną fazą migania; `GET /api/v1/modules`
  niesie `leds` i `traffic`.
- **Sprzęt w repozytorium** (`hardware/`) — projekty KiCad dziesięciu
  płytek: CORE, ADA, KARIS-8, ADA Secure i EPM, z listami części, plikami
  produkcyjnymi, raportami i recenzjami. Niezatwierdzone do produkcji,
  niczego nie zbudowano ani nie zmierzono.
- **EPM rev. D.1 i małe diody RGB** (`hardware/`): zaciski EPM w kolejności L1,
  L2, L3, N, PE; przekładniki opisane L1 S1 S2 itd.; trzy punkty prądowe
  (szyny, MH, WF) zamiast czterech; dwa styki K1 i K2 do cewek styczników;
  diody RGB 1,6 x 1,6 mm na wszystkich frontach. Mapa rejestrów: jasność
  (750, 751), styki, bez punktu 4. Projekty niezatwierdzone do produkcji.
- **Mapa rejestrów w jednej tabeli** (`shared/docs/MAPA_REJESTROW_EPW.xlsx`,
  tworzy ją `generate_register_table.py`) — z propozycją mapy ADA Secure
  i uzupełnieniem EPM, ADA-16 i KARIS-8. Kod programów bez zmian.
- **Mapa rejestrów uzgodniona z kodem** — kod typu EPM to 4 (3 ma ADA Secure);
  EPM dostał wspólne bloki rodziny, a jego pomiary leżą od 1100 i 1400;
  ADA Secure ma adresy z kodu, brakujące funkcje dołożone od 1400 i 2000.
  Audyt programu względem płytek i zlecenie dokończenia:
  `shared/docs/AUDYT_2026-12-30_SPRZET_A_PROGRAM.md`,
  `shared/docs/PROMPT_DOKONCZENIE_OPROGRAMOWANIA.md`. Kod bez zmian.

- **Dostęp zdalny** (etap 4) — logowanie także na odczytach API (jedyny
  wyjątek `GET /api/v1/health`; `/docs` wyłączone; ustawienie
  `api.open_local_reads` tylko dla połączeń z samego sterownika, ruch
  przez pośrednika rozpoznawany po nagłówkach); hasło i sesja dla kont
  z projektu (`core/web_accounts.py`: PBKDF2-SHA256, plik poza gitem,
  wygasanie sesji, limit prób, `tools/epw_web_password.py`); dziennik
  zapisuje kto (`WEB:<osoba>`, `API:<osoba>`), nie sam poziom; konto
  wyłączone nie wchodzi żadną drogą. Panel w przeglądarce `/panel/`
  (Win98, bez frameworka i zasobów z internetu, czytelny na telefonie):
  przegląd, wejścia, wyjścia, analogi, alarmy, moduły, energia, konta;
  sterowanie wyłącznie przez `POST /api/v1/commands` z potwierdzeniem,
  z poszanowaniem LOCAL/REMOTE. Opis: `shared/docs/REMOTE_ACCESS.md`.

- **EPW Connect** — obce urządzenia (falownik, licznik, magazyn, pompa
  ciepła) przez Modbus RTU/TCP, SunSpec, MQTT i REST jako tagi `Ext.*`.
- **Energy Manager** — bilans, nadwyżka z PV, rezerwa magazynu, limit mocy,
  harmonogramy; strona **Energia** w panelu.
- Oba wyłączone, dopóki nie ma konfiguracji. Sprawdzone na symulatorach,
  nie na urządzeniach. Opis: `shared/docs/EPW_CONNECT_I_ENERGY.md`.
- **Format projektu, schemat 3** (sprzęt CORE01 rev. D, etap 1) — druga
  magistrala Modbus (`modbus_bus_b`, `cards[].bus`), katalog modułów
  `ADA-16` i `KARIS-8` z mapą rejestrów (`shared/module_catalog.py`,
  `shared/docs/MODULE_REGISTER_MAP.md`), nastawy modułów wyliczane z
  projektu (czas impulsu, stan po utracie łączności, tryb i filtr AI),
  reguły 4 diod RGB, sekcje `core`, `connect`, `energy` bez haseł.
  Schemat 3 tylko w plikach, które tego wymagają; stare projekty otwierają
  się i zapisują bez zmian. Nowy projekt dostaje magistralę 115200 8E1.
  Mapa rejestrów to propozycja — firmware i płytek jeszcze nie ma.
- **EPW OS: dwie magistrale i moduły ADA-16 / KARIS-8** (etap 2) — osobny
  sterownik, klient i wątek na magistralę (`MODBUS_DRIVER`,
  `MODBUS_DRIVER_B`); awaria jednej nie zatrzymuje drugiej, `COMM.BUS_FAULT`
  liczy obie. Moduł katalogowy: jeden odczyt OBRAZU na obieg, IDENT przy
  połączeniu, napięcia co kilka sekund; nastawy wyliczone z projektu
  wysyłane, zatwierdzane i porównywane przy każdej różnicy CRC (alarm
  `MODULE_SETTINGS_<karta>`, zły typ modułu `MODULE_TYPE_<karta>`); moduł
  bez bloku czytany po staremu. Limit odpowiedzi RTU 50 ms + czas ramki
  (`io_driver.rtu_timeout_ms`), milczący moduł pytany coraz rzadziej
  (`silent_retry_max_s`). KARIS: wartości w mA i V, przerwa pętli = zła
  jakość tagu, nigdy zero. Tagi modułu `Device.<karta>.Supply24V/5V/3V3`,
  `ComAReversed/ComBReversed`, `SettingsOk`, `LinkLossState`,
  `Device.<karta>.AI<n>.Status`. Diody RGB tylko przy zmianie. Wykrywanie
  modułów: `POST/GET /api/v1/modules/discover`, przegląd `GET /api/v1/modules`.
  Symulator: `tools/modbus_sim.py --emulate 1:ADA-16 --emulate 2:KARIS-8`
  (utrata łączności, impuls, zgubione nastawy, przerwa pętli 4–20 mA).
  Sprawdzone wyłącznie na symulatorze.
- **EPW OS: płyta CORE01 rev. D** (etap 3) — warstwa sprzętowa
  `runtime/epw_os/hardware/` z wymiennym zapleczem (prawdziwa płyta na
  Raspberry Pi 5, atrapa do testów); bez płyty w projekcie nic nie
  powstaje. Czujniki do tagów `Cabinet.Core.*` z alarmami (temperatura,
  skraplanie, 24 V / 5 V / 3,3 V, brak obrotów, akumulator); wentylator od
  temperatury, przy błędzie czujnika pełne obroty; diody NET, STUDIO,
  TEMP, ALARM, BUS A, BUS B i 4 RGB według reguł projektu; przycisk
  (test diod / 3 s = bezpieczne wyłączenie); WD_KICK tylko gdy żyją pętla
  SafetyKernel, skan logiki i wątki wszystkich magistral; PWR_OK_N
  wstrzymuje nowe zapisy (`core/write_gate.py`), zanik trafia do dziennika
  po powrocie; akumulator dłużej niż ustawiono = bezpieczne wyłączenie,
  a powrót 24 V w trakcie = restart. Kod wyjścia 4 = wyłączenie. Pliki
  wdrożeniowe `runtime/deploy/rpi5/` (nakładka RS-485, usługa systemd,
  reguła polkit) i `runtime/RASPBERRY_PI_5_DEPLOYMENT.md` — **niesprawdzone
  na sprzęcie**; biblioteki `gpiod` i `smbus2` w `runtime/requirements-rpi5.txt`.
- **Poprawki po przeglądzie 912dcba** (każda z testem padającym przed
  poprawką): watchdog ocenia WIEK ostatniego obiegu każdej pętli, nie
  `is_alive()` wątku (SafetyKernel przez wiek tagu `Safety.System.Healthy`,
  pętla procesu przez `EPWCore.heartbeat()` z `main.py`, skan logiki,
  każda magistrala względem najdłuższego dopuszczalnego obiegu); usługa
  płyty w dwóch wątkach (piny 50 Hz, I2C i sieć osobno), każda część tiku
  osobno odporna; LP5012 (zasilany z CORE_OK) nie dotykany w `open()`,
  inicjowany dopiero przy działającym watchdogu, czytany najwyżej raz na
  sekundę; PWR_OK_N jako zdarzenie zbocza; wentylator na pełne obroty po
  zatrzymaniu (`close()`, `ExecStopPost`); układ PWM po nazwie urządzenia;
  dioda NET ze stanu interfejsów; wyjątki przejściowe (4, 5, 6) nie czynią
  modułu „starym”, werdykt sprawdzany ponownie co 30 s i po powrocie;
  dioda RGB z nieznanym tagiem zgaszona; `link_loss_ms` > 0 nigdy nie daje
  rejestru 0; plik schematu 2 bez nowych pól (czytnik 0315230: 0 ostrzeżeń);
  loginy i tokeny wycinane z adresów URL; przerwa dla milczącego modułu
  ≤ 1/3 `link_loss_ms`, maks. 2 s; adresy ADA-16/KARIS-8 1–127 także w
  wykrywaniu; przykrycie sekcji projektu plikiem `*.local.json` zgłaszane;
  KARIS-8 rewizja A. Wdrożenie: `RuntimeWatchdogSec`, `dtparam=watchdog=on`,
  kwarc 14,7456 MHz potwierdzony, kierunek RS-485 bez `rs485-rts-active-low`.

---

## 1.0.0 — 2026-09-20

EPW OS 1.0.0 · EPW Studio 1.0.0 · EPW Logic Studio 1.0.0

Pierwsze wydanie, w którym **cała droga jest zamknięta**: projekt
powstaje w Studiu, jedzie na sterownik, sterownik go wykonuje, a gdy
padnie karta — wraca z kopii zapasowej.

### Sterownik wykonuje logikę

Program logiki zbudowany w Logic Studio jedzie **skompilowany w
projekcie** i pracuje na sterowniku we własnym skanie. Pasek stanu mówi,
czy naprawdę chodzi: liczba bloków, czas cyklu, najdłuższy skan, ile
wyjść prowadzi. Zatrzymanie skanu sprowadza te wyjścia do stanu
bezpiecznego. Wyjście prowadzone przez logikę jest zablokowane dla
obsługi ręcznej — dopóki skan pracuje.

Program da się przeładować bez restartu (Engineer, dziennik).

Sygnały: `SYS.*`, bity wewnętrzne i retencyjne (`MR.`/`MWR.`,
przeżywają restart) oraz pełna alarmówka przez `SEC.SYSTEM.*` i `REQ.SEC.*`.

### Projekt wchodzi do pracy bez restartu

Wgranie projektu — z panelu (*Plik → Otwórz*) albo ze Studia przez REST
— **przebudowuje sterownik w miejscu**: karty, kanały, sterownik
magistrali, rejestr urządzeń, aparaty, komendy, użytkowników alarmówki,
moduły ze składu, opisy punktów, definicje komend, bramkę MQTT, program
logiki i panel.

Karta skasowana w Studiu zabiera swoje tagi kanałów; skasowany aparat
przestaje dawać się sterować; wymuszenia są zdejmowane. Restart został
jako droga awaryjna.

### Alarmówka

- **Dozór nocny** — linia ma flagę „czuwa nocą", strefa pokazuje tryb,
  a linia wykluczona nocą nie blokuje uzbrojenia.
- **Użytkownicy imienni** — „tylko Kowalski rozbroi magazyn". Osoby
  pochodzą z projektu, ich kody i tokeny zostają na sterowniku,
  a dziennik pisze nazwisko zamiast „Panel:Operator".
- **Sygnalizator jako stan, nie wyjście** — `SEC.SYSTEM.SIREN_ACTIVE`,
  `SIREN_TIME_LEFT`, `STROBE_ACTIVE`, `PANIC` i `REQ.SEC.SILENCE`. To, na
  którym DO wisi syrena i przez jakie blokady, rysuje inżynier.
- **Linia napadowa** (`PANIC`) — alarmuje w każdym stanie strefy,
  domyślnie cicho.
- Przycisk **Wycisz** na panelu: zatrzymuje dźwięk, nie alarm.

### Sterowanie z Home Assistanta

HAOS może uzbrajać (pełny i nocny dozór), rozbrajać, kasować alarm,
wyciszać, zmieniać nastawy zabezpieczeń i wydawać komendy aparatom.
Wymuszenia celowo zostają poza tym kanałem.

Tożsamość jedzie w wiadomości (token per osoba, wydawany na panelu),
bo Home Assistant ma jedno konto MQTT. Odrzucane: retained, stare
ponad 120 s, duplikaty, obcy token, podszycie się, za niski poziom, nie
swoja strefa. Każda odmowa to **cichy alarm**.

### Kopia zapasowa i wymiana sterownika

Pakiet `.epwbak` niesie wszystko, co istniało tylko na karcie: liczniki
łączeń, stan uzbrojenia i tryby, pamięć alarmu, wykluczenia, bity
retencyjne, dziennik audytowy, ustawienia lokalne i sam projekt.

**Nie niesie żadnych sekretów** — niesie inwentarz, kto co miał, więc
odtworzenie kończy się listą kontrolną z nazwiskami. Odtworzenie
odrzuca pakiet niewiarygodny, zanim cokolwiek zapisze, a potem
przebudowuje sterownik bez restartu. Panel, Studio i REST.

### Dwujęzyczność wszędzie

Jedno ustawienie przełącza **cztery interfejsy**: powłokę Studia,
edytor ekranów, Logic Studio i panel sterownika — a razem z Logic Studio
także **bibliotekę bloków** (70 bloków, 12 kategorii, 191 opisów) i
generowany katalog bloków w pomocy. Wybór jest zapamiętywany.

Identyfikatory IEC 61131 celowo nie są tłumaczone.

Testy pilnują, żeby to nie zgniło: tekst interfejsu, który ominął
`tr()`, oblewa test; cztery katalogi tłumaczeń muszą mieć te same klucze
i te same `{placeholdery}`; angielski katalog nie może zawierać polskich
liter.

### Pomoc

Dział pomocy w Studiu urósł z 19 ubogich tematów do 27 pełnych, z
kręgosłupem **„Jak powstaje projekt, krok po kroku"** (dwanaście
kroków). Pomoc sterownika dostała rozdział o logice, o wgrywaniu
projektu, o dozorze nocnym, użytkownikach, sygnalizatorze, sterowaniu
z HA oraz **„Nowy sterownik, krok po kroku"** i **„Wymiana padniętego
sterownika"**.

### Widok główny

Main View to **ekran osadzony w projekcie**, rysowany na żywo. Zniknął
panel pomiarowy, którego wartości produkował `random()` co 250 ms.

### Czego nadal nie ma

- **Mapowanie rejestrów Modbus** potwierdzone na sprzęcie — dziś to
  standard Modbus, nie zmierzone zachowanie kart ELA/ADA/EPM.
  Narzędzie: `runtime/tools/modbus_probe.py`.
- **Historia trendów w kopii zapasowej** — celowo: to pomiary, nie
  konfiguracja, i potencjalnie ogromne.
- **Test zabezpieczeń nie obejmuje toru ADA01** — funkcje ANSI wykonuje
  karta, czego nie da się sprawdzić wymuszeniem tagu.

---

## Wcześniej

Platforma powstała ze scalenia trzech repozytoriów 2026-09-09 (121
zmergowanych PR-ów). Historia sprzed scalenia pozostaje w archiwalnych
repozytoriach `EPW-OS`, `EPW-Logic-Studio` i `EPW-Synoptic-Editor`;
szczegółowe raporty z tamtego okresu leżą w `studio/logic/` oznaczone
jako dokumenty historyczne.
