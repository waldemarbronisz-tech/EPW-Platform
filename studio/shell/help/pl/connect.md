# EPW Connect

Obce urządzenia, które sterownik odpytuje i których wartości stają się
tagami: falownik, licznik energii, magazyn, pompa ciepła, wentylacja.
Każde urządzenie powstaje z **profilu** — mapy rejestrów albo punktów
końcowych opisującej konkretny model — i dostaje adres właściwy dla
protokołu profilu.

## Skąd są profile

Profile leżą w runtime (`epw_os/connect/profiles`) i Studio czyta je
stamtąd; sterownik z podglądem na żywo dokłada swoje. Dziś są to
**wyłącznie profile symulatora i ogólny profil SunSpec**. Profile
prawdziwych urządzeń — konkretnego falownika, licznika, magazynu, pompy
ciepła — **nie istnieją**, bo nie ma ich dokumentacji producenta. To
stan **BLOCKED — MISSING SOURCE**, napisany wprost na stronie; żaden
rejestr nie jest wymyślony. Profil pokazuje też, czy był zweryfikowany
na sprzęcie — dziś żaden nie był.

## Urządzenie

Identyfikator (litery, cyfry, podkreślenie), nazwa, profil, czy jest
włączone i czy sterownik może do niego **pisać**. Zapisy idą wyłącznie
przez Command Managera — tak samo jak każda komenda z panelu — więc
blokady logiki obowiązują i tu. Adres zależy od protokołu: Modbus TCP
(host, port, adres jednostki), Modbus RTU (port szeregowy, adres), REST
(URL, limit czasu), MQTT (broker, port, prefiks tematów).

**Loginy, hasła i tokeny nigdy nie są częścią projektu.** Podaje się je
na sterowniku, w pliku lokalnym; plik projektu ich nie zawiera, a przy
zapisie są wycinane.

## Na żywo

Z podglądem na żywo kolumna „Stan" pokazuje, czy sterownik ma z
urządzeniem łączność, a tabela odczytów — wartości zaznaczonego
urządzenia z jakością i wiekiem. Jeśli na sterowniku plik lokalny
przykrywa sekcję z projektu, sterownik to zgłasza i Studio pokazuje tę
uwagę.

## Sprawdzanie projektu

[Sprawdź projekt](help://validation) zgłasza urządzenie z nieznanym
profilem oraz urządzenie RTU na tym samym porcie szeregowym, co
magistrala kart — dwa mastery na jednym przewodzie.
