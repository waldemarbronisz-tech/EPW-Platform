# Energia

Nastawy Energy Managera — części sterownika, która bilansuje produkcję
PV, sieć, magazyn i odbiory. Studio **nie dokłada tu żadnej funkcji**:
nazwy źródeł, nazwy i zakresy limitów oraz pola odbioru pochodzą
z runtime (`epw_os/energy/config.py`) i są odczytywane stamtąd, a każda
zmiana jest sprawdzana tą samą funkcją, którą sterownik sprawdza
sekcję przy starcie. Co sterownik by odrzucił, Studio pokazuje jako
odrzucone — jego słowami, na czerwono, u góry strony.

## Źródła

Tagi, z których Energy Manager czyta bilans: moc z sieci (dodatnia =
pobór), moc PV, moc magazynu, stan naładowania, obecność sieci,
częstotliwość, praca wyspowa, stop awaryjny, napięcia faz. To zwykle
tagi urządzeń z [EPW Connect](help://connect).

## Limity

Maksymalny pobór z sieci (opcjonalny — niezaznaczony znaczy „bez
ograniczenia"), rezerwa magazynu i histereza, margines nadwyżki
i tolerancja deficytu, zwłoki załączania i wyłączania, czas ustalania,
reakcja na nieświeże dane, potwierdzenie zaniku i powrotu sieci, progi
napięcia i częstotliwości, czas ręcznego nadpisania. Zakres każdego
pola widać w podpowiedzi; pochodzi z runtime.

## Odbiory

Co Energy Manager może przełączać: moc, priorytet (mniejsza liczba =
ważniejszy — załączany pierwszy, zrzucany ostatni), czy tylko
z nadwyżki PV, wyjście (punkt DO sterownika albo komenda do urządzenia
EPW Connect), minimalny SOC, minimalne czasy pracy i przerwy, limit
startów, zrzucanie przy deficycie, praca na zasilaniu awaryjnym, tag
sprzężenia, zakres komfortu, harmonogram i warunki.

## Na żywo

Z podglądem na żywo Studio pokazuje tryb pracy, stan sieci i wyspy,
zmierzone wielkości (wyliczone są tak podpisane) oraz każdy odbiór
z powodem jego stanu — tym, który podaje silnik. Studio niczego nie
przełącza i nie zmienia trybu; to robi się z panelu, przez Command
Managera.
