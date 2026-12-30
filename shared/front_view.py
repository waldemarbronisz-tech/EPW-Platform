"""Front modułu narysowany z opisu — jedna implementacja, dwa programy.

Etap H. EPW OS rysuje tym zakładkę „Device network", EPW Studio ten sam
front w konfiguracji zespołu urządzeń. Dwie implementacje rozjechałyby
się pierwszego dnia, w którym ktoś poprawi tylko jedną.

ZASADA, KTÓREJ TEN PLIK PILNUJE
--------------------------------
Dioda na ekranie znaczy to samo, co dioda na płytce. Z tego wynika rzecz,
której nie wolno obejść:

    Zgaszona dioda na ekranie to TWIERDZENIE, że prawdziwa dioda jest
    zgaszona. Kiedy nie wiemy — a nie wiemy zawsze, gdy nie ma źródła
    albo moduł nie odpowiada — dioda musi wyglądać INACZEJ NIŻ ZAPALONA
    I INACZEJ NIŻ ZGASZONA.

Dlatego `LedState` ma trzy wartości, nie bool, a `set_states()` przyjmuje
wyłącznie te trzy. Zgaszona dioda ERR to komunikat „wszystko w porządku";
nie wolno go wypowiedzieć bez danych. Ta sama reguła, którą etap A
wprowadził przy liczbach: wartość prawdziwa albo „brak danych", nigdy
prawdopodobna.

Dioda bez źródła w katalogu (`FrontLed.source` pusty) NIE DA SIĘ ustawić
na ON ani OFF — `set_states()` to odrzuca, głośno. To nie jest wygoda
interfejsu, to jedyny sposób, żeby „nie wiadomo" nie zgubiło się po
drodze przez czyjeś `.get(ref, False)`.

KOLOR (rozszerzenie etapu H). To, co widać w szafie, ma być na ekranie
w tym samym czasie i w tym samym kolorze. Kolor diody RGB w danej chwili
wylicza MODUŁ — z reguły, ze stanu taga i z własnej fazy migania — więc
ekran pokazuje kolor ODCZYTANY z obrazu diod modułu (rejestry 1300+),
nigdy kolor z reguły, którą sterownik wysłał. Dioda RGB bez odczytanego
koloru jest „nie wiadomo", nie w kolorze domyślnym; `set_states()`
odrzuca ON dla diody RGB bez koloru.

WNIOSKOWANE. TX i RX migają w rytmie ramek (milisekundy), a odpytywanie
idzie kilka razy na sekundę — wiernego mrugania nie da się odwzorować
i widok tego nie udaje. Takie diody (i te zasilane wprost z szyny, których
firmware nie widzi) mają `LedState.inferred = True`, są rysowane
z przerywaną obwódką i opisane w legendzie jako wnioskowane. Nigdy nie
wyglądają jak odczyt.

Widok jest TYLKO DO OGLĄDANIA. Nie ma tu kliknięcia w diodę, nie ma
sterowania i nie ma skrótu do wyjścia.
"""
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from shared import module_catalog as MC


# --- trzy stany diody -------------------------------------------------------

LED_ON = "ON"
LED_OFF = "OFF"
LED_UNKNOWN = "UNKNOWN"
LED_STATES = (LED_ON, LED_OFF, LED_UNKNOWN)


@dataclass(frozen=True)
class LedState:
    """Stan jednej diody plus powód, który trafia do podpowiedzi.

    `detail` jest obowiązkowy dla UNKNOWN i ma mówić DLACZEGO nie wiadomo
    („moduł nie odpowiada", „ta dioda nie ma źródła w katalogu"), bo
    „nie wiadomo" bez powodu wygląda jak usterka programu.

    `colour` to (R, G, B) 0-255, które dioda POKAZUJE - odczytane
    z modułu. Dioda jednokolorowa go nie ma (świeci kolorem obudowy
    z BOM-u); dioda RGB w stanie ON musi go mieć.

    `inferred` mówi, że stan jest WYLICZONY przez sterownik, nie odczytany
    z modułu - rysowany z przerywaną obwódką, żeby nie wyglądał jak odczyt."""

    state: str
    detail: str = ""
    colour: Optional[tuple] = None
    inferred: bool = False

    def __post_init__(self):
        if self.state not in LED_STATES:
            raise ValueError(f"stan diody to jeden z {LED_STATES}, nie {self.state!r}")
        if self.colour is not None:
            if len(self.colour) != 3 or not all(isinstance(c, int) and 0 <= c <= 255 for c in self.colour):
                raise ValueError(f"kolor diody to trzy liczby 0-255, nie {self.colour!r}")
            object.__setattr__(self, "colour", tuple(self.colour))


UNKNOWN = LedState(LED_UNKNOWN)


# --- kolory -----------------------------------------------------------------
# Kolor obudowy diody z BOM-u. Zapalona świeci swoim kolorem, zgaszona
# jest ciemnym śladem tego samego koloru, a "nie wiadomo" ma własny,
# trzeci wygląd - celowo nie ciemniejszą wersją koloru, bo wtedy
# odróżnienie jej od zgaszonej zależałoby od jasności monitora.
# Dioda RGB NIE MA tu koloru: świeci tym, co moduł zgłosił (LedState.colour).
# Zgaszona dioda RGB jest ciemnoszara - "kolor domyślny" diody RGB nie
# istnieje, bo oznaczałby kolor, którego nikt nie odczytał.
_LIT = {
    "GREEN": QColor(60, 220, 90),
    "YELLOW": QColor(240, 210, 60),
    "RED": QColor(240, 70, 60),
    "UNKNOWN": QColor(200, 200, 200),
}
_DARK = {name: QColor(color.red() // 5, color.green() // 5, color.blue() // 5)
         for name, color in _LIT.items()}
_RGB_DARK = QColor(44, 44, 48)
_UNKNOWN_FILL = QColor(95, 95, 105)
_UNKNOWN_MARK = QColor(225, 225, 235)
_INFERRED_RING = QColor(235, 235, 245)

LED_RADIUS_MM = 1.6
_LABEL_POINT_SIZE = 7
_CHANNEL_POINT_SIZE = 6     # numer kanalu pod dioda - jak cyfra na sitodruku
_GROUP_POINT_SIZE = 7       # napis grupy nad rzedem - "DI 1-8" z plytki
# Przerwa w rzedzie diod, od ktorej zaczyna sie nowa grupa. Rozstaw
# w bloku to 3,8-8,0 mm; przerwa miedzy blokami na froncie SEC to 30 mm.
_GROUP_GAP_MM = 14.0
# Pionowy zasieg napisu diody stanu, w milimetrach: tyle miejsca zajmuje
# wiersz tekstu, wiec dioda blizej niz to w pionie LEZY NA NIM.
_LABEL_REACH_MM = 4.5


def _group_of(prefix, y_mm, leds):
    channels = [led.channel for led in leds]
    return (prefix, y_mm, leds[0].x_mm, min(channels), max(channels))


class ModuleFrontWidget(QWidget):
    """Front jednego modułu, w skali, z opisu w katalogu.

    `model` spoza katalogu (EPM, stara karta ELA/ADA, literówka) daje
    ZASTĘPCZY PROSTOKĄT z id, modelem i adresem z projektu - nigdy
    wygląd innego modułu. Ktoś z płytką w ręku musi móc polegać na tym,
    że to, co widzi, to ten moduł.
    """

    clicked = Signal(str)   # id karty - do diagnostyki, nie do sterowania

    def __init__(self, model, card_id="", unit_id=None, bus="", parent=None):
        super().__init__(parent)
        self.model = str(model or "")
        self.card_id = str(card_id or "")
        self.unit_id = unit_id
        self.bus = str(bus or "")
        self.panel = MC.front_panel(self.model)
        self._states = {}
        self._link_ok = None      # None = nikt jeszcze nie powiedział
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setMinimumSize(*self._natural_size())
        self.setMouseTracking(True)

    # --- rozmiar ------------------------------------------------------------

    _SCALE = 3.6                 # pikseli na milimetr
    _PLACEHOLDER_MM = (90.0, 46.0)

    _LEGEND_HEIGHT = 13

    def _natural_size(self):
        if self.panel is None:
            w, h = self._PLACEHOLDER_MM
        else:
            w, h = self.panel.width_mm, self.panel.height_mm
        return int(w * self._SCALE), int(h * self._SCALE) + 18 + self._legend_height()

    def _legend_height(self) -> int:
        return self._LEGEND_HEIGHT if (self._overflow_leds() or self._inferred_leds()) else 0

    def _inferred_leds(self) -> list:
        if self.panel is None:
            return []
        return [led for led in self.panel.leds if led.is_inferred]

    def _overflow_leds(self) -> list:
        """Diody stanu, których napisu nie da się zmieścić obok nich.

        Na froncie ADA dwie diody usterki zasilania stoją 8 mm od
        siebie, a ich sitodruk brzmi "ZŁA POLARYZACJA 24 V" i "ZŁA
        POLARYZACJA COM" - pisany obok, pierwszy był przycinany do
        "ZŁ...", a drugi przejeżdżał przez rząd wejść. Przycięty napis
        przy diodzie usterki jest gorszy niż żaden: "ZŁ..." nie mówi,
        czego dotyczy, a leżąc na rzędzie DI psuje też tamten.

        Takie napisy schodzą pod płytkę, a przy diodzie zostaje numer,
        po którym da się je znaleźć."""
        if self.panel is None:
            return []
        overflow = []
        for led in self.panel.leds:
            if led.channel:
                continue
            metrics = QFontMetricsF(self._label_font())
            if metrics.horizontalAdvance(led.label) > self._label_width_px(led):
                overflow.append(led)
        return overflow

    def _label_font(self) -> QFont:
        font = QFont(self.font())
        font.setPointSize(_LABEL_POINT_SIZE)
        return font

    # --- stan ---------------------------------------------------------------

    def set_link(self, ok):
        """Czy moduł odpowiada. `False` wyszarza front i wypisuje BRAK
        POŁĄCZENIA, a KAŻDA dioda staje się „nie wiadomo" - nie zgaszona.
        `None` znaczy, że nikt jeszcze nie pytał, i wygląda tak samo:
        brak odpowiedzi i brak pytania to jednakowy brak wiedzy."""
        self._link_ok = ok
        self.update()

    def set_states(self, states):
        """`{oznaczenie diody: LedState}`. Oznaczenia są te z płytki
        (D213), bo tylko one nie zmieniają znaczenia przy zmianie nazwy.

        Odrzuca - głośno - diodę, której katalog nie zna, i ustawienie
        ON/OFF dla diody BEZ ŹRÓDŁA. To drugie jest sednem: bez tego
        wystarczyłoby jedno `states.get(ref, LedState(LED_OFF))` u wołającego,
        żeby cała zasada trzech stanów przestała obowiązywać, i nikt by
        tego nie zauważył."""
        if self.panel is None:
            if states:
                raise ValueError(f"{self.model!r} nie ma opisu frontu - nie ma czego zapalać")
            return
        by_ref = {led.ref: led for led in self.panel.leds}
        for ref, state in (states or {}).items():
            led = by_ref.get(ref)
            if led is None:
                raise KeyError(f"{self.model}: front nie ma diody {ref!r}")
            if not isinstance(state, LedState):
                raise TypeError(f"{ref}: stan diody to LedState, nie {type(state).__name__} "
                                f"- bool miałby tylko dwie wartości, a dioda ma trzy")
            if state.state != LED_UNKNOWN and not led.has_source:
                raise ValueError(
                    f"{self.model}/{ref} ({led.label}): ta dioda nie ma źródła w katalogu, "
                    f"więc nie wolno twierdzić, że {state.state}")
            if state.state == LED_ON and led.is_rgb and state.colour is None:
                # Kolor diody RGB pochodzi z odczytu. ON bez koloru to
                # "świeci, nie wiem czym" - a kolor domyślny wyglądałby
                # jak odczyt, którego nie było.
                raise ValueError(
                    f"{self.model}/{ref} ({led.label}): dioda RGB w stanie ON musi mieć kolor "
                    f"odczytany z modułu")
            if state.state != LED_UNKNOWN and led.is_inferred and not state.inferred:
                # Dioda, której stan jest z natury wyliczany (TX/RX,
                # zasilane z szyny), nie może dostać stanu udającego odczyt.
                raise ValueError(
                    f"{self.model}/{ref} ({led.label}): stan tej diody jest wnioskowany - "
                    f"LedState musi mieć inferred=True")
        self._states = dict(states or {})
        self.update()

    def led_state(self, ref) -> LedState:
        """Stan, który NAPRAWDĘ zostanie narysowany - z uwzględnieniem
        utraty łączności i braku źródła. To jest to, co sprawdza test:
        stan diody, nie kolor piksela."""
        if self.panel is None:
            return LedState(LED_UNKNOWN, "model spoza katalogu - nie wiadomo, jak wygląda")
        led = next((l for l in self.panel.leds if l.ref == ref), None)
        if led is None:
            raise KeyError(f"{self.model}: front nie ma diody {ref!r}")
        if not led.has_source:
            return LedState(LED_UNKNOWN, f"{led.label}: ta dioda nie ma źródła")
        if self._link_ok is not True:
            return LedState(LED_UNKNOWN, f"{led.label}: moduł nie odpowiada")
        return self._states.get(ref, LedState(LED_UNKNOWN, f"{led.label}: brak odczytu"))

    def led_states(self) -> dict:
        if self.panel is None:
            return {}
        return {led.ref: self.led_state(led.ref) for led in self.panel.leds}

    def has_link(self) -> bool:
        return self._link_ok is True

    def is_placeholder(self) -> bool:
        return self.panel is None

    # --- rysowanie ----------------------------------------------------------

    def _caption(self) -> str:
        parts = [self.card_id or self.model]
        if self.card_id and self.model and self.model != self.card_id:
            parts.append(self.model)
        if self.unit_id is not None:
            parts.append(f"#{self.unit_id}")
        if self.bus:
            parts.append(self.bus)
        return "  ".join(parts)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        offline = self._link_ok is not True
        legend = self._legend_height()
        body = QRectF(0, 0, self.width() - 1, self.height() - 19 - legend)

        painter.setPen(QPen(QColor(90, 90, 95), 1) if not offline
                       else QPen(QColor(85, 75, 45), 1, Qt.PenStyle.DashLine))
        painter.setBrush(QColor(38, 38, 42) if not offline else QColor(22, 22, 24))
        painter.drawRoundedRect(body, 4, 4)

        font = QFont(self.font())
        font.setPointSize(_LABEL_POINT_SIZE)
        painter.setFont(font)

        if self.panel is None:
            self._paint_placeholder(painter, body)
        else:
            self._paint_groups(painter)
            for led in self.panel.leds:
                self._paint_led(painter, led)

        if offline:
            # W PRAWYM GÓRNYM ROGU, nie na środku: na środku napis leżał
            # na diodach i zasłaniał dokładnie to, o czym miał
            # powiedzieć, że jest nieznane.
            font = QFont(painter.font())
            font.setPointSize(_LABEL_POINT_SIZE + 1)
            font.setBold(True)
            painter.setFont(font)
            text = self.no_link_text()
            width = QFontMetricsF(painter.font()).horizontalAdvance(text) + 12
            badge = QRectF(body.right() - width - 6, body.top() + 6, width, 18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(58, 48, 20))
            painter.drawRoundedRect(badge, 3, 3)
            painter.setPen(QColor(240, 205, 95))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)

        # Font trzeba ustawić z powrotem: plakietka BRAK POŁĄCZENIA
        # rysuje się pogrubieniem, a bez tego podpis modułu bez
        # łączności był GRUBSZY niż podpis modułu, który odpowiada -
        # dokładnie odwrotnie, niż ma być.
        painter.setFont(self._label_font())
        painter.setPen(QColor(205, 205, 210) if not offline else QColor(150, 150, 155))
        painter.drawText(QRectF(0, self.height() - 18 - legend, self.width(), 17),
                         Qt.AlignmentFlag.AlignCenter, self._caption())

        if legend:
            font = QFont(self.font())
            font.setPointSize(_CHANNEL_POINT_SIZE)
            painter.setFont(font)
            painter.setPen(QColor(165, 165, 172) if not offline else QColor(125, 125, 132))
            painter.drawText(
                QRectF(2, self.height() - legend, self.width() - 4, legend),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.legend_text())
        painter.end()

    def legend_text(self) -> str:
        """Napisy, które nie zmieściły się przy diodach, ponumerowane
        tak samo jak znaczki na płytce - i dopisek o diodach
        wnioskowanych, z ich nazwami, żeby nikt nie wziął ich za odczyt."""
        overflow = self._overflow_leds()
        parts = [f"{number}\u2009{led.label}" for number, led in enumerate(overflow, 1)]
        inferred = self._inferred_leds()
        if inferred:
            # Dioda z legendy numerowanej jest tu swoim numerem, żeby nie
            # powtarzać długiego napisu dwa razy w jednej linii.
            names = ", ".join(f"({overflow.index(led) + 1})" if led in overflow else led.label
                              for led in inferred)
            parts.append(f"\u25cc {self.inferred_text()}: {names}")
        return "   ".join(parts)

    # Napis podmieniany przez program, który ma własne tłumaczenia -
    # shared/ nie ma dostępu do katalogu napisów ani runtime, ani Studia.
    _no_link_text = "NO LINK"
    _inferred_text = "inferred, not read"

    def inferred_text(self) -> str:
        return self._inferred_text

    def set_inferred_text(self, text):
        self._inferred_text = str(text)
        self.update()

    def no_link_text(self) -> str:
        return self._no_link_text

    def set_no_link_text(self, text):
        self._no_link_text = str(text)
        self.update()

    def _paint_placeholder(self, painter, body):
        painter.setPen(QPen(QColor(120, 120, 130), 1, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(body.adjusted(6, 6, -6, -6), 3, 3)
        painter.setPen(QColor(185, 185, 195))
        painter.drawText(body, Qt.AlignmentFlag.AlignCenter,
                         f"{self.model or '?'}\n{self.placeholder_text()}")

    _placeholder_text = "front unknown"

    def placeholder_text(self) -> str:
        return self._placeholder_text

    def set_placeholder_text(self, text):
        self._placeholder_text = str(text)
        self.update()

    def _label_width_px(self, led) -> float:
        """Ile miejsca na napis po prawej od diody STANU: do najbliższej
        diody w tym samym rzędzie, a jeśli takiej nie ma - do krawędzi
        płytki.

        Bez tego napisy sąsiednich diod nachodziły na siebie i rząd
        wejść czytało się jako kleks. Napis, którego nie da się
        przeczytać, nie jest opisem diody."""
        right = [other.x_mm for other in self.panel.leds
                 if other is not led and abs(other.y_mm - led.y_mm) < _LABEL_REACH_MM
                 and other.x_mm > led.x_mm]
        limit = min(right) if right else self.panel.width_mm
        return max(0.0, (limit - led.x_mm - LED_RADIUS_MM - 1.0) * self._SCALE)

    def _channel_groups(self) -> list:
        """Rzędy diod kanałowych, po jednym wpisie na rodzaj i rząd:
        `(prefiks, y_mm, x_mm pierwszej, pierwszy numer, ostatni numer)`.

        To jest sitodruk z płytki, policzony, a nie przepisany: "DI 1-8"
        nad rzędem, który NAPRAWDĘ niesie kanały 1-8. Przepisany napis
        przestałby się zgadzać przy pierwszej rewizji z inną liczbą
        diod i nikt by tego nie zauważył."""
        rows = {}
        for led in self.panel.leds:
            prefix = MC.led_source_kind(led)
            if not led.channel:
                continue
            key = (prefix, round(led.y_mm, 1))
            rows.setdefault(key, []).append(led)
        groups = []
        for (prefix, y_mm), leds in rows.items():
            leds.sort(key=lambda l: l.x_mm)
            # PRZERWA DZIELI RZĄD. Front SEC ma linie 1-12 po lewej
            # i 13-24 po prawej, w tych samych rzędach - jeden napis na
            # cały rząd ogłaszałby "LINIE 1-16" nad diodami 1-4 i 13-16.
            # Napis grupy jest policzony z płytki, nie przepisany, więc
            # musi też zobaczyć, gdzie płytka robi przerwę.
            block = [leds[0]]
            for previous, led in zip(leds, leds[1:]):
                if led.x_mm - previous.x_mm > _GROUP_GAP_MM:
                    groups.append(_group_of(prefix, y_mm, block))
                    block = []
                block.append(led)
            groups.append(_group_of(prefix, y_mm, block))
        return sorted(groups, key=lambda g: (g[1], g[2]))

    def _paint_groups(self, painter):
        font = QFont(painter.font())
        font.setPointSize(_GROUP_POINT_SIZE)
        painter.setFont(font)
        painter.setPen(QColor(205, 205, 210) if self._link_ok is True else QColor(140, 140, 148))
        for prefix, y_mm, x_mm, first, last in self._channel_groups():
            if not self._room_above(x_mm, y_mm):
                # Dwa rzędy RGB dzieli 8 mm, a numer kanału pod górnym
                # i napis nad dolnym zajmują razem więcej. Napis, który
                # wylądowałby na cyfrach, jest pomijany - numery pod
                # diodami i tak mówią, które to kanały. Lepiej mniej
                # napisów niż dwa na sobie.
                continue
            caption = prefix if first == last else f"{prefix} {first}-{last}"
            painter.drawText(
                QRectF(x_mm * self._SCALE - 4,
                       (y_mm - LED_RADIUS_MM) * self._SCALE - 13, 120, 12),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, caption)

    # Ile pionowo zajmuje dioda z numerem pod spodem i ile napis grupy
    # nad rzędem - w milimetrach, bo tak opisany jest front.
    _NUMBER_REACH_MM = 4.6
    _GROUP_REACH_MM = 5.2

    def _room_above(self, x_mm, y_mm) -> bool:
        wanted = y_mm - LED_RADIUS_MM - self._GROUP_REACH_MM
        for led in self.panel.leds:
            if led.y_mm >= y_mm or abs(led.x_mm - x_mm) > 20.0:
                continue
            if led.y_mm + self._NUMBER_REACH_MM > wanted:
                return False
        return True

    def _paint_led(self, painter, led):
        state = self.led_state(led.ref)
        centre = QPointF(led.x_mm * self._SCALE, led.y_mm * self._SCALE)
        radius = LED_RADIUS_MM * self._SCALE

        if state.state == LED_UNKNOWN:
            # Trzeci wygląd: wypełnienie w kolorze "nie wiadomo" plus
            # znak zapytania. Celowo NIE ciemniejszy odcień koloru diody -
            # odróżnienie od zgaszonej nie może zależeć od jasności
            # monitora ani od tego, czy ktoś ma włączony tryb nocny.
            painter.setBrush(_UNKNOWN_FILL)
            painter.setPen(QPen(_UNKNOWN_MARK, 1))
            painter.drawEllipse(centre, radius, radius)
            mark = QFont(painter.font())
            mark.setPointSize(max(6, int(radius)))
            mark.setBold(True)
            painter.setFont(mark)
            painter.setPen(_UNKNOWN_MARK)
            painter.drawText(QRectF(centre.x() - radius, centre.y() - radius, radius * 2, radius * 2),
                             Qt.AlignmentFlag.AlignCenter, "?")
        else:
            if state.state == LED_ON and state.colour is not None:
                # Kolor ODCZYTANY z modułu - jedyna droga, którą dioda
                # RGB dostaje kolor na ekranie.
                fill = QColor(*state.colour)
            elif led.is_rgb:
                fill = _RGB_DARK
            else:
                palette = _LIT if state.state == LED_ON else _DARK
                fill = palette.get(led.color, palette["UNKNOWN"])
            painter.setBrush(fill)
            painter.setPen(QPen(QColor(20, 20, 20), 1))
            painter.drawEllipse(centre, radius, radius)
            if state.inferred:
                # Wnioskowane: przerywana obwódka. Ma być widać, że to
                # wyliczenie sterownika, nie odczyt z modułu.
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(_INFERRED_RING, 1, Qt.PenStyle.DashLine))
                painter.drawEllipse(centre, radius + 1.5, radius + 1.5)

        painter.setPen(QColor(190, 190, 200) if self._link_ok is True else QColor(130, 130, 140))
        if led.channel:
            # Sam numer, POD diodą - tak jak cyfra na sitodruku. Pełna
            # nazwa ("DI 5") obok każdej diody nie mieści się w rozstawie
            # 3,8 mm i zamienia rząd w kleks; rodzaj mówi napis grupy.
            font = QFont(painter.font())
            font.setPointSize(_CHANNEL_POINT_SIZE)
            painter.setFont(font)
            painter.drawText(
                QRectF(centre.x() - radius * 2, centre.y() + radius, radius * 4, 11),
                Qt.AlignmentFlag.AlignCenter, str(led.channel))
        elif led in self._overflow_leds():
            font = QFont(painter.font())
            font.setPointSize(_CHANNEL_POINT_SIZE)
            painter.setFont(font)
            number = self._overflow_leds().index(led) + 1
            painter.drawText(
                QRectF(centre.x() + radius, centre.y() - radius - 9, 14, 11),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, str(number))
        else:
            painter.setFont(self._label_font())
            painter.drawText(
                QRectF(centre.x() + radius + 2, centre.y() - 7, self._label_width_px(led), 14),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, led.label)

    # --- interakcja (tylko nawigacja) ---------------------------------------

    def mouseReleaseEvent(self, event):
        """Kliknięcie prowadzi do diagnostyki modułu. Nie steruje niczym
        i nie da się kliknąć pojedynczej diody - widok jest do oglądania."""
        if event.button() == Qt.MouseButton.LeftButton and self.card_id:
            self.clicked.emit(self.card_id)
        super().mouseReleaseEvent(event)

    def event(self, event):
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.ToolTip and self.panel is not None:
            self.setToolTip(self.tooltip_text())
        return super().event(event)

    def tooltip_text(self) -> str:
        if self.panel is None:
            return f"{self.card_id or self.model}: {self.placeholder_text()}"
        unknown = [s.detail for s in self.led_states().values()
                   if s.state == LED_UNKNOWN and s.detail]
        head = f"{self._caption()} — {self.panel.board} rev. {self.panel.revision}"
        if not unknown:
            return head
        return head + "\n" + "\n".join(sorted(set(unknown))[:6])


def device_rows(cards):
    """Układ widoku sieci urządzeń: `[(magistrala, [karty...])]`.

    CORE zawsze pierwszy i wspólny dla obu magistral, więc nie jest
    w żadnym rzędzie - rzędy to same moduły. Dalej rosnąco po adresie
    Modbus: im mniejszy adres, tym bliżej CORE.

    DWA RZĘDY, bo adres 3 może istnieć i na A, i na B - jeden rząd
    posortowany po adresie byłby niejednoznaczny i dwa różne moduły
    stałyby obok siebie, wyglądając jak jeden ciąg. Magistrali, której
    projekt nie używa, nie pokazujemy wcale.

    Karta bez adresu idzie na koniec swojego rzędu: nie ma czym
    sortować, a udawanie adresu 0 postawiłoby ją przed wszystkimi.
    """
    buses = {}
    for card in cards or ():
        bus = str(_get(card, "bus", "A") or "A").upper()
        buses.setdefault(bus, []).append(card)
    rows = []
    for bus in sorted(buses):
        ordered = sorted(buses[bus],
                         key=lambda c: (_get(c, "modbus_unit_id") is None,
                                        _get(c, "modbus_unit_id") or 0,
                                        str(_get(c, "id", ""))))
        rows.append((bus, ordered))
    return rows


def _get(card, name, default=None):
    if isinstance(card, dict):
        return card.get(name, default)
    return getattr(card, name, default)


def _word(source, address):
    for key in (address, str(address)):
        if key in source:
            try:
                return int(source[key])
            except (TypeError, ValueError):
                return None
    return None


def _colour_state(label, colours, slot, detail="") -> LedState:
    """ON w odczytanym kolorze, OFF gdy moduł zgłasza poziom 0, „nie
    wiadomo" gdy tego slotu w odczycie nie ma."""
    entry = colours.get(slot) if colours else None
    if entry is None:
        return LedState(LED_UNKNOWN, f"{label}: moduł nie zgłosił koloru tej diody")
    red, green, blue, level = (int(v) for v in entry)
    if level <= 0:
        return LedState(LED_OFF, detail)
    note = f"poziom {level}/255"
    return LedState(LED_ON, f"{detail}; {note}" if detail else f"{label}: {note}",
                    colour=(red, green, blue))


def led_states_from_module(model, image=None, voltages=None, leds=None, traffic=None) -> dict:
    """`{oznaczenie: LedState}` z tego, co moduł NAPRAWDĘ zgłosił.

    `image` to `{adres: wartość}` z bloku OBRAZ, `voltages` to samo
    z bloku NAPIĘCIA (700-704), `leds` to zdekodowany OBRAZ DIOD
    (`module_catalog.decode_led_image`: słowo stanu diod i kolor każdej
    diody kolorowej, tak jak moduł ją w tej chwili wysterował), `traffic`
    to `{"tx": bool|None, "rx": bool|None}` - czy sterownik w ostatnim
    obiegu wysłał ramkę do tego modułu i czy dostał odpowiedź.

    Rejestru, którego W SŁOWNIKU NIE MA, nie zgadujemy - odpowiednia
    dioda zostaje „nie wiadomo". To jest różnica między „moduł odpowiedział,
    że wejście jest zgaszone" a „nie dostaliśmy tego rejestru", i cały
    etap stoi na tym, żeby jej nie zgubić: `dict.get(address, 0)`
    zamieniłoby brak odpowiedzi w spokojny front.

    Kolor diody RGB pochodzi WYŁĄCZNIE z `leds` - reguła, którą sterownik
    wysłał do modułu, nie jest tu nawet argumentem. Gdy moduł nie zgłasza
    obrazu diod, każda dioda kolorowa jest „nie wiadomo".
    """
    panel = MC.front_panel(model)
    if panel is None:
        return {}
    image = image or {}
    voltages = voltages or {}
    traffic = traffic or {}
    colours = (leds or {}).get("colours") if isinstance(leds, dict) else None
    led_word = (leds or {}).get("status") if isinstance(leds, dict) else None
    states = {}

    status = _word(image, MC.IMAGE_STATUS)
    for led in panel.leds:
        kind, index = MC.led_source_kind(led), MC.led_source_index(led)
        if not led.has_source:
            states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: ta dioda nie ma źródła")
            continue
        if kind == "LEDBIT":
            if led_word is None:
                states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: moduł nie zgłasza obrazu diod")
            else:
                states[led.ref] = LedState(LED_ON if int(led_word) & (1 << index) else LED_OFF)
        elif kind in ("DI", "DO"):
            address = MC.IMAGE_DI if kind == "DI" else MC.IMAGE_DO_MEASURED
            value = _word(image, address)
            states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: brak obrazu {kind}")
                               if value is None else
                               LedState(LED_ON if value & (1 << (index - 1)) else LED_OFF))
        elif kind == "AI":
            # Kolor z obrazu diod; stan wejścia z obrazu modułu idzie
            # tylko do podpowiedzi, żeby było wiadomo, CZEMU dioda
            # świeci tak, a nie inaczej.
            value = _word(image, MC.IMAGE_AI_STATUS_BASE + index - 1)
            detail = "" if value in (None, MC.AI_STATUS_OK) else (
                f"{led.label}: stan {MC.AI_STATUS_NAMES.get(value, value)}")
            states[led.ref] = _colour_state(led.label, colours, MC.led_image_slot(led), detail)
        elif kind == "LINE":
            value = _word(image, MC.IMAGE_SEC_LINE_STATE_BASE + index - 1)
            detail = "" if value in (None, MC.SEC_STATE_SECURE) else (
                f"{led.label}: {MC.SEC_STATE_NAMES.get(value, value)}")
            states[led.ref] = _colour_state(led.label, colours, MC.led_image_slot(led), detail)
        elif kind == "RGB":
            states[led.ref] = _colour_state(led.label, colours, MC.led_image_slot(led))
        elif kind == "TRAFFIC":
            # Ruch na magistrali WEDŁUG ODPYTYWANIA. Prawdziwa dioda miga
            # z każdą ramką; tu jest "był ruch w ostatnim obiegu" i tak
            # jest to opisane - wnioskowane, nie odczytane.
            value = traffic.get("tx" if index == 0 else "rx")
            states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: sterownik nie podał ruchu na magistrali")
                               if value is None else
                               LedState(LED_ON if value else LED_OFF,
                                        f"{led.label}: ruch na magistrali wg odpytywania", inferred=True))
        elif kind == "WIRED":
            if index == 0:
                value = _word(voltages, MC.VOLTAGE_24V)
                states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: brak odczytu napięcia")
                                   if value is None else
                                   LedState(LED_ON if value > 0 else LED_OFF,
                                            f"{led.label}: z pomiaru 24 V w module ({value} mV)", inferred=True))
            elif index == 1:
                # Moduł z odwróconym 24 V nie ma zasilania i nie odpowiada;
                # odpowiedział - więc polaryzacja jest dobra.
                states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: brak obrazu modułu")
                                   if status is None else
                                   LedState(LED_OFF, f"{led.label}: moduł odpowiada, więc zasilanie jest podłączone dobrze",
                                            inferred=True))
            else:
                states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: brak słowa stanu")
                                   if status is None else
                                   LedState(LED_ON if status & (MC.STATUS_COM_A_REVERSED | MC.STATUS_COM_B_REVERSED)
                                            else LED_OFF,
                                            f"{led.label}: z bitów odwróconego COM w słowie stanu", inferred=True))
        else:
            states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: nieznane źródło {led.source}")
    return states


def led_states_for_core(image) -> dict:
    """`{oznaczenie: LedState}` frontu CORE z tego, co usługa płyty
    ODCZYTAŁA z powrotem (`CoreBoardService.led_image()`):

      kicking   czy WD_KICK pracuje; gdy nie, płytka przejmuje diody
                (gasi systemowe, zapala ALARM) i EPW OS nie wie, co świeci
      leds      {NET, ALARM, STUDIO, TEMP, BUS_A, BUS_B: bool} ODCZYTANE
                z pinów, albo None, gdy odczyt się nie udał
      rgb       {1..4: (r, g, b, jasność)} ODCZYTANE z LP5012, albo None
      v24_ok / v5_ok   pomiary szyn w normie (None = brak pomiaru)
      power_ok  PWR_OK (None = nie wiadomo)
      traffic   {"A": {"tx", "rx"}, "B": {...}} z odpytywania magistral

    Diody CORE sterowane z EPW OS pokazują to, co ODCZYTANO z pinu i z
    układu, nie to, co usługa chciała ustawić - rozjazd jest informacją."""
    panel = MC.front_panel(MC.FRONT_CORE)
    image = image or {}
    kicking = image.get("kicking")
    leds = image.get("leds") if isinstance(image.get("leds"), dict) else None
    rgb = image.get("rgb") if isinstance(image.get("rgb"), dict) else None
    traffic = image.get("traffic") or {}
    states = {}
    for led in panel.leds:
        kind, index = MC.led_source_kind(led), MC.led_source_index(led)
        if kind == "CORELED":
            name = MC.CORE_LED_NAMES[index]
            if kicking is not True:
                states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: watchdog nie kopie - diody przejęła płytka")
            elif leds is None or leds.get(name) is None:
                states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: odczyt pinu się nie udał")
            else:
                states[led.ref] = LedState(LED_ON if leds[name] else LED_OFF)
        elif kind == "RGB":
            if kicking is not True:
                states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: watchdog nie kopie - LP5012 bez zasilania")
            elif rgb is None or rgb.get(index) is None:
                states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: odczyt z LP5012 się nie udał")
            else:
                states[led.ref] = _colour_state(led.label, {index: rgb[index]}, index)
        elif kind == "TRAFFIC":
            bus, which = ("A", "B")[index // 2], ("tx", "rx")[index % 2]
            value = (traffic.get(bus) or {}).get(which)
            states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: magistrala {bus} nie pracuje")
                               if value is None else
                               LedState(LED_ON if value else LED_OFF,
                                        f"{led.label}: ruch na magistrali {bus} wg odpytywania", inferred=True))
        elif kind == "COREWIRED":
            if index == 0:
                states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: stan watchdoga nieznany")
                                   if kicking is None else
                                   LedState(LED_ON if kicking else LED_OFF,
                                            f"{led.label}: z faktu, że WD_KICK {'pracuje' if kicking else 'ustał'}",
                                            inferred=True))
            elif index in (1, 2):
                ok = image.get("v24_ok" if index == 1 else "v5_ok")
                states[led.ref] = (LedState(LED_UNKNOWN, f"{led.label}: brak pomiaru szyny")
                                   if ok is None else
                                   LedState(LED_ON if ok else LED_OFF, f"{led.label}: z pomiaru szyny na płycie",
                                            inferred=True))
            else:
                power_ok = image.get("power_ok")
                states[led.ref] = (LedState(LED_OFF, f"{led.label}: 24 V obecne (PWR_OK), więc podłączone dobrze",
                                            inferred=True)
                                   if power_ok is True else
                                   LedState(LED_UNKNOWN, f"{led.label}: brak 24 V albo brak odczytu PWR_OK"))
        else:
            states[led.ref] = LedState(LED_UNKNOWN, f"{led.label}: nieznane źródło {led.source}")
    return states
