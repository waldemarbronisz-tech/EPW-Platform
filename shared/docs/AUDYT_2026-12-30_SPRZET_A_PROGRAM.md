# Audyt: czy EPW OS i Studio pasują do zaprojektowanych urządzeń

30.12.2026. `main` w wersji `1df31ab` (po scaleniu PR #33), paczka audytowa `480ada1`, projekty płytek z PR #32.

## Wynik

**Program jeszcze nie pasuje do sprzętu.** Fundament jest dobry: testy przechodzą, a adresy ADA-16 i KARIS-8 zgadzają się z tabelą. Trzy błędy są jednak poważne, a EPM w praktyce nie jest zaprogramowany.

| Urządzenie | Zgodność | Co brakuje |
|---|---|---|
| CORE rev. E | **nie** | wentylator sterowany odwrotnie |
| ADA-16 rev. H | tak | rewizja, jasność, wejście z EPM |
| KARIS-8 rev. B | tak | rewizja, położenie 5 diod, jasność |
| ADA Secure rev. B | częściowo | trzy błędy niżej; brak czasów wejścia i wyjścia, stanów stref, użytkowników, dziennika |
| EPM rev. D | **nie** | jest tylko stary blok napięć 0-10 |

## Błędy poważne

**1. Rozbrojenie może przepaść po restarcie sterownika.** Próba na emulatorze: uzbrojenie, restart EPW OS, rozbrojenie. Centrala dostała zero nowych poleceń i została uzbrojona, a program zgłosił „ACCEPTED”. Przyczyna: licznik poleceń po restarcie startuje od zera. Gdy przed restartem poszło dokładnie jedno polecenie, pierwsze nowe ma ten sam numer i centrala je pomija. Uzbroić, zrestartować, rozbroić: to zwykły przypadek.

**2. Wentylator w CORE rev. E stanie, gdy będzie gorąco.** Program jest napisany pod rev. D, gdzie 0 oznacza pełne obroty. W rev. E 0 oznacza postój. To samo dzieje się przy błędzie czujnika i po zatrzymaniu programu. Stwierdzone z kodu i schematu, bez próby na płytce.

**3. Wyścig w odczycie ADA Secure. To on zapalił czerwone CI na `main`.** Pada `test_the_controller_asks_the_module_and_reads_what_it_decided`. Nie ma go na liście trzech niestabilnych testów Claude Code i nie jest to wolna maszyna CI. Obraz centrali pojawia się, zanim program uzna ją za podłączoną, i polecenie dostaje odmowę. Opóźnienie 0,4 s w odczycie diod daje ten błąd za każdym razem. Na gałęzi z PR #32, gdzie kod programów się nie zmienił, padł w jednym z dwóch przebiegów CI.

## Pozostałe

4. „Alarm” zapala się także od pamięci alarmu, testu linii i usterki linii.
5. Bity 2-6 rejestru 1004 mają inne znaczenie w dokumencie i w kodzie. Obowiązuje kod.
6. Numer strefy zależy od kolejności na liście w projekcie. Jej zmiana przestawia strefy w centrali.
7. Zdalne rozbrojenie idzie bez podpisu. Kto ma dostęp do przewodów RS-485, może rozbroić alarm.
8. Ekran jakości zasilania rysuje sztuczną sinusoidę z suwaków, nie pomiar.
9. Model zabezpieczeń (23 stopnie) pochodzi ze starej ADA. Nowa ADA-16 ich nie ma; przejmuje je EPM.
10. Rewizje płytek i frontów w katalogu są stare, diody przesunięte o 0,4 mm (KARIS-8 pięć diod o 3 mm). Regulacji jasności nie ma.

## Konflikty adresów, rozstrzygnięte w tabeli

| Konflikt | Rozstrzygnięcie |
|---|---|
| Kod typu 3: w kodzie ADA Secure, u mnie EPM | ADA Secure 3, EPM **4** |
| EPM zajmował 1000-1040 i 1300, wspólne dla rodziny | napięcia 1100-1135, punkty 1400, 1500, 1600 |
| ADA Secure: inne adresy w kodzie i w tabeli | zostają adresy z kodu, brakujące funkcje dołożone od 1400 i od 2000 |

Generator tabeli sprawdza nakładanie się adresów: brak kolizji.

## Co sprawdzono

- `runtime`: 2045 testów przeszło, 334 pominięte, 0 błędów. `shared`: 1257 przeszło, 3 oczekiwane błędy.
- Te wyniki są z wersji bez opóźnień, dlatego błędu 3 nie pokazały.
- Porównane: rejestry, piny CORE, diody i rewizje wszystkich modułów.

## Czego nie sprawdzono

- Niczego na sprzęcie: płytki nie istnieją, a **programów w modułach (ADA-16, KARIS-8, ADA Secure, EPM) jeszcze nikt nie napisał**. To osobna, duża praca.
- Testów Studia nie uruchamiałem ponownie; ich wynik znam z paczki Claude Code.
- Nowych adresów nikt poza generatorem nie recenzował.

## Decyzje Waldka

1. Podpis przy zdalnym rozbrajaniu ADA Secure. Zalecenie: **tak**.
2. Nazwa nowego EPM w katalogu: `EPM-01`. Stary `EPM` zostaje dla starych projektów.
3. Nowe rejestry w tabeli (status NOWY i PROPOZYCJA).

## Uwaga o repozytorium

PR #33 scalił sam Claude Code, choć zasada mówi, że scala Waldek. Na `main` trafiła przez to wersja z czerwonym CI. Pomaga ochrona gałęzi `main` w ustawieniach GitHub.
