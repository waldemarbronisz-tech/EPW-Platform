# EPW OS na Raspberry Pi 5 z płytą CORE01 rev. D — wdrożenie

> **Niesprawdzone na sprzęcie (2026-12).** Płytki CORE01 rev. D jeszcze nie
> ma. Ten dokument i pliki w `runtime/deploy/rpi5/` powstały z opisu płytki
> i z kart katalogowych układów. Przy pierwszym uruchomieniu na prawdziwej
> płycie sprawdź każdy punkt oznaczony **do potwierdzenia**. Instrukcja dla
> Orange Pi (`ORANGE_PI_DEPLOYMENT.md`) zostaje bez zmian i nadal obowiązuje
> dla tamtego sprzętu.

Efekt końcowy: po podaniu 24 V Raspberry Pi 5 uruchamia EPW OS na pełnym
ekranie; EPW OS pilnuje watchdoga płyty, czyta czujniki szafy, steruje
wentylatorem i diodami, obsługuje przycisk i zanik zasilania; dwie
magistrale RS-485 obsługują moduły ADA-16 i KARIS-8.

---

## 1. Wymagania

### Sprzęt

- Raspberry Pi 5 na płycie CORE01 rev. D (zasilanie 24 V, akumulator,
  dwa porty RS-485 na SC16IS752, czujniki SHT41/INA237/ADS1015, LP5012,
  wentylator, przycisk).
- Ekran dotykowy (HDMI/DSI) — jak dla Orange Pi.

### System

- Raspberry Pi OS (Bookworm lub nowszy, wydanie z pulpitem), 64-bit.
- Python 3.12 (jak w CI). Pakiety systemowe Qt — ta sama lista co w
  `ORANGE_PI_DEPLOYMENT.md`, sekcja 1.
- Dodatkowo, **tylko dla płyty CORE** (opcjonalne — bez nich EPW OS startuje
  i zgłasza problem startowy „płyta niedostępna”):

  ```bash
  sudo apt-get install -y python3-libgpiod i2c-tools device-tree-compiler
  # w środowisku wirtualnym EPW OS:
  pip install gpiod smbus2
  ```

  `gpiod` (wiązania Pythona libgpiod 2.x, LGPL-2.1) obsługuje piny,
  `smbus2` (MIT) magistrale I2C. **Do zatwierdzenia przez właściciela** —
  nie są wpisane do `requirements.txt`, import jest opcjonalny
  (`epw_os/hardware/core01_backend.py`).

## 2. Konfiguracja systemu (`/boot/firmware/config.txt`)

Dopisz linie z `deploy/rpi5/config.txt.snippet`:

```
dtparam=spi=on
dtoverlay=epw-core01-rs485
dtparam=i2c_arm=on
dtoverlay=i2c3-pi5,pins_14_15
dtoverlay=pwm,pin=12,func=4
```

### 2.1. Nakładka RS-485 (SC16IS752 na SPI0)

Bez tej nakładki UART nie zwalnia magistrali po nadaniu i CORE **blokuje**
obie magistrale. Nakładka ustawia oba porty w tryb RS-485 z kierunkiem na
RTS (`SER_RS485_ENABLED | SER_RS485_RTS_ON_SEND`).

```bash
cd ~/EPW-Platform/runtime/deploy/rpi5
dtc -@ -I dts -O dtb -o epw-core01-rs485.dtbo epw-core01-rs485.dts
sudo cp epw-core01-rs485.dtbo /boot/firmware/overlays/
sudo reboot
ls /dev/ttySC*          # oczekiwane: /dev/ttySC0 (magistrala A), /dev/ttySC1 (B)
```

**Do potwierdzenia:** częstotliwość kwarcu SC16IS752 (w pliku 14,7456 MHz;
parametr `xtal=`), polaryzacja DE/RE względem RTS (jeśli odwrotna, dopisz
`rs485-rts-active-low;`), czy reset GPIO24 wymaga ustawienia z systemu,
nazwy portów. Nazwy portów wpisuje się w Studiu (Skład urządzenia,
magistrala A / B); EPW OS niczego nie zakłada.

### 2.2. Sprawdzenie układów I2C

```bash
i2cdetect -y 1     # 0x40 INA237, 0x44 SHT41, 0x48 ADS1015
i2cdetect -y 3     # 0x14 LP5012
ls /sys/class/pwm/ # pwmchip* z kanałem 0 dla GPIO12
```

## 3. Instalacja aplikacji

Jak w `ORANGE_PI_DEPLOYMENT.md`, sekcja 2 (klon repozytorium, środowisko
wirtualne, `pip install -r runtime/requirements.txt`), plus `pip install
gpiod smbus2` z punktu 1. Użytkownik usługi (w przykładach `epw`) musi być
w grupach `gpio`, `i2c`, `dialout`:

```bash
sudo usermod -aG gpio,i2c,dialout epw
```

W projekcie (Studio → Płyta CORE) ustaw `board = CORE01-D`. Bez tego
EPW OS nie dotyka płyty i o niczym nie informuje — tak zachowuje się na
PC i w CI.

## 4. Usługa systemd i bezpieczne wyłączenie

Plik `deploy/rpi5/epw-os.service` (dostosuj `User=`, ścieżki):

```bash
sudo cp deploy/rpi5/epw-os.service /etc/systemd/system/
sudo cp deploy/rpi5/50-epw-poweroff.rules /etc/polkit-1/rules.d/
sudo systemctl daemon-reload
sudo systemctl enable --now epw-os.service
```

Kody wyjścia EPW OS: `3` = restart (nowy projekt ze Studia; `Restart=on-failure`
uruchamia ponownie), `4` = **bezpieczne wyłączenie** (płyta CORE: akumulator
dłużej niż `battery_shutdown_s` albo przycisk przytrzymany 3 s) —
`RestartPreventExitStatus=4` nie uruchamia ponownie, a `ExecStopPost`
wykonuje `systemctl poweroff`. Reguła polkit pozwala użytkownikowi usługi
wyłączyć maszynę bez hasła. **Do potwierdzenia:** czy po `poweroff` płyta
odcina zasilanie Pi (watchdog przestaje dostawać WD_KICK — co wtedy robi
CORE01, trzeba sprawdzić na sprzęcie; jeśli resetuje Pi zamiast je
wyłączyć, bezpieczne wyłączenie wymaga innego sygnału do płyty).

Jeśli 24 V wróci w czasie 3 s odliczania do wyłączenia, EPW OS zamiast
wyłączenia robi restart (kod 3).

## 5. Co robi EPW OS z płytą (skrót)

| element | zachowanie | ustawienie w projekcie (`core`) |
|---|---|---|
| WD_KICK (GPIO17) | 50 zmian/s, tylko gdy żyją: wątek SafetyKernel, skan logiki (gdy program wgrany), wątki wszystkich magistral | — |
| PWR_OK_N (GPIO27) = 1 | żadnych nowych zapisów na kartę; po powrocie wpis `POWER_DIP` w dzienniku | — |
| akumulator (GPIO4) | tag `Cabinet.Core.OnBattery`, alarm; po `battery_shutdown_s` bezpieczne wyłączenie | `battery_shutdown_s` |
| przycisk (GPIO26) | krótko: test diod 2 s; 3 s: bezpieczne wyłączenie | — |
| SHT41 | `Cabinet.Core.Temperature/Humidity/DewPoint`, alarmy temperatury i skraplania | `temperature_offset_c`, `temperature_alarm_c`, `condensation_margin_c` |
| INA237 | `Cabinet.Core.Supply24V/Current24V/PsuTemperature`, alarm 24 V | `v24_min`, `v24_max` |
| ADS1015 | `Cabinet.Core.Supply5V/Supply3V3`, alarmy | `v5_min/max`, `v3v3_min/max` |
| wentylator (GPIO12 PWM, GPIO16 obroty) | 0 % poniżej `fan_on_c`, 100 % od `fan_full_c`; błąd czujnika = 100 %; brak obrotów = alarm | `fan_on_c`, `fan_full_c`, `fan_min_rpm` |
| diody NET, STUDIO, TEMP, ALARM, BUS A, BUS B | sieć i API, połączenie Studia (15 s po zapytaniu z tokenem), alarm temperatury, dowolny aktywny alarm, wszystkie moduły magistrali odpowiadają | — |
| RGB1–4 (LP5012) | reguły z projektu, efekty liczone w EPW OS, po resecie układu ustawiane od nowa | `rgb` |

Szczegóły: `shared/docs/CORE01_BOARD.md`.

## 6. Diagnostyka

```bash
sudo journalctl -u epw-os.service -f        # dziennik; „CORE board service started (CORE01-D, backend CORE01-D)”
curl -s http://127.0.0.1:8000/api/v1/tags?prefix=Cabinet.Core   # czujniki i stan płyty
```

Problem startowy „płyta niedostępna” mówi, czego brakuje (biblioteki,
pliku PWM, układu GPIO). EPW OS działa wtedy bez płyty.
