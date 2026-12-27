# Energia i urządzenia

Strona pokazuje, co **EPW Connect** odczytuje z podłączonych urządzeń
(falownik, licznik, magazyn, pompa ciepła) i co robi z tym **Energy
Manager**. Dopóki nic nie jest skonfigurowane, obie funkcje są wyłączone.

## Tryby pracy

- **Tylko podgląd** — liczy i pokazuje, niczego nie przełącza. Tak
  sterownik startuje po restarcie.
- **Ręcznie** — odbiorniki przełącza osoba. Limity i czasy minimalne
  obowiązują nadal.
- **Automatycznie** — przełącza sterownik. Wymaga poziomu Inżyniera.
- **Stan bezpieczny** — wszystkie odbiorniki sterowane stąd są
  wyłączane. Wychodzi się z niego tylko ręcznie.

## Skąd są liczby

Gwiazdka i ramka przerywana oznaczają wartość **obliczoną** (moc domu =
sieć + fotowoltaika + magazyn). Pozostałe są zmierzone. Kreska oznacza,
że świeżego pomiaru nie ma — ostatnia liczba nie jest wtedy pokazywana
na schemacie i niczego nie załącza.

## Dlaczego odbiornik nie rusza

Kolumna **Powód** mówi to wprost: minimalny postój, za mała nadwyżka,
rezerwa magazynu, limit mocy z sieci, brak pomiaru, odmowa wyjścia.

## Czego ta funkcja nie robi

Nie zastępuje zabezpieczeń, falownika, BMS ani automatyki pompy ciepła i
nie tworzy pracy wyspowej. O pracy wyspowej tylko informuje, gdy zgłasza
ją falownik.
