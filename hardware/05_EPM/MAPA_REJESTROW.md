# EPM: mapa rejestrów Modbus (PROPOZYCJA)

Blok POWER 0-10, DIAG 500-504 i 600 zostają **bez zmian** jak w `shared/docs/EPM_REGISTER_MAP.md` w repozytorium: istniejące projekty działają dalej. POWER pokazuje U1 (przed stycznikiem). Wartości 32-bitowe: starsze słowo pierwsze.

**Zmiana adresów 30.12.2026.** Pomiary przesunięte tak, żeby EPM miał te same wspólne bloki co reszta rodziny: 900 tożsamość (typ **4**), 1000-1002 stan, CRC i czas pracy, 700-703 napięcia, 710-749 osiem diod RGB, 1300-1317 obraz diod, 399 zatwierdzenie. Nowy model w katalogu: `EPM-01`; stary `EPM` bez zmian. Nie sprawdzone na sprzęcie, programu modułu jeszcze nie ma.

## Stan modułu, FC4, jeden odczyt 1000-1019

| Adres | Zawartość |
|---|---|
| 1000 | bity: 0 gotowy, 1 nastawy przyjęte, 2 watchdog, 3 brak łączności z CORE, 6 zasilanie, 7 usterka, 8 alarm, 9 wyłączenie w pamięci, 10 próg w miernikach zezwolony, 11 mierniki odpowiadają |
| 1001, 1002 | CRC nastaw, czas pracy w s |
| 1003 | stycznik według napięć: 0 nieznany, 1 załączony, 2 wyłączony, 3 niezgodny z rozkazem, 4 brak fazy |
| 1004 | rozkazy: bity 0-2 W1-W3, 3 K1, 4 K2; bity 8-10 przerwa w obwodzie cewki W1-W3 |
| 1005 | mierniki z przekroczonym progiem prądu, bity 0-2 |
| 1006 | zezwolenia progu: bity 0-2 EN11-EN13, 3 ENK1, 4-6 EN21-EN23, 7 ENK2, 8-10 EN31-EN33 |
| 1007 | usterki: 0 klucze wyjść, 1 zasilanie frontu, 2-4 mierniki 1-3, 6 wzorzec, 7 zezwolenia skasowane, 8 zegar, 9 karta SD |
| 1008-1012 | ostatnie wyłączenie: funkcja, punkt, czas UTC (2 rejestry), liczba wyłączeń |
| 1013-1015, 1016 | prąd W1-W3 w mA, napięcie TRIP w mV |
| 1017-1019 | rezerwa |

## Napięcia, FC4

| Adres | Zawartość | Jednostka |
|---|---|---|
| 1100-1115 | U1: L1, L2, L3, L12, L23, L31, N-PE, częstotliwość, asymetria, kolejność faz, THD L1-L3, kąty L1-L3 | V x 10; Hz x 100; % x 10; ° x 10 |
| 1120-1135 | U2: jak wyżej | |

## Punkt prądowy k = 1-3 (1 szyny, 2 MH, 3 WF), FC4, początek 1400 + 100 (k - 1)

| Przesunięcie | Zawartość | Jednostka |
|---|---|---|
| +0, +2, +4, +6 | I L1, L2, L3, N (liczony) | mA, 32 bity |
| +10 ... +16 | P L1, L2, L3, suma | W, 32 bity ze znakiem |
| +20 ... +26 | Q | var, 32 bity ze znakiem |
| +30 ... +36 | S | VA, 32 bity |
| +40 ... +43 | PF L1, L2, L3, suma | x 1000 ze znakiem |
| +44 ... +47 | cos φ | x 1000 ze znakiem |
| +50, +54 | energia czynna pobrana, oddana | Wh, 64 bity |
| +58, +62 | energia bierna ind., poj. | varh, 64 bity |
| +66 | asymetria prądów | % x 10 |
| +67 ... +69 | THD prądu L1-L3 | % x 10 |
| +70 | alarmy bieżące (bity niżej) | |
| +71 | alarmy zatrzaśnięte | |
| +72 | jakość: 0 dobra, 1 brak kalibracji, 2 poza zakresem, 3 miernik nie odpowiada | |
| +76 ... +78 | kąty prądów L1-L3 względem U1 L1 | ° x 10 |
| +80 ... +86 | największe prądy L1-L3 (mA) i moc czynna (W) od kasowania | 32 bity |

Bity alarmów: 0 przeciążenie, 1 próg prądu w mierniku, 2 podnapięcie, 3 nadnapięcie, 4 brak fazy, 5 asymetria, 6 moc zwrotna, 7 bilans, 8 utrata wiarygodności pomiaru, 9 brak przekładnika.

## Nastawy nadzoru, FC3/6/16

Początek 2000 + 200 (k - 1), dziesięć funkcji po 8 rejestrów: załączona, próg (32 bity), histereza, zwłoka ms, zwłoka powrotu ms, wyjścia (bit 0 W1, 1 W2, 2 W3, 3 styk K1, 4 styk K2), zachowanie (bit 0 zatrzask, bit 1 wyłącz przy utracie wiarygodności).

2900: zachowanie po starcie (0 alarmy bez wyłączania do pierwszego pełnego pomiaru, 1 od razu). 2901: kasowanie alarmów (0xA5A5). 2910-2939: przekładnie, liczba zwojów w oknie, kierunek, przypisanie faz.

Przy progu w mierniku (funkcja 1) K1 działa tylko razem z W1, a K2 razem z W2: tak jest zbudowany sprzęt. Inny zapis moduł odrzuca.

## Moc obwodów EG i jasność

| Adres | Zawartość |
|---|---|
| 1700-1707 | moc obwodów EG liczona: szyny - MH - WF, L1, L2, L3, suma, W, 32 bity ze znakiem |
| 750 | jasność całego modułu, 0-100 % (wszystkie moduły EPW) |
| 751 | jasność diod stanu i kanałów, 0-100 % (wszystkie moduły EPW) |

750 i 751 nie są zapisywane w module: CORE wysyła je po każdym połączeniu. Punkt 4 z rev. C usunięty. Pełna lista: `shared/docs/MAPA_REJESTROW_EPW.xlsx`.

## Rejestrator, FC4 / FC3

| Adres | Zawartość |
|---|---|
| 3000 | stan: 0 stop, 1 pracuje, 2 wyzwolony, 3 gotowy, 4 błąd |
| 3001 | liczba zapisów |
| 3002-3003 | zgubione próbki od startu |
| 3010-3017 | wyzwalanie: źródło, kanał, próg, zbocze, czas przed i po (ms), ręczne |

Same przebiegi idą Ethernetem: `PRZEBIEGI_PROTOKOL.md`. Kalibracja nie jest dostępna przez zwykłe rejestry, tylko w trybie serwisowym.
