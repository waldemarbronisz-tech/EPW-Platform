# EPW EPM: EPM01 rev. C i FRONT05 rev. C

29.12.2026. Miernik i nadzór rozdzielnicy EG. **Projekt płytek gotowy, NIE ZATWIERDZONY DO PRODUKCJI, nic nie zbudowano ani nie zmierzono. Program modułu nie istnieje.** Rev. A i niedokończona rev. B (AD7606C-18) to archiwum.

## Co mierzy

| Pomiar | Napięcia | Prądy L1-L3 |
|---|---|---|
| 1 | U1, przed stycznikiem głównym | szyny główne |
| 2 | U2, za stycznikiem | odpływ MH |
| 3 | U2 | odpływ WF |
| 4 | U2 | obwody EG |

Każdy pomiar ma osobny ADE9000: U, I, P, Q, S, PF, częstotliwość, energie, zapady, przebiegi 8 kS/s. Prąd N jest liczony z sumy faz. N-PE mierzą wolne kanały mierników 1 i 2.

- **Stycznik:** porównanie U1 i U2 pokazuje, że nie załączył, skleił się albo zgubił fazę.
- **Bilans:** szyny = MH + WF + EG. Przed stycznikiem odchodzą tylko lampki i ogranicznik przepięć, do pominięcia.

## Zaciski (patrząc od przodu, od lewej)

| Listwa | Styki |
|---|---|
| X1101, góra | wolny, U1 L3, wolny, U1 L2, wolny, U1 L1, wolny, N, PE |
| X1102, góra | PE, N, wolny, U2 L1, wolny, U2 L2, wolny, U2 L3, wolny |
| X201, góra | +24 V, 0 V, TRIP+, W1, W2, W3, A, B, 0 V magistrali |
| X1201, dół | ekran, szyny L1 P, N, L2 P, N, L3 P, N, EG L1 P, N |
| X1202, dół | MH L1 P, N, L2 P, N, L3 P, N, EG L2 P, N, ekran |
| X1203, dół | WF L1 P, N, L2 P, N, L3 P, N, EG L3 P, N, ekran |

W powyższych opisach dolnych listew P i N to końce przekładnika, nie przewód neutralny.

## Podłączenie

- **Przekładniki: 12 x SCT-013-000 (100 A / 50 mA), nie wersja 1 V.** P = żyła od końcówki wtyku (zwykle biała), N = od tulei (zwykle czerwona). Strzałka w stronę odbiorów. Tylko na izolowany przewód.
- Fazy przekładników i napięć muszą się zgadzać: L1 z L1.
- **Bezpiecznik 0,5-1 A na każdą fazę** obu pomiarów napięcia i ogranicznik przepięć przed modułem.
- Dwa osobne przewody PE (X1101 i X1102). Bez PE masa pomiarowa wisi, prąd do obudowy najwyżej ok. 0,6 mA.
- **0 V zasilania (drugi zacisk od lewej, X201-8): dwa przewody w jednej tulejce, podłączać pierwszy, odłączać ostatni.** Gdy zniknie, prąd modułu może popłynąć przez cewki.
- Zanik 24 V dłuższy niż ok. 1 ms resetuje moduł i kasuje zezwolenia progu: zasilać z UPS.
- TRIP+: osobny bezpiecznik 6 A w szafie, do 28 V. Cewki do 2,5 A na wyjście, razem do 5 A. Na wolne wyjście 2,2 kΩ do 0 V.

## Parametry (z kart i obliczeń)

| Parametr | Wartość |
|---|---|
| Napięcie | 230/400 V, dzielnik 6 x 820 kΩ / 1 kΩ (1:4921) |
| Prąd | sygnał przy 25 A: 128 mV; zakres przetwornika do ok. 139 A |
| Dokładność prądu | przekładnik 1-3 % według producentów, po kalibracji lepiej; **moc przy małym cos φ zależy od kalibracji fazy** (przekładnik do ok. 4°) |
| Zasilanie | 18-28 V DC, ok. 7 W |
| Łączność | RS-485 (znosi 24 V na liniach), Ethernet 10/100 do przebiegów |
| Pamięć przebiegów | 8 MB, ok. 18 s wszystkich kanałów |

**Zwarcie:** przy kilkuset amperach i więcej przekładnik się nasyca i pokaże za mało. Zwarcia wyłączają wyłączniki nadprądowe, nie EPM.

## Wyłączanie

Trzy wyjścia 24 V na cewki. Dwie drogi:

1. **Program** (funkcje nadzoru w EPM), przez bramkę watchdoga: zawieszony program nie wyda rozkazu.
2. **Próg prądu w ADE9000**, wprost przez izolator i logikę. Działa przy zawieszonym programie, ale raz ustawiony: po zaniku zasilania program musi go wpisać od nowa, a skasować zadziałanie też musi program.

To słabsze rozwiązanie niż osobne komparatory z rev. A, za to kilkaset złotych tańsze. **EPM nie zastępuje wyłączników nadprądowych ani RCD.**

Po każdym zaniku zasilania części pomiarowej sprzęt kasuje wszystkie zezwolenia, bo ADE9000 po starcie sam udaje zadziałanie progu.

## Montaż

- Elementy z obu stron, od spodu tylko niskie (do 1,8 mm): pod płytką jest ok. 2,5 mm.
- Nóżki przewlekane obciąć do 1,5 mm.
- Płytka 6-warstwowa, miedź wewnętrzna 35 µm.
- Dwie taśmy FFC 20 żył, 1 mm, typ A, do 15 cm: J301 do J201, J302 do J202. **Nie zamienić.**
- RJ45 jest od spodu frontu, nad zaciskami WF: wymaga wycięcia w obudowie.
- Inny czujnik: przekładnik .../5 A = 2 x 10 mΩ 2512 zamiast 5,1 Ω; cewka Rogowskiego = 2 x 4,7 kΩ zamiast 5,1 Ω i dołożone kondensatory C7x0/C7x1.

## Koszt materiałów (szacunek, 1 sztuka)

| | zł |
|---|---|
| EPM01 z obudową i płytką | ok. 710 |
| FRONT05 | ok. 195 |
| **Razem EPM** | **ok. 905** |
| 12 x SCT-013-000 po 32,51 zł | ok. 390 |

Rev. A kosztowała ok. 1690 zł. Bez montażu i wysyłki.
