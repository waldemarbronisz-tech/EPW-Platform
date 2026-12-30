# Konfiguracja zespołu urządzeń

Sprzęt tego sterownika: moduły ADA-16, KARIS-8 i ADA-SEC na dwóch
magistralach RS-485, stare karty ELA/ADA/EPM, parametry magistral
i wykrywanie tego, co naprawdę odpowiada na przewodzie. To **jedyne**
miejsce, w którym powstają punkty.

## Fronty u góry

Pasek frontów rysuje każdy moduł z projektu tak, jak wygląda w szafie
— tą samą implementacją, której używa panel sterownika. Bez podglądu
na żywo fronty są szare. Z podglądem każda dioda pokazuje stan
**odczytany z modułu**: kolor diody RGB jest tym, co moduł zgłasza
w swoim obrazie, nigdy tym, co chcieliśmy ustawić. Dioda bez odczytu
jest „nie wiadomo", nie zgaszona. Diody TX/RX migają w rytmie ramek —
tego odpytywanie nie odda, więc są pokazane jako „ruch na magistrali"
wyliczony z odpytywania i tak podpisane.

## Zakładka „Rejestr kart"

Jeden wiersz = jeden fizyczny moduł:

| Kolumna | Znaczenie |
|---|---|
| **Id** | pierwszy człon każdego adresu tej karty (`ADA-1` → `ADA-1.DI.1`). Bez kropki i bez spacji |
| **Model** | `ADA-16`, `KARIS-8`, `ADA-SEC` albo model starej karty |
| **Kanały** | rodzaje i liczby kanałów; dla modeli z katalogu liczby są ograniczone przez sprzęt |
| **Adres Modbus** | zakres zależy od modelu: ADA-SEC 1–7 (przełączniki DIP), ADA-16 i KARIS-8 1–127, stare karty 1–247. Unikalny **na jednej magistrali** |
| **Lokalizacja** | gdzie stoi; dziedziczą ją wszystkie jej punkty |
| **Odpowiada** | tylko „Na żywo": czy sterownik ma z niej odczyt |
| **Magistrala** | A albo B. Ten sam adres na A i na B to dwa przewody — dozwolone |

Punkty powstają natychmiast w [Rejestrze punktów](help://points).
Zmniejszenie liczby kanałów usuwa nadmiarowe punkty razem z opisami,
usunięcie karty usuwa wszystkie jej punkty. Na sterowniku dzieje się to
samo przy [przeładowaniu projektu](help://controller).

## Zakładki ADA-16, KARIS-8, ADA-SEC

Każdy model ma swoją zakładkę z listą swoich modułów i nastawami tego,
który jest zaznaczony: czas utraty łączności (po tylu milisekundach bez
ramki od CORE moduł sam wchodzi w stan bezpieczny), wydłużanie impulsów
DI, cztery diody RGB. Pod spodem tabela kanałów.

**Wartości wyliczone są pokazane na szaro i nie da się ich tu zmienić.**
Czas impulsu i stan wyjścia DO po utracie łączności pochodzą z aparatu
podpiętego do punktu — zmienia się je w [Rejestrze
aparatów](help://devices). Tryb wejścia KARIS-8 pochodzi z typu
sygnału punktu (0–10 V albo 4–20 mA): **kanał bez typu sygnału jest
w module wyłączony i nigdy nie będzie odczytany** — Studio pokazuje to
na czerwono, a [Sprawdź projekt](help://validation) zgłasza błąd. Typ
zacisku ADA-SEC pochodzi z [linii dozorowej](help://lines).

Na dole: obraz nastaw (rejestry 900+), dokładnie taki, jaki sterownik
wyśle do modułu, odczyta z powrotem i porówna po CRC.

## Zakładka „Magistrale"

Magistrala A to dotychczasowa magistrala kart, B jest opcjonalna. Nowy
projekt dostaje 115200 8E1. Parametry to te, które runtime naprawdę
obsługuje: transport, port, prędkość, parzystość, bity danych i stopu.
Karta na magistrali B przy nieskonfigurowanej B jest błędem
sprawdzania projektu.

## Zakładka „Wykrywanie"

Sterownik przeszukuje wybraną magistralę w podanym zakresie adresów
(tylko odczyt bloku IDENT, między zwykłymi odpytaniami, niczego nie
zapisuje). Wymaga podglądu na żywo i poziomu Engineer. Wynik jest
porównany z projektem i każdy rozjazd wypisany: moduł z projektu, który
**nie odpowiada**; moduł na magistrali, którego **nie ma w projekcie**;
**inny typ** pod adresem niż w projekcie. Znaleziony moduł dodajesz do
projektu jednym przyciskiem — dostaje kanały z katalogu, adres i
magistralę z wyniku.
