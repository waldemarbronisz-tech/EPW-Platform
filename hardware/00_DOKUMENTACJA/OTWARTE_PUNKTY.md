# Otwarte punkty

## Blokują zamówienie płytek

| Nr | Co | Kto |
|---|---|---|
| 1 | Przymiarka wydruków 1:1 w D9MG i D6MG. Wymiary D9MG są już z modelu 3D, lista w `POMIARY_OBUDOWY.md` | Waldek |
| 2 | Śruby frontów: otwór 2,5 mm nie daje luzu śrubie M2,5, dobrać po obejrzeniu słupków: w modelu 3D to kołki 2,6-3 mm bez otworu | Waldek |
| 3 | Dioda RGB 19-337, przekaźnik G5NB-1A4-E, F0505S, G6K, generator Y1251: porównać nóżki z kupioną sztuką | Waldek |
| 4 | Nóżki STM32G431 i STM32H723 wczytać do CubeMX | program |
| 5 | ADE9000: praca liczników podczas czytania bufora, na płytce uruchomieniowej | przed EPM |
| 5a | **KARIS-8, front:** diody 24V, RUN, TX, RX i ERR przesunięte o 3 mm od żebra pokrywy (x = 47,5 mm). Położenie żebra znane tylko z rysunku. Napisy przy górnej i dolnej krawędzi wchodzą pod ramkę | potwierdzić pomiarem D6MG |
| 5b | **Małe diody RGB:** jasność przez pokrywę i czytelność z 2-3 m sprawdzić na jednej płytce, zanim powstaną wszystkie fronty | prototyp |

## Blokują uruchomienie

| Nr | Co |
|---|---|
| 6 | **CORE rev. E: EPW OS steruje wentylatorem odwrotnie.** Najpierw program, potem włączenie |
| 7 | Programów ADA, ADA Secure, KARIS-8 i EPM nie ma. Wymagania są w README i `PROGRAM_WYMAGANIA.md` |
| 8 | CORE: `PSU_MAX_CURRENT` najwyżej 3000, po próbie cieplnej 4000, nigdy 5000 |
| 9 | ADA Secure: bezpiecznik w szafie 2 A zwłoczny, zasilanie 20-28 V |

## Świadomie zostawione

| Co | Dlaczego |
|---|---|
| ADA Secure: styki przekaźników 0,2 mm od cewki | tylko do 30 V DC. Napis jest na spodzie płytki, więc **nakleić „MAX 30 V DC, NIE 230 V” na osłonę zacisków** (także CORE) |
| EPM: próg prądu w mierniku, nie w osobnych komparatorach | koszt; zwarcia i tak wyłączają wyłączniki nadprądowe |
| EPM: jeden zacisk 0 V | brak miejsca: dwa przewody w jednej tulejce. Przerwa 0 V może pobudzić cewki, sprawdzić próbą |
| EPM: izolacja części pomiarowej funkcjonalna (F0505S) | część pomiarowa jest na PE; przewód PE obowiązkowy |
| ADA Secure: terminator magistrali alarmowej na ścieżce 78 mm | przy 19 200 b/s bez znaczenia |
| Diody RGB 19-337: niebieska i zielona znoszą tylko 150 V ESD | montować z opaską na nadgarstku, nie dotykać frontu bez pokrywy |
| Diody 24V, ZŁA POLARYZACJA, 5V i TX/RX magistrali w CORE bez regulacji jasności | świecą wprost z zasilania albo linii, działają też bez programu |
| EPM: styki K1, K2 zależą od zasilania części pomiarowej, położenie styku niesprawdzane | brak miejsca na osobne zasilanie; obwód krytyczny podłączyć do W1-W3 |
| CORE: podpory pod H3 i H4, frezowanie dwóch ścianek obudowy | wynika z miejsca na Raspberry Pi |

## Próby na prototypach

24 i 30 V na RS-485 z terminatorem i bez; grzanie CORE przy 3 i 4 A; zanik i powrót zasilania EPM w każdej kolejności; kalibracja przekładników; progi wejść ADA; udary i EMC. Szczegóły w README modułów.
