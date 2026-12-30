# EPM01 i FRONT05 rev. D: niezależna recenzja, 30.12.2026

Recenzent pracował na plikach KiCad i kartach, bez wglądu w generator. Nic nie zmierzono na sprzęcie.

| Nr | Waga | Uwaga | Co zrobiono |
|---|---|---|---|
| 1 | krytyczna | Wolne zaciski X1102-1, X1201-7, X1202-3 to pływający metal: odstęp przez nie 2,9-3,5 mm zamiast 5,5 mm. DRC tego nie widzi | wylewki i tor K1 odsunięte; zmierzone 5,63 / 5,62 / 5,62 mm (`ZRODLA/EPM/odstepy.py`), napisy NC |
| 2 | ważna | G5NB-1A4 ma styk 3 A, nie 5 A | w projekcie i BOM G5NB-1A4-E (5 A 250 V AC, 3 A 30 V DC) |
| 3 | ważna | Łeb śruby H1 4,8 mm od 230 V | początek toru L1 przesunięty; 5,63 mm |
| 4 | drobna | Próg prądu może zamknąć K1, K2 bez procesora, gdy ma zezwolenie | tak ma być; start mierników opisany w wymaganiach programu |
| 5 | drobna | Szybkie powtarzanie TRIP omija limit czasu | opisane: przerwa 1,5 s |
| 6 | drobna | Wolne opadanie F_OK | opisane |
| 7 | drobna | Wyłączone W ma 21 V przez 22 kΩ | opisane |
| 8 | drobna | Brak gaszenia i kontroli styków K1, K2; zwarty tranzystor nie jest wykrywany | gaszenie przy cewce w szafie; opisane jako ryzyko |
| 9 | drobna | Łeb śruby H2 0,18 mm od masy RS-485 | teraz ponad 0,5 mm, podkładki do 6 mm |
| 10 | drobna | Klasa izolacji F0505S nieznana | bez zmian, przewód PE obowiązkowy |
| 11 | drobna | Wyjęta tylko J302 zasila procesor bokiem | opisane |
| 12 | drobna | Tory W1-W3 zwężone do 0,5 mm przy kluczu | bez zmian (rozstaw nóżek), do próby cieplnej |

**Potwierdzone:** kolejność wszystkich sześciu listew i napisy; S1 na wejście dodatnie, S2 na ujemne, fazy napięć i prądów zgodne; nóżki ISO7762F; brak zasilania po dowolnej stronie albo wyjęte taśmy nie załączają K1 ani K2; 4096 stanów logiki; limit czasu 0,33 / 0,56 / 0,89 s; taśmy 40 z 40 styków; przetwornica pomiaru ok. 150 z 200 mA.

**Niesprawdzone:** nóżki 19-337 (rysunek w karcie był dla recenzenta nieczytelny, projektant odczytał je z rysunku), pełny opis TPS4H160B, metal wewnątrz zacisków, grzanie, rzeczywiste przebiegi włączania.

Poprawki 1-3 sprawdziły skrypt `odstepy.py` i DRC, nie ten sam recenzent po raz drugi.

**D.1 (30.12, po recenzji):** F201 i D202 przesunięte spod stopki ścianki obudowy, strona 24 V ułożona od nowa. Sprawdzone automatycznie (DRC, netlista, odstępy), recenzent tej wersji nie oglądał.
