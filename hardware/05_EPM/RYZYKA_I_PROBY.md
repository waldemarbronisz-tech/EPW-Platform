# EPM: ryzyka i próby

| Nr | Ryzyko | Co zrobić |
|---|---|---|
| 1 | Obudowa D9MG znana z modelu 3D, nie z pomiaru | wydruk 1:1 na tekturze 1,6 mm, pomiary z `POMIARY_OBUDOWY.md` |
| 2 | Izolacja PS501 (F0505S, 3 kV DC): karta nie podaje klasy | traktować jako funkcjonalną, PE obowiązkowo; próba napięciem |
| 3 | Karta ADE9000 nie mówi wprost, czy liczniki pracują podczas czytania bufora | sprawdzić na płytce uruchomieniowej przed zamówieniem |
| 4 | Przesunięcie próbkowania między miernikami | wyznaczać po starcie z U2 |
| 5 | Błąd fazy SCT-013 | kalibracja w 3-4 punktach prądu, osobno dla każdej sztuki |
| 6 | Reset pojedynczego miernika przy włączonym zezwoleniu i zawieszonym programie | może wyłączyć; próba |
| 7 | Nasycenie przekładnika przy zwarciu | próba z prądnicą, próg nie wyżej niż ok. 70 A |
| 8 | Nóżki F0505S i generatora Y1251 | porównać z kupioną sztuką |
| 9 | Funkcje nóżek STM32H723 | wczytać do CubeMX |
| 10 | Udar 6 kV: rezystory bez zapasu | ogranicznik przepięć przed modułem |
| 11 | Przerwa 0 V modułu przy podłączonych cewkach | próba z prawdziwą cewką, zanim wyzwalacze zostaną podłączone |
| 12 | Trwałe zwarcie +5 V: dioda D203 (3 A) wobec ograniczenia ok. 7,5 A | próba zwarcia, ewentualnie dioda 5 A |
| 13 | Zegar mierników: ok. 18 pF wobec 15 pF z karty generatora | zmierzyć wypełnienie na nóżce 29 |
| 14 | Szum U2 od SPI | zmierzyć z pracującym SPI i bez |
| 15 | K1 i K2 zasilane z przetwornicy pomiaru (200 mA): z oboma przekaźnikami ok. 160 mA | zmierzyć 5 V i 3,3 V pomiaru przy załączeniu obu, sprawdzić, czy mierniki się nie resetują |
| 16 | Trwałość styków K1, K2 przy cewkach | próba z docelowym stycznikiem i warystorem, 1000 cykli |
| 18 | Wyjęta tylko taśma J302: linie z EPM01 zasilają wyłączony procesor przez 33 Ω | taśmy wkładać i wyjmować bez zasilania |
| 17 | Izolacja styków od części pomiarowej i od 24 V | próba napięciem 2 kV AC przed pierwszym podaniem 230 V |

Kolejność uruchamiania: 1) 24 V z ograniczeniem 0,5 A bez 230 V, szyny 5 V, 3,3 V, 3,3 V pomiaru; 2) taśmy i procesor; 3) komunikacja z miernikami; 4) napięcia z autotransformatora przez separację; 5) prądy; 6) wyłączanie na żarówce, potem na cewce; 7) zanik i powrót zasilania w każdej kolejności, z oscyloskopem na W1-W3, K1 i K2.
