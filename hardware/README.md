# EPW: cała rodzina sprzętu

30.12.2026. Dziesięć płytek w pięciu urządzeniach. **Projekty kompletne, NIC NIE JEST ZATWIERDZONE DO PRODUKCJI: brakuje pomiaru obudów i prototypów. Niczego nie zbudowano ani nie zmierzono.**

| Katalog | Urządzenie | Płytki | Obudowa |
|---|---|---|---|
| 01_CORE | sterownik z Raspberry Pi 5 | CORE01 E.1, FRONT01 B.3 | D9MG |
| 02_ADA | 16 wejść, 16 wyjść | ADA01 H.1, FRONT02 C.3 | D9MG |
| 03_KARIS | KARIS-8, 8 wejść analogowych | KARIS01 B.1, FRONT03 A.3 | D6MG |
| 04_ADA_SECURE | alarm, 24 linie | SEC01 B.1, FRONT04 A.4 | D9MG |
| 05_EPM | miernik i nadzór EG | EPM01 D.1, FRONT05 D.1 | D9MG |

W każdym katalogu: `README.md` (podłączenie, parametry, zasady dla programu), `KICAD` (projekt i schemat PDF), `BOM` (części z cenami), `PRODUKCJA_HOLD_FOR_REVIEW` (gerbery, listy do JLCPCB, wydruk 1:1).

## Zacznij tu

1. `00_DOKUMENTACJA/POMIARY_OBUDOWY.md`: co wiadomo o obudowie i co jeszcze sprawdzić.
2. `00_DOKUMENTACJA/OTWARTE_PUNKTY.md`: co zostało i czyje to jest.
3. `00_DOKUMENTACJA/STAN_KONTROLI.md`: co sprawdzono i czym.

**30.12:** diody RGB na wszystkich frontach zmniejszone z 5 x 5 do 1,6 x 1,6 mm, jasność ustawiana z EPW OS (rejestry 750 i 751). EPM rev. D: normalna kolejność faz, przekładniki S1 S2, dwa styki K1 i K2.

Zamówienie płytek (dopiero po pomiarach): miedź wewnętrzna **35 µm** w ADA01, SEC01 i EPM01, laminat 1,6 mm. Po lutowaniu nóżki obciąć do 1,5 mm.
