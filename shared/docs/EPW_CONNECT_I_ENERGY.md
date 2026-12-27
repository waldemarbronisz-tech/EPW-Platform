# EPW Connect i Energy Manager

Dwa podsystemy EPW OS pracujące na CORE (Raspberry Pi). Nie mają własnych
płytek. Powstały według ECR-EPW-CONNECT-ENERGY-001. **Sprawdzone wyłącznie
na symulatorach. Z prawdziwym falownikiem, licznikiem, magazynem ani pompą
ciepła nie było żadnej próby.**

## Co było przed zmianą (audyt)

| obszar | stan w repozytorium | wniosek |
|---|---|---|
| Modbus | `drivers/modbus_driver.py`: jedna magistrala kart EPW, RTU i TCP, stałe adresowanie | klient i ramki użyte ponownie, sterownik kart nietknięty |
| MQTT | `core/mqtt_manager.py`: publikuje stan EPW i przyjmuje `Link.*` | nie jest czytnikiem urządzeń; Connect ma osobnego subskrybenta |
| tagi | `TagManager` z jakością i czasem | Connect publikuje `Ext.*`, Energy `Energy.*`, reszta systemu widzi zwykłe tagi |
| komendy | `CommandManager`: safety kernel, wymuszenia, logika, zezwolenie | odbiorniki na DO idą tą samą drogą, bez skrótów |
| `safety_kernel.py` | — | nie zmieniany |

## Sprzęt CORE

| interfejs | jest na CORE01 rev. D | do czego |
|---|---|---|
| Ethernet (gniazdo Raspberry Pi) | tak | Modbus TCP, SunSpec, REST, MQTT |
| RS-485, 2 porty izolowane | tak | port A: karty EPW; port B: Modbus RTU obcych urządzeń |
| USB | tak | przejściówki |
| CAN | **nie** | urządzenia tylko z CAN: gotowa izolowana bramka CAN–Ethernet, dobierana do konkretnego modelu |
| SG Ready | przez DO karty ADA **i przekaźnik** | wejścia pompy zwykle wymagają styku bezpotencjałowego, a ADA ma wyjścia tranzystorowe |
| wyjście 0–10 V | **nie** | osobny moduł wyjść analogowych; wejścia analogowe się do tego nie nadają |

## EPW Connect (`runtime/epw_os/connect/`)

`adapters` (protokół) → `profile` (dane modelu) → `model` (wspólne nazwy) →
`device` (tożsamość, odpytywanie, wiek) → `manager` (tagi). Zapis ma jedną
drogę: `commands`.

- **Znaki:** sieć > 0 pobór, magazyn > 0 rozładowanie, PV ≥ 0.
- **Jakość:** GOOD, STALE, BAD, UNKNOWN (w tagach `NOT_INITIALIZED`).
  Utrata łączności nigdy nie zamienia wartości na zero.
- **Tożsamość:** sam adres, który odpowiada, nie wystarcza. Profil podaje, co
  urządzenie ma zwrócić. Inna odpowiedź = `WRONG_DEVICE`, wszystkie wartości BAD.
- **Ponowienia:** 2, 4, 8… do 300 s. Każde łącze ma własny wątek.
- **Profil** to plik JSON. Wymaga nazwy dokumentu producenta, z którego
  pochodzą rejestry. Import zawsze ustawia `verified: false`.
- **Wykrywanie:** SunSpec sam opisuje swoją mapę. Zwykły Modbus tego nie
  potrafi, więc urządzenie dodaje się ręcznie.

Komenda przechodzi, gdy zgadza się wszystko: istnieje w profilu, sterowanie
tym urządzeniem włączono (`allow_control`, domyślnie nie), poziom dostępu,
miejsce sterowania, tryb LIVE, urządzenie ONLINE, zakres z instrukcji i
minimalny odstęp. Potem odczyt kontrolny. Każda próba trafia do dziennika.

## Energy Manager (`runtime/epw_os/energy/`)

| tryb | działanie | kto włącza |
|---|---|---|
| `MONITOR_ONLY` | liczy, nie przełącza; tak startuje sterownik | Operator |
| `MANUAL` | przełącza osoba, limity i czasy obowiązują | Operator |
| `AUTOMATIC` | przełącza sterownik | Engineer |
| `SAFE` | wszystkie odbiorniki wyłączane; wyjście tylko ręczne | Operator lub sygnał E-STOP |

Kolejność decyzji: SAFE → zanik sieci → limit mocy i rezerwa magazynu →
warunki i temperatura maksymalna → polecenie ręczne → temperatura minimalna →
harmonogram → nadwyżka z PV.

| scenariusz | realizacja |
|---|---|
| A nadwyżka PV | jeden odbiornik naraz, według priorytetu i zmierzonego skutku; najpierw magazyn, od `battery_first_soc_pct` także jego moc ładowania |
| B rezerwa magazynu | poniżej rezerwy odbiorniki elastyczne stoją; nieznany stan traktowany jak pusty. EPW nie steruje rozładowaniem |
| C ogrzewanie | SG Ready lub nastawa przez profil, granice temperatury |
| D zanik sieci | z pomiaru napięć lub sygnału falownika; milczący licznik = stan nieznany, nie zanik. Pracę wyspową tylko zgłasza falownik |
| E harmonogram | dni i godziny, warunki (np. alarm rozbrojony), minimalny SOC |

Zabezpieczenia przed taktowaniem: minimalna praca i postój, limit załączeń na
godzinę, zwłoki. Czasy przeżywają restart. Moc domu, nadwyżka i energia dobowa
są **obliczane** i tak oznaczone.

## Bezpieczeństwo

- Connect jest tylko klientem: nie otwiera żadnego portu Modbus.
- Hasła i tokeny wyłącznie w `config/connect_secrets.local.json` (poza gitem),
  API ich nie zwraca. Token REST tylko przez HTTPS, certyfikat sprawdzany.
- Modbus nie ma szyfrowania ani haseł. Urządzenia powinny stać w osobnej sieci
  (VLAN), do której dostęp ma CORE. To zadanie dla konfiguracji routera.
- Awaria chmury lub Connect nie wpływa na zabezpieczenia: żadne z nich z tych
  danych nie korzysta.

## Uruchomienie na symulatorze

    cd runtime
    python tools/connect_sim.py --port 1503

`epw_os/config/connect.local.json`:

    {"enabled": true, "devices": [
      {"id": "PV1", "profile": "epw_sim_pv_inverter", "connection": {"host": "127.0.0.1", "tcp_port": 1503, "unit": 1}},
      {"id": "MET", "profile": "epw_sim_meter", "connection": {"host": "127.0.0.1", "tcp_port": 1503, "unit": 2}},
      {"id": "ESS1", "profile": "epw_sim_ess", "connection": {"host": "127.0.0.1", "tcp_port": 1503, "unit": 3}}]}

`epw_os/config/energy.local.json`:

    {"enabled": true,
     "sources": {"grid_power": "Ext.MET.GRID.ACTIVE_POWER", "pv_power": "Ext.PV1.PV.ACTIVE_POWER",
                 "ess_power": "Ext.ESS1.ESS.ACTIVE_POWER", "soc": "Ext.ESS1.ESS.SOC"},
     "loads": [{"id": "CWU", "name": "Grzałka CWU", "power_w": 2000, "surplus": true, "output": {"target": "ADA01.DO.5"}}]}

API: `/api/v1/connect`, `/api/v1/energy`. Panel: strona **Energia**.

## Stan elementów zamówienia

| nr | element | stan |
|---:|---|---|
| 1 | audyt repozytorium | gotowy, wyżej |
| 2, 4, 5 | architektura, model danych, profile | IMPLEMENTED AND TESTED (symulator) |
| 3 | plan adapterów | niżej |
| 6 | Modbus TCP | IMPLEMENTED AND TESTED (symulator) |
| 6 | Modbus RTU | IMPLEMENTED — REQUIRES VALIDATION (ramki przez pseudoterminal, nie przez RS-485) |
| — | SunSpec, modele 1 i 101–103, odczyt | IMPLEMENTED — REQUIRES VALIDATION (sztuczna mapa) |
| — | REST, odczyt | IMPLEMENTED — REQUIRES VALIDATION (lokalny serwer testowy) |
| 7 | MQTT, odczyt | IMPLEMENTED — REQUIRES VALIDATION (bez prawdziwego brokera) |
| 8, 9 | Energy Manager i reguły | IMPLEMENTED AND TESTED (symulator) |
| 10 | EPW OS: tagi, alarmy, dziennik, API, strona panelu | IMPLEMENTED AND TESTED |
| 10 | Studio: edycja urządzeń i reguł, sekcje w `projekt.epw` | PROPOSED — dziś konfiguracja leży w plikach sterownika |
| 11 | zabezpieczenia programowe | IMPLEMENTED AND TESTED; podział sieci: PROPOSED |
| 12 | testy | `test_connect.py`, `test_energy.py`, `test_connect_integration.py`, `gui_smoke/test_page_energy.py` |
| 14 | rozszerzenia sprzętu | tabela „Sprzęt CORE” |
| — | profile prawdziwych urządzeń | BLOCKED — trzeba modeli i ich dokumentacji Modbus |
| — | zapis przez REST i MQTT | PROPOSED |
| — | BACnet/IP, CAN, KNX, OPC UA, OpenTherm | PROPOSED — najpierw bramka na Modbus lub MQTT |

Kolejność dalszych adapterów: zapis MQTT → BACnet/IP → pozostałe, gdy pojawi
się urządzenie, które ich wymaga.
