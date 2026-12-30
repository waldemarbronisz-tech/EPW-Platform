"""Zestawienie materiałowe (EPM01 / FRONT05, zmienna PRJ) z netlisty KiCada (xlsx z formułami + csv)."""
import csv
import os
import re
import sys

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib  # noqa: E402

PRJ = os.environ.get("PRJ", "EPM01")
_parts = importlib.import_module("parts")
MECH, PARTS = _parts.MECH[PRJ], _parts.PARTS
REVN = {"EPM01": "D.1", "FRONT05": "D.1"}[PRJ]
NET = "/home/claude/work/revq/%s.net" % PRJ
TITLE = {"EPM01": "EPW EPM: pomiar 2 x U, 3 x I i wyłączanie", "FRONT05": "EPW EPM: procesor, Ethernet i diody"}[PRJ]
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/work/revq/out"
os.makedirs(OUT, exist_ok=True)

t = open(NET, encoding="utf-8").read()
comps = []
for blk in re.split(r"\n    \(comp ", t[t.index("(components"):t.index("(libparts")])[1:]:
    ref = re.search(r'\(ref "([^"]+)"', blk).group(1)
    val = re.search(r'\(value "([^"]*)"', blk).group(1)
    fp = re.search(r'\(footprint "([^"]*)"', blk).group(1)
    props = dict(re.findall(r'\(property \(name "([^"]+)"\) \(value "([^"]*)"\)', blk))
    comps.append(dict(ref=ref, value=val, fp=fp, mpn=props.get("Typ", ""), mfr=props.get("Producent", ""),
                      desc=props.get("Opis", ""), dnp='(property (name "dnp"))' in blk))

PARTS["RGB16"] = dict(PARTS["RGB"], footprint="EPW:LED_RGB_Everlight_19-337", mpn="19-337/R6GHBHC-A01/2T", desc="Dioda RGB 1,6x1,6 mm, trzy osobne struktury", price=0.5, src="LCSC C264519", sure="szacunkowa")
by_mpn = {}
for k, d in PARTS.items():
    by_mpn.setdefault((d["mpn"], d["footprint"]), (k, d))


def refkey(r):
    m = re.match(r"([A-Z]+)(\d+)", r)
    return (m.group(1), int(m.group(2))) if m else (r, 0)


groups = {}
for c in comps:
    if c['ref'].startswith('TP'):
        continue                               # pola pomiarowe na płytce, nie elementy
    key = (c["mpn"], c["fp"], c["dnp"])        # etykiety złączy (np. WYJŚCIE 5) nie rozbijają pozycji
    groups.setdefault(key, []).append(c)

ORDER = ["K", "T", "U", "Q", "PS", "RN", "R", "RV", "C", "D", "F", "X", "J", "S", "L", "Y", "BT"]


def gsort(item):
    (mpn, fp, dnp), cs = item
    pre = refkey(sorted(cs, key=lambda c: refkey(c["ref"]))[0]["ref"])
    return (ORDER.index(pre[0]) if pre[0] in ORDER else 99, dnp, pre[1])


rows = []
for (mpn, fp, dnp), cs in sorted(groups.items(), key=gsort):
    cs = sorted(cs, key=lambda c: refkey(c["ref"]))
    k, d = by_mpn[(mpn, fp)]
    # zwięzły zapis oznaczeń: R801-R816
    refs, run = [], []
    for c in cs:
        p, n = refkey(c["ref"])
        if run and run[-1][0] == p and run[-1][1] + 1 == n:
            run.append((p, n))
        else:
            if run:
                refs.append(run)
            run = [(p, n)]
    refs.append(run)
    txt = ", ".join("%s%d" % r[0] if len(r) == 1 else ("%s%d, %s%d" % (r[0] + r[-1]) if len(r) == 2 else
                                                        "%s%d-%s%d" % (r[0] + r[-1])) for r in refs)
    vals = sorted({c["value"] for c in cs})
    val = d["value"]                        # wartość katalogowa, nie etykieta złącza
    rows.append(dict(qty=len(cs), refs=txt, value=val, mfr=d["mfr"], mpn=d["mpn"], desc=d["desc"],
                     fp=fp.split(":")[-1], price=d["price"], src=d["src"], sure=d["sure"], dnp=dnp, key=k))

# ---------------- xlsx ----------------
F = "Arial"
thin = Side(style="thin", color="999999")
B = Border(left=thin, right=thin, top=thin, bottom=thin)
HDR = PatternFill("solid", fgColor="1F3864")
SEC = PatternFill("solid", fgColor="D9E1F2")
INP = PatternFill("solid", fgColor="FFF2CC")
wb = Workbook()

# arkusz założeń
za = wb.active
za.title = "Założenia"
za["A1"] = "%s rev. %s - zestawienie materiałowe: założenia" % (PRJ, REVN)
za["A1"].font = Font(name=F, bold=True, size=14)
rowsz = [("Liczba kart do zbudowania", 1, "szt.", "Zmień, aby przeliczyć koszt całego zamówienia."),
         ("Kurs EUR", 4.27, "zł", "Orientacyjny, 2026-09-20. Używany dla cen podanych w EUR."),
         ("Kurs USD", 3.65, "zł", "Orientacyjny, 2026-09-20. Używany dla cen podanych w USD.")]
za["A3"], za["B3"], za["C3"], za["D3"] = "Parametr", "Wartość", "Jedn.", "Uwagi"
for c in "ABCD":
    za[c + "3"].font = Font(name=F, bold=True, color="FFFFFF")
    za[c + "3"].fill = HDR
for i, (a, b, c, dsc) in enumerate(rowsz):
    r = 4 + i
    za.cell(r, 1, a).font = Font(name=F)
    cell = za.cell(r, 2, b)
    cell.font = Font(name=F, color="0000FF")
    cell.fill = INP
    za.cell(r, 3, c).font = Font(name=F)
    za.cell(r, 4, dsc).font = Font(name=F)
notes = [
    "Żółte pola (kolumna B) są do edycji - koszt w arkuszach 'BOM' i 'Podsumowanie' przelicza się sam.",
    "Ceny 'sprawdzona': znalezione u dystrybutora (źródło w kolumnie 'Źródło ceny').",
    "Ceny 'szacunkowa': typowe ceny katalogowe - potwierdzić w koszyku przed zamówieniem.",
    "Ceny mieszane: część z cen brutto (sklepy), część netto (Mouser/TME) - różnica rzędu VAT.",
    "Elementy oznaczone 'NIE' w kolumnie 'Montaż' (C710-C731, C810-C831, C910-C931 na EPM01) nie wchodzą do kosztu.",
    "Ilości i oznaczenia pochodzą z netlisty KiCada - zestawienie zgadza się ze schematem 1:1.",
]
for i, n in enumerate(notes):
    za.cell(9 + i, 1, n).font = Font(name=F, italic=True)
za.column_dimensions["A"].width = 30
za.column_dimensions["B"].width = 12
za.column_dimensions["C"].width = 8
za.column_dimensions["D"].width = 70
N_CELL, EUR_CELL, USD_CELL = "Założenia!$B$4", "Założenia!$B$5", "Założenia!$B$6"

# arkusz BOM
ws = wb.create_sheet("BOM")
cols = ["Poz.", "Ilość / kartę", "Oznaczenia", "Wartość", "Producent", "Typ / MPN", "Opis",
        "Obudowa (footprint)", "Montaż", "Cena jedn. [zł]", "Wartość / kartę [zł]",
        "Ilość na zamówienie", "Wartość zamówienia [zł]", "Źródło ceny", "Pewność ceny"]
widths = [5, 8, 26, 16, 20, 30, 60, 38, 8, 11, 13, 11, 14, 26, 12]
ws["A1"] = "%s rev. %s - zestawienie materiałowe (elementy ze schematu)" % (PRJ, REVN)
ws["A1"].font = Font(name=F, bold=True, size=14)
for i, (c, w) in enumerate(zip(cols, widths), 1):
    cell = ws.cell(3, i, c)
    cell.font = Font(name=F, bold=True, color="FFFFFF")
    cell.fill = HDR
    cell.alignment = Alignment(wrap_text=True, vertical="center")
    cell.border = B
    ws.column_dimensions[get_column_letter(i)].width = w
ws.row_dimensions[3].height = 30
r0 = 4
for i, d in enumerate(rows):
    r = r0 + i
    vals = [i + 1, d["qty"], d["refs"], d["value"], d["mfr"], d["mpn"], d["desc"], d["fp"],
            "NIE" if d["dnp"] else "TAK"]
    for j, v in enumerate(vals, 1):
        c = ws.cell(r, j, v)
        c.font = Font(name=F, color="0000FF" if j == 2 else "000000")
        c.border = B
        c.alignment = Alignment(wrap_text=j in (3, 7), vertical="top")
    # cena: przeliczenie z waluty tam, gdzie źródło podaje EUR/USD
    dd = PARTS[d["key"]]
    if "eur" in dd:
        price = "=ROUND(%s*%s,2)" % (dd["eur"], EUR_CELL)
    elif "usd" in dd:
        price = "=ROUND(%s*%s,2)" % (dd["usd"], USD_CELL)
    else:
        price = d["price"]
    pc = ws.cell(r, 10, price)
    pc.font = Font(name=F, color="0000FF" if not str(price).startswith("=") else "000000")
    pc.number_format = '#,##0.00'
    if "eur" in dd or "usd" in dd:
        pc.comment = Comment("%s - przeliczone kursem z arkusza Założenia" % dd["src"], PRJ)
    ws.cell(r, 11, '=IF(I{r}="TAK",B{r}*J{r},0)'.format(r=r)).number_format = '#,##0.00'
    ws.cell(r, 12, "=B{r}*{n}".format(r=r, n=N_CELL))
    ws.cell(r, 13, '=IF(I{r}="TAK",L{r}*J{r},0)'.format(r=r)).number_format = '#,##0.00'
    ws.cell(r, 14, d["src"])
    ws.cell(r, 15, d["sure"])
    for j in range(10, 16):
        ws.cell(r, j).border = B
        if j != 10:
            ws.cell(r, j).font = Font(name=F)
        ws.cell(r, j).alignment = Alignment(vertical="top")
    if d["sure"] == "sprawdzona":
        ws.cell(r, 15).fill = PatternFill("solid", fgColor="E2EFDA")
    if d["dnp"]:
        for j in range(1, 16):
            ws.cell(r, j).font = Font(name=F, italic=True, color="808080")
rl = r0 + len(rows) - 1
rs = rl + 2
ws.cell(rs, 10, "RAZEM").font = Font(name=F, bold=True)
ws.cell(rs, 11, "=SUM(K{a}:K{b})".format(a=r0, b=rl)).number_format = '#,##0.00'
ws.cell(rs, 13, "=SUM(M{a}:M{b})".format(a=r0, b=rl)).number_format = '#,##0.00'
ws.cell(rs + 1, 10, "Sztuk / kartę").font = Font(name=F)
ws.cell(rs + 1, 11, '=SUMIF(I{a}:I{b},"TAK",B{a}:B{b})'.format(a=r0, b=rl))
for c in (11, 13):
    ws.cell(rs, c).font = Font(name=F, bold=True)
ws.cell(rs + 1, 11).font = Font(name=F)
ws.freeze_panes = "D4"
ws.auto_filter.ref = "A3:O%d" % rl
BOM_TOTAL, BOM_ORDER, BOM_ROWS = "BOM!$K$%d" % rs, "BOM!$M$%d" % rs, (r0, rl)

# arkusz mechanika
wm = wb.create_sheet("Montaż i mechanika")
wm["A1"] = "Elementy montażowe spoza schematu"
wm["A1"].font = Font(name=F, bold=True, size=14)
mc = ["Poz.", "Ilość / kartę", "Element", "Przeznaczenie", "Cena jedn. [zł]", "Wartość / kartę [zł]",
      "Ilość na zamówienie", "Wartość zamówienia [zł]", "Pewność ceny"]
for i, (c, w) in enumerate(zip(mc, [5, 8, 44, 44, 11, 13, 11, 14, 12]), 1):
    cell = wm.cell(3, i, c)
    cell.font = Font(name=F, bold=True, color="FFFFFF")
    cell.fill = HDR
    cell.alignment = Alignment(wrap_text=True)
    cell.border = B
    wm.column_dimensions[get_column_letter(i)].width = w
for i, m in enumerate(MECH):
    r = 4 + i
    vals = [i + 1, m["qty"], m["mpn"], m["desc"], m["price"]]
    for j, v in enumerate(vals, 1):
        c = wm.cell(r, j, v)
        c.font = Font(name=F, color="0000FF" if j in (2, 5) else "000000")
        c.border = B
    wm.cell(r, 5).number_format = '#,##0.00'
    wm.cell(r, 6, "=B{r}*E{r}".format(r=r)).number_format = '#,##0.00'
    wm.cell(r, 7, "=B{r}*{n}".format(r=r, n=N_CELL))
    wm.cell(r, 8, "=G{r}*E{r}".format(r=r)).number_format = '#,##0.00'
    wm.cell(r, 9, "szacunkowa")
    for j in range(6, 10):
        wm.cell(r, j).font = Font(name=F)
        wm.cell(r, j).border = B
ml = 4 + len(MECH) - 1
wm.cell(ml + 2, 5, "RAZEM").font = Font(name=F, bold=True)
wm.cell(ml + 2, 6, "=SUM(F4:F%d)" % ml).number_format = '#,##0.00'
wm.cell(ml + 2, 8, "=SUM(H4:H%d)" % ml).number_format = '#,##0.00'
MECH_TOTAL, MECH_ORDER = "'Montaż i mechanika'!$F$%d" % (ml + 2), "'Montaż i mechanika'!$H$%d" % (ml + 2)

# podsumowanie
sm = wb.create_sheet("Podsumowanie", 0)
sm["A1"] = "%s rev. %s - koszt materiałów" % (PRJ, REVN)
sm["A1"].font = Font(name=F, bold=True, size=14)
sm["A2"] = "%s, EPW Platform / BroniszLabs, 2026-12-30" % TITLE
sm["A2"].font = Font(name=F, italic=True)
hdr = ["Pozycja", "Na 1 kartę [zł]", "Na zamówienie [zł]"]
for i, h in enumerate(hdr, 1):
    c = sm.cell(4, i, h)
    c.font = Font(name=F, bold=True, color="FFFFFF")
    c.fill = HDR
    c.border = B
lines = [("Elementy ze schematu (arkusz BOM)", "=" + BOM_TOTAL, "=" + BOM_ORDER),
         ("Montaż i mechanika (PCB, obudowa, taśma)", "=" + MECH_TOTAL, "=" + MECH_ORDER)]
a, b = BOM_ROWS
key_rows = {}
for i, d in enumerate(rows):
    key_rows.setdefault(d["key"], a + i)
DETAIL = [("TPS4H160", "klucze wyjść z pomiarem"), ("HC4851", "przełączniki linii"), ("RELAY5", "przekaźniki"), ("STM32G431", "mikrokontroler"), ("ISO1410", "RS-485 izolowane ISO1410"),
          ("SC16IS752", "podwójny UART"), ("TPS54560", "przetwornica 5,1 V"), ("LMR16006", "przetwornica 0,6 A")]
lines_detail = [("  w tym " + lab, "=BOM!$K$%d" % key_rows[k], "=BOM!$M$%d" % key_rows[k])
                for k, lab in DETAIL if k in key_rows]
r = 5
for label, f1, f2 in lines + [("RAZEM", "=B5+B6", "=C5+C6")] + lines_detail:
    sm.cell(r, 1, label).font = Font(name=F, bold=label == "RAZEM")
    for j, f in ((2, f1), (3, f2)):
        c = sm.cell(r, j, f)
        c.number_format = '#,##0.00'
        c.font = Font(name=F, bold=label == "RAZEM")
    for j in (1, 2, 3):
        sm.cell(r, j).border = B
        if label == "RAZEM":
            sm.cell(r, j).fill = SEC
    r += 1
sm.cell(r + 1, 1, "Liczba kart:").font = Font(name=F)
sm.cell(r + 1, 2, "=" + N_CELL).font = Font(name=F, color="008000")
sm.cell(r + 2, 1, "Udział cen sprawdzonych w koszcie 1 karty:").font = Font(name=F)
c = sm.cell(r + 2, 2, '=SUMIF(BOM!O{a}:O{b},"sprawdzona",BOM!K{a}:K{b})/B7'.format(a=a, b=b))
c.number_format = "0.0%"
c.font = Font(name=F)
sm.cell(r + 4, 1, "Bez kosztu montażu, przesyłek i narzędzi. Ceny: patrz arkusz Założenia.").font = Font(name=F, italic=True)
sm.column_dimensions["A"].width = 48
sm.column_dimensions["B"].width = 18
sm.column_dimensions["C"].width = 20

path = os.path.join(OUT, "%s_BOM_rev%s.xlsx" % (PRJ, REVN))
wb.save(path)

# csv (do importu u dystrybutora)
with open(os.path.join(OUT, "%s_BOM_rev%s.csv" % (PRJ, REVN)), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Ilosc", "Oznaczenia", "Wartosc", "Producent", "Typ/MPN", "Opis", "Footprint", "Montaz"])
    for d in rows:
        w.writerow([d["qty"], d["refs"], d["value"], d["mfr"], d["mpn"], d["desc"], d["fp"],
                    "NIE" if d["dnp"] else "TAK"])
print(path, "pozycji:", len(rows), "elementów:", sum(d["qty"] for d in rows))
