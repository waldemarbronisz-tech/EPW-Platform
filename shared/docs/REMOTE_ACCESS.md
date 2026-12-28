# Dostęp zdalny do EPW OS: konta, logowanie, panel w przeglądarce (etap 4)

Stan: **IMPLEMENTED — REQUIRES VALIDATION** (sprawdzone na wirtualnej
magistrali i atrapie płyty, nie na sprzęcie; przeglądarka: zrzuty z
silnika Chromium wbudowanego w Qt). Kod: `runtime/epw_os/backend/api.py`,
`runtime/epw_os/core/web_accounts.py`, `runtime/epw_os/web/`.

## Zasada

Sterownik ma być obsługiwalny i diagnozowalny z przeglądarki, przez VPN,
z tymi samymi uprawnieniami co z panelu dotykowego — **bez drugiej drogi
sterowania**. Każda komenda z przeglądarki to `POST /api/v1/commands`,
czyli `CommandManager` z pełną weryfikacją (safety kernel, blokada
logiki, bit zezwolenia, wymuszenia, LOCAL/REMOTE). Odrzucenie wraca z
powodem i trafia do dziennika.

## Jedno konto, trzy drogi wejścia

Konto (kto istnieje, poziom User/Operator/Engineer, strefy, włączone) to
**lista użytkowników projektu** (Studio → alarmówka → użytkownicy;
`intrusion_users` w `projekt.epw`). Musi to być ta sama osoba przy
klawiaturze, w przeglądarce i w Home Assistant — dlatego tożsamość jest
jedna i jedzie z projektem, a **poświadczenia zostają na sterowniku**,
nigdy w projekcie i nigdy w repozytorium:

| droga | kto | poświadczenie | plik na sterowniku | ważność |
|---|---|---|---|---|
| PIN | człowiek przy panelu dotykowym | kod | `access.local.json` (SHA-256) | sesja panelu |
| **hasło + sesja** | **człowiek w przeglądarce** | hasło ≥ 8 znaków | `web_accounts.local.json` (PBKDF2-HMAC-SHA256, 310 000 iteracji, sól 16 B) | ciasteczko `epw_session` HttpOnly SameSite=Strict; 30 min bezczynności, 12 h maksimum (ustawialne) |
| token | maszyna: Home Assistant, Studio, skrypt | token zdalny osoby (`access_manager`) albo token poziomu (`api_tokens.local.json`) | SHA-256 | bez wygasania, cofany przez ponowne wydanie |

Limit prób: 5 nieudanych logowań hasłem na login **lub** adres → 5 minut
blokady, także dla poprawnego hasła. Sesje żyją tylko w pamięci — restart
wylogowuje wszystkich. Konto wyłączone w projekcie (`enabled: false`) nie
wchodzi żadną drogą, a otwarta sesja ginie przy następnym zapytaniu.
Zmiana hasła kończy wszystkie sesje tej osoby.

### Gdzie zakłada się konta i hasła

- **Tożsamość**: Studio (użytkownicy alarmówki), wgranie projektu.
  Uzasadnienie: konto musi być jedno dla trzech dróg, a użytkownicy już są
  w projekcie i w `AccessManager`; druga, równoległa lista na sterowniku
  rozjechałaby się z pierwszą.
- **Hasło**: na sterowniku — Engineer w panelu webowym (strona „Konta”,
  `PUT /api/v1/accounts/{id}/password`), sama osoba dla siebie (z podaniem
  obecnego hasła), albo narzędzie `python tools/epw_web_password.py JAN`
  (pierwsze hasło instalacji, gdy nikt nie może się jeszcze zalogować).
- **PIN** i **token zdalny**: jak dotąd, Engineer na panelu.

## Logowanie także na odczytach

Każdy punkt API wymaga tożsamości (sesja, token osoby albo token
poziomu). **Jedyny wyjątek: `GET /api/v1/health`** — stan procesu i nazwy
podsystemów, bez danych instalacji. Dokumentacja OpenAPI (`/docs`,
`/openapi.json`) jest wyłączona. Test `test_every_api_route_refuses_an_
anonymous_caller_except_health` przechodzi po **całej tablicy tras**
aplikacji, więc nowy punkt bez logowania zatrzyma CI.

Ustawienie `controller.local.json`:

```json
"api": {
  "open_local_reads": false,
  "session_idle_minutes": 30,
  "session_max_hours": 12,
  "cookie_secure": false
}
```

`open_local_reads: true` zostawia odczyty otwarte **tylko** dla połączeń z
samego sterownika: adres 127.0.0.1 **i** brak nagłówków pośrednika.
Ruch przez `tailscale serve`, nginx itp. też przychodzi z 127.0.0.1, ale
niesie `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto`,
`X-Real-IP`, `Forwarded`, `Via` albo `Tailscale-User-Login` — taki ruch
zawsze musi się zalogować. Otwarte odczyty lokalne są poziomem User:
nigdy nie sterują.

Dziennik zapisuje **kto**: `WEB:Jan Kowalski` (sesja), `API:Jan Kowalski`
(token osoby), `API:Engineer` (token poziomu — maszyna), `LOCAL:User`
(otwarty odczyt lokalny). Nieudane logowania: `WEB_LOGIN_FAILED` z podaną
nazwą oznaczoną jako deklaracja, `API_AUTH_FAILED` z rozpoznaną
tożsamością.

## Nasłuch i VPN

Domyślnie API i panel nasłuchują na **127.0.0.1:8000**. `0.0.0.0` nigdy
nie jest domyślne; inny adres w `controller.local.json` jest głośno
zgłaszany przy starcie. Dostęp z zewnątrz: VPN (np. Tailscale) i
`tailscale serve --bg http://127.0.0.1:8000` na sterowniku — pośrednik
daje HTTPS, a jego nagłówki sprawiają, że każdy odczyt wymaga logowania
nawet przy `open_local_reads`. Przy HTTPS ustaw `cookie_secure: true`.
Przypadkowe przekierowanie portu na routerze nic nie da, bo proces nie
słucha na adresie sieciowym.

## Panel w przeglądarce (`/panel/`)

Pliki statyczne (`index.html`, `panel.css`, `panel.js`, `i18n.json`),
serwowane przez FastAPI, bez frameworku, bez budowania, bez bibliotek i
zasobów z internetu; styl Win98 według `STUDIO_UI_STANDARD.md`
(`#C0C0C0`/`#D4D0C8`, Tahoma 11 px, bevel 2 px, granat `#000080`);
czytelny na telefonie (pasek nawigacji zwija się do kafelków, czcionka
14 px). Teksty PL/EN z `i18n.json` (test pilnuje równości kluczy).

| strona | co pokazuje | sterowanie |
|---|---|---|
| Przegląd | projekt i rewizja, stan podsystemów, program logiki, tryb pracy, miejsce sterowania, magistrale z liczbą odpowiadających kart, płyta CORE (`Cabinet.Core.*`), aktywne alarmy | — |
| Wejścia | tagi `*.DI.*` z opisem i lokalizacją z rejestru punktów, jakość | — |
| Wyjścia | aparaty z `command` i sprzężeniem, tagi `*.DO.*`; przyciski ZAŁĄCZ/WYŁĄCZ | tylko Operator+, z potwierdzeniem, `POST /api/v1/commands`; w LOCAL przyciski wyłączone i baner |
| Analogi | tagi `*.AI.*` przeliczone z `signal_type`/zakresów punktu (jednostka), surowa wartość obok | — |
| Alarmy | lista aktywnych (id, komunikat, priorytet, stan, od kiedy) | brak potwierdzania z przeglądarki (poza zakresem) |
| Moduły | magistrale, karty: model, adres, odpowiada, stan nastaw, firmware/rewizja, napięcia modułu | — |
| Energia | tryb, bilans (`values`, pola obliczane oznaczone), odbiorniki | Operator+, z potwierdzeniem, istniejące `POST /api/v1/energy/*` (przez `EnergyManager` → `CommandManager`) |
| Konta | tylko Engineer: kto ma PIN/token/hasło, sesje; ustawianie haseł | `PUT /api/v1/accounts/{id}/password` |

Panel **nie edytuje struktury projektu** i nie zmienia nastaw. Nowe
punkty API: `POST/GET/DELETE /api/v1/session`, `GET /api/v1/accounts`,
`PUT/DELETE /api/v1/accounts/{id}/password`, `GET /api/v1/points`
(rejestr punktów, skalowanie, aparaty, lista komend `CommandManager`).

## Zapis odczytów modułów do historii (sprawdzone, bez zmian)

`Historian` subskrybuje `tag_changed` i zapisuje każdą zmianę tagu
przechodzącą przez strefę nieczułości, niezależnie od źródła — tagi
ADA-16/KARIS-8 (`ADA1.DI.*`, `K1.AI.*` w mA/V, `Device.<karta>.*`) i
płyty CORE (`Cabinet.Core.*`) trafiają tam tą samą drogą co dotychczasowe.
Nie wymagało to zmian w kodzie.

## Poza zakresem etapu 4 (świadomie)

Wykres historii i dziennik zdarzeń w przeglądarce (osobne zadanie),
potwierdzanie alarmów z przeglądarki, konta tworzone poza projektem.
