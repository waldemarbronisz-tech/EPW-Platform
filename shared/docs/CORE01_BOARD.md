# Płyta CORE01 rev. D w EPW OS (kontrakt, PROPOZYCJA)

**Niesprawdzone na sprzęcie (2026-12)** — płytki nie ma. To opis tego, co
EPW OS robi z płytą i skąd bierze liczby; każda pozycja „do potwierdzenia”
czeka na pierwszy egzemplarz. Kod: `runtime/epw_os/hardware/`
(`backend.py` — interfejs i mapa pinów, `core01_backend.py` — prawdziwa
płyta, `fake_backend.py` — atrapa do testów, `core_board.py` — usługa).
Wdrożenie: `runtime/RASPBERRY_PI_5_DEPLOYMENT.md`.

## Zasada

Warstwa sprzętowa jest wymienna: ta sama usługa pracuje na prawdziwej płycie
i na atrapie. **Bez płyty (PC, CI) nic nie jest budowane i nic nie jest
zgłaszane** — usługa powstaje tylko, gdy projekt ma `core.board` różne od
pustego. Płyta nazwana, ale niedostępna (nie Raspberry Pi, brak bibliotek
`gpiod`/`smbus2`): problem startowy `CORE_BOARD_UNAVAILABLE`, EPW OS pracuje
dalej bez niej. Usługa niczego nie steruje poza wentylatorem i diodami i nie
dotyka zabezpieczeń: „ekran informuje, sprzęt chroni”.

## Piny (BCM) i układy

| funkcja | pin / adres | uwagi |
|---|---|---|
| magistrale A, B | SC16IS752, SPI0 CS0, IRQ GPIO25, reset GPIO24 | nakładka `deploy/rpi5/epw-core01-rs485.dts`; porty w projekcie (`modbus_bus.port`, `modbus_bus_b.port`) |
| WD_KICK | GPIO17 | 50 zmian/s (min. 20) |
| PWR_OK_N | GPIO27 | 1 = 24 V poniżej ok. 19,3 V |
| akumulator | GPIO4 | 0 = praca z akumulatora |
| przycisk | GPIO26 | 0 = wciśnięty |
| NET, ALARM, STUDIO, TEMP | GPIO22, 23, 5, 6 | 1 = świeci |
| BUS A, BUS B | GPIO13, 19 | |
| wentylator | PWM GPIO12 (odwrócony), obroty GPIO16 (2 impulsy/obrót) | `dtoverlay=pwm,pin=12,func=4`, 25 kHz |
| SHT41 | I2C1 0x44 | `0xFD`, 6 bajtów, CRC-8 0x31 |
| INA237 | I2C1 0x40 | ADCRANGE ±40,96 mV (1,25 µV/LSB), AVG 64, bocznik 10 mΩ; VBUS 3,125 mV/LSB; DIETEMP 125 m°C/LSB |
| ADS1015 | I2C1 0x48 | kanał 0 = 5 V, 1 = 3,3 V, PGA ±4,096 V (2 mV/LSB), dzielniki 1:2 |
| LP5012 | I2C3 0x14 (GPIO14/15) | OUT0..11 = RGB1 R,G,B, RGB2 R,G,B …; `DEVICE_CONFIG0` bit 6 = włączony; po resecie przez watchdog wszystko ustawiane od nowa |

## Watchdog

WD_KICK zmienia stan co 20 ms **tylko wtedy**, gdy każda pilnowana pętla
**pracuje** — nie „jej wątek istnieje” (zablokowany wątek nadal jest
„żywy”), lecz „jej ostatni zakończony obieg jest świeży” (przegląd 912dcba,
pkt 1):

| pętla | znacznik | dopuszczalny wiek |
|---|---|---|
| `main` — pętla okresowa sterownika (SafetyKernel) | wiek ostatniego wywołania `TagManager.check_watchdogs()` z wątku kernela (kernel robi je na początku każdego obiegu; `TagManager` zapisuje znacznik tylko dla wątku o nazwie `SafetyKernel`); `safety_kernel.py` nietknięty | 3 × `poll_interval` + 1 s; do pierwszego obiegu wystarczy żywy wątek |
| `process` — pętla procesu (Qt albo tryb bez ekranu) | `EPWCore.heartbeat()` wołane z `main.py` (QTimer 500 ms / pętla 1 s), po `supervise_process_loop()` | 5 s |
| `logic` — skan logiki, gdy program jest wgrany | `LogicEngine.last_scan_at` | 3 × czas cyklu + 1 s |
| `bus_A`, `bus_B` — wątek każdej skonfigurowanej magistrali | `ModbusDriver.last_cycle_at` wobec `max_cycle_s()` | najdłuższy **dopuszczalny** obieg: każda karta z pełnym limitem czasu i ponowieniami, próby wykrywania, odstęp — razy 2, plus 1 s |

Milczący moduł nie zatrzymuje kopnięć: jego limit czasu jest wliczony w
najdłuższy dopuszczalny obieg, a brak odpowiedzi to alarm, nie powód do
zatrzymania watchdoga. Tag `Cabinet.Core.WatchdogKicking`.

Zawieszenie wątku SafetyKernel przed jego pierwszym obiegiem nie jest
wykrywane (wtedy liczy się tylko `is_alive()`) — świadome ograniczenie bez
zmiany `safety_kernel.py`.

Usługa płyty pracuje w dwóch wątkach: szybki (50 Hz, same piny: wejścia,
WD_KICK, zasilanie, akumulator, przycisk, odliczanie wyłączenia) i wolny
(10 Hz: czujniki I2C co 1 s, wentylator, diody, RGB, sieć). Każda część
obiegu jest osobno odporna na błąd — martwy LP5012 nie blokuje ani
watchdoga, ani wyłączenia. LP5012 jest zasilany z CORE_OK (wyjście
watchdoga): nie jest dotykany w `open()`, inicjowany dopiero gdy kopnięcia
trwają, czytany najwyżej raz na sekundę.

## Zasilanie

- PWR_OK_N = 1 (zdarzenie zbocza gpiod z własnego wątku, nie odpytywanie):
  `write_gate.suspend_writes()` natychmiast — `atomic_write_json`, zapis
  projektu i historian nie zaczynają nowych zapisów. Po powrocie:
  `resume_writes()` i wpis `POWER_DIP` (czas trwania) w dzienniku.
- Akumulator: tag `Cabinet.Core.OnBattery`, alarm `CORE_BATTERY`, wpisy
  `BATTERY_POWER` / `MAINS_POWER`. Dłużej niż `core.battery_shutdown_s`:
  bezpieczne wyłączenie z 3 s odliczaniem; jeśli w tym czasie wróci 24 V —
  restart (`request_restart`) zamiast wyłączenia (`request_shutdown`, kod
  wyjścia 4, `systemctl poweroff` w usłudze).
- Przycisk: krótko (< 1 s) — test diod 2 s (statusowe świecą, RGB białe);
  przytrzymany 3 s — bezpieczne wyłączenie (bez zamiany na restart).

## Czujniki, wentylator, alarmy (co 1 s)

| tag | źródło | alarm |
|---|---|---|
| `Cabinet.Core.Temperature` (°C, z `temperature_offset_c`) | SHT41 | `CORE_TEMPERATURE` > `temperature_alarm_c` |
| `Cabinet.Core.Humidity` (%) | SHT41 | — |
| `Cabinet.Core.DewPoint` (°C, wzór Magnusa 17,62/243,12) | obliczony | `CORE_CONDENSATION` gdy T − Td < `condensation_margin_c` |
| `Cabinet.Core.Supply24V`, `Current24V`, `PsuTemperature` | INA237 | `CORE_SUPPLY_24V` poza `v24_min..v24_max` |
| `Cabinet.Core.Supply5V`, `Supply3V3` | ADS1015 | `CORE_SUPPLY_5V`, `CORE_SUPPLY_3V3` |
| `Cabinet.Core.FanSpeed` (%), `FanRpm` | sterowanie, tacho | `CORE_FAN` gdy ≥ 30 % i obroty < `fan_min_rpm` przez 10 s |
| `Cabinet.Core.PowerOk`, `OnBattery`, `Button`, `WatchdogKicking` | GPIO | `CORE_BATTERY` |

Błąd czujnika: tagi dostają jakość BAD (ostatnia wartość zostaje), alarm
`CORE_SENSOR_<układ>`; przy błędzie SHT41 wentylator na 100 %. Krzywa
wentylatora: 0 % do `fan_on_c`, liniowo do 100 % przy `fan_full_c`.

Progi domyślne (propozycja, w projekcie): 24 V 20,4–28 V, 5 V 4,5–5,5 V,
3,3 V 3,0–3,6 V, alarm temperatury 60 °C, margines skraplania 2 °C,
wentylator 40–60 °C, min. 300 obr/min, akumulator 300 s.

## Diody

| dioda | świeci gdy |
|---|---|
| NET | podsystem API pracuje i jakiś interfejs poza `lo` jest `up` z nośną (`/sys/class/net`; nazwa hosta nie jest sprawdzana — na Raspberry Pi OS wskazuje 127.0.1.1) |
| STUDIO | w ciągu ostatnich 15 s przyszło uwierzytelnione zapytanie REST (token) |
| TEMP | aktywny alarm temperatury, skraplania lub błędu SHT41 |
| ALARM | dowolny aktywny alarm; miga w czasie odliczania do wyłączenia |
| BUS A / BUS B | sterownik magistrali żyje, port otwarty, wszystkie jej karty ONLINE |
| RGB1–4 | reguły `core.rgb` z projektu (stałe albo od tagu BOOL); tryby OFF, ON, BLINK, PULSE, PATTERN, HEARTBEAT liczone w EPW OS; rejestry pisane tylko przy zmianie i po wykrytym resecie LP5012. Tag nieznany, nieodczytany albo o złej jakości = dioda **zgaszona** (nie `on_false`) — tak samo na modułach |

### Odczyt diod z powrotem (rozszerzenie etapu H, 2026-12-30)

Front CORE na ekranie („Device network" w EPW OS, w Studiu po etapie D) jest
rysowany z tego, co usługa **odczytała z powrotem**, nie z tego, co chciała
ustawić: raz na sekundę (`LED_READBACK_PERIOD_S`) czyta wysterowany poziom
każdego pinu diod (`gpiod` zwraca poziom, na jaki wyjście jest wysterowane)
i rejestry `OUTx_COLOR` / `LEDx_BRIGHTNESS` układu LP5012
(`HardwareBackend.read_leds()`, `read_rgb()`; `CoreBoardService.led_image()`;
`shared.front_view.led_states_for_core()`). Pin, który mówi co innego niż
zamiar usługi, jest na ekranie taki, jak mówi pin — rozjazd jest widoczny,
nie wygładzony. Nieudany odczyt = cały front „nie wiadomo" (nie ostatnia
wartość). Gdy WD_KICK nie pracuje, płytka przejmuje diody (niżej) i układ
LP5012 nie ma zasilania: nic nie jest czytane i front mówi „nie wiadomo".

Diody CORE, których usługa nie steruje, są **wnioskowane** i tak oznaczone
na ekranie (przerywana obwódka, legenda): RUN z faktu, że WD_KICK pracuje
(wyjście watchdoga płytki); 24V i 5V z pomiarów szyn w granicach `v24_*`
i `v5_*`; ZŁA POLARYZACJA 24 V z PWR_OK; TX A / RX A / TX B / RX B z
odpytywania magistral (ruch w ostatnim obiegu — rzeczywiste mruganie w
rytmie ramek nie jest do odwzorowania i nie jest udawane).
**Do potwierdzenia na sprzęcie:** czy odczyt wyjścia przez `gpiod`
odzwierciedla stan pinu także przy zwarciu diody; czy LP5012 zwraca
rejestry koloru po zapisie z włączonym auto-increment.

Po zatrzymaniu programu wentylator idzie na pełne obroty (`close()` i
`ExecStopPost` usługi, także po awarii procesu). Układ PWM wybierany po
urządzeniu `1f00098000.pwm` (RP1 PWM0), nie po kolejności — Raspberry Pi 5
ma drugi układ PWM dla własnego wentylatora.

## Co robi płytka, gdy WD_KICK ustaje (właściciel, 2026-12)

Nie resetuje Raspberry Pi i nie odcina zasilania. Po ok. 1–4 s puszcza
przekaźnik „STAN CORE” (styk zgłasza awarię na zewnątrz), gasną diody
sterowane z systemu, zapala się ALARM. Bezpieczne wyłączenie (`poweroff`)
działa więc bez przeszkód; po nim Raspberry Pi wstaje dopiero po odłączeniu
i ponownym podaniu 24 V. Zawieszony Linux restartuje wbudowany watchdog
Raspberry Pi (`dtparam=watchdog=on`, `RuntimeWatchdogSec` w systemd), bo
płytka tego nie robi.

## Do potwierdzenia na sprzęcie

- identyfikator INA237 (0x2370) i kolejność bajtów przez `smbus2` — tylko
  ostrzeżenie w dzienniku, nie blokuje startu;
- etykieta układu GPIO (`pinctrl-rp1`; bez niej ostrzeżenie i układ o
  największej liczbie linii) i nazwa urządzenia PWM;
- nazwy `/dev/ttySC*`; oscyloskop na RS-485 (kwarc 14,7456 MHz i kierunek
  RTS/DE potwierdzone ze schematu);
- progi i krzywa wentylatora.
