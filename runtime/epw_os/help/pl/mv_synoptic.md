# Schemat synoptyczny

Main View to strona startowa programu — schemat jednokreskowy instalacji
przykładowej, z lewej strony ekranu.

Układ (od góry): Zasilanie wejściowe → **Q1** (wyłącznik, DO01) →
**KMG** (stycznik generatora, DO02) → szyna zbiorcza → dwa odejścia:
**KM1** (stycznik, DO03) zasilający "DOM" i **KM2** (stycznik, DO04)
zasilający "WARSZTAT".

Każdy aparat rysowany jest w kolorze pokazującym jego aktualny stan
(otwarty/zamknięty) i reaguje na kliknięcie — patrz
[Sterowanie aparatami i wymagane uprawnienia](help://mv_control).
Nazwy "DOM"/"WARSZTAT" oraz opisy aparatów pochodzą z tych samych
opisów, które ustawia się w Control Outputs — zmiana opisu tam pojawi
się tutaj po ponownym otwarciu programu.

## Przyciski

Ekran może mieć **przyciski** (symbol „Przycisk” w edytorze). Przycisk
nie steruje aparatem — pisze jeden **bit wewnętrzny WE** logiki
(np. `M.START`), a logika czyta go blokiem „Wejście bitowe”. Nasadka
przycisku pokazuje wartość bitu: zielona = TRUE. Tryb ustawia projektant:
**przełączanie** (każde kliknięcie odwraca bit) albo **impuls** (TRUE,
po zadanym czasie FALSE). Zapis podlega tym samym zasadom co na stronie
[Bity wewnętrzne](help://dio_internal_bits): poziom dostępu z rejestru
bitu, wpis w dzienniku audytowym, bit wymuszony ze Studia nie daje się
przełączyć — odmowa pokazuje powód.

## Przyciski alarmowe

Przycisk może zamiast bitu nieść **działanie alarmowe**: uzbrój, uzbrój
nocą, rozbrój, zablokuj linię, odblokuj, rozpocznij lub zakończ test,
wycisz sygnalizator — na strefie albo linii wskazanej w Studio. Kliknięcie
najpierw pyta, potem idzie jako **żądanie** do systemu alarmowego: z
modułem `ADA-SEC` w projekcie żądanie wychodzi przez menedżera komend do
modułu, który decyduje we własnym firmware; bez modułu decyduje system
alarmowy w oprogramowaniu. Panel sam nigdy nie zmienia stanu alarmu.
Odmowa (za niski poziom, strefa niedostępna dla tej osoby, „nie” od
modułu) pokazuje powód; uzbrojenie przy otwartej linii pyta „uzbroić mimo
to?” i wymienia linie. Nasadka świeci, gdy działanie obowiązuje (strefa
uzbrojona dla „uzbrój”); blokada linii nie ma takiego odczytu, więc jej
nasadka pozostaje ciemna.

## Odtwarzanie (czarna skrzynka)

Sterownik prowadzi **czarną skrzynkę**: stan każdego tagu w każdej
chwili ostatniego okresu pracy (bufor kołowy na 100 000 zmian; gdy się
zapełni, najstarsze zmiany znikają, a początek dostępnego czasu przesuwa
się do przodu). Przycisk **Odtwarzanie** uruchamia suwak czasu: ekran
rysuje stan z wybranej chwili dokładnie tak, jak rysował go wtedy — te
same symbole, te same kolory, z tych samych wartości i jakości. Żółty
pasek z czasem mówi, że to przeszłość. Na czas odtwarzania **przyciski
i aparaty nie przyjmują poleceń** — kliknięcie nic nie robi, żadne
żądanie nie wychodzi. **Na żywo** (ponowne naciśnięcie przycisku) wraca
do bieżącego stanu.

**Zrzut czarnej skrzynki** (Operator) zapisuje całą zawartość bufora do
pliku JSON w katalogu `blackbox/` sterownika; sterownik robi to też sam,
gdy pojawi się alarm, nie częściej niż raz na minutę, i zachowuje 20
ostatnich plików. Plik odtwarza się tym samym mechanizmem co suwak, ale
panel nie ma jeszcze otwierania pliku — to osobne zadanie. Czarna
skrzynka tylko czyta: nie jest drogą do wyjść.
