"""RS-485 EPW odporny na trwałe 24 V (do 32 V) na A, B i 0 V: ISO7731F + THVD2410 + NUP3105 + terminator z bezpiecznikiem samoczynnym. Wspólny dla wszystkich modułów."""

R25 = "Resistor_SMD:R_2512_6332Metric"
CZ = {
    "ISO7731F": dict(value="ISO7731F", footprint="Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", mfr="Texas Instruments", mpn="ISO7731FDWR", desc="Izolator 3 kanały (2/1), 5 kV, stan domyślny niski: bez zasilania DE = 0", price=8.0, src="LCSC C2865127", sure="szacunkowa"),
    "THVD2410": dict(value="THVD2410", footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mfr="Texas Instruments", mpn="THVD2410DR", desc="Nadajnik-odbiornik RS-485 500 kb/s, linie wytrzymują trwale +-70 V", price=9.0, src="-", sure="szacunkowa"),
    "NUP3105": dict(value="NUP3105L", footprint="Package_TO_SOT_SMD:SOT-23", mfr="onsemi", mpn="NUP3105LT1G", desc="Tłumik przepięć dwóch linii, praca do 32 V, SOT-23", price=0.8, src="LCSC C133092", sure="szacunkowa"),
    "R120W": dict(value="100R 2W", footprint=R25, mfr="dowolny", mpn="100 Ω 2 W 1 %, 2512", desc="Terminator: 100 Ω + 4-20 Ω bezpiecznika samoczynnego = 104-120 Ω", price=0.4, src="-", sure="szacunkowa"),
    "PTC005": dict(value="PTC 50mA 60V", footprint="Fuse:Fuse_1206_3216Metric", mfr="Littelfuse", mpn="1206L005/60WR", desc="Bezpiecznik samoczynny terminatora, 0,05 / 0,15 A, 60 V", price=1.2, src="LCSC C315892", sure="szacunkowa"),
}
SY = {"ISO7731F": "EPW:ISO7731DW_1", "THVD2410": "Interface_UART:SP3485EN", "NUP3105": "Diode:SM712_SOT23", "R120W": "Device:R", "PTC005": "Device:Polyfuse"}


def czesci(PARTS, SYM):
    PARTS.update(CZ); SYM.update(SY)


def symbol(uklad):
    P, I, O, W = "passive", "input", "output", "power_in"
    return uklad("ISO7731DW_1", "U", "", "Izolator cyfrowy 2/1, 5 kV", [("1", "VCC1", W), ("3", "INA", I), ("4", "INB", I), ("5", "OUTC", O), ("7", "EN1", I), ("2", "GND1", W), ("8", "GND1", W), ("6", "NC", P)],
                 [("16", "VCC2", W), ("14", "OUTA", O), ("13", "OUTB", O), ("12", "INC", I), ("10", "EN2", I), ("15", "GND2", W), ("9", "GND2", W), ("11", "NC", P)], (), (), 10.16)


def rs485(C, s, n, pre, x0, y0, tx, rx, de, fe=None, term="TB4", rx_rail="+3V3"):
    """C = moduł common; n = numer arkusza * 100; pre = przedrostek sieci strony magistrali (etykiety lokalne)."""
    part, pwr = C.part, C.pwr
    v5, v3, g, a, b = pre + "5V", pre + "3V3", pre + "0V", pre + "A", pre + "B"
    r_, de_, d_, ta, tb = pre + "RO", pre + "DE", pre + "DI", pre + "TA", pre + "TB"

    def kon(p, net, sg, x):
        s.wire(*p, x, p[1] + sg * 2.54)
        if net in ("+5V", "+3V3", "GND"):
            pwr(s, net, x, p[1] + sg * 2.54)
        else:
            s.label(net, x, p[1] + sg * 2.54, rot=90 if sg < 0 else 270)

    def cap(key, ref, x, y, top, bot, **kw):
        c = part(s, key, ref, x, y, side="right", **kw)
        for q, net, sg in zip(sorted((c.pin(1), c.pin(2)), key=lambda q: q[1]), (top, bot), (-1, 1)):
            kon(q, net, sg, x)
    # zasilanie strony magistrali
    ps = part(s, "F0505S", "PS%d" % (n + 1), x0 + 48.26, y0 + 12.7, side="top")
    vi, gi, vo, go = ps.pin("1"), ps.pin("2"), ps.pin("7"), ps.pin("5")
    s.path(vi, (vi[0] - 5.08, vi[1]), (vi[0] - 5.08, vi[1] - 5.08)); pwr(s, "+5V", vi[0] - 5.08, vi[1] - 5.08)
    s.path(gi, (gi[0] - 5.08, gi[1]), (gi[0] - 5.08, gi[1] + 5.08)); pwr(s, "GND", gi[0] - 5.08, gi[1] + 5.08)
    s.wire(*vo, vo[0] + 5.08, vo[1]); s.label(v5, vo[0] + 5.08, vo[1])
    s.wire(*go, go[0] + 15.24, go[1]); s.label(g, go[0] + 15.24, go[1]); s.flag(go[0] + 10.16, go[1], rot=180)
    cap("C10u", "C%d" % (n + 1), x0 + 15.24, y0 + 12.7, "+5V", "GND")
    cap("C10u", "C%d" % (n + 2), x0 + 96.52, y0 + 12.7, v5, g); cap("R270H", "R%d" % (n + 1), x0 + 109.22, y0 + 12.7, v5, g)
    ld = part(s, "AP2112K", "U%d" % (n + 2), x0 + 139.7, y0 + 11.43, side="top")
    lv, lo, lg, le = ld.pin("VIN"), ld.pin("VOUT"), ld.pin("GND"), ld.pin("EN")
    s.wire(*lv, lv[0] - 7.62, lv[1]); s.label(v5, lv[0] - 7.62, lv[1], rot=180)
    s.path(le, (lv[0] - 2.54, le[1]), (lv[0] - 2.54, lv[1])); s.nc(*ld.pin("NC"))
    s.wire(*lg, lg[0], lg[1] + 2.54); s.label(g, lg[0], lg[1] + 2.54, rot=270)
    s.wire(*lo, lo[0] + 5.08, lo[1]); s.label(v3, lo[0] + 5.08, lo[1])
    cap("C1u", "C%d" % (n + 3), x0 + 172.72, y0 + 12.7, v5, g); cap("C10u", "C%d" % (n + 4), x0 + 185.42, y0 + 12.7, v3, g); cap("C100n", "C%d" % (n + 5), x0 + 198.12, y0 + 12.7, v3, g)

    def nozki(u, mapa, d=5.08, globalne={}):
        xs = [u.pin(k)[0] for k in u.pins]; ys = [u.pin(k)[1] for k in u.pins]; brak = set(u.pins) - set(mapa)
        if brak: raise SystemExit("%s: nieopisane %s" % (u.ref, brak))
        for k, net in mapa.items():
            p = u.pin(k)
            if net is None: s.nc(*p); continue
            r = 180 if p[0] == min(xs) else 0 if p[0] == max(xs) else 90 if p[1] == min(ys) else 270
            e = (p[0] + {180: -d, 0: d}.get(r, 0), p[1] + {90: -2.54, 270: 2.54}.get(r, 0)); s.wire(*p, *e)
            if net in globalne: s.glabel(net, *e, rot=r, shape=globalne[net])
            elif net in ("+3V3", "GND"): pwr(s, net, *e, rot={180: 90, 0: 270}.get(r, 0) if net == "+3V3" else {180: 270, 0: 90}.get(r, 0))
            else: s.label(net, *e, rot=r)
    # izolator i nadajnik-odbiornik
    u = part(s, "ISO7731F", "U%d" % (n + 1), x0 + 66.04, y0 + 63.5, side="bottom")
    nozki(u, {"1": "+3V3", "3": tx, "4": de, "5": rx, "7": "+3V3", "2": "GND", "8": "GND", "6": None, "16": v3, "14": d_, "13": de_, "12": r_, "10": v3, "15": g, "9": g, "11": None}, 5.08, {tx: "input", de: "input", rx: "output"})
    w = part(s, "THVD2410", "U%d" % (n + 3), x0 + 175.26, y0 + 58.42, side="right")
    nozki(w, {"1": r_, "2": de_, "3": de_, "4": d_, "5": g, "6": a, "7": b, "8": v3}, 5.08)
    cap("C100n", "C%d" % (n + 6), x0 + 33.02, y0 + 44.45, "+3V3", "GND"); cap("C100n", "C%d" % (n + 8), x0 + 205.74, y0 + 55.88, v3, g); cap("R10k", "R%d" % (n + 6), x0 + 147.32, y0 + 55.88, v3, r_)
    # stan spoczynkowy linii logicznych
    for x, ref, rail, sig, shp in ((x0 + 5.08, "R%d" % (n + 2), "GND", de, "input"), (x0 + 17.78, "R%d" % (n + 3), "+3V3", tx, "input"), (x0 + 30.48, "R%d" % (n + 4), rx_rail, rx, "output")):
        if rail == "GND" and getattr(C, "RS485_BEZ_DE", False) and fe: continue
        r = part(s, "R10k", ref, x, y0 + 97.79, side="right")
        s.wire(*r.pin(1), x, r.pin(1)[1] - 2.54); s.wire(*r.pin(2), x, r.pin(2)[1] + 2.54)
        if rail == "GND":
            s.glabel(sig, x, r.pin(1)[1] - 2.54, rot=90, shape=shp); pwr(s, "GND", x, r.pin(2)[1] + 2.54)
        else:
            pwr(s, rail, x, r.pin(1)[1] - 2.54); s.glabel(sig, x, r.pin(2)[1] + 2.54, rot=270, shape=shp)
    # terminator: A - bezpiecznik - 100R - zworka - B; tłumik przepięć przy zacisku
    cap("PTC005", "F%d" % (n + 1), x0 + 109.22, y0 + 53.34, a, ta); cap("R120W", "R%d" % (n + 5), x0 + 121.92, y0 + 53.34, ta, tb)
    j = part(s, "HDR2", "J%d" % (n + 1), x0 + 134.62, y0 + 71.12, value="TERMINATOR", side="right"); j1, j2 = j.pin(1), j.pin(2)
    s.wire(*j1, j1[0] - 10.16, j1[1]); s.label(tb, j1[0] - 10.16, j1[1], rot=180); s.wire(*j2, j2[0] - 10.16, j2[1]); s.label(b, j2[0] - 10.16, j2[1], rot=180)
    tv = part(s, "NUP3105", "D%d" % (n + 1), x0 + 124.46, y0 + 87.63, side="top")
    for pn, net, sg in (("1", a, -1), ("2", b, 1)):
        p = tv.pin(pn); s.wire(*p, p[0] + sg * 2.54, p[1]); s.label(net, p[0] + sg * 2.54, p[1], rot=180 if sg < 0 else 0)
    p = tv.pin("3"); s.wire(*p, p[0], p[1] + 2.54); s.label(g, p[0], p[1] + 2.54, rot=270)
    for y1, y2 in ((y0 + 40.0, y0 + 46.0), (y0 + 82.5, y0 + 104.0)):
        s.gline(x0 + 66.04, y1, x0 + 66.04, y2, width=0.3, dash=True)
    s.text("logika (GND)", x0 + 43.0, y0 + 103.0); s.text("magistrala (%s)" % g, x0 + 69.0, y0 + 103.0)
    s.text("A, B, 0V: trwale do 32 V względem siebie; F%d i R%d chronią terminator" % (n + 1, n + 5), x0 + 92.0, y0 + 108.0)
    if term is None:
        return
    x = part(s, term, "X%d" % (n + 1), x0 + 200.66, y0 + 86.36, value="RS-485", side="top")
    order = {"TB6": (a, b, g, a, b, g), "TB4": (a, b, g, fe), "TB4S": (a, b, g, fe), "TB9S": tuple(pre + q if q in ("A", "B", "0V") else q for q in getattr(C, "TB9_ORDER", ()))}[term]
    ZAC = getattr(C, "RS485_ZACISK", None)
    for k, net in enumerate(ZAC(pre, fe) if ZAC else order):
        p = x.pin(str(k + 1))
        if not net:
            s.nc(*p); continue
        s.wire(*p, p[0] - 7.62, p[1])
        if net.startswith("TRIP_"):
            s.wire(p[0] - 7.62, p[1], p[0] - 13.97, p[1]); s.glabel(net, p[0] - 13.97, p[1], rot=180, shape="output")
        elif net == fe and getattr(C, "RS485_FE_GLOB", False):
            s.glabel(net, p[0] - 7.62, p[1], rot=180, shape="passive")
        else:
            s.label(net, p[0] - 7.62, p[1], rot=180)
    if fe:
        for i, (key, ref) in enumerate((("R1M", "R%d" % (n + 8)), ("C1n2k", "C%d" % (n + 7)))):
            if getattr(C, "RS485_FE_GLOB", False):
                c = part(s, key, ref, x0 + 147.32 + 12.7 * i, y0 + 91.44, side="right"); q1, q2 = c.pin(1), c.pin(2)
                kon(q1, g, -1, q1[0]); s.wire(*q2, q2[0], q2[1] + 2.54); s.glabel(fe, q2[0], q2[1] + 2.54, rot=270, shape="passive")
            else:
                cap(key, ref, x0 + 147.32 + 12.7 * i, y0 + 91.44, g, fe)
