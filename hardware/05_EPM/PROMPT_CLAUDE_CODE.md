# Prompt dla Claude Code: EPM rev. C i CORE rev. E w EPW OS oraz EPW Studio

**CEL:** EPW OS i EPW Studio obsługują EPM rev. C (2 pomiary napięć, 4 punkty prądowe) w emulacji, a sterowanie wentylatorem zależy od rewizji CORE.

**KONTEKST:** `MAPA_REJESTROW.md`, `PRZEBIEGI_PROTOKOL.md`, `README.md` z tej paczki. W repozytorium: `shared/docs/EPM_REGISTER_MAP.md`, `shared/module_catalog.py`, `runtime/epw_os/drivers/device_blocks.py`, `runtime/tools/device_emulation.py`, `runtime/epw_os/gui/pages/page_power_quality.py`, `runtime/epw_os/hardware/backend.py`. Zacznij od pokazania rozbieżności między dokumentami a kodem.

**ZAKRES**

1. Bloki rejestrów z mapy. Blok POWER 0-10, DIAG i stare projekty bez zmian.
2. Studio: EPM z czterema punktami, nazwy, przekładnia, liczba zwojów, kierunek, przypisanie faz, progi, histereza, zwłoki, wyjścia W1-W3, zachowanie po starcie i przy utracie wiarygodności.
3. EPW OS, ANALIZATOR SIECI (domyślny): napięcia przed i za stycznikiem, stan stycznika, moce i energie punktów, bilans, asymetria, alarmy.
4. EPW OS, OSCYLOSKOP: wybór kanałów, skale U i I, podstawa czasu, przybliżanie, pauza, dwa kursory, amplituda, okres i faza, wyzwalanie, zapis, CSV. Tylko prawdziwe próbki; sygnał testowy wyłącznie w jawnym trybie DEMO z napisem. Luki widoczne.
5. Emulator EPM: rejestry i strumień, z wymuszaniem usterek.
6. CORE: rewizja płytki w projekcie. Rev. D: GPIO12 0 = pełne obroty, 1 = stop. Rev. E: 1 = kręci, 0 = stoi, tylko załącz / wyłącz. Nieznana rewizja: nie sterować i zgłosić.

**GRANICE:** `safety_kernel.py` nietknięty bez osobnej zgody. EPW OS nie wydaje wyłączenia za EPM, tylko pokazuje. Port przebiegów i Modbus tylko w sieci lokalnej, domyślnie wyłączone. Praca na gałęzi, żadnego push do `main`, PR do ręcznego scalenia. Brak danych pokazuj jako brak, nie jako zero.

**DOWÓD UKOŃCZENIA:** wynik testów (emulacja, tak opisana): 1 stary projekt bez zmian; 2 wszystkie rejestry; 3 EPM nie odpowiada; 4 stycznik sklejony; 5 stycznik nie załączył; 6 brak fazy; 7 bilans niezgodny; 8 przeciążenie ze zwłoką i histerezą; 9 utrata wiarygodności; 10 restart EPM; 11 luka w próbkach; 12 zły CRC; 13 wolny odbiorca; 14 zamknięcie oscyloskopu w trakcie zapisu alarmowego; 15 CSV zgodny z próbkami; 16 wentylator dla rev. D, E i nieznanej. Do tego zrzuty obu widoków i lista tego, czego nie zrobiono.
