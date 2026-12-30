# Prompt dla Claude Code: dokończenie EPW OS i EPW Studio pod zaprojektowane urządzenia

## CEL

EPW OS i EPW Studio pasują do aktualnych płytek (CORE rev. E, ADA-16 rev. H, KARIS-8 rev. B, ADA Secure rev. B, EPM rev. D), znane błędy są naprawione, a EPM działa w całości na emulatorze: konfiguracja, pomiary, nadzór, analizator i oscyloskop. CI na `main` jest zielone.

## KONTEKST

- Warunek startu: PR #32 (sprzęt, rejestry) scalony przez Waldka. Pracuj na gałęzi od aktualnego `main`.
- Uzasadnienia i dowody: `shared/docs/AUDYT_2026-12-30_SPRZET_A_PROGRAM.md`.
- **Kontrakt rejestrów:** `shared/docs/MAPA_REJESTROW_EPW.xlsx`, tworzony przez `generate_register_table.py`. Kolumna statusu: W KODZIE, PROPOZYCJA, NOWY. Ten prompt pozwala wdrożyć w emulatorze PROPOZYCJA i NOWY wymienione niżej. W `MODULE_REGISTER_MAP.md` oznaczaj je „PROPOSED, NOT TESTED ON HARDWARE”.
- EPM: `hardware/05_EPM/README.md`, `MAPA_REJESTROW.md`, `PRZEBIEGI_PROTOKOL.md`, `PROGRAM_WYMAGANIA.md`.
- Położenie i nazwy diod: `hardware/PODGLAD/FRONTY/diody.json`.
- Programów modułów (firmware) nie ma. Wszystko sprawdzasz na emulatorach i tak to nazywasz.

Zanim zaczniesz: potwierdź w kodzie każdy punkt etapu 1. Jeśli któryś okaże się nieprawdą, napisz to i nie „naprawiaj”.

## ZAKRES

### Etap 1. Błędy (osobny PR, najpierw)

1. **Rozbrojenie może przepaść po restarcie sterownika.** `sec_module_authority.py`: `_sequence` startuje od 0, a moduł reaguje na zmianę rejestru 402. Gdy w module stoi 1 (przed restartem poszło jedno polecenie), pierwsze nowe polecenie też ma numer 1 i moduł go nie wykonuje. Program bierze stary wynik z 403 i zgłasza przyjęcie. Napraw: po połączeniu odczytaj 402 i licz dalej, także po powrocie łączności. Bez odczytu nie wysyłaj polecenia. Wynik uznaj tylko dla numeru wysłanego w tej sesji i po zapisie. Sukces uzbrojenia lub rozbrojenia potwierdza dopiero obraz modułu (1003). Test: ten sam emulator, uzbrojenie, restart sterownika, rozbrojenie; oraz numer 65535 i zero.
2. **Wyścig przy odczycie ADA Secure, czerwone CI.** `modbus_driver._poll_module()` wysyła `sec_module_image` przed `driver_comm_ok`. Obraz jest widoczny, gdy stan urządzenia to jeszcze „nieznany”, i polecenie dostaje odmowę. Wysyłaj obraz po `driver_comm_ok`. Test z opóźnieniem 0,4 s w `_read_leds`: dziś zawsze pada, po poprawce musi przechodzić. Nie wydłużaj czasu w istniejącym teście.
3. **Fałszywy „Alarm”.** `sec_module_authority.py` ustawia `Alarm` od każdego bitu 1004, więc także od pamięci alarmu, testu linii i usterki linii. Alarmem są tylko bity 0, 1, 2, 7, 8, 9 albo stan ALARM. Pozostałe mają własne tagi.
4. **Bity 1004:** obowiązuje katalog (`SEC_ALARM_*`, bity 0-6). Popraw `MODULE_REGISTER_MAP.md`. Nowe: 7 napad lub przymus, 8 pożar, 9 zalanie, 10 usterka sygnalizatora, 11 usterka zasilania, 12 utracone nastawy.
5. **Wentylator CORE rev. E jest odwrotny niż rev. D.** Dodaj płytkę `CORE01-E` w projekcie i Studiu, domyślną dla nowych projektów.

| Płytka | GPIO12 | Sterowanie |
|---|---|---|
| CORE01-D | 0 = pełne obroty, 1 = stop | PWM jak dziś |
| CORE01-E | 1 = kręci, 0 = stoi | tylko załącz / wyłącz, bez PWM |
| nieznana | nie ruszać | alarm „nieznana rewizja CORE” |

   Rev. E: załącz przy `fan_on_c`, wyłącz 5 °C niżej, stan trzymaj co najmniej 60 s; załącz przy braku lub błędzie czujnika, przy starcie i przy zamykaniu programu. Dotyczy też `ExecStopPost` w `epw-os.service`, `config.txt.snippet`, `CORE01_BOARD.md`, `fake_backend.py` i tekstów Studia. Usługa musi znać rewizję z pliku, bo po awarii projektu nie odczyta. Alarm braku obrotów działa w obu rewizjach. W opisie wdrożenia dopisz `PSU_MAX_CURRENT=3000`, nigdy 5000.

### Etap 2. Katalog i fronty

1. Rewizje: ADA-16 8 (H), KARIS-8 2 (B), ADA Secure 2 (B). Starsza rewizja daje informację, nie blokadę.
2. Położenia diod, nazwy i rewizje frontów bierz z `diody.json`, nie z przepisanych liczb. Aktualne: B.3, C.3, A.3, A.4, D.1. Test porównuje katalog z plikiem.
3. Liczba diod RGB jest cechą modelu: EPM ma 8 (710-749), pozostałe 4.
4. **Jasność:** 750 cały moduł, 751 diody stanu i kanałów, 0-100 %. Suwaki w Studio i EPW OS, tryb nocny dla całej szafy z godzinami, wysyłka po każdym połączeniu. ERR nie schodzi poniżej 10 %. CORE: LP5012 i PWM programowy. Dla diod 24V i ZŁA POLARYZACJA (w CORE także 5V, TX, RX) nie pokazuj regulacji. Moduł bez tych rejestrów pracuje dalej z informacją „bez regulacji”.
5. Blok DIAG 500-504 i 600 także dla nowych modułów, jeśli moduł odpowiada. Brak bloku nie jest awarią.

### Etap 3. ADA Secure

Adresy z kodu zostają. Dochodzi układ nastaw 2, rejestry od 2000, oraz stan rozszerzony 1400-1627 i 641-643. Moduł z układem 1 działa jak dziś.

1. Linie: funkcja, filtr, praca nocna, zgoda na blokadę, dodatkowe strefy.
2. Strefy: czas na wyjście, na wejście, czas alarmu, przypisanie sygnalizatorów. Stan każdej strefy i lista linii blokujących uzbrojenie na ekranie.
3. Numer strefy zapisany w projekcie na stałe, 1-16. Dziś zależy od kolejności, więc przestawienie stref zmienia ich znaczenie w module. Stare projekty: nadaj numery według obecnej kolejności.
4. Dziennik modułu, użytkownicy (bez kodów), wyjścia, reguły. GSM i magistrala alarmowa: tylko nastawy i stan „brak urządzenia”.
5. Wybór modułu przy kilku ADA Secure w projekcie: polecenie bez wskazania odrzuć, nie wysyłaj do pierwszego.
6. **Podpis polecenia (610, 620-628):** napisz i przetestuj, ale zostaw wyłączony. Włączenie i wymaganie podpisu to decyzja Waldka. Klucza nie zapisuj w projekcie, dzienniku ani API.

### Etap 4. Wejście EPM w ADA-16 i drobne

Nastawy 340-343, stan 432, kasowanie 441, liczniki DI 400-431 i 440. Progi kolorów KARIS-8 840-847 i 850-857. Układ nastaw 2, zgodność z 1.

### Etap 5. EPM (osobny PR)

**Model i zgodność**
- Nowy model `EPM-01`: typ 4, rewizja 4 (D), 8 diod RGB, front FRONT05 D.1, zakres adresów 1-127. Stary `EPM` i stare projekty bez zmian.
- `blocks_for_model("EPM-01")` musi nadal dawać POWER 0-10 i DIAG. Dziś model z katalogu by je stracił. Usuń `EPM_BLOCKED`.

**Sterownik**
- Co obieg: 1000-1019, 1100-1135, dla punktów 1400 / 1500 / 1600 rejestry +0 do +47 i +66 do +72, 1700-1707. Rzadziej: energie, THD, wartości największe, 700-703, 3000-3003. Blok 1300-1317 jak w innych modułach. Najwyżej 125 rejestrów na odczyt.
- Nastawy ze zgodnością CRC i 399, jak w innych modułach. Czas UTC 950-952 co 10 min i po połączeniu.
- Tagi z jakością: brak odpowiedzi, jakość 2 lub 3 albo kąt 0xFFFF daje brak wartości, nigdy zero. Jakość 1 (brak kalibracji) daje wartość z ostrzeżeniem. Energie 64-bitowe bez utraty dokładności.

**Studio**
- Nazwy trzech punktów, przekładnia, liczba przejść przewodu, kierunek i faza każdego przekładnika, rodzaj czujnika.
- Nadzór: 10 funkcji x 3 punkty z progiem, histerezą, zwłoką, powrotem, wyjściami W1-W3 i K1, K2 oraz zachowaniem. Domyślnie wszystko wyłączone.
- Blokady: próg w mierniku najwyżej 70 A; przy tym progu K1 tylko z W1, a K2 tylko z W2.
- Ostrzeżenia w „Sprawdź projekt”: funkcja bez wyjścia (tylko alarm), W1 bez punktu, który widzi ten odpływ, brak roli „stycznik główny”, przekładnia niewpisana.

**EPW OS, analizator sieci (widok domyślny)**
- Napięcia przed i za stycznikiem, stan stycznika, prądy, moce, energie, cos φ, THD, asymetria, bilans i moc obwodów EG z dopiskiem „liczona”. Wykres wskazowy.
- Alarmy bieżące i zatrzaśnięte, ostatnie wyłączenie (funkcja, punkt, czas), przerwa w cewce W1-W3.
- Do 2906 wpisuj rozkaz stycznika głównego. Służy tylko do porównania.
- Polecenia wyłącznie przez `CommandManager`: kasowanie alarmów, kasowanie wartości największych, próba toru bez wyłączania, ręczny zapis. **Nie ma polecenia wyłączenia i nie dodawaj go.**

**EPW OS, oscyloskop**
- Klient TCP 5020 według `PRZEBIEGI_PROTOKOL.md`: CRC, numer próbki, luki, przesterowanie, brak kalibracji, wersja. Klucz dostępu podaje się na panelu i trzyma poza projektem.
- Protokół nie opisuje logowania ani wyboru kanałów i dzielnika. Zaproponuj to w dokumencie jako wersję 1 (liczba losowa i HMAC, klucz nigdy jawnie) i użyj w emulatorze.
- Wybór kanałów, osobne skale U i I, podstawa czasu, przybliżanie, pauza, dwa kursory, amplituda, okres, faza, wyzwalanie, zapis zdarzeń, CSV i COMTRADE.
- Rysowanie nie może spowalniać odczytu Modbus ani panelu. Dane w ograniczonym buforze.
- `page_power_quality.py` rysuje dziś sztuczną sinusoidę z suwaków. Zostaw ją tylko w jawnym trybie DEMO z napisem na wykresie. Bez EPM pokaż „brak danych”.

**Zabezpieczenia i alarmy**
- Źródłem zabezpieczeń elektrycznych jest EPM. Dzisiejszy model 23 stopni pochodzi ze starej ADA: zostaw go dla niej.
- `PROT.*` nie może twierdzić, że ochrona działa, gdy nie ma źródła: brak EPM, brak łączności, brak zgodności CRC albo bit 10 rejestru 1000 równy 0 przy włączonym progu.
- Zablokowania stopnia z panelu dla EPM nie ma. Zmiana nastaw tylko przez projekt.

**Emulator EPM**
- Wszystkie bloki, nastawy z odrzucaniem błędnych, strumień 5020. Usterki na żądanie: stycznik sklejony, stycznik nie załączył, brak fazy, przeciążenie, próg w mierniku, bilans niezgodny, przerwa w cewce, miernik nie odpowiada, restart, luka, zły CRC ramki.

### Etap 6. Testy i dokumentacja

Trzy niestabilne testy z Twojego podsumowania: wstrzyknij zegar, nie wydłużaj limitów i nie pomijaj ich. Zaktualizuj `MODULE_REGISTER_MAP.md`, `EPM_REGISTER_MAP.md`, `CORE01_BOARD.md`, pomoc Studia i `CHANGELOG.md`. W generatorze tabeli przestaw status wdrożonych rejestrów na W KODZIE i wygeneruj xlsx.

## GRANICE

- `safety_kernel.py` bez zmian. Jeśli któryś punkt tego wymaga, zatrzymaj się i zapytaj.
- Praca na gałęzi, PR do **ręcznego scalenia przez Waldka**. Nie scalasz sam i nie robisz push do `main`. PR #33 scaliłeś sam: nie powtarzaj tego.
- Nie zmieniaj plików w `hardware/`. Rozbieżność zgłoś.
- Zajęty lub niejasny adres: nie wymyślaj nowego, zapytaj.
- Modbus TCP, port 5020 i API domyślnie wyłączone lub lokalne. Repozytorium jest publiczne: żadnych kluczy, haseł i adresów.
- Nie twierdź, że coś działa na sprzęcie.

## DOWÓD UKOŃCZENIA

1. Lista plików i wynik pełnych testów w CI, zielony na gałęzi. Nazwy testów pominiętych i powód.
2. Etap 1: test, który padał przed poprawką i przechodzi po niej, dla każdego z punktów 1, 2, 3 i 5.
3. Stare projekty (stary `EPM`, `CORE01-D`, ADA Secure układ 1) otwierają się i działają bez zmian.
4. EPM na emulatorze, każdy z osobnym testem: 1 wszystkie rejestry i skale; 2 brak odpowiedzi; 3 stycznik sklejony; 4 stycznik nie załączył; 5 brak fazy; 6 bilans niezgodny; 7 przeciążenie ze zwłoką i histerezą; 8 utrata wiarygodności; 9 restart EPM; 10 luka w próbkach; 11 zły CRC; 12 wolny odbiorca; 13 zamknięcie oscyloskopu w trakcie zapisu zdarzenia; 14 CSV zgodny z próbkami; 15 odrzucone K1 bez W1 i próg ponad 70 A; 16 energia ponad 2^53; 17 jasność wysłana ponownie po powrocie łączności; 18 `PROT.*` bez EPM.
5. Zrzuty: analizator, oscyloskop, DEMO, nadzór w Studio, ADA Secure ze strefami.
6. Zmierzony czas obiegu magistrali: CORE + 2 x ADA-16 + KARIS-8 + ADA Secure + EPM.
7. Lista rzeczy niezrobionych i pytań. Nie skracaj jej.
