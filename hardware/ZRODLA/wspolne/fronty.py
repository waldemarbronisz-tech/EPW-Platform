"""Widoki frontów do repozytorium: rozjaśnienie renderów i położenie diod na obrazie.
fronty.py <projekty> <rendery> <wyjście>"""
import json, os, sys
import numpy as np, pcbnew
from PIL import Image, ImageDraw
K, R, W = sys.argv[1:4]; os.makedirs(W, exist_ok=True)
ST = ["24V", "RUN", "TX", "RX", "ERR"]
CORE = dict(zip(range(201, 214), ["24V", "5V", "RUN", "BUS A", "TX A", "RX A", "BUS B", "TX B", "RX B", "NET", "STUDIO", "TEMP", "ALARM"]))
def nazwa(pl, nr, v):
    if v.startswith("RGB"): return v
    if v.startswith("AI"): return v
    if v.startswith("L") and v[1:].isdigit(): return "LINIA " + v[1:]
    if v.startswith("REV") or v.startswith("ZŁA"): return "ZŁA POLARYZACJA COM" if "COM" in v else "ZŁA POLARYZACJA 24V"
    if pl == "FRONT01": return CORE[nr]
    if pl == "FRONT02" and nr <= 216: return "DI %d" % (nr - 200)
    if pl == "FRONT02" and nr <= 232: return "DO %d" % (nr - 216)
    if pl == "FRONT05": return v
    return ST[nr - 233]
KOL = {"zielona": "zielony", "żółta": "żółty", "czerwona": "czerwony"}
wyn = {}
for u, pl, model, ox in (("CORE", "FRONT01", "CORE", 1.95), ("ADA", "FRONT02", "ADA-16", 1.95), ("KARIS-8", "FRONT03", "KARIS-8", 2.42), ("ADA_Secure", "FRONT04", "ADA Secure", 1.95), ("EPM", "FRONT05", "EPM", 1.95)):
    im = Image.open(f"{R}/EPW_{u}_przod.png"); a = np.asarray(im).astype(float) / 255; a[..., :3] = np.clip(a[..., :3] ** .72 * 1.12, 0, 1); im = Image.fromarray((a * 255 + .5).astype("uint8"))
    al = np.asarray(im)[..., 3] > 200; k = np.where(al.sum(0) > 200)[0]; x0, x1 = k[0], k[-1] + 1
    L = 159.5 if pl != "FRONT03" else 106.25; s = im.width / (L - .0 + 4) if False else im.width / (im.width / ((x1 - x0) / {159.5: 159.2, 106.25: 105.95}[L]))
    y0 = np.where(al.sum(1) > 200)[0][0]
    b = pcbnew.LoadBoard(f"{K}/{pl}/{pl}.kicad_pcb"); d = []
    for f in b.GetFootprints():
        if f.IsFlipped() or not f.GetFPIDAsString().split(":")[-1].startswith("LED"): continue
        p = f.GetPosition(); nr = int(f.GetReference()[1:]); rgb = "RGB" in f.GetFPIDAsString()
        X, Y = x0 + (p.x / 1e6 + ox - .15) * s, y0 + (p.y / 1e6 + 22.15 - .05) * s
        d.append(dict(nazwa=nazwa(pl, nr, f.GetValue()), ref=f.GetReference(), rodzaj="RGB" if rgb else "zwykła", kolor=None if rgb else KOL.get(f.GetValue(), {"24V": "zielony", "RUN": "zielony", "TX": "żółty", "RX": "zielony", "ERR": "czerwony"}.get(f.GetValue(), "czerwony")), x=round(X / im.width, 4), y=round(Y / im.height, 4), srednica=round((4.2 if rgb else 1.8) * s / im.width, 4)))
    d.sort(key=lambda q: int(q["ref"][1:])); n = f"EPW_{u}_front.png"; im.save(f"{W}/{n}", optimize=True)
    wyn[model] = dict(obraz=n, szerokosc=im.width, wysokosc=im.height, plytka=pl, diody=d)
    t = im.copy(); g = ImageDraw.Draw(t)
    for q in d: x, y, r = q["x"] * im.width, q["y"] * im.height, q["srednica"] * im.width / 2; g.ellipse((x - r, y - r, x + r, y + r), outline=(255, 0, 0, 255), width=3)
    t.save(f"/tmp/kontrola_{u}.png"); print(model, len(d), round(s, 3))
json.dump(dict(opis="x, y i srednica jako część szerokości (x, srednica) i wysokości (y) obrazu; początek w lewym górnym rogu", moduly=wyn), open(f"{W}/diody.json", "w"), ensure_ascii=False, indent=1)
