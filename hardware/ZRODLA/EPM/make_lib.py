"""Buduje lokalną bibliotekę symboli EPW.kicad_sym oraz footprinty EPW.pretty."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ksch import _extract

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "lib")
os.makedirs(LIB, exist_ok=True)


def pin(num, name, x, y, a, typ="passive", length=5.08, hide_name=False):
    return ('      (pin %s line (at %.2f %.2f %d) (length %.2f)%s\n'
            '        (name "%s" (effects (font (size 1.27 1.27))))\n'
            '        (number "%s" (effects (font (size 1.27 1.27))))\n      )\n'
            % (typ, x, y, a, length, "", name, num))


def props(ref, value, fp="", desc="", ry=15.24, vy=-15.24):
    return ('    (property "Reference" "%s" (at 0 %.2f 0)\n      (effects (font (size 1.27 1.27)))\n    )\n'
            '    (property "Value" "%s" (at 0 %.2f 0)\n      (effects (font (size 1.27 1.27)))\n    )\n'
            '    (property "Footprint" "%s" (at 0 0 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )\n'
            '    (property "Datasheet" "~" (at 0 0 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )\n'
            '    (property "ki_description" "%s" (at 0 0 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )\n'
            % (ref, ry, value, vy, fp, desc))


def poly(pts, w=0.0, fill="none"):
    return ('      (polyline (pts %s)\n        (stroke (width %.3f) (type default)) (fill (type %s))\n      )\n'
            % (" ".join("(xy %.2f %.2f)" % p for p in pts), w, fill))


def rect(x1, y1, x2, y2, w=0.254, fill="none"):
    return ('      (rectangle (start %.2f %.2f) (end %.2f %.2f)\n'
            '        (stroke (width %.3f) (type default)) (fill (type %s))\n      )\n'
            % (x1, y1, x2, y2, w, fill))


def txt(s, x, y, size=1.0):
    return '      (text "%s" (at %.2f %.2f 0)\n        (effects (font (size %.2f %.2f)))\n      )\n' % (s, x, y, size, size)


def dashed(x1, y1, x2, y2):
    return ('      (polyline (pts (xy %.2f %.2f) (xy %.2f %.2f))\n'
            '        (stroke (width 0.152) (type dash)) (fill (type none))\n      )\n' % (x1, y1, x2, y2))


# ----------------------------------------------------------------------
# Moduł WeAct Studio STM32G431CoreBoard V1.0 (STM32G431CBU6), wtykany
# w dwie listwy żeńskie 2x12. Mapa listew P1/P2 wg oficjalnego schematu
# producenta (github.com/WeActStudio/WeActStudio.STM32G431CoreBoard,
# WeAct-STM32G431CxUxCoreBoard_V10_SchDoc.pdf). Pady: P1.n -> n, P2.n -> 24+n.
# VCC: wejście 3,3-20 V (LDO na module), 3V3: wyjście LDO modułu.
# ----------------------------------------------------------------------
WEACT_P1 = ["VCC", "VCC", "GND", "GND", "PB12", "PB13", "PB14", "PB15", "PC6", "PA8", "PA9", "PA10",
            "PA11", "PA12", "PA15", "PC10", "PC11", "PB3", "PB4", "PB5", "PB6", "PB7", "PB8", "PB9"]
WEACT_P2 = ["3V3", "3V3", "GND", "GND", "PB10", "PB11", "PB2", "VREF+", "PB0", "PB1", "PA7", "PC4",
            "PA5", "PA6", "PA3", "PA4", "PA1", "PA2", "NRST", "PA0", "PC14", "PC15", "VB", "PC13"]
WEACT_NOTE = {"PB8": "PB8/BOOT0", "PC6": "PC6/LED", "PC13": "PC13/KEY", "PA11": "PA11/USB-",
              "PA12": "PA12/USB+", "PC14": "PC14/X32", "PC15": "PC15/X32"}


def weact_pads():
    """nazwa -> lista numerów padów"""
    d = {}
    for i, n in enumerate(WEACT_P1):
        d.setdefault(n, []).append(str(i + 1))
    for i, n in enumerate(WEACT_P2):
        d.setdefault(n, []).append(str(24 + i + 1))
    return d


def weact():
    n = "WeAct_STM32G431_CoreBoard"
    pads = weact_pads()
    g = rect(-15.24, 30.48, 15.24, -30.48, 0.254, "background")
    p = ""
    left = ["PA0", "PA1", "PA2", "PA3", "PA4", "PA5", "PA6", "PA7", "PA8", "PA9", "PA10",
            "PA11", "PA12", "PA15", None, "NRST", "VB", "VREF+"]
    right = ["PB0", "PB1", "PB2", "PB3", "PB4", "PB5", "PB6", "PB7", "PB8", "PB9", "PB10", "PB11",
             "PB12", "PB13", "PB14", "PB15", "PC4", "PC6", "PC10", "PC11", "PC13", "PC14", "PC15"]
    typ = lambda nm: {"NRST": "input", "VB": "passive", "VREF+": "passive"}.get(nm, "bidirectional")
    for i, nm in enumerate(left):
        if nm:
            p += pin(pads[nm][0], WEACT_NOTE.get(nm, nm), -20.32, 27.94 - 2.54 * i, 0, typ(nm))
    for i, nm in enumerate(right):
        p += pin(pads[nm][0], WEACT_NOTE.get(nm, nm), 20.32, 27.94 - 2.54 * i, 180, typ(nm))
    top = [("VCC", pads["VCC"][0], -7.62), ("VCC", pads["VCC"][1], -5.08),
           ("3V3", pads["3V3"][0], 5.08), ("3V3", pads["3V3"][1], 7.62)]
    for nm, num, x in top:
        # drugi pin 3V3 bierny - jedno źródło na sieć (reguła ERC)
        p += pin(num, nm, x, 35.56, 270, "power_in" if nm == "VCC" else
                 ("power_out" if num == pads["3V3"][0] else "passive"))
    for k, num in enumerate(pads["GND"]):
        p += pin(num, "GND", -3.81 + 2.54 * k, -35.56, 90, "power_in")
    g += txt("WeAct STM32G431", 0, 22.0, 1.27)
    g += txt("CoreBoard V1.0", 0, 19.5, 1.27)
    return ('  (symbol "%s" (pin_names (offset 0.508)) (in_bom yes) (on_board yes)\n%s'
            '    (symbol "%s_0_1"\n%s    )\n    (symbol "%s_1_1"\n%s    )\n  )\n'
            % (n, props("U", n, "EPW:WeAct_STM32G431_CoreBoard_2x12",
                        "Modul WeAct STM32G431CBU6 w 2 listwach 2x12; VCC 3,3-20 V, 3V3 wyjscie LDO", 33.02, -33.02),
               n, g, n, p))


# ----------------------------------------------------------------------
# ISO808A (PowerSO-36) - wyprowadzenia wg tabeli 1 karty ST.
# Pole pod układem (pad 37) = VCC. Drugie wyprowadzenie każdego wyjścia
# leży w tym samym punkcie i jest ukryte.
# ----------------------------------------------------------------------
def iso808a():
    n = "ISO808A"
    g = rect(-15.24, 27.94, 15.24, -27.94, 0.254, "background")
    g += dashed(0.0, 26.67, 0.0, -26.67)
    g += txt("ISO808A", -7.62, 0.0, 1.27)
    p = ""

    def add(num, name, x, y, a, typ, hide=False):
        t = pin(num, name, x, y, a, typ)
        return t.replace("(length 5.08)", "(length 5.08) hide") if hide else t
    p += add("2", "VDD", -10.16, 33.02, 270, "power_in")
    p += add("15", "GNDDD", -10.16, -33.02, 90, "power_in")
    for num, name, y, typ in (("3", "OUT_EN", 17.78, "input"), ("4", "~{SS}", 12.70, "input"), ("5", "CLK", 7.62, "input"),
                              ("6", "SDI", 2.54, "input"), ("13", "SDO", -5.08, "output"),
                              ("7", "~{PGOOD}", -12.70, "open_collector"), ("14", "~{FAULT}", -17.78, "open_collector")):
        p += add(num, name, -20.32, y, 0, typ)
    p += add("37", "VCC", 10.16, 33.02, 270, "power_in")
    p += add("19", "GNDCC", 10.16, -33.02, 90, "power_in")
    for k in range(8):
        y = 17.78 - 5.08 * k
        p += add(str(36 - 2 * k), "OUT%d" % (k + 1), 20.32, y, 180, "output")
        p += add(str(35 - 2 * k), "OUT%d_2" % (k + 1), 20.32, y, 180, "passive", True)
    for i, num in enumerate((1, 8, 9, 10, 11, 12, 16, 17, 18, 20)):
        p += add(str(num), "NC", -5.08, 22.86 - 2.54 * i, 0, "no_connect", True).replace("(length 5.08)", "(length 0.00)")
    return ('  (symbol "%s" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)\n%s'
            '    (symbol "%s_0_1"\n%s    )\n    (symbol "%s_1_1"\n%s    )\n  )\n'
            % (n, props("U", n, "EPW:ISO808A_PowerSO-36",
                        "8-kanalowy klucz od plusa z izolacja i SPI", 30.48, -30.48), n, g, n, p))


def dcdc_sip7():
    """Izolowana przetwornica 5 V / 5 V 1 W, SIP-7 (Mornsun F_S-1WR3): 1 = Vin, 2 = GND, 5 = 0V, 7 = +Vo."""
    n = "DCDC_ISO_SIP7"
    g = rect(-10.16, 7.62, 10.16, -7.62, 0.254, "background") + dashed(0.0, 6.35, 0.0, -6.35)
    p = (pin("1", "+Vin", -15.24, 5.08, 0, "power_in") + pin("2", "GND", -15.24, -5.08, 0, "power_in")
         + pin("7", "+Vo", 15.24, 5.08, 180, "power_out") + pin("5", "0V", 15.24, -5.08, 180, "passive"))
    return ('  (symbol "%s" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)\n%s'
            '    (symbol "%s_0_1"\n%s    )\n    (symbol "%s_1_1"\n%s    )\n  )\n'
            % (n, props("PS", n, "EPW:Mornsun_F_S-1WR3_SIP7",
                        "Izolowana przetwornica 5V/5V 1W SIP-7", 10.16, -10.16), n, g, n, p))


def uklad(n, ref, fp, opis, lewo, prawo, gora=(), dol=(), w=12.7):
    """Prosty symbol prostokątny: listy (numer, nazwa, typ); None = przerwa."""
    h = 2.54 * (max(len(lewo), len(prawo)) + 1) / 2
    h = 2.54 * round(h / 2.54 + 0.49)
    p = ""
    for lst, x, a in ((lewo, -w - 5.08, 0), (prawo, w + 5.08, 180)):
        for i, q in enumerate(lst):
            if q:
                p += pin(q[0], q[1], x, h - 2.54 * (i + 1), a, q[2])
    for lst, y, a in ((gora, h + 5.08, 270), (dol, -h - 5.08, 90)):
        for i, q in enumerate(lst):
            p += pin(q[0], q[1], 5.08 * i - 5.08 * (len(lst) - 1) / 2 if len(lst) % 2 else 5.08 * i - 5.08 * (len(lst) // 2), y, a, q[2])
    return ('  (symbol "%s" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)\n%s    (symbol "%s_0_1"\n%s    )\n    (symbol "%s_1_1"\n%s    )\n  )\n'
            % (n, props(ref, n, fp, opis, h + 2.54, -h - 2.54), n, rect(-w, h, w, -h, 0.254, "background"), n, p))


def tlc59711():
    """Karta TI SBVS181A, obudowa PWP (HTSSOP-20)."""
    o = [("OUT%s%d" % (c, i), "%d" % (b + k)) for i, b in ((0, 3), (1, 6), (2, 13), (3, 16)) for k, c in enumerate("RGB")]
    return uklad("TLC59711", "U", "", "12 wyjsc pradowych PWM", [("9", "SDTI", "input"), ("10", "SCKI", "input"), None, ("1", "IREF", "passive"), None, None, ("11", "SCKO", "output"), ("12", "SDTO", "output")],
                 [(nr, nm, "open_collector") for nm, nr in o], [("19", "VCC", "power_in"), ("20", "VREG", "power_in")], [("2", "GND", "power_in"), ("21", "PAD", "power_in")])


def lp5012():
    """Karta TI SLVSEH2B, obudowa PW (TSSOP-24)."""
    return uklad("LP5012", "U", "", "12 wyjsc pradowych PWM I2C", [("5", "SDA", "bidirectional"), ("7", "SCL", "input"), ("8", "EN", "input"), None, ("1", "ADDR0", "input"), ("3", "ADDR1", "input"), None, ("9", "IREF", "passive"), ("10", "VCAP", "passive"), None, ("11", "NC", "no_connect")],
                 [(str(12 + i if i < 6 else 13 + i), "OUT%d" % i, "open_collector") for i in range(12)], [("4", "VCC", "power_in")], [("2", "AGND", "power_in"), ("6", "PGND", "power_in"), ("18", "DGND", "power_in")])


def rgb3():
    """Everlight 61-238/RSGCBKC-B02 (DSE-0008393): zielona 4+ 1-, czerwona 5+ 2-, niebieska 6+ 3-."""
    return uklad("LED_RGB_3CH", "D", "", "Dioda RGB, trzy osobne struktury", [("5", "RA", "passive"), ("4", "GA", "passive"), ("6", "BA", "passive")], [("2", "RK", "passive"), ("1", "GK", "passive"), ("3", "BK", "passive")], w=5.08)


def pmos33():
    """P-MOSFET w PowerDI3333-8: 1-3 zrodlo, 4 bramka, 5 dren (pole)."""
    return uklad("PMOS_PDI3333", "Q", "", "P-MOSFET", [("5", "D", "passive")], [("1", "S", "passive"), ("2", "S", "passive"), ("3", "S", "passive")], dol=[("4", "G", "input")], w=5.08)


def tps4h160():
    """Karta TI SLVSCV8E, wersja B, obudowa PWP (HTSSOP-28)."""
    return uklad("TPS4H160B", "U", "", "Klucz 4 x od plusa z pomiarem pradu", [("3", "IN1", "input"), ("4", "IN2", "input"), ("5", "IN3", "input"), ("6", "IN4", "input"), None, ("7", "SEH", "input"), ("8", "SEL", "input"), ("14", "DIAG_EN", "input"), ("13", "THER", "input"), None, ("9", "~{FAULT}", "open_collector"), ("10", "CS", "passive"), ("11", "CL", "passive")],
                 [("28", "OUT1", "passive"), ("27", "OUT1", "passive"), None, ("26", "OUT2", "passive"), ("25", "OUT2", "passive"), None, ("18", "OUT3", "passive"), ("17", "OUT3", "passive"), None, ("16", "OUT4", "passive"), ("15", "OUT4", "passive"), None, ("2", "NC", "no_connect"), ("19", "NC", "no_connect"), ("24", "NC", "no_connect")],
                 [("20", "VS", "power_in"), ("21", "VS", "power_in"), ("22", "VS", "power_in"), ("23", "VS", "power_in")], [("1", "GND", "power_in"), ("12", "GND", "power_in"), ("29", "PAD", "power_in")])


def lvc08():
    """74LVC08A, TSSOP-14: cztery bramki AND w jednym symbolu."""
    return uklad("74LVC08_1", "U", "", "4 bramki AND", [("1", "1A", "input"), ("2", "1B", "input"), None, ("4", "2A", "input"), ("5", "2B", "input"), None, ("9", "3A", "input"), ("10", "3B", "input"), None, ("12", "4A", "input"), ("13", "4B", "input")],
                 [("3", "1Y", "output"), None, None, ("6", "2Y", "output"), None, None, ("8", "3Y", "output"), None, None, ("11", "4Y", "output")], [("14", "VCC", "power_in")], [("7", "GND", "power_in")])


def fp_rgb():
    """Pola z karty Everlight: 1,3 x 0,9 mm, 3,4 mm między rzędami, raster 1,6 mm. Widok z góry (karta pokazuje spód, stąd odbicie)."""
    s = ['(footprint "LED_RGB_61-238" (version 20221018) (generator epw_gen)', '  (layer "F.Cu")', '  (descr "Everlight 61-238 5,0x5,0 mm; widok z gory; sciety rog obudowy porownac z karta")', '  (attr smd)',
         '  (fp_text reference "D**" (at 0 -3.4) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))', '  (fp_text value "RGB" (at 0 3.4) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_rect (start -2.5 -2.5) (end 2.5 2.5) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))', '  (fp_poly (pts (xy 3.6 2.0) (xy 3.6 3.1) (xy 2.5 3.1)) (stroke (width 0.05) (type solid)) (fill solid) (layer "F.SilkS"))', '  (fp_line (start 1.5 2.5) (end 2.5 1.5) (stroke (width 0.15) (type solid)) (layer "F.Fab"))']
    for a, b, c, d in ((-3.25, -2.75, 3.25, -2.75), (3.25, -2.75, 3.25, 2.75), (3.25, 2.75, -3.25, 2.75), (-3.25, 2.75, -3.25, -2.75)):
        s.append('  (fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))' % (a, b, c, d))
    for y in (-2.6, 2.6):
        s.append('  (fp_line (start -2.5 %.2f) (end 2.5 %.2f) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % (y, y))
    for n, x, y in (("1", 2.35, -1.6), ("2", 2.35, 0), ("3", 2.35, 1.6), ("4", -2.35, -1.6), ("5", -2.35, 0), ("6", -2.35, 1.6)):
        s.append('  (pad "%s" smd rect (at %.2f %.2f) (size 1.3 0.9) (layers "F.Cu" "F.Paste" "F.Mask"))' % (n, x, y))
    return "\n".join(s + [")"]) + "\n"


# ---------------------------------------------------------------- EPM
def _u(n, ref, opis, lewo, prawo, gora=(), dol=(), w=12.7):
    return uklad(n, ref, "", opis, lewo, prawo, gora, dol, w)


def epm_symbole():
    P, I, O, W, B = "passive", "input", "output", "power_in", "bidirectional"
    o = ""
    # ADI AD7606C-18, LQFP-64, tryb szeregowy programowy
    o += _u("AD7606C18", "U", "ADC 8 x 18 bit rownoczesnie, wejscia bipolarne",
            [(str(49 + k), "V%d%s" % (k // 2 + 1, "+-"[k % 2]), P) for k in range(16)] + [None, ("34", "REF_SEL", I), ("42", "REFIO", P), ("44", "REFCAPA", P), ("45", "REFCAPB", P), ("36", "REGCAP", P), ("39", "REGCAP", P)],
            [("13", "~{CS}", I), ("12", "SCLK", I), ("29", "SDI", I), ("24", "DOUTA", O), ("25", "DOUTB", O), ("27", "DOUTC", O), ("28", "DOUTD", O), ("9", "CONVST", I), ("14", "BUSY", O), ("11", "RESET", I), ("15", "FRSTDATA", O),
             ("6", "PAR/SER", I), ("7", "~{STBY}", I), ("8", "RANGE", I), ("3", "OS0", I), ("4", "OS1", I), ("5", "OS2", I), ("10", "~{WR}", I)] + [(str(k), n, B) for k, n in ((19, "DOUTE"), (20, "DOUTF"), (21, "DOUTG"), (22, "DOUTH"))] + [(str(k), "DB", P) for k in (16, 17, 18, 30, 31, 32, 33)],
            [(str(k), "AVCC", W) for k in (1, 37, 38, 48)] + [("23", "VDRIVE", W)],
            [(str(k), "AGND", W) for k in (2, 26, 35, 40, 41, 47)] + [("43", "REFGND", W), ("46", "REFGND", W)], w=22.86)
    o += _u("OPA4197_1", "U", "4 wzmacniacze operacyjne", [("3", "1+", I), ("2", "1-", I), None, ("5", "2+", I), ("6", "2-", I), None, ("10", "3+", I), ("9", "3-", I), None, ("12", "4+", I), ("13", "4-", I)],
            [("1", "1 WY", O), None, None, ("7", "2 WY", O), None, None, ("8", "3 WY", O), None, None, ("14", "4 WY", O)], [("4", "V+", W)], [("11", "V-", W)], 10.16)
    o += _u("LM339_1", "U", "4 komparatory, otwarty kolektor", [("5", "1+", I), ("4", "1-", I), None, ("7", "2+", I), ("6", "2-", I), None, ("9", "3+", I), ("8", "3-", I), None, ("11", "4+", I), ("10", "4-", I)],
            [("2", "1 WY", "open_collector"), None, None, ("1", "2 WY", "open_collector"), None, None, ("14", "3 WY", "open_collector"), None, None, ("13", "4 WY", "open_collector")], [("3", "V+", W)], [("12", "V-", W)], 10.16)
    o += _u("HC00_1", "U", "4 bramki NAND", [("1", "1A", I), ("2", "1B", I), None, ("4", "2A", I), ("5", "2B", I), None, ("9", "3A", I), ("10", "3B", I), None, ("12", "4A", I), ("13", "4B", I)],
            [("3", "1Y", O), None, None, ("6", "2Y", O), None, None, ("8", "3Y", O), None, None, ("11", "4Y", O)], [("14", "VCC", W)], [("7", "GND", W)], 10.16)
    o += _u("HC03_1", "U", "4 bramki NAND, otwarty dren", [("1", "1A", I), ("2", "1B", I), None, ("4", "2A", I), ("5", "2B", I), None, ("9", "3A", I), ("10", "3B", I), None, ("12", "4A", I), ("13", "4B", I)],
            [("3", "1Y", "open_collector"), None, None, ("6", "2Y", "open_collector"), None, None, ("8", "3Y", "open_collector"), None, None, ("11", "4Y", "open_collector")], [("14", "VCC", W)], [("7", "GND", W)], 10.16)
    o += _u("HC20_1", "U", "2 bramki NAND 4-wejsciowe", [("1", "1A", I), ("2", "1B", I), ("4", "1C", I), ("5", "1D", I), None, ("9", "2A", I), ("10", "2B", I), ("12", "2C", I), ("13", "2D", I)],
            [("6", "1Y", O), None, None, None, None, ("8", "2Y", O), None, ("3", "NC", "no_connect"), ("11", "NC", "no_connect")], [("14", "VCC", W)], [("7", "GND", W)], 10.16)
    o += _u("HC14_1", "U", "6 inwerterow Schmitta", [("1", "1A", I), ("3", "2A", I), ("5", "3A", I), ("9", "4A", I), ("11", "5A", I), ("13", "6A", I)],
            [("2", "1Y", O), ("4", "2Y", O), ("6", "3Y", O), ("8", "4Y", O), ("10", "5Y", O), ("12", "6Y", O)], [("14", "VCC", W)], [("7", "GND", W)], 10.16)
    o += _u("HCT4053_1", "U", "3 przelaczniki analogowe", [("12", "X0", P), ("13", "X1", P), None, ("2", "Y0", P), ("1", "Y1", P), None, ("5", "Z0", P), ("3", "Z1", P), None, ("6", "~{E}", I)],
            [("14", "X", P), ("11", "S1", I), None, ("15", "Y", P), ("10", "S2", I), None, ("4", "Z", P), ("9", "S3", I)], [("16", "VCC", W)], [("7", "VEE", W), ("8", "GND", W)], 10.16)
    o += _u("TRAFO_PP", "T", "Transformator przeciwsobny 1:1,3 5 kV", [("1", "P1", P), None, ("2", "PS", P), None, ("3", "P2", P)], [("6", "W1", P), None, ("5", "WS", P), None, ("4", "W2", P)], w=7.62)
    o += _u("BAV99_1", "D", "Dwie diody szeregowo", [("3", "S", P)], [("2", "K", P), ("1", "A", P)], w=5.08)
    o += _u("TPS7A30_1", "U", "LDO ujemny nastawny", [("8", "IN", W), None, ("5", "EN", I), None, ("6", "NR", P)], [("1", "OUT", "power_out"), None, ("2", "FB", I), None, ("3", "NC", P), ("7", "DNC", "no_connect")], (), [("4", "GND", W), ("9", "PAD", W)], 10.16)
    o += _u("DS4520_1", "U", "9 wyjsc I2C z pamiecia", [("9", "SDA", B), ("10", "SCL", I), None, ("6", "A0", I), ("7", "A1", I), ("11", "A2", I)], [(n, "IO%d" % i, B) for i, n in enumerate(("1", "2", "3", "4", "5", "12", "13", "14", "15"))], [("8", "VCC", W)], [("16", "GND", W)], 10.16)
    o += _u("ISO1640DW_1", "U", "Izolator I2C 5 kV", [("3", "VCC1", W), ("5", "SDA1", B), ("6", "SCL1", B), ("1", "GND1", W), ("7", "GND1", W), ("2", "NC", P), ("4", "NC", P), ("8", "NC", P)], [("14", "VCC2", W), ("12", "SDA2", B), ("11", "SCL2", B), ("9", "GND2", W), ("16", "GND2", W), ("10", "NC", P), ("13", "NC", P), ("15", "NC", P)], w=10.16)
    import rs485b
    o += rs485b.symbol(uklad)
    o += _u("ADP7118_1", "U", "LDO 5 V", [("1", "VIN", W), None, ("3", "EN", I)], [("5", "VOUT", "power_out"), None, ("4", "SENSE", I)], (), [("2", "GND", W)], 7.62)
    o += _u("MAX809_1", "U", "Nadzor napiecia", [("3", "VCC", W)], [("2", "~{RESET}", O)], (), [("1", "GND", W)], 7.62)
    o += _u("APS6404_1", "U", "PSRAM 8 MB QSPI", [("1", "~{CE}", I), ("6", "CLK", I)], [("5", "IO0", B), ("2", "IO1", B), ("3", "IO2", B), ("7", "IO3", B)], [("8", "VCC", W)], [("4", "GND", W)], 10.16)
    P, I, O, W, B, V = "passive", "input", "output", "power_in", "bidirectional", "power_out"
    # ADI ADE9000, LFCSP-40, nozki z tabeli 5 karty
    o += _u("ADE9000_1", "U", "Miernik energii 3 fazy",
            [("7", "IAP", I), ("8", "IAN", I), ("9", "IBP", I), ("10", "IBN", I), ("11", "ICP", I), ("12", "ICN", I), ("13", "INP", I), ("14", "INN", I), None, ("20", "VAP", I), ("19", "VAN", I), ("22", "VBP", I), ("21", "VBN", I), ("24", "VCP", I), ("23", "VCN", I), None, ("16", "REF", P), ("25", "AVDDOUT", P), ("3", "DVDDOUT", P), None, None, None],
            [("37", "SCLK", I), ("39", "MOSI", I), ("38", "MISO", "tri_state"), ("40", "~{SS}", I), None, ("31", "~{IRQ0}", O), ("32", "~{IRQ1}", O), None, ("33", "CF1", O), ("34", "CF2", O), ("35", "CF3/ZX", O), ("36", "CF4/EVENT", O), None, ("29", "CLKIN", I), ("30", "CLKOUT", O), ("6", "~{RESET}", I), ("4", "PM0", I), ("5", "PM1", I)],
            [("27", "VDD", W), ("1", "PULL_HIGH", P)], [("2", "DGND", W), ("26", "AGND", W), ("28", "GND", W), ("15", "REFGND", W), ("17", "NC1", P), ("18", "NC2", P), ("41", "EP", W)], 17.78)
    o += _u("TPS2553_1", "U", "Klucz 5 V z ograniczeniem pradu", [("1", "IN", W), ("3", "EN", I)], [("6", "OUT", V), ("4", "~{FAULT}", "open_collector"), ("5", "ILIM", P)], (), [("2", "GND", W)], 10.16)
    o += _u("OSC4_1", "Y", "Generator CMOS", [("1", "EN", I)], [("3", "OUT", O)], [("4", "VDD", W)], [("2", "GND", W)], 7.62)
    o += _u("TCA9539_1", "U", "Ekspander I2C z zerowaniem", [("22", "SCL", I), ("23", "SDA", B), ("1", "~{INT}", "open_collector"), ("3", "~{RESET}", I), ("21", "A0", I), ("2", "A1", I)],
            [(str(n), "P%d%d" % (k // 8, k % 8), B) for k, n in enumerate(list(range(4, 12)) + list(range(13, 21)))], [("24", "VCC", W)], [("12", "GND", W)], 12.7)
    return o


def fp_trafo():
    """WE-PPTI 9,14 x 12,7 mm (z wyprowadzeniami), raster 2,54. Pola ZAŁOŻONE jak w 750315371: porównać z rysunkiem Wurth przed płytką."""
    s = ['(footprint "WE_PPTI_9.1x12.7" (version 20221018) (generator epw_gen)', '  (layer "F.Cu")', '  (descr "750313638; pola do potwierdzenia z karta")', '  (attr smd)',
         '  (fp_text reference "T**" (at 0 -5.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))', '  (fp_text value "750313638" (at 0 5.6) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_rect (start -7.1 -4.85) (end 7.1 4.85) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))', '  (fp_rect (start -4.0 -4.57) (end 4.0 4.57) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))']
    for n, x, y in (("1", -5.75, -2.54), ("2", -5.75, 0), ("3", -5.75, 2.54), ("4", 5.75, 2.54), ("5", 5.75, 0), ("6", 5.75, -2.54)):
        s.append('  (pad "%s" smd rect (at %.2f %.2f) (size 2.0 1.2) (layers "F.Cu" "F.Paste" "F.Mask"))' % (n, x, y))
    return "\n".join(s + [")"]) + "\n"


def power_copy(src, new):
    body = _extract("power", src)
    # najpierw podsymbole, potem symbol nadrzędny - odwrotna kolejność
    # zamieniłaby nazwę nadrzędną dwukrotnie
    body = body.replace('(symbol "%s_' % src, '(symbol "%s_' % new)
    body = body.replace('(symbol "%s"' % src, '(symbol "%s"' % new, 1)
    body = body.replace('(property "Value" "%s"' % src, '(property "Value" "%s"' % new, 1)
    body = body.replace('(name "%s"' % src, '(name "%s"' % new)
    return "  " + body.replace("\n", "\n") + "\n"


def build_symbols(libname="EPW", libdir=None):
    libdir = libdir or LIB
    out = "(kicad_symbol_lib (version 20220914) (generator epw_gen)\n"
    out += iso808a() + dcdc_sip7() + tlc59711() + lp5012() + rgb3() + pmos33() + tps4h160() + lvc08() + epm_symbole()
    out += power_copy("+24V", "COM_A") + power_copy("+24V", "COM_B")
    out += power_copy("GND", "GND_A") + power_copy("GND", "GND_B")
    out += power_copy("GND", "GND_ISO")
    out += power_copy("+3V3", "+3V3_RS")
    out += ")\n"
    out = out.replace('"EPW:', '"%s:' % libname)
    with open(os.path.join(libdir, "%s.kicad_sym" % libname), "w", encoding="utf-8") as f:
        f.write(out)


# ----------------------------------------------------------------------
# footprinty własne
# ----------------------------------------------------------------------
def fp_f0505():
    """Mornsun F_S-1WR3: piny 1, 2, 5, 7 w rastrze 2,54 mm (0 / 2,54 / 10,16 / 15,24), korpus 19,65 x 6,0 mm, wys. 10,16 mm."""
    s = ['(footprint "Mornsun_F_S-1WR3_SIP7" (version 20221018) (generator epw_gen)', '  (layer "F.Cu")',
         '  (descr "Izolowana przetwornica SIP-7: 1 Vin, 2 GND, 5 0V, 7 +Vo; polozenie rzedu wyprowadzen w korpusie sprawdzic na sztuce")', '  (attr through_hole)',
         '  (fp_text reference "PS**" (at -2.1 -3.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "F0505S-1WR3" (at -2.1 19) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    for e, w, l in ((0.0, 0.12, "F.SilkS"), (0.25, 0.05, "F.CrtYd")):
        x0, x1, y0, y1 = -5.1 - e, 0.9 + e, -2.21 - e, 17.44 + e
        for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            s.append('  (fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width %.2f) (type solid)) (layer "%s"))' % (a, b, c, d, w, l))
    for n, y in (("1", 0.0), ("2", 2.54), ("5", 10.16), ("7", 15.24)):
        s.append('  (pad "%s" thru_hole %s (at 0 %.2f) (size 1.6 1.6) (drill 1.0) (layers "*.Cu" "*.Mask"))' % (n, "rect" if n == "1" else "circle", y))
    s.append(")")
    return "\n".join(s) + "\n"


def fp_rem1():
    pads = [("1", 0.0), ("2", 2.54), ("6", 12.70), ("7", 15.24)]
    s = ['(footprint "RECOM_REM1_SIP7" (version 20221018) (generator epw_gen)',
         '  (layer "F.Cu")',
         '  (descr "RECOM REM1 SIP7, piny 1 +Vin, 2 -Vin, 6 -Vout, 7 +Vout; piny 3-5 nieobecne; raster 2,54 mm; korpus 19,6 x 6,0 x 10,2 mm")',
         '  (attr through_hole)',
         '  (fp_text reference "PS**" (at 7.62 -4.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "REM1-0505S" (at 7.62 4.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    x0, x1, y0, y1 = -2.18, 17.42, -3.0, 3.0
    for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        s.append('  (fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % (a, b, c, d))
        s.append('  (fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))'
                 % (a - 0.5 if a == x0 else a + 0.5, b - 0.5 if b == y0 else b + 0.5,
                    c - 0.5 if c == x0 else c + 0.5, d - 0.5 if d == y0 else d + 0.5))
    s.append('  (fp_line (start 7.62 -3.0) (end 7.62 3.0) (stroke (width 0.12) (type dash)) (layer "F.SilkS"))')
    for n, x in pads:
        s.append('  (pad "%s" thru_hole %s (at %.2f 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask"))'
                 % (n, "rect" if n == "1" else "circle", x))
    s.append(")")
    return "\n".join(s) + "\n"


def fp_fuse():
    s = ['(footprint "Fuse_Radial_P5.10mm_MF-R" (version 20221018) (generator epw_gen)',
         '  (layer "F.Cu")',
         '  (descr "Bezpiecznik polimerowy promieniowy, raster 5,1 mm (Bourns MF-R050, korpus ok. 7,4 x 3,0 mm)")',
         '  (attr through_hole)',
         '  (fp_text reference "F**" (at 2.55 -3.2) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "MF-R050" (at 2.55 3.2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_rect (start -1.15 -1.6) (end 6.25 1.6) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))',
         '  (fp_rect (start -1.65 -2.1) (end 6.75 2.1) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
         '  (pad "1" thru_hole rect (at 0 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask"))',
         '  (pad "2" thru_hole circle (at 5.1 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask"))',
         ")"]
    return "\n".join(s) + "\n"


def fp_weact():
    """Dwie listwy żeńskie 2x12 pod moduł. Widok od góry = widok modułu z góry.
    P2 u góry: rząd wewnętrzny y=2,54 (piny nieparzyste), zewnętrzny y=0 (parzyste).
    P1 u dołu: zewnętrzny y=25,4 (nieparzyste), wewnętrzny y=22,86 (parzyste).
    Rozstaw rzędów wewnętrznych 20,32 mm; obrys modułu 36,28 x 28,14 mm."""
    s = ['(footprint "WeAct_STM32G431_CoreBoard_2x12" (version 20221018) (generator epw_gen)',
         '  (layer "F.Cu")',
         '  (descr "Gniazda 2x12 raster 2,54 pod WeAct STM32G431CoreBoard V1.0; P1 pady 1-24, P2 pady 25-48")',
         '  (attr through_hole)',
         '  (fp_text reference "U**" (at 13.97 -3.2) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "WeAct STM32G431" (at 13.97 12.7) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_rect (start -6.97 -1.37) (end 29.31 26.77) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))',
         '  (fp_rect (start -7.47 -1.87) (end 29.81 27.27) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
         '  (fp_text user "P2" (at -3.5 1.27) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text user "P1" (at -3.5 24.13) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))']
    for k in range(1, 25):
        col = (k - 1) // 2
        x = col * 2.54
        y2 = 2.54 if k % 2 else 0.0
        y1 = 25.40 if k % 2 else 22.86
        for num, y in ((k, y1), (24 + k, y2)):
            shape = "rect" if num in (1, 25) else "circle"
            s.append('  (pad "%d" thru_hole %s (at %.2f %.2f) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))'
                     % (num, shape, x, y))
    s.append(")")
    return "\n".join(s) + "\n"


def fp_iso808a():
    """PowerSO-36 z biblioteki KiCada (wariant z polem 6,4 x 11,27 mm): otwory pod układem
    zmniejszone do 0,3 mm, żeby cyna nie uciekała. Większe pole wariantu bez otworów
    (9,4 mm) zostawia tylko 1,3 mm do pinów logicznych - nie używać."""
    n = "HSOP-36-1EP_11.0x15.9mm_P0.65mm_SlugDown_ThermalVias"
    t = open("/usr/share/kicad/footprints/Package_SO.pretty/%s.kicad_mod" % n, encoding="utf-8").read()
    t = t.replace(n, "ISO808A_PowerSO-36").replace("(size 1 1) (drill 0.7)", "(size 0.6 0.6) (drill 0.3)")
    a = '(pad "37" smd rect (at 0 0) (size 6.4 11.27) (layers "F.Cu" "F.Paste" "F.Mask")'
    assert a in t
    t = t.replace(a, a.replace(' "F.Paste"', ""))      # pasta w 15 oknach zamiast jednego: pokrycie ok. 56 %
    k = t.rindex(")")
    return t[:k] + "".join('  (pad "" smd rect (at %.2f %.2f) (size 1.55 1.75) (layers "F.Paste"))\n' % (x, y) for x in (-2.05, 0, 2.05) for y in (-4.4, -2.2, 0, 2.2, 4.4)) + ")\n"


def fp_tsr_wi():
    """TSR 0.6/1 WI: rozstaw wyprowadzeń jak TSR 1, korpus większy (12,1 x 8,6 mm wg RS).
    Położenie korpusu względem wyprowadzeń przyjęte jak w TSR 1 - potwierdzić z rysunkiem TRACO."""
    n = "Converter_DCDC_TRACO_TSR-1_THT"
    t = open("/usr/share/kicad/footprints/Converter_DCDC.pretty/%s.kicad_mod" % n, encoding="utf-8").read()
    t = t.replace(n, "TRACO_TSR_WI_SIP3")
    t = re.sub(r"\n  \(fp_line[^\n]*F\.CrtYd[^\n]*", "", t)
    k = t.rindex(")")
    return t[:k] + '  (fp_rect (start -3.8 -6.9) (end 8.9 2.3) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))\n)\n'


def fp_c1808():
    s = ['(footprint "C_1808_4520Metric" (version 20221018) (generator epw_gen)', '  (layer "F.Cu")',
         '  (descr "Kondensator 1808 (4,5 x 2,0 mm), odstęp padów 3,0 mm")', '  (attr smd)',
         '  (fp_text reference "C**" (at 0 -2.1) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_text value "1nF Y2" (at 0 2.1) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '  (fp_rect (start -3.15 -1.35) (end 3.15 1.35) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    for n, x in (("1", -2.2), ("2", 2.2)):
        s.append('  (pad "%s" smd rect (at %.2f 0) (size 1.4 2.2) (layers "F.Cu" "F.Paste" "F.Mask"))' % (n, x))
    return "\n".join(s + [")"]) + "\n"


def build_footprints(libname="EPW", libdir=None):
    d = os.path.join(libdir or LIB, "%s.pretty" % libname)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "C_1808_4520Metric.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_c1808())
    with open(os.path.join(d, "Mornsun_F_S-1WR3_SIP7.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_f0505())
    with open(os.path.join(d, "TRACO_TSR_WI_SIP3.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_tsr_wi())
    with open(os.path.join(d, "WE_PPTI_9.1x12.7.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_trafo())
    with open(os.path.join(d, "LED_RGB_61-238.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_rgb())
    with open(os.path.join(d, "ISO808A_PowerSO-36.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(fp_iso808a())


def fp_tb9hv(d):
    n = "TerminalBlock_Phoenix_MKDS-1,5-9-5.08_1x09_P5.08mm_Horizontal"; t = open("/usr/share/kicad/footprints/TerminalBlock_Phoenix.pretty/%s.kicad_mod" % n, encoding="utf-8").read().replace('"' + n + '"', '"MKDS-1,5-9_pola_owalne"')
    t, k = re.subn(r"\(pad \"(\d)\" thru_hole \w+ \(at ([-\d. ]+)\) \(size [\d. ]+\)", r'(pad "\1" thru_hole oval (at \2) (size 2.0 3.0)', t); assert k == 9, k
    open(os.path.join(d, "MKDS-1,5-9_pola_owalne.kicad_mod"), "w", encoding="utf-8").write(t)


def build(libname, libdir):
    os.makedirs(libdir, exist_ok=True)
    build_symbols(libname, libdir)
    build_footprints(libname, libdir)
    fp_tb9hv(os.path.join(libdir, "%s.pretty" % libname))


if __name__ == "__main__":
    build("EPW", LIB)
    print("biblioteka EPW zbudowana")
