# EPM: mapa rejestrów Modbus (PROPOZYCJA)

Blok POWER 0-10, DIAG 500-504 i 600 zostają **bez zmian** jak w `shared/docs/EPM_REGISTER_MAP.md` w repozytorium: istniejące projekty działają dalej. POWER pokazuje U1 (przed stycznikiem). Wartości 32-bitowe: starsze słowo pierwsze.

## Napięcia, FC4

| Adres | Zawartość | Jednostka |
|---|---|---|
| 1000-1015 | U1: L1, L2, L3, L12, L23, L31, N-PE, częstotliwość, asymetria, kolejność faz, zapas | V x 10; Hz x 100; % x 10 |
| 1020-1035 | U2: jak wyżej | |
| 1040 | stan stycznika: 0 nieznany, 1 załączony, 2 wyłączony, 3 niezgodny z rozkazem, 4 brak fazy | |

## Punkt prądowy k = 1-4, FC4, początek 1100 + 100 (k - 1)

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
| +70 | alarmy bieżące (bity niżej) | |
| +71 | alarmy zatrzaśnięte | |
| +72 | jakość: 0 dobra, 1 brak kalibracji, 2 poza zakresem, 3 miernik nie odpowiada | |

Bity alarmów: 0 przeciążenie, 1 próg prądu w mierniku, 2 podnapięcie, 3 nadnapięcie, 4 brak fazy, 5 asymetria, 6 moc zwrotna, 7 bilans, 8 utrata wiarygodności pomiaru, 9 brak przekładnika.

## Nastawy nadzoru, FC3/6/16

Początek 2000 + 200 (k - 1), dziesięć funkcji po 8 rejestrów: załączona, próg (32 bity), histereza, zwłoka ms, zwłoka powrotu ms, wyjścia (bity W1-W3), zachowanie (bit 0 zatrzask, bit 1 wyłącz przy utracie wiarygodności).

2900: zachowanie po starcie (0 alarmy bez wyłączania do pierwszego pełnego pomiaru, 1 od razu). 2901: kasowanie alarmów (0xA5A5). 2910-2949: przekładnie, liczba zwojów w oknie, kierunek, przypisanie faz.

## Rejestrator, FC4 / FC3

| Adres | Zawartość |
|---|---|
| 3000 | stan: 0 stop, 1 pracuje, 2 wyzwolony, 3 gotowy, 4 błąd |
| 3001 | liczba zapisów |
| 3002-3003 | zgubione próbki od startu |
| 3010-3017 | wyzwalanie: źródło, kanał, próg, zbocze, czas przed i po (ms), ręczne |

Same przebiegi idą Ethernetem: `PRZEBIEGI_PROTOKOL.md`. Kalibracja nie jest dostępna przez zwykłe rejestry, tylko w trybie serwisowym.
