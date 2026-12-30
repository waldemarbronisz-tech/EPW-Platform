"""Device network — fronty wszystkich skonfigurowanych urządzeń.

Etap H. Zastępuje dotychczasową Topologię systemu. Moduł obecny
w sieci Modbus świeci diodami jak w rzeczywistości; moduł dodany do
projektu, ale nieodpowiadający, jest wyszarzony z napisem BRAK
POŁĄCZENIA, a WSZYSTKIE jego diody są w stanie „nie wiadomo" — nie
zgaszone. Rysowaniem zajmuje się `shared/front_view.py`, ta sama
implementacja, której używa Studio; tutaj jest tylko układ strony
i podłączenie do danych sterownika.

Strona jest TYLKO DO OGLĄDANIA. Żadnego sterowania, żadnego klikania
diod — kliknięcie modułu prowadzi do jego diagnostyki i tyle.

Źródłem listy urządzeń jest PROJEKT — to samo źródło co drzewko
i płótno z etapu A, nie trzecia lista.

Rozszerzenie etapu H: diody świecą TYM, CO MODUŁ ZGŁOSIŁ. Strona bierze
od sterownika odczyty (`module_images(card_id)`: obraz modułu, napięcia,
obraz diod z kolorami, ruch na magistrali) i od usługi płyty CORE
odczyt pinów i układu LP5012 (`core_image()`), a `shared.front_view`
zamienia je na stany diod. Reguła wysłana do modułu nie jest tu nigdzie
argumentem - kolor na ekranie pochodzi z odczytu albo go nie ma.
"""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from epw_os.core.device_manager import DeviceStatus
from epw_os.core.tag_manager import TagQuality
from epw_os.gui.pages.topology_model import build_topology
from epw_os.i18n import tr
from shared import module_catalog as MC
from shared.front_view import (
    LED_OFF, LED_ON, LedState, ModuleFrontWidget, device_rows,
    led_states_for_core, led_states_from_module,
)

CORE_CARD_ID = "CORE"
REFRESH_PERIOD_MS = 1000     # odpytywanie idzie 2-3 razy na sekundę; raz na sekundę nadąża za tym, co widać


class PageDeviceNetwork(QWidget):
    """`project_manager` daje listę kart; `tag_manager` i `device_manager`
    są opcjonalne — bez nich każdy moduł jest „nie wiadomo", co jest
    prawdą o stronie otwartej bez działającego sterownika."""

    module_selected = Signal(str)

    def __init__(self, project_manager=None, tag_manager=None, device_manager=None, parent=None,
                 module_images=None, core_image=None, refresh_period_ms=REFRESH_PERIOD_MS):
        super().__init__(parent)
        self.project_manager = project_manager
        self.tag_manager = tag_manager
        self.device_manager = device_manager
        # `module_images(card_id)` -> odczyty modułu (EPWCore.module_led_image),
        # `core_image()` -> odczyt diod płyty CORE (EPWCore.core_led_image).
        # Bez nich: moduły tylko z tagów DI/DO, CORE cały "nie wiadomo".
        self._module_images = module_images if callable(module_images) else None
        self._core_image = core_image if callable(core_image) else None
        self._fronts = {}          # card id -> ModuleFrontWidget
        self._timer = QTimer(self)
        self._timer.setInterval(int(refresh_period_ms))
        self._timer.timeout.connect(self.refresh)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        title = QLabel(tr("nav.device_network"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("PageHeader")
        outer.addWidget(title)

        self.lbl_empty = QLabel(tr("pages.device_network.no_modules"))
        self.lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty.setVisible(False)
        outer.addWidget(self.lbl_empty)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._body = QWidget()
        self._rows = QVBoxLayout(self._body)
        self._rows.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(self._body)
        outer.addWidget(scroll, 1)

        self.rebuild()
        if refresh_period_ms and refresh_period_ms > 0:
            self._timer.start()

    # --- dane ---------------------------------------------------------------

    def cards(self) -> list:
        """Karty z projektu, po jednej na KARTĘ - przez `build_topology`,
        ten sam czytnik, z którego korzystało drzewko po etapie A.

        `config["devices"]` niesie jeden wpis na kartę I RODZAJ KANAŁU,
        więc front rysowany z tej listy wprost pojawiłby się dwa razy
        dla karty z DI i AI. Drugi czytnik tej samej listy to dokładnie
        ta rozjeżdżająca się para ścieżek, którą etap A tu zlikwidował -
        dlatego ta strona nie ma własnego.
        """
        config = getattr(self.project_manager, "config", None) or {}
        return build_topology(config.get("devices") or []).all_cards()

    def _module_is_online(self, card_id) -> bool:
        """Czy moduł odpowiada - wprost z rejestru urządzeń sterownika.

        Bez menedżera urządzeń odpowiedź brzmi „nie wiem", a nie „tak":
        strona otwarta bez działającego sterownika nie ma prawa zapalić
        ani jednej diody. Tu i tylko tu rozstrzyga się napis BRAK
        POŁĄCZENIA, bo `ModuleFrontWidget.set_link(False)` sam z siebie
        zamienia KAŻDĄ diodę modułu w „nie wiadomo".
        """
        devices = getattr(self.device_manager, "devices", None)
        if not isinstance(devices, dict):
            return False
        record = devices.get(card_id)
        if not isinstance(record, dict):
            return False
        return record.get("status") == DeviceStatus.ONLINE

    def _states_from_tags(self, front) -> dict:
        """Stany diod, które MAMY czym potwierdzić dzisiaj.

        Wejścia i wyjścia dwustanowe mają swoje tagi (`ADA1.DI.5`) -
        sterownik je odpytuje i zapisuje, więc dioda DI/DO ma prawdziwe
        źródło już teraz. Diody kanałów analogowych, linii SEC, napięć
        i RGB czekają na OBRAZ modułu (blok 1000+) i na pętlę, która go
        czyta - dlatego ich tu nie ma i zostają „nie wiadomo".

        Diody, której tagu nie ma albo którego jakość nie jest GOOD, NIE
        WPISUJEMY do słownika: brak wpisu to „nie wiadomo", a wpisanie
        `LED_OFF` byłoby twierdzeniem, że prawdziwa dioda jest zgaszona.
        """
        states = {}
        if front.panel is None or self.tag_manager is None:
            return states
        reader = getattr(self.tag_manager, "get_tag", None)
        if not callable(reader):
            return states
        for led in front.panel.leds:
            kind = MC.led_source_kind(led)
            if kind not in ("DI", "DO"):
                continue
            index = MC.led_source_index(led)
            if index is None:
                continue
            tag = reader(f"{front.card_id}.{kind}.{index}")
            if tag is None or getattr(tag, "quality", None) is not TagQuality.GOOD:
                continue
            states[led.ref] = LedState(LED_ON if tag.value else LED_OFF)
        return states

    # --- układ ---------------------------------------------------------------

    def rebuild(self):
        """Przebudowuje widok z projektu. CORE zawsze pierwszy i wspólny
        dla obu magistral; dalej moduły rosnąco po adresie, w podziale na
        magistrale A i B. Magistrali, której projekt nie używa, nie
        pokazujemy wcale."""
        while self._rows.count():
            item = self._rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
        self._fronts.clear()

        cards = self.cards()
        self.lbl_empty.setVisible(not cards)

        core_row = QHBoxLayout()
        core = self._front(CORE_CARD_ID, "CORE", None, "")
        core_row.addWidget(core)
        core_row.addStretch()
        holder = QWidget()
        holder.setLayout(core_row)
        self._rows.addWidget(holder)

        for bus, bus_cards in device_rows(cards):
            label = QLabel(tr("pages.device_network.bus", bus=bus))
            self._rows.addWidget(label)
            row = QHBoxLayout()
            for card in bus_cards:
                row.addWidget(self._front(card.card_id, card.model,
                                          card.unit_id, card.bus))
            row.addStretch()
            container = QWidget()
            container.setLayout(row)
            container.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self._rows.addWidget(container)

        self.refresh()

    def _front(self, card_id, model, unit_id, bus) -> ModuleFrontWidget:
        widget = ModuleFrontWidget(model, card_id=card_id, unit_id=unit_id, bus=bus)
        widget.set_no_link_text(tr("pages.device_network.no_link"))
        widget.set_placeholder_text(tr("pages.device_network.front_unknown"))
        widget.set_inferred_text(tr("pages.device_network.inferred"))
        widget.clicked.connect(self.module_selected)
        self._fronts[card_id] = widget
        return widget

    # --- odświeżanie ---------------------------------------------------------

    def _states_from_readings(self, front) -> dict:
        """Stany diod z ODCZYTÓW sterownika: obraz modułu, napięcia,
        obraz diod (kolor, jaki moduł w tej chwili wyświetla) i ruch na
        magistrali. Pusty słownik, gdy sterownik nie ma odczytu - wtedy
        zostają tagi DI/DO i reszta jest "nie wiadomo"."""
        if self._module_images is None or front.panel is None:
            return {}
        report = self._module_images(front.card_id)
        if not isinstance(report, dict):
            return {}
        return led_states_from_module(front.model, image=report.get("image"), voltages=report.get("voltages"),
                                      leds=report.get("leds"), traffic=report.get("traffic"))

    def refresh(self, *_):
        for card_id, widget in self._fronts.items():
            if card_id == CORE_CARD_ID:
                # Front CORE z ODCZYTU usługi płyty: piny diod i układ
                # LP5012 czytane z powrotem, nie to, co usługa chciała
                # ustawić. Bez płyty (None) cały front zostaje "nie
                # wiadomo" - prawda o sterowniku bez CORE01 pod spodem.
                image = self._core_image() if self._core_image is not None else None
                if not isinstance(image, dict):
                    widget.set_link(False)
                    continue
                widget.set_link(True)
                widget.set_states(led_states_for_core(image))
                continue
            online = self._module_is_online(card_id)
            widget.set_link(online)
            if not online or widget.is_placeholder():
                continue
            states = self._states_from_tags(widget)
            states.update(self._states_from_readings(widget))
            widget.set_states(states)

    # --- to, czego pytają testy ----------------------------------------------

    def front_for(self, card_id) -> ModuleFrontWidget:
        return self._fronts.get(card_id)

    def module_ids_in_order(self) -> list:
        """Id modułów w kolejności rysowania, z CORE na początku -
        sprawdzalne bez oglądania pikseli."""
        return list(self._fronts)

    def led_state(self, card_id, ref) -> LedState:
        front = self._fronts.get(card_id)
        if front is None:
            raise KeyError(f"na tej stronie nie ma modułu {card_id!r}")
        return front.led_state(ref)
