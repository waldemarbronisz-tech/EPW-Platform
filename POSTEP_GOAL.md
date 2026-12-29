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
| B — katalog modułów | nietknięte | — | `ADA-SEC` typ 3, mapa rejestrów jako kontrakt dla firmware, EPM jako BLOCKED |
| C — alarm: moduł rządzi | nietknięte | — | autorytet w module, żądania przez `CommandManager`, brak zapisu uzbrojenia i blokad w `runtime_state.json` |
| D — EPW Studio | nietknięte | — | skład urządzenia, ustawienia modułu, linie SEC, wykrywanie modułów, kontrola projektu |
| E — przyciski w synoptyce | nietknięte | — | uzbrój / rozbrój / zablokuj / odblokuj / test jako żądania |
| F — próba na symulatorze | nietknięte | — | symulator `ADA-SEC`, pełna próba od projektu do panelu |
| G — czarna skrzynka i odtwarzanie | nietknięte | — | stan w chwili T, bufor kołowy, suwak czasu na synoptyce |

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
- `test_permissions_2026_09_24` i `test_safety_kernel` — niestabilne czasowo:
  ten sam wybór puszczony trzy razy dał 1, 0 i 1 błąd.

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
