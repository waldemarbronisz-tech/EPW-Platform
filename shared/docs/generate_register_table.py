"""Jedna tabela wszystkich rejestrow Modbus rodziny EPW -> MAPA_REJESTROW_EPW.xlsx

Uruchomienie z katalogu glownego repozytorium:
    python shared/docs/generate_register_table.py
Wymaga openpyxl. Adresy istniejacych blokow brane sa z kodu
(shared/module_catalog.py, runtime/epw_os/drivers/device_blocks.py),
wiec tabela nie moze sie z nim rozjechac.
"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "runtime")]
from shared import module_catalog as M                       # noqa: E402
from shared.logic.protection_stages import STAGES            # noqa: E402
from epw_os.drivers import device_blocks as B                # noqa: E402

KOD, DOK, NOWY = "W KODZIE", "PROPOZYCJA", "NOWY"
ADA, KAR, SEC, EPM, SADA, SELA = "ADA-16", "KARIS-8", "ADA Secure", "EPM", "ADA (stara)", "ELA (stara)"
R = []          # wiersze


def w(dev, grupa, adr, sym, opis, fc_r="FC4", fc_w="", n=1, typ="uint16", jedn="", mn=1, war="", fab="", tag="",
      jak="na żądanie", st=NOWY, uw="", kan="", bits=None):
    """Jeden rejestr (albo wartosc wielorejestrowa); bits = [(bit, symbol, opis, tag)]."""
    dost = "zapis" if fc_w and not fc_r else "odczyt i zapis" if fc_w else "odczyt"
    baza = dict(dev=dev, grupa=grupa, adr=adr, n=n, fc_r=fc_r, fc_w=fc_w, dost=dost, kan=kan, jak=jak, st=st)
    R.append(dict(baza, rodz="rejestr" if fc_r not in ("FC1", "FC2") else "bit wej./wyj.", bit=None, sym=sym, opis=opis,
                  typ=typ, jedn=jedn, mn=mn, war=war, fab=fab, tag=tag, uw=uw))
    for b, s, o, t in bits or []:
        R.append(dict(baza, rodz="bit rejestru", bit=b, sym=f"{sym}.{s}", opis=o, typ="bit", jedn="", mn="", war="0 / 1", fab="", tag=t, uw=""))


HR, HW = "FC3", "FC6 / FC16"

# ---------------------------------------------------------------- wspolne bloki
def ident(d, typ, rew, di, do, ai, st, uw_typ="", uw_rew=""):
    a = M.IDENT_BASE
    o = [("ZNACZNIK", "Znacznik modułu EPW", "0x4550 („EP”)"), ("WERSJA_MAPY", "Wersja mapy rejestrów", "1"),
         ("TYP", "Typ modułu", "1 = ADA-16, 2 = KARIS-8, 3 = ADA Secure, 4 = EPM"), ("REWIZJA", "Rewizja płytki", rew),
         ("FIRMWARE", "Wersja programu: główna << 8 | poboczna", ""), ("ILE_DI", "Liczba wejść cyfrowych", str(di)),
         ("ILE_DO", "Liczba wyjść cyfrowych", str(do)), ("ILE_AI", "Liczba wejść analogowych", str(ai)), ("ILE_AO", "Liczba wyjść analogowych", "0")]
    for i, (s, op, war) in enumerate(o):
        w(d, "Tożsamość", a + i, "IDENT_" + s, op, war=str(typ) + (" (" + war + ")") if s == "TYP" else war, jak="przy połączeniu", st=st,
          uw={"TYP": uw_typ, "REWIZJA": uw_rew}.get(s, ""))
    w(d, "Tożsamość", M.IDENT_SERIAL, "IDENT_NR_SERYJNY", "Numer seryjny, starsze słowo pierwsze", n=3, typ="uint48", jak="przy połączeniu", st=st)


def diag(d, st, uw=""):
    P = f"DEV.<karta>."
    w(d, "Diagnostyka", B.DIAG_STATUS, "DIAG_STATUS", "Słowo stanu karty", jak="co kilka sekund", st=st, uw=uw, bits=[
        (0, "READY", "Gotowa", P + "READY"), (1, "RUNNING", "Pracuje", P + "RUNNING"), (2, "FAULT", "Awaria", P + "FAULT"),
        (3, "WATCHDOG_OK", "Watchdog w porządku", P + "WATCHDOG_OK"), (4, "POWER_OK", "Zasilanie w porządku", P + "POWER_OK"),
        (5, "CONFIG_OK", "Nastawy w porządku", P + "CONFIG_OK"), (6, "MAINTENANCE", "Tryb serwisowy", P + "MAINTENANCE"),
        (7, "SIMULATION", "Karta emulowana", P + "SIMULATION"), (8, "IO_FAULT", "Awaria toru wejść lub wyjść", "")])
    w(d, "Diagnostyka", B.DIAG_FIRMWARE, "DIAG_FIRMWARE", "Wersja programu: główna << 8 | poboczna", jak="co kilka sekund", st=st)
    w(d, "Diagnostyka", B.DIAG_TEMPERATURE, "DIAG_TEMPERATURE", "Temperatura karty", typ="int16", jedn="°C", mn=0.1, jak="co kilka sekund", st=st)
    w(d, "Diagnostyka", B.DIAG_SUPPLY, "DIAG_SUPPLY", "Napięcie zasilania karty", jedn="V", mn=0.01, jak="co kilka sekund", st=st)
    w(d, "Diagnostyka", B.DIAG_ERRORS, "DIAG_ERRORS", "Licznik błędów od włączenia", jak="co kilka sekund", st=st)
    w(d, "Polecenia", B.DIAG_CMD, "DIAG_CMD", "Polecenie dla karty", fc_r="", fc_w="FC6", war="1 = restart karty, 2 = ponowne wczytanie nastaw", st=st,
      tag="REQ.DEV.<karta>.RESET / RESYNC", uw=("W ADA Secure restart nie rozbraja: stan wraca z pamięci." if d == SEC else ""))


def napiecia(d, st, com=False, czujniki=False):
    w(d, "Napięcia", 700, "V24", "Napięcie 24 V", jedn="V", mn=0.001, jak="co kilka sekund", st=st, tag="Device.<karta>.Supply24V", war="w normie 20-28 V" if d == SEC else "w normie 18-30 V")
    w(d, "Napięcia", 701, "V5", "Napięcie 5 V", jedn="V", mn=0.001, jak="co kilka sekund", st=st, tag="Device.<karta>.Supply5V", war="w normie 4,5-5,5 V")
    w(d, "Napięcia", 702, "V3V3", "Napięcie 3,3 V", jedn="V", mn=0.001, jak="co kilka sekund", st=st, tag="Device.<karta>.Supply3V3", war="w normie 3,0-3,6 V")
    b = [(0, "V24", "24 V poza normą", ""), (1, "V5", "5 V poza normą", ""), (2, "V3V3", "3,3 V poza normą", "")]
    if com:
        b += [(3, "COM_A", "Odwrócony COM grupy A (DO 1-8)", "Device.<karta>.ComAReversed"), (4, "COM_B", "Odwrócony COM grupy B (DO 9-16)", "Device.<karta>.ComBReversed")]
    if d == SEC:
        b += [(5, "V12", "Napięcie czujek lub syren poza normą", ""), (6, "V_LIN", "Napięcie linii poza normą", "")]
    w(d, "Napięcia", 703, "V_USTERKI", "Usterki napięć", jak="co kilka sekund", st=st, bits=b)
    if czujniki:
        w(d, "Napięcia", 704, "V24_CZUJNIKI", "Napięcie 24 V dla czujników", jedn="V", mn=0.001, jak="co kilka sekund", st=st)


def rgb(d, st, ile=4):
    for n in range(1, ile + 1):
        a = M.RGB_BASE + M.RGB_STRIDE * (n - 1); s = st if n <= 4 else NOWY; k = f"RGB{n}"
        z = dict(fc_r=HR, fc_w=HW, jak="przy zmianie", st=s, kan=n)
        w(d, "Diody RGB", a, k + "_TRYB", f"Dioda RGB {n}: tryb", war="0 zgaszona, 1 ciągle, 2 miganie, 3 puls, 4 wzór, 5 heartbeat", fab="0", **z)
        w(d, "Diody RGB", a + 1, k + "_RG", f"Dioda RGB {n}: czerwony << 8 | zielony", fab="0", **z)
        w(d, "Diody RGB", a + 2, k + "_BJ", f"Dioda RGB {n}: niebieski << 8 | jasność", fab="0", **z)
        w(d, "Diody RGB", a + 3, k + "_OKRES", f"Dioda RGB {n}: okres efektu", jedn="ms", fab="0", **z)
        w(d, "Diody RGB", a + 4, k + "_STAN", f"Dioda RGB {n}: stan", war="0 w porządku, 1 zgaszona przez watchdog, 2 błąd", st=s, kan=n)
    z = dict(fc_r=HR, fc_w=HW, jedn="%", war="0-100", jak="przy zmianie i po połączeniu", st=NOWY)
    w(d, "Diody RGB", 750, "JASNOSC", "Jasność wszystkich diod modułu", fab="60", uw="Mnoży jasność ustawioną dla każdej diody RGB. Nie jest zapisywana ani objęta CRC: CORE wysyła ją po połączeniu, przyciemnianie na noc robi EPW OS. ERR nie schodzi poniżej 10 %. Bez regulacji: diody 24 V i zła polaryzacja (zasilane wprost).", **z)
    w(d, "Diody RGB", 751, "JASNOSC_STANU", "Jasność diod stanu i kanałów (nie RGB)", fab="60", uw="Mnożona przez 750. Tylko diody sterowane przez procesor modułu.", **z)


def diody_obraz(d, st, nazwy):
    q = dict(jak="co obieg", st=st)
    w(d, "Obraz diod", M.LEDS_STATUS, "DIODY_STAN", "Diody jednokolorowe sterowane programem", bits=[(0, "RUN", "Świeci RUN", ""), (1, "ERR", "Świeci ERR", "")], **q)
    w(d, "Obraz diod", M.LEDS_COUNT_REGISTER, "DIODY_ILE", "Liczba diod kolorowych w bloku", war=str(len(nazwy)), **q)
    for i, n in enumerate(nazwy):
        a = M.LEDS_COLOUR_BASE + M.LEDS_WORDS_PER_LED * i
        w(d, "Obraz diod", a, f"DIODA{i+1}_RG", f"Dioda {n}: teraz czerwony << 8 | zielony", kan=i + 1, **q)
        w(d, "Obraz diod", a + 1, f"DIODA{i+1}_BJ", f"Dioda {n}: teraz niebieski << 8 | jasność", kan=i + 1, uw="Po uwzględnieniu 750. 0 = nie świeci." if i == 0 else "", **q)


def zatwierdz(d, st, crc):
    w(d, "Polecenia", M.COMMIT_REGISTER, "ZATWIERDZ", "Zatwierdzenie nastaw: moduł sprawdza je, zapisuje i podaje CRC", fc_r="", fc_w="FC6", war="0xA55A", jak="po wysłaniu nastaw", st=st, uw=crc)


def czas(d):
    w(d, "Czas", 950, "CZAS_UTC", "Czas UTC z CORE, sekundy od 1970", fc_r=HR, fc_w="FC16", n=2, typ="uint32", jedn="s", jak="co 10 min", uw="Zapisać razem z 952. Moduł nie ma własnego zegara z podtrzymaniem.")
    w(d, "Czas", 952, "CZAS_MS", "Milisekundy do rejestru 950", fc_r=HR, fc_w="FC16", jedn="ms", war="0-999", jak="co 10 min")


# ---------------------------------------------------------------- ADA-16
d = ADA
ident(d, M.TYPE_ADA16, "8 = H", 16, 16, 0, KOD, uw_rew="W kodzie jest 7 (G). Aktualna płytka to H: zmienić na 8.")
for n in range(1, 17):
    w(d, "Wejścia DI", n - 1, f"DI{n}", f"Wejście {n}", fc_r="FC2", typ="bit", war="0 / 1", tag=f"<karta>.DI.{n}", jak="zapasowo, gdy nie ma obrazu", st=KOD, kan=n)
for n in range(1, 17):
    w(d, "Wyjścia DO", n - 1, f"DO{n}", f"Wyjście {n}", fc_r="FC1", fc_w="FC5", typ="bit", war="0 / 1", fab="0", tag=f"<karta>.DO.{n}", jak="zapis tylko przy zmianie", st=KOD, kan=n)
ob = dict(jak="co obieg", st=KOD)
w(d, "Obraz", M.IMAGE_STATUS, "STAN", "Słowo stanu modułu", **ob, bits=[(0, "GOTOWY", "Gotowy", ""), (1, "NASTAWY_OK", "Nastawy przyjęte", "Device.<karta>.SettingsOk"),
    (2, "WATCHDOG_OK", "Watchdog w porządku", ""), (3, "UTRATA_LACZNOSCI", "Wyjścia w stanie po utracie łączności", "Device.<karta>.LinkLossState"),
    (4, "COM_A_ODWR", "Odwrócony COM grupy A", "Device.<karta>.ComAReversed"), (5, "COM_B_ODWR", "Odwrócony COM grupy B", "Device.<karta>.ComBReversed"),
    (6, "ZASILANIE", "Zasilanie poza normą", ""), (7, "USTERKA_WEWY", "Usterka wejść lub wyjść", "")])
w(d, "Obraz", M.IMAGE_SETTINGS_CRC, "CRC_NASTAW", "CRC-16 przyjętych nastaw", **ob)
w(d, "Obraz", M.IMAGE_UPTIME, "CZAS_PRACY", "Czas od włączenia", jedn="s", uw="Przewija się przy 65535.", **ob)
def maska(ile, pref, op, tag=""):
    return [(i, f"{pref}{i+1}", f"{op} {i+1}", tag.format(i + 1) if tag else "") for i in range(ile)]
w(d, "Obraz", M.IMAGE_DI, "DI_MASKA", "Wejścia DI 1-16", bits=maska(16, "DI", "Wejście", "<karta>.DI.{}"), **ob)
w(d, "Obraz", M.IMAGE_DO_MEASURED, "DO_ZMIERZONE", "Wyjścia DO 1-16, stan zmierzony", bits=maska(16, "DO", "Zmierzone wyjście", "<karta>.DO.{}"), **ob)
w(d, "Obraz", M.IMAGE_DO_COMMANDED, "DO_ZADANE", "Wyjścia DO 1-16, stan zadany", bits=maska(16, "DO", "Zadane wyjście"), **ob)
w(d, "Obraz", M.IMAGE_DO_FAULTS, "DO_USTERKI", "Usterki wyjść DO 1-16", bits=maska(16, "DO", "Usterka wyjścia"),
  uw="Przerwy w obciążeniu ten sprzęt nie wykrywa. Wykrywa zwarcie, przegrzanie i napięcie przy wyłączonym wyjściu.", **ob)
w(d, "Obraz", M.IMAGE_RESERVED, "REZERWA_1007", "Rezerwa", **ob)
napiecia(d, KOD, com=True); rgb(d, KOD); diody_obraz(d, KOD, [f"RGB{n}" for n in range(1, 5)])
z = dict(fc_r=HR, fc_w="FC16", jak="gdy CRC się różni", st=KOD)
w(d, "Nastawy modułu", 300, "NAST_WERSJA", "Wersja układu nastaw", war="1", fab="1", **z)
w(d, "Nastawy modułu", 301, "UTRATA_CZAS", "Czas do uznania łączności za utraconą", jedn="s", mn=0.1, war="0 = wyłączone", fab="50 (5 s)", **z)
w(d, "Nastawy modułu", 302, "DI_WYDLUZENIE", "Wydłużanie krótkich impulsów na wejściach", jedn="ms", war="0 = wyłączone", fab="0", **z)
w(d, "Nastawy modułu", 303, "REZERWA_303", "Rezerwa", war="0", fab="0", **z)
for n in range(1, 17):
    w(d, "Nastawy wyjść", M.SETTINGS_DO_PULSE_BASE + n - 1, f"DO{n}_IMPULS", f"Wyjście {n}: czas impulsu", jedn="ms", war="0 = stan trwały", fab="0", kan=n, **z)
for n in range(1, 17):
    w(d, "Nastawy wyjść", M.SETTINGS_DO_LINK_LOSS_BASE + n - 1, f"DO{n}_PO_UTRACIE", f"Wyjście {n}: stan po utracie łączności", war="0 wyłącz, 1 trzymaj, 2 załącz", fab="0", kan=n, **z)
zatwierdz(d, KOD, "CRC z rejestrów 300-335. Po dodaniu 340-343: wersja układu 2, CRC z 300-335 i 340-343.")
v2 = dict(fc_r=HR, fc_w="FC16", jak="gdy CRC się różni", uw="Wymaga układu nastaw 2 w kodzie.")
w(d, "Wejście EPM", 340, "EPM_REAKCJA", "Co robi moduł po sygnale na zaciskach EPM+ i EPM-", war="0 nic, 1 zmień wyjścia wg 341 i 342 do skasowania, 2 zmień na czas trwania sygnału", fab="0", **v2)
w(d, "Wejście EPM", 341, "EPM_WYLACZ", "Maska wyjść wyłączanych sygnałem EPM", war="bit 0 = DO1", fab="0", **v2)
w(d, "Wejście EPM", 342, "EPM_ZALACZ", "Maska wyjść załączanych sygnałem EPM", war="bit 0 = DO1", fab="0", **v2)
w(d, "Wejście EPM", 343, "EPM_FILTR", "Najkrótszy sygnał EPM uznany za ważny", jedn="ms", fab="0", **v2)
w(d, "Wejście EPM", 432, "EPM_STAN", "Stan wejścia wyzwalającego", jak="co kilka sekund", bits=[(0, "AKTYWNE", "Sygnał EPM obecny", ""), (1, "PAMIEC", "Sygnał był od ostatniego kasowania", "")])
for n in range(1, 17):
    w(d, "Liczniki DI", 400 + 2 * (n - 1), f"DI{n}_LICZNIK", f"Wejście {n}: licznik impulsów", n=2, typ="uint32", jedn="impulsy", kan=n, jak="co kilka sekund", uw="Od włączenia; trwałą sumę prowadzi EPW OS.")
w(d, "Polecenia", 440, "LICZNIKI_ZERUJ", "Zerowanie liczników wejść", fc_r="", fc_w="FC6", war="maska, bit 0 = DI1")
w(d, "Polecenia", 441, "EPM_KASUJ", "Kasowanie pamięci sygnału EPM", fc_r="", fc_w="FC6", war="0xA5A5")
UD = "Dziś sterownik nie czyta tego bloku w nowych modułach: dopisać."
diag(d, NOWY, UD)

# ---------------------------------------------------------------- KARIS-8
d = KAR
AIS = "0 w porządku, 1 przerwa, 2 powyżej zakresu, 3 przeciążenie, 4 brak kalibracji, 5 błąd przetwornika"
ident(d, M.TYPE_KARIS8, "2 = B", 0, 0, 8, KOD, uw_rew="W kodzie jest 1 (A). Aktualna płytka to B: zmienić na 2.")
w(d, "Obraz", 1000, "STAN", "Słowo stanu modułu", **ob, bits=[(0, "GOTOWY", "Gotowy", ""), (1, "NASTAWY_OK", "Nastawy przyjęte", "Device.<karta>.SettingsOk"),
    (2, "WATCHDOG_OK", "Watchdog w porządku", ""), (3, "UTRATA_LACZNOSCI", "Brak łączności z CORE", "Device.<karta>.LinkLossState"),
    (6, "ZASILANIE", "Zasilanie poza normą", ""), (7, "USTERKA_WEWY", "Usterka toru wejść", "")])
w(d, "Obraz", 1001, "CRC_NASTAW", "CRC-16 przyjętych nastaw", **ob)
w(d, "Obraz", 1002, "CZAS_PRACY", "Czas od włączenia", jedn="s", uw="Przewija się przy 65535.", **ob)
for a in range(1003, 1008):
    w(d, "Obraz", a, f"REZERWA_{a}", "Nieużywane w KARIS-8", war="0", **ob)
UAI = "Jednostka zależy od trybu: 0-10 V daje mV, 4-20 mA daje µA. Do tagu trafia V albo mA."
for n in range(1, 9):
    w(d, "Obraz", M.IMAGE_AI_BASE + n - 1, f"AI{n}", f"Wejście analogowe {n}", jedn="V lub mA", mn=0.001, tag=f"<karta>.AI.{n}", kan=n, uw=UAI, **ob)
for n in range(1, 9):
    w(d, "Obraz", M.IMAGE_AI_STATUS_BASE + n - 1, f"AI{n}_STAN", f"Wejście analogowe {n}: stan", war=AIS, tag=f"Device.<karta>.AI{n}.Status", kan=n, **ob)
for n in range(1, 9):
    w(d, "Odczyt pojedynczy", M.AI_VALUE_BASE + n - 1, f"AI{n}_POJ", f"Wejście analogowe {n} (kopia z obrazu)", jedn="V lub mA", mn=0.001, st=KOD, kan=n, uw=UAI)
for n in range(1, 9):
    w(d, "Odczyt pojedynczy", M.AI_STATUS_BASE + n - 1, f"AI{n}_STAN_POJ", f"Wejście analogowe {n}: stan (kopia z obrazu)", war=AIS, st=KOD, kan=n)
napiecia(d, KOD, czujniki=True); rgb(d, KOD); diody_obraz(d, KOD, [f"RGB{n}" for n in range(1, 5)] + [f"AI{n}" for n in range(1, 9)])
w(d, "Nastawy modułu", 300, "NAST_WERSJA", "Wersja układu nastaw", war="1", fab="1", **z)
w(d, "Nastawy modułu", 301, "UTRATA_CZAS", "Czas do uznania łączności za utraconą", jedn="s", mn=0.1, war="0 = wyłączone", fab="50 (5 s)", **z)
for a in (302, 303):
    w(d, "Nastawy modułu", a, f"REZERWA_{a}", "Rezerwa", war="0", fab="0", **z)
for n in range(1, 9):
    w(d, "Nastawy wejść", M.SETTINGS_AI_MODE_BASE + n - 1, f"AI{n}_TRYB", f"Wejście {n}: tryb", war="0 wyłączone, 1 = 0-10 V, 2 = 4-20 mA", fab="0", kan=n, **z)
for n in range(1, 9):
    w(d, "Nastawy wejść", M.SETTINGS_AI_FILTER_BASE + n - 1, f"AI{n}_FILTR", f"Wejście {n}: filtr", jedn="ms", war="0 = brak", fab="0", kan=n, **z)
v2k = dict(v2, uw="Tylko do koloru diody kanału, nie do alarmów. Wymaga układu nastaw 2 w kodzie.")
for b, s, o in ((840, "DOL", "dolna"), (850, "GORA", "górna")):
    for n in range(1, 9):
        w(d, "Nastawy wejść", b + n - 1, f"AI{n}_PROG_{s}", f"Wejście {n}: {o} granica normy", jedn="V lub mA", mn=0.001, war="0 = wyłączona", fab="0", kan=n, **v2k)
zatwierdz(d, KOD, "CRC z 300-303, 820-827 i 830-837. Po dodaniu progów: wersja układu 2, dochodzą 840-847 i 850-857.")
diag(d, NOWY, UD)

# ---------------------------------------------------------------- ADA Secure
d = SEC
nowe = dict(jak="co obieg")
ident(d, M.TYPE_SEC, "2 = B", 24, "0 (2 po dodaniu poleceń przekaźników)", 0, KOD, uw_rew="W kodzie jest 1 (A). Aktualna płytka to B: zmienić na 2.")
k1 = dict(jak="co obieg", st=KOD)
LIN = 24; STREF = 16
WYJ = ["czujki +1", "czujki +2", "czujki +3", "czujki +4", "syrena: dźwięk", "syrena: światło", "sygnalizator wewnętrzny", "przekaźnik 1", "przekaźnik 2"]
for n in range(1, LIN + 1):
    w(d, "Linie", n - 1, f"LINIA{n}", f"Linia {n}: naruszona", fc_r="FC2", typ="bit", war="0 / 1", tag=f"<karta>.DI.{n}", jak="zapasowo, gdy nie ma obrazu", kan=n, uw="Działa także po rozbrojeniu: do automatyki domu.")
for n in (1, 2):
    w(d, "Wyjścia", n - 1, f"PRZEKAZNIK{n}", f"Przekaźnik {n}", fc_r="FC1", fc_w="FC5", typ="bit", war="0 / 1", fab="0", tag=f"<karta>.DO.{n}", jak="zapis tylko przy zmianie", kan=n,
      uw="Zapis działa tylko, gdy funkcja wyjścia to „steruje CORE”. Inaczej moduł odmawia (wyjątek 3).")
w(d, "Obraz", 1000, "STAN", "Słowo stanu modułu", **k1, bits=[(0, "GOTOWY", "Gotowy", ""), (1, "NASTAWY_OK", "Nastawy przyjęte", "Device.<karta>.SettingsOk"), (2, "WATCHDOG_OK", "Watchdog w porządku", ""),
    (3, "UTRATA_LACZNOSCI", "Brak łączności z CORE", "Device.<karta>.LinkLossState"), (6, "ZASILANIE", "Zasilanie poza normą", ""), (7, "USTERKA_WEWY", "Usterka linii lub wyjść", "")])
w(d, "Obraz", 1001, "CRC_NASTAW", "CRC-16 przyjętych nastaw", **k1)
w(d, "Obraz", 1002, "CZAS_PRACY", "Czas od włączenia", jedn="s", uw="Przewija się przy 65535.", **k1)
w(d, "Obraz", M.IMAGE_SEC_SYSTEM_STATE, "SYSTEM", "Stan całej centrali", war="0 rozbrojona, 1 uzbrojona, 2 czas na wejście, 3 czas na wyjście, 4 alarm", tag="Security.Module.<karta>.SystemState", **k1)
w(d, "Obraz", M.IMAGE_SEC_ALARM_FLAGS, "ALARMY", "Alarmy i pamięć", **k1, uw="Bity 7-12 nowe. Alarmem jest tylko: 0, 1, 2, 7, 8, 9.", bits=[(0, "WLAMANIE", "Włamanie", ""), (1, "SABOTAZ", "Sabotaż", ""), (2, "TECHNICZNY", "Alarm techniczny", ""), (3, "PAMIEC", "Alarm w pamięci", ""),
    (4, "USTERKA_LINII", "Usterka linii", ""), (5, "PRZECIAZENIE_12V", "Suma prądów ponad 2,5 A", ""), (6, "TEST", "Trwa test linii", ""), (7, "NAPAD", "Napad lub kod pod przymusem", ""), (8, "POZAR", "Pożar", ""), (9, "ZALANIE", "Zalanie", ""),
    (10, "SYGNALIZATOR", "Usterka sygnalizatora", ""), (11, "ZASILANIE", "Usterka zasilania czujek lub modułu", ""), (12, "NASTAWY", "Utracone nastawy", "")])
for cz, ile, od in ((0, 16, 1), (1, 8, 17)):
    w(d, "Obraz", M.IMAGE_SEC_BYPASS_LOW + cz, f"LINIE_ZABLOKOWANE_{cz+1}", f"Linie {od}-{od+ile-1}: zablokowana", **k1, bits=[(i, f"L{od+i}", f"Linia {od+i}: zablokowana", "") for i in range(ile)])
w(d, "Obraz", M.IMAGE_SEC_WARMUP_REMAINING, "ROZRUCH_ZOSTALO", "Ile jeszcze trwa rozruch czujek", jedn="s", **k1)
for n in range(1, LIN + 1):
    w(d, "Obraz", M.IMAGE_SEC_LINE_STATE_BASE + n - 1, f"LINIA{n}_STAN", f"Linia {n}: stan", war="0 spokój, 1 naruszenie, 2 sabotaż, 3 zwarcie, 4 przerwa, 5 nieokreślony", kan=n, **k1)
SY = "0 w porządku, 1 przerwa, 2 zwarcie, 3 przeciążenie"
for i, o in enumerate(WYJ[4:7]):
    w(d, "Obraz", M.IMAGE_SEC_SOUNDER_STATUS_BASE + i, f"SYGN{i+1}_STAN", "Stan wyjścia: " + o, war=SY, kan=i + 5, **k1)
for i, o in enumerate(WYJ[:4]):
    w(d, "Obraz", M.IMAGE_SEC_DETECTOR_SUPPLY_BASE + i, f"ZASCZ{i+1}_STAN", "Stan wyjścia: " + o, war=SY, kan=i + 1, **k1)
for i in range(2):
    w(d, "Obraz", M.IMAGE_SEC_RELAY_BASE + i, f"PRZEKAZNIK{i+1}_STAN", f"Przekaźnik {i+1}: stan", war="0 / 1", kan=i + 8, **k1)
w(d, "Stan rozszerzony", 1400, "WYJSCIA", "Które wyjścia są załączone", **nowe, bits=[(i, f"WY{i+1}", "Załączone: " + o, "") for i, o in enumerate(WYJ)])
w(d, "Stan rozszerzony", 1401, "AWARIE", "Awarie", **nowe, bits=[(0, "BRAK_CORE", "Brak łączności z CORE", ""), (1, "MAGISTRALA", "Usterka magistrali alarmowej", ""), (2, "MANIPULATOR", "Brak manipulatora", ""),
    (3, "EKSPANDER", "Brak ekspandera", ""), (4, "GSM", "Awaria lub brak modułu GSM", ""), (5, "GSM_ZAGLUSZANIE", "Zagłuszanie sieci GSM", ""), (6, "SYRENA", "Usterka syreny", ""), (7, "ZASILANIE_CZUJEK", "Usterka zasilania czujek", ""),
    (8, "BLOKADA_KODU", "Blokada po złych kodach", ""), (9, "ZWORKA_NAPIECIA", "Napięcie niezgodne z nastawą 12 / 24 V", ""), (10, "PAMIEC", "Błąd pamięci nastaw lub dziennika", ""), (11, "CZAS", "Czas nieustawiony", "")])
w(d, "Stan rozszerzony", 1402, "PAMIEC_STREF", "Strefy z alarmem w pamięci", war="bit 0 = strefa 1", **nowe)
w(d, "Stan rozszerzony", 1403, "DZIENNIK_OSTATNI", "Numer ostatniego zdarzenia w dzienniku", uw="Zmiana numeru mówi sterownikowi, że jest nowe zdarzenie. Przewija się przy 65535.", **nowe)
SST = "0 nieużywana, 1 rozbrojona, 2 czas na wyjście, 3 uzbrojona, 4 uzbrojona nocnie, 5 czas na wejście, 6 alarm, 7 sabotaż"
for n in range(1, STREF + 1):
    w(d, "Stan rozszerzony", 1403 + n, f"STREFA{n}_STAN", f"Strefa {n}: stan", war=SST, kan=n, **nowe)
for n in range(1, LIN + 1):
    w(d, "Linie szczegółowo", 1429 + n, f"LINIA{n}_POZIOM", f"Linia {n}: napięcie względem zasilania linii", jedn="%", mn=0.1, war="progi 17 / 42 / 75 %", kan=n, jak="na żądanie", uw="Do uruchomienia i szukania złych rezystorów.")
for i, o in enumerate(WYJ[:7]):
    w(d, "Wyjścia", 1460 + i, f"WY{i+1}_PRAD", "Prąd: " + o, jedn="mA", war="do 500 mA" if i < 4 else "do 1000 mA", kan=i + 1, jak="co kilka sekund")
for i, o in enumerate(WYJ[4:7]):
    w(d, "Wyjścia", 1467 + i, f"WY{i+5}_NAPIECIE", "Napięcie na zacisku: " + o, jedn="V", mn=0.001, kan=i + 5, jak="co kilka sekund", uw="Przy wyłączonym wyjściu: ok. 18 % dobrze, ponad 75 % przerwa, ok. 0 zwarcie.")
napiecia(d, KOD)
for a_, s, o in ((704, "V_CZUJKI", "Napięcie czujek (12 lub 24 V)"), (705, "V_SYRENY", "Napięcie syren (12 lub 24 V)"), (706, "V_LIN", "Napięcie zasilania linii")):
    w(d, "Napięcia", a_, s, o, jedn="V", mn=0.001, jak="co kilka sekund")
w(d, "Napięcia", 707, "I_SUMA", "Suma prądów wyjść", jedn="mA", war="do 2500 mA", jak="co kilka sekund")
rgb(d, KOD); diody_obraz(d, KOD, [f"RGB{n}" for n in range(1, 5)] + [f"linii {n}" for n in range(1, LIN + 1)])
for n in range(1, LIN + 1):
    a = M.RGB_SEC_LINE_BASE + M.RGB_STRIDE * (n - 1); q = dict(fc_r=HR, fc_w=HW, jak="przy zmianie", st=KOD, kan=n)
    w(d, "Diody linii", a, f"DL{n}_TRYB", f"Dioda linii {n}: tryb", war="jak diody RGB", fab="0", **q)
    w(d, "Diody linii", a + 1, f"DL{n}_RG", f"Dioda linii {n}: czerwony << 8 | zielony", fab="0", **q)
    w(d, "Diody linii", a + 2, f"DL{n}_BJ", f"Dioda linii {n}: niebieski << 8 | jasność", fab="0", **q)
    w(d, "Diody linii", a + 3, f"DL{n}_OKRES", f"Dioda linii {n}: okres efektu", jedn="ms", fab="0", **q)
    w(d, "Diody linii", a + 4, f"DL{n}_LED_STAN", f"Dioda linii {n}: stan", war="0 w porządku, 1 zgaszona przez watchdog, 2 błąd", st=KOD, kan=n)
w(d, "Ostatni alarm", 1480, "ALARM_RODZAJ", "Rodzaj ostatniego alarmu", war="0 brak, 1 włamanie, 2 sabotaż, 3 pożar, 4 zalanie, 5 napad / przymus, 6 awaria")
w(d, "Ostatni alarm", 1481, "ALARM_LINIA", "Linia, która wywołała alarm", war="0 = nie linia")
w(d, "Ostatni alarm", 1482, "ALARM_STREFA", "Strefa ostatniego alarmu")
w(d, "Ostatni alarm", 1483, "ALARM_CZAS", "Czas alarmu UTC", n=2, typ="uint32", jedn="s")
UM = "Protokół magistrali alarmowej i te urządzenia jeszcze nie istnieją."
w(d, "Magistrala alarmowa", 1490, "MAG_OBECNE", "Obecne urządzenia (pozycje 1-8 z nastaw)", war="bit 0 = pozycja 1", jak="co kilka sekund", uw=UM)
w(d, "Magistrala alarmowa", 1491, "MAG_SABOTAZ", "Sabotaż obudowy urządzeń", war="bit 0 = pozycja 1", jak="co kilka sekund", uw=UM)
w(d, "Magistrala alarmowa", 1492, "MAG_BLEDY", "Licznik błędów magistrali", jak="co kilka sekund", uw=UM)
w(d, "Moduł GSM", 1500, "GSM_STAN", "Stan modułu GSM", war="0 brak, 1 start, 2 szuka sieci, 3 zalogowany, 4 roaming, 5 brak karty SIM, 6 błąd PIN, 7 zagłuszanie", jak="co kilka sekund", uw=UM)
w(d, "Moduł GSM", 1501, "GSM_SYGNAL", "Siła sygnału", typ="int16", jedn="dBm", jak="co kilka sekund", uw=UM)
w(d, "Moduł GSM", 1502, "GSM_KOLEJKA", "Liczba wiadomości czekających na wysłanie", jak="co kilka sekund", uw=UM)
w(d, "Moduł GSM", 1503, "GSM_WYNIK", "Wynik ostatniej wysyłki", war="0 brak, 1 wysłano, 2 błąd", jak="co kilka sekund", uw=UM)
w(d, "Moduł GSM", 1504, "GSM_TEST_CZAS", "Czas ostatniego udanego testu UTC", n=2, typ="uint32", jedn="s", uw=UM)
w(d, "Dziennik", 1600, "DZ_NAJSTARSZY", "Numer najstarszego zdarzenia w pamięci")
w(d, "Dziennik", 1601, "DZ_ILE", "Liczba zdarzeń w pamięci")
w(d, "Dziennik", 1610, "DZ_WYBOR", "Numer zdarzenia do odczytu", fc_r=HR, fc_w="FC6", uw="Najpierw zapis numeru, potem odczyt 1620-1627.")
for a_, s, o, k_ in ((1620, "DZ_NUMER", "Wybrane zdarzenie: numer", {}), (1621, "DZ_CZAS", "Wybrane zdarzenie: czas UTC", dict(n=2, typ="uint32", jedn="s")),
        (1623, "DZ_KOD", "Wybrane zdarzenie: rodzaj", dict(war="1 alarm, 2 koniec alarmu, 3 sabotaż, 4 uzbrojenie, 5 rozbrojenie, 6 zły kod, 7 blokada kodu, 8 blokada linii, 9 awaria, 10 koniec awarii, 11 start modułu, 12 zmiana nastaw, 13 test")),
        (1624, "DZ_ZRODLO", "Wybrane zdarzenie: skąd", dict(war="1 linia, 2 strefa, 3 manipulator, 4 CORE, 5 stacyjka, 6 GSM, 7 moduł")),
        (1625, "DZ_NUMER_ZRODLA", "Wybrane zdarzenie: numer linii, strefy lub urządzenia", {}), (1626, "DZ_UZYTKOWNIK", "Wybrane zdarzenie: numer użytkownika", dict(war="0 = brak")),
        (1627, "DZ_CRC", "Wybrane zdarzenie: CRC-16 rejestrów 1620-1626", {})):
    w(d, "Dziennik", a_, s, o, **k_)
q = dict(fc_r=HR, fc_w="FC16", jak="na polecenie", st=KOD)
w(d, "Uzbrajanie", M.COMMAND_SEC_CODE, "POL_KOD", "Polecenie", war="1 uzbrój, 2 uzbrój nocnie, 3 rozbrój, 4 zablokuj linię, 5 odblokuj linię, 6 początek testu, 7 koniec testu, 8 wycisz, 9 kasuj pamięć alarmu", uw="Zapisać 400-402 jednym FC16.", **q)
w(d, "Uzbrajanie", M.COMMAND_SEC_ARGUMENT, "POL_ARGUMENT", "Numer strefy albo linii", war="0 = cała centrala", **q)
w(d, "Uzbrajanie", M.COMMAND_SEC_SEQUENCE, "POL_NUMER", "Numer polecenia: moduł wykonuje je, gdy numer się zmieni", uw="Po starcie CORE musi odczytać ten rejestr i liczyć dalej. Licząc od zera, może trafić w ten sam numer i polecenie przepadnie.", **q)
w(d, "Uzbrajanie", M.COMMAND_SEC_RESULT, "POL_WYNIK", "Wynik polecenia z rejestru 402", fc_r=HR, war="0 czeka, 1 przyjęte, 2 niegotowe, 3 nieznane, 4 odmowa na miejscu, 5 zły podpis, 6 brak uprawnień, 7 blokada po złych kodach", jak="po poleceniu", st=KOD, uw="Wyniki 5-7 nowe.")
UP = "Dotyczy rozbrojenia, blokady linii i kasowania pamięci. Wymaga decyzji Waldka."
w(d, "Podpis polecenia", 610, "LOSOWA", "Jednorazowa liczba losowa do podpisu", n=4, typ="uint64", uw="Ważna 30 s i na jedno polecenie. Każdy odczyt daje nową. " + UP)
w(d, "Podpis polecenia", 620, "POL_UZYTKOWNIK", "Numer użytkownika", fc_r="", fc_w="FC16", war="1-32", uw="Zapisać 620-628 przed 400-402. " + UP)
w(d, "Podpis polecenia", 621, "POL_PODPIS", "Podpis polecenia, 128 bitów", fc_r="", fc_w="FC16", n=8, typ="bajty", uw="HMAC-SHA-256 skrócony do 128 bitów z: klucz modułu; liczba losowa, polecenie, argument, numer polecenia, użytkownik. Klucz ustawia serwis przez SWD.")
w(d, "Uzbrajanie", 641, "POL_NIEGOTOWE_1", "Linie 1-16, które blokują uzbrojenie", war="bit 0 = linia 1", jak="po poleceniu")
w(d, "Uzbrajanie", 642, "POL_NIEGOTOWE_2", "Linie 17-24, które blokują uzbrojenie", war="bit 0 = linia 17", jak="po poleceniu")
w(d, "Uzbrajanie", 643, "BLOKADA_KODU_S", "Ile jeszcze trwa blokada po złych kodach", jedn="s", jak="po poleceniu")
ns = dict(fc_r=HR, fc_w="FC16", jak="gdy CRC się różni")
kz = dict(ns, st=KOD)
w(d, "Nastawy modułu", 300, "NAST_WERSJA", "Wersja układu nastaw", war="1", fab="1", **kz)
w(d, "Nastawy modułu", 301, "UTRATA_CZAS", "Czas do uznania łączności z CORE za utraconą", jedn="s", mn=0.1, war="0 = wyłączone", fab="50 (5 s)", uw="Nigdy nie rozbraja.", **kz)
for a in (302, 303):
    w(d, "Nastawy modułu", a, f"REZERWA_{a}", "Rezerwa", war="0", fab="0", **kz)
for n in range(1, LIN + 1):
    w(d, "Nastawy linii", M.SETTINGS_SEC_LINE_TYPE_BASE + n - 1, f"LINIA{n}_TYP", f"Linia {n}: typ", war="0 NC, 1 NO, 2 EOL, 3 2EOL", fab="0", kan=n, **kz)
for n in range(1, LIN + 1):
    w(d, "Nastawy linii", M.SETTINGS_SEC_LINE_ZONE_BASE + n - 1, f"LINIA{n}_STREFA", f"Linia {n}: numer strefy", war="0 = bez strefy, 1-16", fab="0", kan=n, **kz)
for n in range(1, 5):
    w(d, "Nastawy wyjść", M.SETTINGS_SEC_DETECTOR_SUPPLY_BASE + n - 1, f"CZUJKI{n}_ZAL", f"Zasilanie czujek {n}: załączone", war="0 / 1", kan=n, **kz)
for n in range(1, 4):
    w(d, "Nastawy wyjść", M.SETTINGS_SEC_SOUNDER_BASE + n - 1, f"SYGN{n}_ZAL", f"Zezwolenie: {WYJ[3+n]}", war="0 / 1", kan=n + 4, **kz)
w(d, "Nastawy ogólne", M.SETTINGS_SEC_DETECTOR_WARMUP, "ROZRUCH", "Rozruch czujek po włączeniu zasilania", jedn="s", fab="60", **kz)
w(d, "Nastawy ogólne", M.SETTINGS_SEC_RESERVED_396, "REZERWA_396", "Rezerwa", war="0", fab="0", **kz)
zatwierdz(d, KOD, "Układ 1 (dziś): CRC z 300-303, 340-387, 388-396. Układ 2: dochodzą 2000-2191, 2200-2327, 2340-2393, 2400-2411, 2500-3139, 3200-3327, 3400-3499, 3500-3531. Przy uzbrojonej strefie moduł odmawia.")
FUN = "0 tylko automatyka, 1 natychmiastowa, 2 opóźniona (wejście), 3 podążająca, 4 całodobowa, 5 sabotażowa, 6 pożar, 7 zalanie, 8 napad, 9 stacyjka chwilowa, 10 stacyjka stała"
for n in range(1, LIN + 1):
    b = 2000 + 8 * (n - 1)
    for i, (s, o, k_) in enumerate((("UZYWANA", "używana", dict(war="0 / 1", fab="0")), ("FUNKCJA", "funkcja", dict(war=FUN, fab="0")), ("STREFY_DOD", "dodatkowe strefy", dict(war="bit 0 = strefa 1", fab="0", uw="Strefa podstawowa jest w 364-387.")),
            ("FILTR", "najkrótsze naruszenie", dict(jedn="ms", fab="300")), ("OPCJE", "opcje", dict(war="bit 0 aktywna nocą, 1 wolno blokować, 2 gong, 3 uzbrajać mimo naruszenia", fab="0")),
            ("AUTOBLOKADA", "liczba alarmów, po której linia blokuje się sama", dict(war="0 = nigdy", fab="0")), ("ZASILANIE", "wyjście, z którego jest zasilana czujka", dict(war="0 = inne, 1-4", fab="0", uw="Naruszenie nie liczy się podczas rozruchu tego wyjścia.")),
            ("REZERWA", "rezerwa", dict(war="0", fab="0")))):
        w(d, "Nastawy linii", b + i, f"LINIA{n}_{s}", f"Linia {n}: {o}", kan=n, **ns, **k_)
for n in range(1, STREF + 1):
    b = 2200 + 8 * (n - 1)
    for i, (s, o, k_) in enumerate((("WYJSCIE", "czas na wyjście", dict(jedn="s", fab="60")), ("WEJSCIE", "czas na wejście", dict(jedn="s", fab="30")), ("ALARM_CZAS", "czas trwania alarmu", dict(jedn="s", fab="180")),
            ("SYGNALIZATORY", "wyjścia załączane alarmem", dict(war="bit 0 = wyjście 1 (kolejność jak w 1400)", fab="0")), ("SYGN_NOC", "wyjścia załączane alarmem w trybie nocnym", dict(war="jak wyżej", fab="0")),
            ("OPCJE", "opcje", dict(war="bit 0 używana, 1 uzbrajanie bez kodu, 2 zdalne uzbrajanie, 3 zdalne rozbrajanie", fab="0")), ("REZERWA1", "rezerwa", dict(war="0", fab="0")), ("REZERWA2", "rezerwa", dict(war="0", fab="0")))):
        w(d, "Nastawy stref", b + i, f"STREFA{n}_{s}", f"Strefa {n}: {o}", kan=n, **ns, **k_)
for n, o in enumerate(WYJ, 1):
    b = 2340 + 6 * (n - 1)
    for i, (s, op, k_) in enumerate((("FUNKCJA", "funkcja", dict(war="0 wyłączone, 1 zasilanie czujek, 2 alarm, 3 sabotaż, 4 awaria, 5 uzbrojone, 6 reguła, 7 steruje CORE", fab="1" if n < 5 else "2" if n < 8 else "0")),
            ("STREFY", "strefy", dict(war="bit 0 = strefa 1", fab="0")), ("CZAS", "czas załączenia", dict(jedn="s", war="0 = dopóki trwa przyczyna", fab="0")), ("ODWROCENIE", "odwrócenie", dict(war="0 / 1", fab="0")),
            ("OPOZNIENIE", "opóźnienie", dict(jedn="s", mn=0.1, fab="0")), ("BEZ_CORE", "stan po utracie CORE", dict(war="0 bez zmian, 1 wyłącz, 2 załącz", fab="0")))):
        w(d, "Nastawy wyjść", b + i, f"WY{n}_{s}", f"Wyjście {n} ({o}): {op}", kan=n, **ns, **k_)
for i, (s, o, k_) in enumerate((("ZLE_KODY", "Liczba złych kodów do blokady", dict(fab="5")), ("BLOKADA_CZAS", "Czas blokady po złych kodach", dict(jedn="s", fab="90")), ("REZERWA_2", "Rezerwa (rozruch jest w 395)", dict(war="0", fab="0")),
        ("SYRENA_BEZ_CORE", "Syrena po awarii CORE", dict(war="0 nie, 1 tylko gdy uzbrojony", fab="0")), ("SYRENA_BEZ_CORE_CZAS", "Zwłoka syreny po awarii CORE", dict(jedn="s", fab="60")), ("NAPIECIE_CZUJEK", "Oczekiwane napięcie czujek", dict(jedn="V", war="12 lub 24", fab="12", uw="Tylko kontrola: napięcie ustawia zworka J601.")),
        ("NAPIECIE_SYREN", "Oczekiwane napięcie syren", dict(jedn="V", war="12 lub 24", fab="12", uw="Tylko kontrola: napięcie ustawia zworka J602.")), ("GSM_TEST", "Co ile test łączności GSM", dict(jedn="h", war="0 = nigdy", fab="24")),
        ("PROG_1", "Próg linii: zwarcie / spokój", dict(jedn="%", mn=0.1, fab="170")), ("PROG_2", "Próg linii: spokój / naruszenie", dict(jedn="%", mn=0.1, fab="420")), ("PROG_3", "Próg linii: naruszenie / przerwa", dict(jedn="%", mn=0.1, fab="750")), ("REZERWA", "Rezerwa", dict(war="0", fab="0")))):
    w(d, "Nastawy ogólne", 2400 + i, "OG_" + s, o, **ns, **k_)
WAR = "0 brak, 1 linia naruszona, 2 strefa uzbrojona, 3 strefa w alarmie, 4 awaria nr, 5 wyjście załączone, 6 brak CORE"
for n in range(1, 65):
    b = 2500 + 10 * (n - 1)
    for i, (s, o, k_) in enumerate((("AKTYWNA", "włączona", dict(war="0 / 1", fab="0")), ("W1_RODZAJ", "warunek 1, rodzaj", dict(war=WAR, fab="0")), ("W1_NUMER", "warunek 1, numer", dict(fab="0")),
            ("LACZENIE", "połączenie warunków", dict(war="0 tylko 1, 1 oba, 2 którykolwiek, 3 pierwszy i nie drugi", fab="0")), ("W2_RODZAJ", "warunek 2, rodzaj", dict(war=WAR, fab="0")), ("W2_NUMER", "warunek 2, numer", dict(fab="0")),
            ("OPOZNIENIE", "opóźnienie", dict(jedn="s", mn=0.1, fab="0")), ("CZAS", "czas trwania", dict(jedn="s", mn=0.1, war="0 = dopóki trwa warunek", fab="0")), ("WYJSCIE", "wyjście", dict(war="1-9", fab="0")), ("DZIALANIE", "działanie", dict(war="0 załącz, 1 wyłącz, 2 miganie", fab="0")))):
        w(d, "Reguły", b + i, f"REGULA{n}_{s}", f"Reguła {n}: {o}", kan=n, **ns, **k_)
for n in range(1, 33):
    b = 3200 + 4 * (n - 1)
    for i, (s, o, k_) in enumerate((("AKTYWNY", "aktywny", dict(war="0 / 1", fab="0")), ("PRAWA", "uprawnienia", dict(war="bit 0 uzbraja, 1 rozbraja, 2 blokuje linie, 3 kasuje sabotaż, 4 test, 5 zdalnie", fab="0")), ("STREFY", "strefy", dict(war="bit 0 = strefa 1", fab="0")), ("REZERWA", "rezerwa", dict(war="0", fab="0")))):
        w(d, "Użytkownicy", b + i, f"UZYTKOWNIK{n}_{s}", f"Użytkownik {n}: {o}", kan=n, uw="Samego kodu nie ma w rejestrach. Nadaje się go na manipulatorze." if i == 0 else "", **ns, **k_)
for n in range(1, 11):
    b = 3400 + 10 * (n - 1)
    w(d, "Powiadomienia GSM", b, f"TEL{n}_NUMER", f"Telefon {n}: numer, 16 znaków ASCII", n=8, typ="tekst", kan=n, uw="Dana osobowa: nie zapisywać w dziennikach.", **ns)
    w(d, "Powiadomienia GSM", b + 8, f"TEL{n}_ZDARZENIA", f"Telefon {n}: o czym powiadamiać", war="bit 0 alarm, 1 sabotaż, 2 awaria, 3 uzbrojenie, 4 rozbrojenie, 5 test, 6 brak zasilania", fab="0", kan=n, **ns)
    w(d, "Powiadomienia GSM", b + 9, f"TEL{n}_SPOSOB", f"Telefon {n}: sposób", war="bit 0 SMS, bit 1 dzwonienie", fab="0", kan=n, **ns)
for n in range(1, 9):
    b = 3500 + 4 * (n - 1)
    for i, (s, o, k_) in enumerate((("RODZAJ", "rodzaj", dict(war="0 brak, 1 manipulator, 2 ekspander linii, 3 moduł GSM", fab="0")), ("ADRES", "adres", dict(fab="0")), ("STREFY", "strefy obsługiwane", dict(war="bit 0 = strefa 1", fab="0")), ("OPCJE", "opcje", dict(war="bit 0: brak urządzenia to sabotaż", fab="0")))):
        w(d, "Nastawy magistrali", b + i, f"MAG{n}_{s}", f"Urządzenie {n} na magistrali alarmowej: {o}", kan=n, uw=UM, **ns, **k_)
czas(d); diag(d, NOWY, UD)

# ---------------------------------------------------------------- EPM
d = EPM
ident(d, 4, "4 = D", 0, 0, 0, NOWY, uw_typ="Nowy kod typu: dopisać do katalogu modułów.")
UZ = "U1, przed stycznikiem głównym."
for i, f in enumerate(("L1", "L2", "L3")):
    w(d, "Zasilanie (stary blok)", i, "POWER_U" + f, "Napięcie fazowe " + f, jedn="V", mn=0.1, tag=f"<karta>.U{f}.RMS", jak="co obieg", st=KOD, uw=UZ)
w(d, "Zasilanie (stary blok)", B.POWER_FREQ, "POWER_FREQ", "Częstotliwość sieci", jedn="Hz", mn=0.01, tag="<karta>.FREQ", jak="co obieg", st=KOD)
w(d, "Zasilanie (stary blok)", B.POWER_UN, "POWER_UN", "Napięcie N-PE", jedn="V", mn=0.1, jak="co obieg", st=KOD)
for a_ in range(5, 10):
    w(d, "Zasilanie (stary blok)", a_, f"REZERWA_{a_}", "Rezerwa", war="0", jak="co obieg", st=KOD)
BP = ["MAINS_OK", "L1_OK", "L2_OK", "L3_OK", "NEUTRAL_OK", "PHASE_SEQUENCE_OK", "BACKUP_AVAILABLE", "BACKUP_ACTIVE", "DC_BUS_OK", "AUX_POWER_OK", "POWER_24V_OK"]
BO = ["Są wszystkie fazy", "Jest L1", "Jest L2", "Jest L3", "N w porządku", "Kolejność faz w porządku", "Dostępne zasilanie rezerwowe", "Praca z zasilania rezerwowego", "Szyna DC w porządku", "Zasilanie pomocnicze w porządku", "24 V w porządku"]
w(d, "Zasilanie (stary blok)", B.POWER_STATUS, "POWER_STATUS", "Słowo stanu zasilania", jak="co obieg", st=KOD, bits=[(i, s, BO[i], "PWR." + s) for i, s in enumerate(BP)],
  uw="EPM rev. D nie ma wejść dla bitów 6-9: zwracać 0.")
for z_, b, gdzie in ((1, 1100, "przed stycznikiem"), (2, 1120, "za stycznikiem")):
    for i, f in enumerate(("L1", "L2", "L3", "L12", "L23", "L31", "NPE")):
        w(d, "Napięcia sieci", b + i, f"U{z_}_{f}", f"Napięcie {f.replace('NPE', 'N-PE')} {gdzie}", jedn="V", mn=0.1, jak="co obieg", st=DOK, kan=z_)
    w(d, "Napięcia sieci", b + 7, f"U{z_}_F", f"Częstotliwość {gdzie}", jedn="Hz", mn=0.01, jak="co obieg", st=DOK, kan=z_)
    w(d, "Napięcia sieci", b + 8, f"U{z_}_ASYM", f"Asymetria napięć {gdzie}", jedn="%", mn=0.1, jak="co obieg", st=DOK, kan=z_)
    w(d, "Napięcia sieci", b + 9, f"U{z_}_KOLEJNOSC", f"Kolejność faz {gdzie}", war="0 nieznana, 1 prawidłowa, 2 odwrotna, 3 brak fazy", jak="co obieg", st=DOK, kan=z_)
    for i, f in enumerate(("L1", "L2", "L3")):
        w(d, "Napięcia sieci", b + 10 + i, f"U{z_}_THD_{f}", f"Zniekształcenia THD napięcia {f} {gdzie}", jedn="%", mn=0.1, jak="co kilka sekund", kan=z_)
    for i, f in enumerate(("L1", "L2", "L3")):
        w(d, "Napięcia sieci", b + 13 + i, f"U{z_}_KAT_{f}", f"Kąt napięcia {f} {gdzie}", jedn="°", mn=0.1, war="0-359,9 względem U1 L1", jak="co obieg", kan=z_, uw="Do wykresu wskazowego." + (" 0xFFFF, dopóki nie wyznaczono przesunięcia między miernikami." if z_ == 2 else ""))
w(d, "Stan EPM", 1003, "STYCZNIK", "Stycznik główny według napięć", war="0 nieznany, 1 załączony, 2 wyłączony, 3 niezgodny z rozkazem, 4 brak fazy", jak="co obieg", st=DOK)
w(d, "Stan EPM", 1000, "STAN", "Słowo stanu modułu", jak="co obieg", bits=[(0, "GOTOWY", "Gotowy", ""), (1, "NASTAWY_OK", "Nastawy przyjęte", ""), (2, "WATCHDOG_OK", "Watchdog w porządku", ""), (3, "UTRATA_LACZNOSCI", "Brak łączności z CORE", ""),
    (6, "ZASILANIE", "Zasilanie poza normą", ""), (7, "USTERKA_WEWY", "Usterka wyjść lub mierników", ""), (8, "ALARM", "Trwa alarm", ""), (9, "WYLACZENIE", "Wyłączenie w pamięci", ""), (10, "PROG_AKTYWNY", "Próg prądu w miernikach zezwolony", ""), (11, "POMIAR_OK", "Wszystkie mierniki odpowiadają", "")])
w(d, "Stan EPM", 1001, "CRC_NASTAW", "CRC-16 przyjętych nastaw", jak="co obieg")
w(d, "Stan EPM", 1002, "CZAS_PRACY", "Czas od włączenia", jedn="s", jak="co obieg", uw="Przewija się przy 65535.")
w(d, "Wyłączanie", 1004, "WY_STAN", "Wyjścia wyłączające", jak="co obieg", bits=[(i, f"W{i+1}", f"Podany rozkaz na W{i+1}", "") for i in range(3)] + [(3 + i, f"K{i+1}", f"Podany rozkaz na styk K{i+1}", "") for i in range(2)] + [(8 + i, f"W{i+1}_PRZERWA", f"W{i+1}: przerwa w obwodzie cewki", "") for i in range(3)], uw="Bez rezystora 2,2 kΩ wolne wyjście stale zgłasza przerwę. K1, K2: tylko rozkaz, położenia styku i obwodu cewki moduł nie sprawdza.")
for i in range(3):
    w(d, "Wyłączanie", 1013 + i, f"W{i+1}_PRAD", f"Prąd wyjścia W{i+1}", jedn="mA", war="do 2500 mA", kan=i + 1, jak="co kilka sekund", uw="Mierzony, gdy wyjście jest załączone.")
w(d, "Wyłączanie", 1016, "TRIP_NAPIECIE", "Napięcie na zacisku TRIP+", jedn="V", mn=0.001, war="do 28 V", jak="co kilka sekund")
w(d, "Wyłączanie", 1005, "PROGI_STAN", "Mierniki, w których przekroczony jest próg prądu", jak="co obieg", bits=maska(3, "OC", "Próg przekroczony, miernik"))
w(d, "Wyłączanie", 1006, "PROGI_ZEZWOLENIA", "Zezwolenia progu: który miernik wyłącza które wyjście", jak="co kilka sekund", bits=[(4 * j + k, f"EN{j+1}{k+1}", f"Miernik {k+1} może wyłączyć W{j+1}", "") for j in range(3) for k in range(3)] + [(3, "ENK1", "Próg, który wyłącza W1, zamyka też styk K1", ""), (7, "ENK2", "Próg, który wyłącza W2, zamyka też styk K2", "")], uw="Zanik zasilania kasuje je sprzętowo.")
w(d, "Wyłączanie", 1008, "OST_FUNKCJA", "Ostatnie wyłączenie: funkcja", war="0 brak, 1-10 jak funkcje nadzoru")
w(d, "Wyłączanie", 1009, "OST_PUNKT", "Ostatnie wyłączenie: punkt prądowy", war="1 szyny, 2 MH, 3 WF")
w(d, "Wyłączanie", 1010, "OST_CZAS", "Ostatnie wyłączenie: czas UTC", n=2, typ="uint32", jedn="s")
w(d, "Wyłączanie", 1012, "WYLACZENIA_ILE", "Liczba wyłączeń")
w(d, "Stan EPM", 1007, "USTERKI", "Usterki modułu", jak="co kilka sekund", bits=[(0, "WYJSCIA", "Usterka klucza wyjść", ""), (1, "ZAS_FRONTU", "Zwarcie 5 V na froncie", "")] + [(2 + i, f"MIERNIK{i+1}", f"Miernik {i+1} nie odpowiada", "") for i in range(3)] + [(6, "WZORZEC", "Nastawy miernika różne od wzorca", ""), (7, "ZEROWANIE", "Zezwolenia skasowane przez zanik zasilania", ""), (8, "ZEGAR", "Czas nieustawiony", ""), (9, "KARTA_SD", "Brak karty microSD lub błąd zapisu", "")])
for a in (1017, 1018, 1019):
    w(d, "Stan EPM", a, f"REZERWA_{a}", "Rezerwa", war="0", jak="co obieg")
PKT = {1: "szyny główne", 2: "odpływ MH", 3: "odpływ WF"}
AL = ["przeciążenie", "próg prądu w mierniku", "podnapięcie", "nadnapięcie", "brak fazy", "asymetria", "moc zwrotna", "bilans", "utrata wiarygodności pomiaru", "brak przekładnika"]
AS = ["PRZECIAZENIE", "PROG_MIERNIKA", "PODNAPIECIE", "NADNAPIECIE", "BRAK_FAZY", "ASYMETRIA", "MOC_ZWROTNA", "BILANS", "WIARYGODNOSC", "BRAK_PRZEKLADNIKA"]
for k in range(1, 4):
    b = 1400 + 100 * (k - 1); p = f"P{k}_"; g = f"Punkt {k}: {PKT[k]}"
    def e(o_, s, op, st=DOK, jak="co obieg", **q): w(d, g, b + o_, p + s, f"{PKT[k][0].upper()+PKT[k][1:]}: {op}", kan=k, st=st, jak=jak, **q)
    F4 = ("L1", "L2", "L3")
    for i, f in enumerate(F4 + ("N",)): e(2 * i, "I_" + f, f"prąd {f}" + (" (liczony)" if f == "N" else ""), n=2, typ="uint32", jedn="A", mn=0.001)
    for o_, s, op, j, t in ((10, "P", "moc czynna", "W", "int32"), (20, "Q", "moc bierna", "var", "int32"), (30, "S", "moc pozorna", "VA", "uint32")):
        for i, f in enumerate(F4 + ("SUMA",)): e(o_ + 2 * i, f"{s}_{f}", f"{op} {f.lower() if f == 'SUMA' else f}", n=2, typ=t, jedn=j)
    for i, f in enumerate(F4 + ("SUMA",)): e(40 + i, "PF_" + f, f"współczynnik mocy {f.lower() if f == 'SUMA' else f}", typ="int16", mn=0.001)
    for i, f in enumerate(F4 + ("SUMA",)): e(44 + i, "COSFI_" + f, f"cos φ {f.lower() if f == 'SUMA' else f}", typ="int16", mn=0.001)
    for o_, s, op, j in ((50, "EP_POBRANA", "energia czynna pobrana", "Wh"), (54, "EP_ODDANA", "energia czynna oddana", "Wh"), (58, "EQ_IND", "energia bierna indukcyjna", "varh"), (62, "EQ_POJ", "energia bierna pojemnościowa", "varh")):
        e(o_, s, op, n=4, typ="uint64", jedn=j, jak="co kilka sekund")
    e(66, "ASYM", "asymetria prądów", jedn="%", mn=0.1)
    for i, f in enumerate(F4): e(67 + i, "THD_" + f, f"zniekształcenia THD prądu {f}", st=NOWY, jedn="%", mn=0.1, jak="co kilka sekund")
    e(70, "ALARMY", "alarmy bieżące", bits=[(i, AS[i], f"Punkt {k}: {AL[i]}", "") for i in range(10)])
    e(71, "ALARMY_ZATRZ", "alarmy zatrzaśnięte", bits=[(i, AS[i], f"Punkt {k}, w pamięci: {AL[i]}", "") for i in range(10)])
    e(72, "JAKOSC", "jakość pomiaru", war="0 dobra, 1 brak kalibracji, 2 poza zakresem, 3 miernik nie odpowiada")
    for i, f in enumerate(F4): e(76 + i, "KAT_" + f, f"kąt prądu {f}", st=NOWY, jedn="°", mn=0.1, war="0-359,9 względem U1 L1", uw="Do wykresu wskazowego." + ("" if k == 1 else " 0xFFFF, dopóki nie wyznaczono przesunięcia między miernikami."))
    for i, f in enumerate(F4): e(80 + 2 * i, "IMAX_" + f, f"największy prąd {f} od kasowania", st=NOWY, n=2, typ="uint32", jedn="A", mn=0.001, jak="co kilka sekund")
    e(86, "PMAX", "największa moc czynna od kasowania", st=NOWY, n=2, typ="int32", jedn="W", jak="co kilka sekund")
for i, f in enumerate(("L1", "L2", "L3", "SUMA")):
    w(d, "Obwody EG (liczone)", 1700 + 2 * i, "EG_P_" + f, f"Moc czynna obwodów EG {f.lower() if f == 'SUMA' else f}: szyny minus MH minus WF", n=2, typ="int32", jedn="W", jak="co obieg", uw="Wynik liczony z trzech pomiarów, bez własnych przekładników: przy małym poborze EG błąd bywa większy od wyniku.")
ne = dict(fc_r=HR, fc_w=HW, jak="gdy CRC się różni", st=DOK)
PJ = [("A", .001), ("A", .001), ("V", .1), ("V", .1), ("V", .1), ("%", .1), ("W", 1), ("%", .1), ("", 1), ("A", .001)]
for k in range(1, 4):
    for i in range(10):
        b = 2000 + 200 * (k - 1) + 8 * i; j, m = PJ[i]; pre = f"P{k}_{AS[i]}_"; op = f"{PKT[k][0].upper()+PKT[k][1:]}, {AL[i]}: "; g = f"Nadzór {k}: {PKT[k]}"
        uw1 = {1: "Najwyżej 70 A: wyżej nasycony przekładnik może progu nie osiągnąć. Działa sprzętowo, także przy zawieszonym programie.", 8: "Ta funkcja nie ma progu: wpisać 0."}.get(i, "")
        w(d, g, b, pre + "ZAL", op + "załączona", war="0 / 1", fab="0", kan=k, **ne)
        w(d, g, b + 1, pre + "PROG", op + "próg", n=2, typ="int32" if i == 6 else "uint32", jedn=j, mn=m, fab="0", kan=k, uw=uw1, **ne)
        w(d, g, b + 3, pre + "HISTEREZA", op + "histereza", jedn=j, mn=m, fab="0", kan=k, **ne)
        w(d, g, b + 4, pre + "ZWLOKA", op + "zwłoka", jedn="ms", fab="0", kan=k, uw="Przy progu w mierniku bez znaczenia." if i == 1 else "", **ne)
        w(d, g, b + 5, pre + "POWROT", op + "zwłoka powrotu", jedn="ms", fab="0", kan=k, **ne)
        w(d, g, b + 6, pre + "WYJSCIA", op + "wyjścia wyłączające", war="bit 0 = W1, 1 = W2, 2 = W3, 3 = K1, 4 = K2; 0 = tylko alarm", fab="0", kan=k, uw="Sprzętowo K1 działa tylko razem z W1, a K2 z W2: bit 3 bez bitu 0 albo 4 bez 1 moduł odrzuca." if i == 1 else "Impuls najwyżej ok. 0,6 s, ograniczony sprzętowo.", **ne)
        w(d, g, b + 7, pre + "ZACHOWANIE", op + "zachowanie", war="bit 0 zatrzask, bit 1 wyłącz przy utracie wiarygodności", fab="0", kan=k, **ne)
g = "Nastawy ogólne"; nn = dict(ne, st=NOWY)
w(d, "Nastawy modułu", 300, "NAST_WERSJA", "Wersja układu nastaw", war="1", fab="1", **nn)
w(d, "Nastawy modułu", 301, "UTRATA_CZAS", "Czas do uznania łączności z CORE za utraconą", jedn="s", mn=0.1, war="0 = wyłączone", fab="50 (5 s)", **dict(nn, uw="Tylko sygnalizacja: nadzór i wyłączanie działają dalej bez CORE."))
zatwierdz(d, NOWY, "CRC z 300-301, 2000-2079, 2200-2279, 2400-2479, 2900, 2902-2905, 2907, 2910-2939, 3010-3016, 3100-3107.")
w(d, g, 2900, "PO_STARCIE", "Zachowanie po starcie", war="0 bez wyłączania do pierwszego pełnego pomiaru, 1 od razu", fab="0", **ne)
w(d, "Polecenia", 2901, "KASUJ_ALARMY", "Kasowanie alarmów i pamięci wyłączenia", fc_r="", fc_w="FC6", war="0xA5A5", st=DOK)
w(d, g, 2902, "UN", "Napięcie znamionowe fazowe", jedn="V", mn=0.1, fab="2300", **nn)
w(d, g, 2903, "FN", "Częstotliwość znamionowa", jedn="Hz", mn=0.01, fab="5000", **nn)
w(d, g, 2904, "FAZA_PROG", "Próg obecności fazy", jedn="V", mn=0.1, fab="1600", **dict(nn, uw="Wartość do potwierdzenia na prototypie."))
w(d, g, 2905, "FAZA_ZWLOKA", "Zwłoka obecności fazy", jedn="ms", fab="100", **dict(nn, uw="Wartość do potwierdzenia na prototypie."))
w(d, "Stan EPM", 2906, "STYCZNIK_ROZKAZ", "Rozkaz stycznika głównego podany przez CORE", fc_r=HR, fc_w="FC6", war="0 nieznany, 1 załączony, 2 wyłączony", fab="0", jak="przy zmianie", uw="Tylko do porównania ze stanem w 1003. Niczym nie steruje, poza CRC.")
w(d, g, 2907, "STYCZNIK_CZAS", "Czas na zmianę stanu stycznika", jedn="ms", fab="1000", **nn)
w(d, "Polecenia", 2908, "KASUJ_MAKS", "Kasowanie wartości największych", fc_r="", fc_w="FC6", war="0xA5A5")
w(d, "Polecenia", 2909, "SPRAWDZ_TOR", "Próba toru progu prądu bez wyłączania", fc_r="", fc_w="FC6", war="0xA5A5", uw="Zdalnego rozkazu wyłączenia celowo nie ma: EPW OS nie wyłącza za EPM.")
for k in range(1, 4):
    b = 2910 + 10 * (k - 1)
    for i, (s, o, q) in enumerate((("PIERW", "prąd pierwotny przekładnika", dict(jedn="A", mn=0.1, fab="1000")), ("WTOR", "prąd wtórny przekładnika", dict(jedn="mA", mn=0.1, fab="500")), ("ZWOJE", "liczba przejść przewodu przez okno", dict(fab="1")),
            ("KIER_L1", "kierunek L1", dict(war="0 zgodny, 1 odwrócony", fab="0")), ("KIER_L2", "kierunek L2", dict(war="0 zgodny, 1 odwrócony", fab="0")), ("KIER_L3", "kierunek L3", dict(war="0 zgodny, 1 odwrócony", fab="0")),
            ("FAZA_L1", "faza na wejściu 1", dict(war="1-3", fab="1")), ("FAZA_L2", "faza na wejściu 2", dict(war="1-3", fab="2")), ("FAZA_L3", "faza na wejściu 3", dict(war="1-3", fab="3")), ("CZUJNIK", "rodzaj czujnika", dict(war="0 brak, 1 przekładnik mA, 2 przekładnik .../5 A, 3 cewka Rogowskiego", fab="1", uw="Rodzaje 2 i 3 wymagają innych elementów na płytce.")))):
        w(d, "Przekładniki", b + i, f"P{k}_{s}", f"{PKT[k][0].upper()+PKT[k][1:]}: {o}", kan=k, **ne, **q)
w(d, "Rejestrator", 3000, "REJ_STAN", "Stan rejestratora", war="0 stop, 1 pracuje, 2 wyzwolony, 3 gotowy, 4 błąd", jak="co kilka sekund", st=DOK)
w(d, "Rejestrator", 3001, "REJ_ILE", "Liczba zapisów", jak="co kilka sekund", st=DOK)
w(d, "Rejestrator", 3002, "REJ_ZGUBIONE", "Zgubione próbki od startu", n=2, typ="uint32", jak="co kilka sekund", st=DOK)
for a_, s, o, q in ((3010, "ZRODLO", "źródło", dict(war="0 wyłączone, 1 poziom, 2 alarm, 3 wyłączenie, 4 zapad napięcia", fab="3")), (3011, "KANAL", "kanał", dict(war="0-27, jak w protokole przebiegów", fab="0")), (3012, "PROG", "próg", dict(n=2, typ="int32", war="0,1 V albo mA zależnie od kanału", fab="0")),
        (3014, "ZBOCZE", "zbocze", dict(war="0 narastające, 1 opadające, 2 oba", fab="0")), (3015, "PRZED", "czas przed", dict(jedn="ms", fab="200")), (3016, "PO", "czas po", dict(jedn="ms", war="przed i po razem do ok. 18 s", fab="800"))):
    w(d, "Rejestrator", a_, "WYZW_" + s, "Wyzwalanie zapisu: " + o, **ne, **q)
w(d, "Polecenia", 3017, "WYZW_RECZNE", "Ręczne wyzwolenie zapisu", fc_r="", fc_w="FC6", war="0xA5A5", st=DOK)
for a_, s, o, q in ((3100, "WLACZONE", "przesył przebiegów włączony", dict(war="0 / 1", fab="0", uw="Domyślnie wyłączone. Klucz dostępu ustawia serwis, nie ma go w rejestrach.")), (3101, "DHCP", "adres z DHCP", dict(war="0 / 1", fab="1")), (3102, "IP", "adres IP", dict(n=2, typ="uint32", fab="0")), (3104, "MASKA", "maska", dict(n=2, typ="uint32", fab="0")), (3106, "BRAMA", "brama", dict(n=2, typ="uint32", fab="0"))):
    w(d, "Ethernet", a_, "ETH_" + s, "Ethernet: " + o, **nn, **q)
w(d, "Ethernet", 3110, "ETH_STAN", "Stan łącza", war="0 brak kabla, 1 brak adresu, 2 gotowe, 3 odbiorca połączony", jak="co kilka sekund")
w(d, "Ethernet", 3111, "ETH_IP_TERAZ", "Aktualny adres IP", n=2, typ="uint32")
w(d, "Ethernet", 3113, "ETH_MAC", "Adres MAC", n=3, typ="uint48")
napiecia(d, NOWY); rgb(d, NOWY, 8); diody_obraz(d, NOWY, [f"RGB{n}" for n in range(1, 9)]); czas(d); diag(d, KOD)

# ---------------------------------------------------------------- stare karty
d = SADA; os = "Pierwsza generacja. Nowe urządzenie to ADA-16."
for n in range(1, 17):
    w(d, "Wyjścia DO", n - 1, f"DO{n}", f"Wyjście {n}", fc_r="FC1", fc_w="FC5", typ="bit", war="0 / 1", tag=f"<karta>.DO.{n}", jak="zapis tylko przy zmianie", st=KOD, kan=n, uw=os)
for n in range(1, 9):
    w(d, "Wyjścia AO", n - 1, f"AO{n}", f"Wyjście analogowe {n}", fc_r=HR, fc_w="FC6", tag=f"<karta>.AO.{n}", jak="przy zmianie", st=KOD, kan=n, uw="Wartość surowa. " + os)
P = "PROT."
w(d, "Zabezpieczenia", B.PROT_STATUS, "PROT_STATUS", "Stan zbiorczy zabezpieczeń", jak="co obieg", st=KOD, uw="Funkcje te przejmuje EPM (nadzór od 2000).", bits=[(i, s, o, t) for i, (s, o, t) in enumerate((("READY", "Gotowe", P + "READY"), ("ACTIVE", "Aktywne", P + "ACTIVE"), ("BLOCKED", "Zablokowany któryś stopień", P + "BLOCKED"), ("FAIL", "Awaria", P + "FAIL"), ("ANY_START", "Pobudzony któryś stopień", P + "ANY_START"), ("ANY_TRIP", "Zadziałał któryś stopień", P + "ANY_TRIP"), ("TEST_ACTIVE", "Trwa autotest", P + "TEST_ACTIVE"), ("TEST_OK", "Autotest poprawny", P + "TEST_OK"), ("ANY_LATCHED", "Zatrzaśnięty któryś stopień", "")))])
for a_, s, o in ((B.PROT_FIRMWARE, "PROT_FIRMWARE", "Wersja programu"), (B.PROT_FIRMWARE_BUILD, "PROT_FIRMWARE_BUILD", "Numer kompilacji"), (B.PROT_CHECKSUM_LO, "PROT_CHECKSUM_LO", "CRC-16 nastaw"), (B.PROT_CHECKSUM_HI, "PROT_CHECKSUM_HI", "Rezerwa CRC")):
    w(d, "Zabezpieczenia", a_, s, o, jak="co obieg", st=KOD)
for a_ in range(105, 110):
    w(d, "Zabezpieczenia", a_, f"REZERWA_{a_}", "Rezerwa", jak="co obieg", st=KOD)
for i, (sid, ansi, nazwa, stopien, _) in enumerate(STAGES):
    t = f"PROT.{sid}."
    w(d, "Zabezpieczenia", B.PROT_STAGE_BASE + i, sid, f"Stopień {nazwa}, {stopien}", kan=i + 1, jak="co obieg", st=KOD, bits=[(0, "ENABLED", "Załączony", t + "ENABLED"), (1, "START", "Pobudzony", t + "START"), (2, "TRIP", "Zadziałał", t + "TRIP"), (3, "BLOCKED", "Zablokowany", t + "BLOCKED"), (4, "LATCHED", "Zatrzaśnięty", t + "LATCHED")])
w(d, "Polecenia", B.PROT_CMD, "PROT_CMD", "Polecenie zabezpieczeń", fc_r="", fc_w="FC6", war="1 kasuj, 2 kasuj zatrzask, 3 autotest", tag="REQ.PROT.RESET / RESET_LATCH / TEST", st=KOD)
w(d, "Polecenia", B.PROT_BLOCK_STAGE, "PROT_BLOCK_STAGE", "Zablokuj stopień", fc_r="", fc_w="FC6", war="1-23", tag="REQ.PROT.<stopień>.BLOCK", st=KOD)
w(d, "Polecenia", B.PROT_UNBLOCK_STAGE, "PROT_UNBLOCK_STAGE", "Odblokuj stopień", fc_r="", fc_w="FC6", war="1-23", tag="REQ.PROT.<stopień>.UNBLOCK", st=KOD)
diag(d, KOD)
d = SELA
for n in range(1, 17):
    w(d, "Wejścia DI", n - 1, f"DI{n}", f"Wejście {n}", fc_r="FC2", typ="bit", war="0 / 1", tag=f"<karta>.DI.{n}", jak="co obieg", st=KOD, kan=n, uw="Pierwsza generacja. Zastępuje ją ADA-16.")
for n in range(1, 9):
    w(d, "Wejścia AI", n - 1, f"AI{n}", f"Wejście analogowe {n}", tag=f"<karta>.AI.{n}", jak="co obieg", st=KOD, kan=n, uw="Wartość surowa. Zastępuje ją KARIS-8.")
diag(d, KOD)

# ---------------------------------------------------------------- kontrola
OBSZAR = {"FC1": "cewki", "FC2": "wejścia", "FC4": "wejściowe", "FC3": "podtrzymywane", "": "podtrzymywane"}
bledy, zajete, symbole = [], {}, set()
for r in R:
    if r["bit"] is None:
        for a in range(r["adr"], r["adr"] + r["n"]):
            k = (r["dev"], OBSZAR[r["fc_r"]], a)
            if k in zajete: bledy.append(f"zajęty adres {k}: {zajete[k]} i {r['sym']}")
            zajete[k] = r["sym"]
        for a in range(r["adr"], r["adr"] + r["n"]):      # ten sam adres w FC3 i FC4 bylby mylacy
            for o1, o2 in (("wejściowe", "podtrzymywane"), ("podtrzymywane", "wejściowe")):
                if OBSZAR[r["fc_r"]] == o1 and (r["dev"], o2, a) in zajete and r["dev"] != SADA: bledy.append(f"adres w dwóch obszarach {r['dev']} {a}")
        if r["n"] in (2, 4) and r["typ"] == "uint16": bledy.append("typ " + r["sym"])
    k = (r["dev"], r["sym"])
    if k in symbole: bledy.append(f"powtórzony symbol {k}")
    symbole.add(k)
if bledy: sys.exit("\n".join(bledy[:40]))
R.sort(key=lambda r: ([ADA, KAR, SEC, EPM, SADA, SELA].index(r["dev"]), 0 if r["fc_r"] in ("FC1", "FC2") else 1, r["fc_r"] in ("FC1",), r["adr"], -1 if r["bit"] is None else r["bit"]))

# ---------------------------------------------------------------- arkusz
def zapisz(plik):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.worksheet.table import Table, TableStyleInfo
    from openpyxl.formatting.rule import FormulaRule
    wb = Workbook(); ws = wb.active; ws.title = "Rejestry"
    K = [("Urządzenie", 13), ("Grupa", 24), ("Kanał", 8), ("Adres", 9), ("Adres hex", 11), ("Bit", 6), ("Rodzaj", 14), ("Symbol", 32), ("Opis", 54), ("Dostęp", 15), ("Odczyt", 9), ("Zapis", 12), ("Liczba rej.", 11),
         ("Typ", 9), ("Jednostka", 11), ("Mnożnik", 10), ("Wartości i zakres", 52), ("Fabrycznie", 12), ("Tag w EPW OS", 34), ("Kiedy", 25), ("Status", 14), ("Uwagi", 60)]
    ws.append([k for k, _ in K])
    for i, r in enumerate(R, 2):
        v = [r["dev"], r["grupa"], r["kan"] if r["kan"] != "" else None, r["adr"], f'="0x"&DEC2HEX(D{i},4)', r["bit"], r["rodz"], r["sym"], r["opis"], r["dost"], r["fc_r"], r["fc_w"], r["n"] if r["bit"] is None else None, r["typ"], r["jedn"], r["mn"], r["war"], r["fab"], r["tag"], r["jak"], r["st"], r["uw"]]
        ws.append([None if x == "" else x for x in v])
    n = ws.max_row
    f, fb = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True, color="FFFFFF")
    sr, le = Alignment(horizontal="center", vertical="top"), Alignment(vertical="top", wrap_text=True)
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            c.font = f; c.alignment = sr if c.column in (3, 4, 5, 6, 11, 12, 13, 14, 15, 16) else le
    for i, (_, sz) in enumerate(K, 1):
        c = ws.cell(1, i); c.font = fb; c.fill = PatternFill("solid", fgColor="1F3864"); c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[c.column_letter].width = sz
    ws.row_dimensions[1].height = 30; ws.freeze_panes = "E2"
    t = Table(displayName="Rejestry", ref=f"A1:V{n}"); t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False); ws.add_table(t)
    for tekst, kol in ((KOD, "C6E0B4"), (DOK, "FFE699"), (NOWY, "BDD7EE")):
        ws.conditional_formatting.add(f"U2:U{n}", FormulaRule(formula=[f'$U2="{tekst}"'], fill=PatternFill("solid", bgColor=kol)))
    ws.conditional_formatting.add(f"A2:V{n}", FormulaRule(formula=['$F2<>""'], font=Font(color="7F7F7F")))
    ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = 8; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_title_rows = "1:1"
    # opis
    o = wb.create_sheet("Opis")
    devs = [ADA, KAR, SEC, EPM, SADA, SELA]
    L = [("Mapa rejestrów Modbus RTU rodziny EPW", None), ("", None), ("Programów modułów jeszcze nie ma: to jest kontrakt, według którego powstaną. Nic nie sprawdzono na sprzęcie.", None), ("", None),
         ("Status", "H"), (KOD, "EPW OS już zna ten rejestr (gałąź main, 30.12.2026). Sprawdzone najwyżej na symulatorze."), (DOK, "Zapisany w dokumentach projektu, w kodzie go nie ma."), (NOWY, "Dodany w tej tabeli. Do zatwierdzenia."), ("", None),
         ("Zasady", "H"), ("Adresy", "Od 0, jak w ramce. Programy liczące od 1 pokażą numer o 1 większy."), ("Kilka rejestrów", "Starsze słowo pierwsze. Adres w tabeli to pierwszy rejestr."), ("Mnożnik", "Wartość = rejestr x mnożnik, w podanej jednostce."),
         ("Obszary", "FC1/FC5 cewki, FC2 wejścia, FC3/FC6/FC16 rejestry podtrzymywane, FC4 rejestry wejściowe. Ten sam adres w różnych obszarach to różne rzeczy."), ("Kanał", "Numer wejścia, wyjścia, linii, strefy, reguły, diody albo punktu pomiaru."), ("Bity", "Szare wiersze to bity rejestru. Filtr „Rodzaj” = „rejestr” je ukrywa."),
         ("Nastawy", "Zapis, potem 0xA55A do rejestru 399, potem porównanie CRC. Niezatwierdzone nie obowiązują."), ("Odczyt naraz", "Najwyżej 125 rejestrów w jednym zapytaniu."), ("Magistrala", "RS-485, 115200 8E1, adresy modułów 1-127."), ("CORE", "Nie ma własnych rejestrów: jest masterem i nie wystawia Modbusa na zewnątrz."), ("Brak w tabeli", "Moduł GSM, manipulator i ekspander: nie mają jeszcze projektu ani protokołu. ADA Secure pokazuje tylko ich stan."), ("", None)]
    for r in L: o.append([r[0] or None, None if r[1] in (None, "H") else r[1]])
    h = o.max_row + 1
    o.append(["Liczba rejestrów (bez wierszy bitów)", KOD, DOK, NOWY, "Razem"])
    for x in devs:
        q = o.max_row + 1
        o.append([x] + [f'=COUNTIFS(Rejestry!$A$2:$A${n},$A{q},Rejestry!$U$2:$U${n},{c}${h},Rejestry!$G$2:$G${n},"<>bit rejestru")' for c in "BCD"] + [f"=SUM(B{q}:D{q})"])
    q = o.max_row + 1
    o.append(["Razem"] + [f"=SUM({c}{h+1}:{c}{q-1})" for c in "BCDE"])
    for row in o.iter_rows():
        for c in row: c.font = f; c.alignment = Alignment(vertical="top", wrap_text=c.column == 2 and c.row < h)
    o["A1"].font = Font(name="Arial", size=14, bold=True); o["A3"].font = Font(name="Arial", size=10, bold=True, color="C00000")
    for i, r in enumerate(L, 1):
        if r[1] == "H": o.cell(i, 1).font = Font(name="Arial", size=11, bold=True)
        elif r[1]: o.cell(i, 1).font = Font(name="Arial", size=10, bold=True)
    for c in o[h]: c.font = fb; c.fill = PatternFill("solid", fgColor="1F3864")
    for c in o[q]: c.font = Font(name="Arial", size=10, bold=True)
    for i, kol in ((6, "C6E0B4"), (7, "FFE699"), (8, "BDD7EE")): o.cell(i, 1).fill = PatternFill("solid", fgColor=kol)
    o.column_dimensions["A"].width = 38; o.column_dimensions["B"].width = 90
    for c in "CDE": o.column_dimensions[c].width = 14
    wb.save(plik)


if __name__ == "__main__":
    cel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("MAPA_REJESTROW_EPW.xlsx")
    zapisz(cel)
    print(cel, len(R), "wierszy;", dict(Counter((r["dev"], r["st"]) for r in R if r["bit"] is None)))
