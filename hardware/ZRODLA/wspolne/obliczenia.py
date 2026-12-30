"""Bilanse i obliczenia do przeglądu elektrycznego. Wynik: tabela markdown. Wartości WEJ z projektu/kart, ZAŁ = założenie do sprawdzenia pomiarem."""
from math import log, sqrt
import sys
f = lambda x, n=2: ("%.*f" % (n, x)).replace(".", ","); o = []
def tab(t, w, uw=""): o.append("\n## %s\n\n| Wielkość | Obliczenie | Wynik |\n|---|---|---|\n%s\n%s" % (t, "\n".join("| %s | %s | **%s** |" % r for r in w), uw))
RO = 0.0175
# CORE
P5 = 5.1 * 3; eta = .88; Rk = 2 * .2 * RO / .75; Rs = 4 * .010; pow_ = 2 * (.1595 * .0902 + .1595 * .0575 + .0902 * .0575); Rth = 1 / (7 * pow_ * .72)
tab("CORE: zasilanie Raspberry Pi i ciepło", [("Moc oddawana 5,1 V, 3 A ciągle", "5,1 x 3", f(P5, 1) + " W"), ("Straty przetwornicy (sprawność 0,88 ZAŁ)", "P/0,88 - P", f(P5 / eta - P5, 1) + " W"), ("Prąd z 24 V", "%s / 24" % f(P5 / eta, 1), f(P5 / eta / 24) + " A"),
  ("Opór przewodu J303: 2 x 0,2 m, 0,75 mm² + 4 styki po 10 mΩ (ZAŁ)", "2·l·ρ/S + 4·Rs", f((Rk + Rs) * 1000, 0) + " mΩ"), ("Napięcie przy Pi, 3 A", "5,1 - 3 x R", f(5.1 - 3 * (Rk + Rs)) + " V"), ("Napięcie przy Pi, 5 A chwilowo", "5,1 - 5 x R", f(5.1 - 5 * (Rk + Rs)) + " V"),
  ("Opór cieplny zamkniętej obudowy (7 W/m²K, 72 % pola, ZAŁ)", "1/(h·A)", f(Rth, 1) + " K/W"), ("Przyrost w środku przy 8 W / 12 W", "P x Rth", "%s / %s K" % (f(8 * Rth, 0), f(12 * Rth, 0)))],
  "\nWniosek: bez otworów wentylacyjnych przy 40 °C w szafie i 12 W wnętrze ma ok. %s °C. Otwory i wentylator są konieczne; wentylator 40 x 40 mm nie mieści się pionowo pod płytką frontową (36 mm wolnego)." % f(40 + 12 * Rth, 0))
# ADA
R = .25
tab("ADA: 16 wyjść", [("Moc w ISO808A, 8 x 0,5 A (0,125 Ω typ., na gorąco przyjęte 0,25 Ω ZAŁ)", "8·I²·R", f(8 * .25 * R) + " W"), ("Prąd grupy / COM", "8 x 0,5", "4 A (zabezpieczenie w szafie do 6 A)"), ("Oba COM razem", "16 x 0,5", "8 A"), ("Tranzystor odwrotnej polaryzacji COM (28 mΩ ZAŁ na gorąco)", "4² x 0,028", f(16 * .028) + " W"), ("Prąd ograniczenia układu", "karta ISO808A", "min. 0,7 A na kanał")],
  "\nWniosek: 0,5 A na kanał ma zapas do progu ograniczenia 0,7 A. Praca wszystkich 16 kanałów naraz w zamkniętej obudowie: do pomiaru temperatury.")
# KARIS
q = 4.096 / 32768; k = .2867; Rb = 214.8
tab("KARIS-8: tor pomiarowy", [("Krok w trybie 0-10 V", "4,096/32768/0,2867", f(q / k * 1000) + " mV"), ("Krok w trybie 4-20 mA", "2,048/32768/(0,2867·214,8)", f(q / 2 / k / Rb * 1e6) + " µA"), ("Spadek przy 20 mA", "0,020 x 214,8", f(.02 * Rb) + " V"), ("Moc bocznika przy 20 mA / przy 42 mA", "I²R", "%s / %s W" % (f(.0004 * Rb, 3), f(.042 ** 2 * Rb))), ("Moc tranzystora przy 24 V / 30 V na wejściu 4-20 mA", "(U - 0,042·214,8) x 0,042", "%s / %s W" % (f((24 - .042 * Rb) * .042), f((30 - .042 * Rb) * .042))),
  ("Błąd od rezystorów 0,1 % dzielnika i bocznika, najgorzej", "3 x 0,1 %", "0,3 %"), ("Błąd od obciążenia dzielnika przez przetwornik", "z projektu", "0,5-0,8 %, usuwa kalibracja")], "\nWniosek: bez kalibracji ok. 1 %. Zasilacz czujników i wejścia nie są izolowane między sobą.")
# SEC
tab("ADA Secure: linie i zasilanie", [("Linia 2EOL spokój (1,1 kΩ + styk NC)", "próg z tabeli kodów", "17-42 % zakresu"), ("Moc opornika kontrolnego syreny 2,2 kΩ przy 24 V", "U²/R", f(576 / 2200) + " W (dlatego 0,5 W)"), ("Prąd czujek razem", "4 x 0,5 A", "2 A; suma z 12 V do 2,5 A pilnowana programem"), ("Pobór z 24 V przy 12 V x 2,5 A (sprawność 0,88 ZAŁ)", "30/0,88/24", f(30 / .88 / 24) + " A")])
# EPM
K = lambda Tk, Tp=40: 226 * sqrt(log(1 + (Tk - Tp) / (234.5 + Tp)))
def I(S, Tk, t=.5): return K(Tk) * S / sqrt(t)
S1 = 4.2 * .035 * 2; S2 = 4.2 * .070 * 2
tab("EPM: wejścia napięciowe", [("Prąd dzielnika 6 x 820 kΩ + 10 kΩ przy 230 V", "230/4,93 MΩ", f(230 / 4.93, 0) + " µA"), ("Napięcie na jednym oporniku, 230 V / 400 V", "U/6", "%s / %s V" % (f(230 / 6, 0), f(400 / 6, 0))), ("Moc jednego opornika przy 400 V", "U²/R", f((400 / 6) ** 2 / 820e3 * 1000, 1) + " mW"), ("Udar 4 kV (kategoria III, 300 V): na jeden opornik", "4000/6", f(4000 / 6, 0) + " V"), ("Napięcie na wejściu wzmacniacza przy 400 V", "400·10k/4,93M", f(400 / 493, 2) + " V")],
  "\nWniosek: 667 V na opornik przy udarze 4 kV przekracza zwykłe dopuszczalne przeciążenie części 1206. Typ opornika o podwyższonej odporności udarowej dobrać z karty albo ograniczyć udar przed modułem. **OPEN.**")
tab("EPM: wejścia prądowe i boczniki", [("Moc bocznika 1 mΩ przy 5 A", "I²R", f(25 * .001 * 1000, 0) + " mW"), ("Obciążenie przekładnika: bocznik + 2 x 2 m przewodu 2,5 mm², 5 A", "25·(1 mΩ + 28 mΩ)", f(25 * (.001 + 4 * RO / 2.5), 2) + " VA"), ("Energia w boczniku, 100 A przez 0,5 s", "I²Rt", f(1e4 * .001 * .5, 0) + " J"),
  ("Prąd 0,5 s dla miedzi S, warstwy zewnętrzne 35 µm, do 160 °C", "K·S/√t, S = 2 x 4,2 x 0,035 mm²", f(I(S1, 160), 0) + " A"), ("To samo do 250 °C", "", f(I(S1, 250), 0) + " A"), ("To samo, miedź 70 µm, do 160 °C", "S = 2 x 4,2 x 0,070 mm²", f(I(S2, 160), 0) + " A")],
  "\nWniosek: **100 A przez 0,5 s wymaga miedzi 70 µm na warstwach zewnętrznych.** Przy zwykłych 35 µm przyjmować do ok. 50 A przez 0,5 s. To obliczenie bez oddawania ciepła, nie pomiar.\n\nPrzekładnik przy rozwarciu obwodu wtórnego daje napięcie groźne dla życia. Diody S5MB równolegle do boczników przejmują prąd przy przerwie bocznika, ale **nie chronią przy przerwie przed zaciskiem**. Listwa zwierająca w szafie jest obowiązkowa.")
tab("EPM: wyłączanie", [("Klucz TPS4H160B, 2,5 A (0,16 Ω na kanał, na gorąco przyjęte 0,29 Ω ZAŁ)", "I²R", f(6.25 * .29, 1) + " W w impulsie do ok. 0,6 s"), ("Trzy cewki naraz po 2,5 A", "3 x 2,5", "7,5 A z osobnego plusa TRIP+")], "\nImpuls jest krótki, więc liczy się energia, nie moc ciągła. Zachowanie przy zwarciu cewki: do próby. EPM nie zastępuje wyłączników nadprądowych, RCD ani certyfikowanego zabezpieczenia.")
open(sys.argv[1], "w", encoding="utf-8").write("# Przegląd elektryczny: obliczenia\n\nTo są **obliczenia, nie pomiary**. ZAŁ = wartość przyjęta, do sprawdzenia w karcie albo na prototypie. Skrypt: `10_SOURCE_SCRIPTS/fin_gen/obliczenia.py`.\n" + "\n".join(o) + "\n")
