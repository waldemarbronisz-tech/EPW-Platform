# EPW EPM: EPM01 rev. D.1 i FRONT05 rev. D.1

30.12.2026. Miernik i nadzór rozdzielnicy EG. **Projekt płytek gotowy, NIE ZATWIERDZONY DO PRODUKCJI, nic nie zbudowano ani nie zmierzono. Program modułu nie istnieje.** Rev. A-C to archiwum.

**Zmiany w rev. D:** zaciski w normalnej kolejności L1, L2, L3, N, PE; przekładniki opisane L1 S1 S2, L2 S1 S2, L3 S1 S2; dwa styki K1 i K2 do cewek styczników; bez osobnego pomiaru prądu obwodów EG; małe diody RGB na froncie.

## Co mierzy

| Pomiar | Napięcia | Prądy L1-L3 |
|---|---|---|
| 1 | U1, przed stycznikiem głównym | szyny główne |
| 2 | U2, za stycznikiem | odpływ MH |
| 3 | U2 | odpływ WF |

Każdy pomiar ma osobny ADE9000: U, I, P, Q, S, PF, częstotliwość, energie, zapady, przebiegi 8 kS/s. Prąd N jest liczony z sumy faz. N-PE mierzą wolne kanały mierników 1 i 2.

- **Stycznik:** porównanie U1 i U2 pokazuje, że nie załączył, skleił się albo zgubił fazę.
- **Obwody EG** nie mają własnych przekładników: pobór = szyny - MH - WF. Przy małym poborze błąd takiego odejmowania bywa większy od wyniku. Przed stycznikiem odchodzą tylko lampki i ogranicznik przepięć, do pominięcia.

## Zaciski (patrząc od przodu, od lewej)

| Listwa | Styki |
|---|---|
| X1101, góra | wolny, U1 L1, wolny, U1 L2, wolny, U1 L3, wolny, N, PE |
| X1102, góra | U2 L1, wolny, U2 L2, wolny, U2 L3, wolny, N, PE, wolny |
| X201, góra | +24 V, 0 V, TRIP+, W1, W2, W3, A, B, 0 V magistrali |
| X1201, dół | szyny L1 S1, S2, L2 S1, S2, L3 S1, S2, wolny, **styk K1, K1** |
| X1202, dół | **styk K2, K2**, wolny, MH L1 S1, S2, L2 S1, S2, L3 S1, S2 |
| X1203, dół | WF L1 S1, S2, L2 S1, S2, L3 S1, S2, ekran, ekran, ekran |

S1 to początek, S2 koniec uzwojenia przekładnika.

## Podłączenie

- **Przekładniki: 9 x SCT-013-000 (100 A / 50 mA), nie wersja 1 V.** S1 = żyła od końcówki wtyku (zwykle biała), S2 = od tulei (zwykle czerwona). Strzałka w stronę odbiorów. Tylko na izolowany przewód.
- Fazy przekładników i napięć muszą się zgadzać: L1 z L1.
- **Bezpiecznik 0,5-1 A na każdą fazę** obu pomiarów napięcia i ogranicznik przepięć przed modułem.
- Dwa osobne przewody PE (X1101 i X1102). Bez PE masa pomiarowa wisi, prąd do obudowy najwyżej ok. 0,6 mA.
- **0 V zasilania (drugi zacisk od lewej, X201-8): dwa przewody w jednej tulejce, podłączać pierwszy, odłączać ostatni.** Gdy zniknie, prąd modułu może popłynąć przez cewki.
- Zanik 24 V dłuższy niż ok. 1 ms resetuje moduł i kasuje zezwolenia progu: zasilać z UPS.
- **Zaciski z napisem NC zostawić puste.** Są w środku bariery izolacji.
- Wyłączone wyjście W ma przez 22 kΩ ok. 21 V bez obciążenia (tak sprawdza się obwód cewki, prąd ok. 1,1 mA). Cewce to nie szkodzi, wejście elektroniczne może to uznać za sygnał.
- TRIP+: osobny bezpiecznik 6 A w szafie, do 28 V. Cewki do 2,5 A na wyjście, razem do 5 A. Na wolne wyjście 2,2 kΩ do 0 V.

### Styki K1 i K2: napięcie na cewkę stycznika

Styk zwierny bez własnego napięcia, przekaźnik Omron G5NB-1A4-E: do 5 A przy 230 V AC, do 3 A przy 24 V DC (obciążenie rezystancyjne). Połączenie: L (albo +24 V) przez bezpiecznik do 2 A, zacisk K1, drugi zacisk K1, cewka A1, cewka A2 do N (albo 0 V).

- **Przy cewce warystor 275 V (230 V AC) albo dioda (24 V DC).** Bez tego styk się wypala.
- **Impuls trwa najwyżej ok. 0,6 s** (rozrzut 0,3-0,9 s), pilnuje tego sprzęt. Pasuje do cewki wyzwalającej, przekaźnika z podtrzymaniem i stycznika, który sam się podtrzymuje. Zwykły stycznik bez podtrzymania po tym czasie odpadnie.
- Na zaciskach K1 i K2 może być 230 V także po wyłączeniu 24 V modułu.
- Jeżeli jeden styk jest na 230 V, drugi może być na 24 V: mają osobną izolację (5,5 mm).

## Parametry (z kart i obliczeń)

| Parametr | Wartość |
|---|---|
| Napięcie | 230/400 V, dzielnik 6 x 820 kΩ / 1 kΩ (1:4921) |
| Prąd | sygnał przy 25 A: 128 mV; zakres przetwornika do ok. 139 A |
| Dokładność prądu | przekładnik 1-3 % według producentów, po kalibracji lepiej; **moc przy małym cos φ zależy od kalibracji fazy** (przekładnik do ok. 4°) |
| Zasilanie | 18-28 V DC, ok. 7 W |
| Łączność | RS-485 (znosi 24 V na liniach), Ethernet 10/100 do przebiegów |
| Pamięć przebiegów | 8 MB, ok. 24 s wszystkich kanałów |

**Zwarcie:** przy kilkuset amperach i więcej przekładnik się nasyca i pokaże za mało. Zwarcia wyłączają wyłączniki nadprądowe, nie EPM.

## Wyłączanie

Trzy wyjścia 24 V (W1-W3) i dwa styki (K1, K2). Dwie drogi:

1. **Program** (funkcje nadzoru w EPM), przez bramkę watchdoga: zawieszony program nie wyda rozkazu.
2. **Próg prądu w ADE9000**, wprost przez izolator i logikę. Działa przy zawieszonym programie, ale raz ustawiony: po zaniku zasilania program musi go wpisać od nowa, a skasować zadziałanie też musi program.

Styki: program steruje K1 i K2 osobno. Próg prądu zamyka K1 tylko razem z W1, a K2 razem z W2, jeśli w nastawach jest na to zgoda.

**Styki są słabszą drogą niż W1-W3:** ich cewki zasila izolowana część pomiarowa. Gdy ona padnie, K1 i K2 nie zadziałają, a W1-W3 tak (z programu). Obwód, który musi się wyłączyć, podłączyć do W. Położenia styku moduł nie sprawdza, skutek widać po napięciu U2.

To słabsze rozwiązanie niż osobne komparatory z rev. A, za to kilkaset złotych tańsze. **EPM nie zastępuje wyłączników nadprądowych ani RCD.**

Po każdym zaniku zasilania części pomiarowej sprzęt kasuje wszystkie zezwolenia, bo ADE9000 po starcie sam udaje zadziałanie progu.

## Montaż

- Elementy z obu stron, od spodu tylko niskie (do 1,8 mm): pod płytką jest ok. 2,9 mm, a na 2 mm od krawędzi tylko 0,3 mm.
- Nóżki przewlekane obciąć do 1,5 mm.
- Płytka 6-warstwowa, miedź wewnętrzna 35 µm.
- Dwie taśmy FFC 20 żył, 1 mm, typ A, do 15 cm: J301 do J201, J302 do J202. **Nie zamienić.**
- Śruby M3 bez podkładek szerszych niż 6 mm: przy H1 jest 5,6 mm od łba do 230 V.
- Front na 4 tulejkach 4 mm.
- RJ45 jest od spodu frontu, nad zaciskami WF: wymaga wycięcia w obudowie.
- Inny czujnik: przekładnik .../5 A = 2 x 10 mΩ 2512 zamiast 5,1 Ω; cewka Rogowskiego = 2 x 4,7 kΩ zamiast 5,1 Ω i dołożone kondensatory C7x0/C7x1.

## Koszt materiałów (szacunek, 1 sztuka)

| | zł |
|---|---|
| EPM01 z obudową i płytką | ok. 750 |
| FRONT05 | ok. 225 |
| **Razem EPM** | **ok. 975** |
| 9 x SCT-013-000 po 32,51 zł | ok. 293 |

Bez montażu i wysyłki. W rev. C podane było 905 zł, ale z ceną płytek 4-warstwowych; obie mają 6 warstw, więc uczciwie wychodziło ok. 1035 zł. Ceny szacunkowe.
