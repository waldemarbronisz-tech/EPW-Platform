"""Generator schematu FRONT02 rev. C - płytka z diodami modułu ADA (32 kanały i 5 diod stanu), taśma FFC 20 żył do ADA01 (J401)."""
from common import DOWN, LEFT, RIGHT, UP, Board, Sheet, part, pin_net, pwr, sheet_symbol, vpart
from parts import FRONT

B = Board("FRONT02", "C", "Płytka z diodami modułu ADA", [("01_front", "Diody i rejestry", 2), ("02_rgb", "Diody RGB i zła polaryzacja", 3)])
GR = [("DI 1-8", "DI", 1, "LED_G"), ("DI 9-16", "DI", 9, "LED_G"), ("DO 1-8", "DO", 1, "LED_Y"), ("DO 9-16", "DO", 9, "LED_Y")]
# diody stanu od góry: (opis, dioda, opornik, typ, anoda, katoda)
STAN = [("24V", "D233", None, "LED_G", "F_24V", "GND"), ("RUN", "D234", "R201", "LED_G", "LED_RUN", "K_OK"), ("TX", "D235", "R202", "LED_Y", "LED_TX", "K_OK"),
        ("RX", "D236", "R203", "LED_G", "LED_RX", "K_OK"), ("ERR", "D237", "R204", "LED_R", "+3V3", "K_ERR")]


def sheet_front(page):
    s = B.sheet("Diody i rejestry", page)
    s.section(20, 20, 130, 136, "A", "TAŚMA Z ADA01 (J401)", [
        "Złącze od spodu, diody od góry. Styk n = styk 21 - n na ADA01.",
        "Rezystory szeregowe i bezpieczniki są na ADA01."])
    j = part(s, "FFC20", "J201", 88.9, 78.74, value="ADA01 J401", side="top")
    for n in range(1, 21):
        p, net = j.pin(21 - n), FRONT[n][1]
        dg = 27.94 if net in ("F_SCK", "F_OK", "REV_K", "REV_COM") else 10.16
        s.wire(*p, p[0] - dg, p[1])
        s.glabel(net, p[0] - dg, p[1], rot=180, shape="passive") if net in ("F_SCK", "F_OK", "REV_K", "REV_COM") else s.label(net, p[0] - 10.16, p[1], rot=180)
    pin_net(s, j.pin("MP"), "GND", DOWN, d=2.54)
    for x, net in ((27.94, "+3V3"), (43.18, "GND"), (58.42, "+5V")):
        g = net == "GND"
        s.flag(x, 111.76) if g else pwr(s, net, x, 111.76)
        s.wire(x, 111.76, x, 121.92)
        s.flag(x, 121.92, rot=180) if not g else pwr(s, net, x, 121.92)
        s.wire(x, 116.84, x + 3.81, 116.84)
        s.label(net, x + 3.81, 116.84)
    vpart(s, "C10u", "C205", 119.38, 68.58, "+3V3", "GND")

    s.section(136, 20, 406, 136, "B", "DIODY KANAŁÓW: 4 REJESTRY 74HC595 W ŁAŃCUCHU", [
        "Dane: F_SDI > U201 > U202 > U203 > U204 > U205 (arkusz 3). Wyjście QA = kanał 1 (9). Prąd diody (3,3 - 2,0) / 1k = 1,3 mA; 8 diod = 10 mA na układ (limit 70 mA).",
        "OE_N = 1, gdy watchdog modułu odcina wyjścia: diody kanałów gasną, więc nie pokazują nieaktualnego stanu."])
    for i, (nm, pre, first, key) in enumerate(GR):
        x = 165.1 + 66.04 * i
        u = part(s, "HC595", "U%d" % (201 + i), x, 81.28, side="bottom")
        for pn, net in (("14", "F_SDI" if i == 0 else "SQ%d" % i), ("11", "F_SCK"), ("12", "F_LATCH"), ("13", "OE_N")):
            pin_net(s, u.pin(pn), net, LEFT, d=2.54)
        pin_net(s, u.pin("10"), "+3V3", LEFT, d=2.54) if False else (s.wire(*u.pin("10"), u.pin("10")[0] - 2.54, u.pin("10")[1]), s.label("+3V3", u.pin("10")[0] - 2.54, u.pin("10")[1], rot=180))
        for k, pn in enumerate(("15", "1", "2", "3", "4", "5", "6", "7")):
            pin_net(s, u.pin(pn), "Q%s%02d" % (pre[1], first + k), RIGHT, d=2.54)
        if i < 3:
            pin_net(s, u.pin("9"), "SQ%d" % (i + 1), RIGHT, d=2.54)
        else:
            pin_net(s, u.pin("9"), "SQ4", RIGHT, {"SQ4": "output"}, d=2.54)
        pin_net(s, u.pin("16"), "+3V3", UP, d=2.54)
        pin_net(s, u.pin("8"), "GND", DOWN, d=2.54)
        vpart(s, "C100n", "C%d" % (201 + i), x + 25.4, 116.84, "+3V3", "GND")
        s.text(nm, x - 4.0, 50.0, bold=True)

    s.section(20, 142, 406, 218, "C", "DIODY I OPORNIKI", ["Drabinki RN201-RN208 4 x 1 kΩ. Zielone: wejścia, żółte: wyjścia."])
    for i, (nm, pre, first, key) in enumerate(GR):
        for k in range(8):
            ch, x = first + k, 27.94 + 93.98 * i + 10.16 * k
            q = 8 * i + k
            if k % 4 == 0:
                rn = part(s, "RP1k", "RN%d" % (201 + q // 4), x + 15.24, 170.18, side="right")
                # wyprowadzenia 1-4 od dołu, 5-8 od góry; opornik k: 1+k i 8-k
                for m in range(4):
                    pin_net(s, rn.pin(str(8 - m)), "Q%s%02d" % (pre[1], ch + m), UP, d=2.54)
                    pin_net(s, rn.pin(str(1 + m)), "A%s%02d" % (pre[1], ch + m), DOWN, d=2.54)
            d = part(s, key, "D%d" % (201 + q), x, 204.47, rot=90, side="right", hide_value=True)
            pin_net(s, d.pin("A"), "A%s%02d" % (pre[1], ch), UP, d=2.54)
            pin_net(s, d.pin("K"), "GND", DOWN, d=2.54)

    s.section(20, 224, 286, 282, "D", "DIODY STANU I LOGIKA ZANIKU PROGRAMU", [
        "F_OK = 1: watchdog przepuszcza wyjścia. Gdy program stanie: OE_N = 1, RUN, TX, RX gasną, ERR zapala się sprzętowo.",
        "ERR świeci też na polecenie programu (LED_ERR)."])
    for i, (nm, dref, rref, key, a_, k_) in enumerate(STAN):
        x = 27.94 + 17.78 * i
        d = part(s, key, dref, x, 269.24, rot=90, side="right", hide_value=True)
        if rref:
            r = part(s, "R1k" if nm == "ERR" else "R680", rref, x, 256.54, side="right")
            s.wire(*r.pin(2), *d.pin("A"))
            pin_net(s, r.pin(1), a_, UP, d=2.54)
        else:
            pin_net(s, d.pin("A"), a_, UP, d=5.08)
        pin_net(s, d.pin("K"), k_, DOWN, d=2.54)
        s.text(nm, x - 6.5, 263.5, bold=True)
    for i, (ref, g, dr) in enumerate((("Q201", "F_OK", "OE_N"), ("Q202", "F_OK", "K_OK"), ("Q203", "OE_N", "K_ERR"), ("Q204", "LED_ERR", "K_ERR"))):
        q = part(s, "QBSS", ref, 124.46 + 27.94 * i, 259.08, side="right")
        pin_net(s, q.pin("G"), g, LEFT, d=2.54)
        pin_net(s, q.pin("D"), dr, UP, d=2.54)
        pin_net(s, q.pin("S"), "GND", DOWN, d=2.54)
    for i, (ref, key, a_, b_) in enumerate((("R205", "R10k", "+3V3", "OE_N"), ("R206", "R1Ms", "F_OK", "GND"), ("R207", "R100k", "LED_ERR", "GND"))):
        vpart(s, key, ref, 231.14 + 17.78 * i, 259.08, a_, b_)
    return s, (292, 222, 114, 32, 2)


G3 = {"F_SCK": "input", "SQ4": "input", "F_OK": "input", "REV_K": "passive", "REV_COM": "input"}


def sheet_rgb(page):
    s = B.sheet("Diody RGB i zła polaryzacja", page)
    s.section(20, 20, 250, 170, "A", "CZTERY DIODY RGB DOWOLNEGO UŻYTKU: STEROWNIK PRĄDOWY U205", [
        "U205 dostaje dane z końca łańcucha 74HC595, wspólnym zegarem: bez nowych linii i adresów. Rozkaz 25h odróżnia jego ramkę, inne bity ignoruje.",
        "Prąd: 41 x 1,21 V / 8k2 = 6 mA na strukturę przy pełnej jasności; program zmniejsza go 7-bitowo na kolor i 16-bitowo PWM.",
        "Po włączeniu wszystkie wyjścia są wyłączone (BLANK = 1), dopóki program nie wyśle ramki."])
    u = part(s, "TLC59711", "U205", 88.9, 99.06, side="bottom")
    pin_net(s, u.pin("9"), "SQ4", LEFT, G3, 7.62)
    pin_net(s, u.pin("10"), "F_SCK", LEFT, G3, 7.62)
    for q in ("11", "12"):
        s.nc(*u.pin(q))
    for q in ("19", "20"):
        pin_net(s, u.pin(q), "+3V3", UP, d=2.54)
    for q in ("2", "21"):
        pin_net(s, u.pin(q), "GND", DOWN, d=2.54)
    p = u.pin("1")
    s.wire(*p, 45.72, p[1])
    r = part(s, "R8k2", "R208", 45.72, p[1] + 6.35, side="left")
    s.wire(45.72, p[1], *r.pin(1))
    pin_net(s, r.pin(2), "GND", DOWN, d=2.54)
    vpart(s, "C1u", "C206", 43.18, 63.5, "+3V3", "GND")
    for i in range(4):
        x, y = 187.96, 50.8 + 30.48 * i
        d = part(s, "RGB", "D%d" % (238 + i), x, y, value="RGB%d" % (i + 1), side="top")
        for q in ("4", "5", "6"):
            a = d.pin(q)
            s.wire(*a, 170.18, a[1])
        s.wire(170.18, d.pin("5")[1], 170.18, d.pin("6")[1])
        s.wire(170.18, d.pin("5")[1], 165.1, d.pin("5")[1])
        s.label("HB_5V", 165.1, d.pin("5")[1], rot=180)
        for q, c in (("2", "R"), ("1", "G"), ("3", "B")):
            pin_net(s, d.pin(q), "RGB%d_%s" % (i + 1, c), RIGHT, d=5.08)
    for i, b_ in ((0, 3), (1, 6), (2, 13), (3, 16)):
        for k, c in enumerate("RGB"):
            pin_net(s, u.pin(str(b_ + k)), "RGB%d_%s" % (i + 1, c), RIGHT, d=5.08)

    s.section(256, 20, 406, 170, "B", "SPRZĘTOWE GASZENIE DIOD RGB", [
        "F_OK = 1 (watchdog modułu widzi pracujący program):",
        "Q206 otwiera Q205 i diody mają zasilanie 5 V.",
        "Program stoi albo restart: F_OK = 0, Q205 zatkany,",
        "diody gasną najpóźniej po ok. 0,13 s. Nie mogą więc",
        "udawać, że moduł pracuje. Odcięcie nie zależy od U205."])
    q5 = part(s, "AO3401", "Q205", 335.28, 88.9, side="right", mirror="x")
    pin_net(s, q5.pin("S"), "+5V", UP, d=7.62)
    pin_net(s, q5.pin("D"), "HB_5V", DOWN, d=5.08)
    pin_net(s, q5.pin("G"), "HB_G", LEFT, d=5.08)
    q6 = part(s, "QBSS", "Q206", 299.72, 124.46, side="right")
    pin_net(s, q6.pin("D"), "HB_G", UP, d=5.08)
    pin_net(s, q6.pin("S"), "GND", DOWN, d=2.54)
    pin_net(s, q6.pin("G"), "F_OK", LEFT, G3, 5.08)
    vpart(s, "R100k", "R209", 279.4, 88.9, "+5V", "HB_G")
    vpart(s, "C10u", "C207", 363.22, 116.84, "HB_5V", "GND")
    vpart(s, "C10u", "C208", 383.54, 116.84, "+5V", "GND")

    s.section(20, 176, 250, 240, "C", "ZŁA POLARYZACJA", [
        "ZASILANIE (D242): świeci prądem z odwrotnie podłączonych 24 V, rezystor i dioda blokująca są na ADA01. COM (D243): zapala transoptor grupy A albo B.",
        "R210 bocznikuje prąd upływu, żeby dioda nie widziała napięcia wstecznego. Obie działają bez udziału programu."])
    d = part(s, "LED_R", "D242", 60.96, 213.36, rot=90, side="right", value="REV 24V")
    pin_net(s, d.pin("A"), "GND", UP, d=5.08) if False else (s.wire(*d.pin("A"), d.pin("A")[0], d.pin("A")[1] - 5.08), s.label("GND", d.pin("A")[0], d.pin("A")[1] - 5.08, rot=UP))
    pin_net(s, d.pin("K"), "REV_K", DOWN, G3, 5.08)
    r = part(s, "R100k", "R210", 96.52, 213.36, side="right")
    s.wire(*r.pin(1), 96.52, r.pin(1)[1] - 2.54)
    s.label("GND", 96.52, r.pin(1)[1] - 2.54, rot=UP)
    pin_net(s, r.pin(2), "REV_K", DOWN, G3, 2.54)
    r = part(s, "R680", "R211", 139.7, 205.74, side="right")
    pin_net(s, r.pin(1), "+3V3", UP, d=2.54)
    d = part(s, "LED_R", "D243", 139.7, 219.71, rot=90, side="right", value="REV COM")
    s.wire(*r.pin(2), *d.pin("A"))
    pin_net(s, d.pin("K"), "REV_COM", DOWN, G3, 2.54)

    s.section(256, 176, 406, 240, "D", "PUNKTY SERWISOWE (DOSTĘPNE PO ZDJĘCIU POKRYWY)", [])
    for i, (ref, net) in enumerate((("TP201", "+5V"), ("TP202", "+3V3"), ("TP203", "GND"))):
        tp = part(s, "TP", ref, 284.48 + 35.56 * i, 213.36, value=net, side="right", rot=0 if net == "GND" else 180)
        pin_net(s, tp.pin(1), net, DOWN if net == "GND" else UP, d=2.54)
    return s, (20, 246, 250, 36, 2)


def root_sheet(uuids_out):
    s = Sheet("FRONT02 - diody modułu ADA", B.proj, rev=B.rev, date="2026-12-27", comments=B.comments(1, "Spis i zasady"), refbase=1)
    s.text("FRONT02 - PŁYTKA Z DIODAMI MODUŁU ADA", 20.0, 30.0, size=5.0, bold=True)
    s.text("Platforma EPW - 32 diody kanałów i 5 diod stanu pod przezroczystą pokrywą, rewizja %s" % B.rev, 20.0, 37.0, size=2.0)
    s.section(20, 42, 200, 108, "A", "ZASADY", [
        "Diody wejść pokazują to, co widzi sterownik po filtrze.",
        "Diody wyjść pokazują zmierzone napięcie na zacisku, nie rozkaz.",
        "Gdy program stanie: diody kanałów, RUN, TX i RX gasną, ERR świeci.",
        "24V i ZŁA POLARYZACJA świecą bez udziału programu. RGB to ozdoba: nie niesie informacji bezpieczeństwa.",
        "Mocowanie: 4 górne słupki obudowy przez tulejki 3,5 mm (szyjka ma w środku ok. 42 mm)."])
    s.section(20, 114, 200, 162, "C", "ARKUSZE", [])
    for i, (fn, name, page) in enumerate(B.sheets):
        uuids_out.append(sheet_symbol(s, name, fn + ".kicad_sch", 30.48, 124.46 + 19.05 * i, 160.02, 8.89, str(page)))
    s.section(206, 42, 406, 108, "B", "POLA OD LEWEJ", [
        "1. nazwa urządzenia", "2. DI 1-8 (górny rząd), DI 9-16 (dolny)", "3. stan: 24V, RUN, TX, RX, ERR", "4. DO 1-8 (górny rząd), DO 9-16 (dolny)", "5. cztery diody RGB w kwadracie", "Zła polaryzacja: pod nazwą urządzenia"])
    s.section(206, 114, 406, 150, "D", "DO SPRAWDZENIA PRZED ZAMÓWIENIEM PCB", [
        "1. Słupki, występy, żebra i szerokość szyjki D9MG: pomiar i wydruk 1:1.",
        "2. Taśma FFC typu A (styki po tej samej stronie na obu końcach)."])
    return s


def build():
    return B.build(root_sheet, [sheet_front, sheet_rgb])


if __name__ == "__main__":
    build()
