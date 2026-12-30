# EPM: przesył przebiegów (PROPOZYCJA)

**Dlaczego Ethernet:** RS-485 przy 115 200 b/s niesie ok. 11 kB/s, a 28 kanałów x 8 kS/s x 2 B to 448 kB/s.

TCP, port 5020, tylko sieć lokalna, wyłączony domyślnie, dostęp po kluczu ustawionym w EPW Studio. Liczby od najmłodszego bajtu.

## Ramka

| Bajty | Pole |
|---|---|
| 0-3 | `EPMW` |
| 4 | wersja = 1 |
| 5 | typ: 1 strumień, 2 zapis zdarzenia, 3 opis kanałów, 4 stan, 5 błąd |
| 6-7 | bity: 0 luka przed ramką, 1 przesterowanie, 2 dane testowe (DEMO), 3 brak kalibracji |
| 8-11 | numer ramki |
| 12-19 | numer pierwszej próbki od startu |
| 20-27 | czas pierwszej próbki, µs UTC |
| 28 | jakość czasu: 0 PTP, 1 NTP, 2 własny zegar |
| 29 | dzielnik próbkowania względem 8 kS/s |
| 30-31 | liczba próbek na kanał |
| 32-35 | maska kanałów |
| 36-39 | długość danych |
| 40... | próbki int16, kanał po kanale |
| koniec | CRC-32 całości |

Opis kanałów (typ 3) podaje nazwę, jednostkę, mnożnik i przesunięcie: wartość = próbka x mnożnik + przesunięcie.

Kanały: 0-2 U1, 3 N-PE 1, 4-6 I szyn; 7-9 U2, 10 N-PE 2, 11-13 I MH; 14-20 WF; 21-27 EG (14-16 i 21-23 to ponownie U2, do wyrównania czasu; 17 i 24 puste).

## Zasady

- **Luki nie są zasłaniane.** Numer próbki rośnie także w luce, bit 0 ją oznacza, wykres pokazuje przerwę.
- Przebiegi płyną do pamięci cały czas. Otwarcie i zamknięcie oscyloskopu niczego w EPM nie przełącza: nie zeruje energii, nie zmienia kalibracji, nie zatrzymuje zapisu alarmowego.
- Wolny odbiorca: EPM pomija ramki strumienia i to zgłasza, zapis zdarzeń nie cierpi.
- Zdarzenie: domyślnie 200 ms przed i 800 ms po, do ok. 18 s razem. Zapis na kartę microSD, eksport CSV i COMTRADE robi EPW OS.
- Dane testowe zawsze z bitem 2 i widocznym napisem DEMO.
- Kąty między miernikami są pewne dopiero po wyznaczeniu przesunięcia po starcie; do tego czasu EPW OS ich nie podaje.
