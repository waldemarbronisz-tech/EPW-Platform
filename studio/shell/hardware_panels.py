"""Etap D - the hardware of the installation, configured in Studio.

Four panels for the KONFIGURACJA tree, all over the same two things
every other panel uses - the Project object (shared/project_format.py)
for what is CONFIGURED and the controller's REST API (controller_link.
ControllerLink) for what is HAPPENING:

  DeviceAssemblyPanel   "Konfiguracja zespołu urządzeń": the fronts of
                        every module as the controller sees them (the one
                        drawing implementation, shared/front_view.py, the
                        same as EPW OS's own Device network page), the
                        card registry (project_panels.CardsPanel,
                        embedded), one tab per catalogue model (ADA-16,
                        KARIS-8, ADA-SEC) with the module's settings and
                        the values DERIVED from the apparatuses shown as
                        derived (never editable here), the two RS-485
                        buses, and module discovery through the
                        controller.
  CoreBoardPanel        "Płyta CORE": CoreBoardConfig (thresholds, fan,
                        battery, the four RGB LED rules) and the board's
                        live picture - its front from what the pins and
                        the LP5012 READ BACK, its measurements, its alarms.
  ConnectPanel          "EPW Connect": third-party devices from profiles,
                        their addresses, their live readings.
  EnergyPanel           "Energia": the Energy Manager's sources, limits
                        and loads, validated by the RUNTIME'S OWN rules
                        (runtime_contracts.energy_check - no second table
                        of limits in Studio), and its live state.

Three rules, the same ones the rest of the platform keeps:

  * Studio CONFIGURES and WATCHES - it never commands. No button here
    sets an output, arms a zone or switches a load; the only writes to
    the controller are the discovery sweep (reads IDENT, writes nothing
    to any module) and the project itself, through the controller panel.
  * A value the controller derives from the project (a DO's pulse time
    from its apparatus, a KARIS input's mode from its signal type, a
    SEC terminal's type from its line) is SHOWN as derived and edited
    where it comes from. Two places to edit one thing is how the two
    drift apart.
  * What is not known is not drawn as known: a front without a reading
    is "nie wiadomo", a limit without the runtime's rules cannot be
    checked and the panel says so, a profile for a device nobody has
    documented does not exist here (BLOCKED - MISSING SOURCE).
"""
import json
import re
from dataclasses import asdict

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

from shared import module_catalog as MC
from shared.front_view import ModuleFrontWidget, device_rows, led_states_for_core, led_states_from_module
from studio.shell import runtime_contracts
from studio.shell.i18n import tr
from studio.shell.project_format import (
    BUS_A, BUS_B, Card, ConnectDevice, CoreBoardConfig, EnergyLoad, ModbusBusConfig, RgbEffect, RgbRule,
    connect_section, energy_section,
)
from studio.shell.project_panels import (
    CardsPanel, _GREY_READONLY_BG, _LIVE_BAD_BG, _LIVE_BG, _MISSING_MODBUS_BG, _id_prefix_for_model, _next_unique,
    _prep_table, _section_label, find_point_owner, sync_points_for_card,
)

MODEL_TABS = (MC.MODEL_ADA16, MC.MODEL_KARIS8, MC.MODEL_SEC)
SIGNAL_TYPES = ("", "0-10V", "4-20mA")
BUSES = (BUS_A, BUS_B)
CORE_CARD_ID = "CORE"
_WARN_BG = QColor("#FFF1B8")
_ERROR_BG = _MISSING_MODBUS_BG
_DERIVED_BG = _GREY_READONLY_BG
_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")
PROTOCOL_FIELDS = {
    "modbus": ("transport", "host", "tcp_port", "port", "unit"),
    "sunspec": ("transport", "host", "tcp_port", "port", "unit"),
    "rest": ("url", "timeout_s"),
    "mqtt": ("host", "port", "prefix"),
}


# --- small helpers -----------------------------------------------------------------------

def unit_id_range(model) -> tuple:
    """(lowest, highest) Modbus unit id a card of `model` may have: ADA
    Secure reads 1-7 from its DIP switches, the other catalogue modules
    answer 1-127, a first-generation card takes the whole Modbus range."""
    model = MC.normalize_model(model)
    if model == MC.MODEL_SEC:
        return MC.SEC_MIN_UNIT_ID, MC.SEC_MAX_UNIT_ID
    if MC.is_catalog_model(model):
        return MC.MIN_UNIT_ID, MC.MAX_UNIT_ID
    return 1, 247


def next_free_unit_id(project, bus, model, exclude_card=None):
    lo, hi = unit_id_range(model)
    used = {c.modbus_unit_id for c in project.cards
            if c is not exclude_card and c.modbus_unit_id is not None
            and str(getattr(c, "bus", BUS_A) or BUS_A).upper() == str(bus).upper()}
    for unit in range(lo, hi + 1):
        if unit not in used:
            return unit
    return None


def new_card_for_model(project, model, unit_id=None, bus=BUS_A) -> Card:
    """A card of a catalogue model with EXACTLY the channels the board
    carries (the catalogue's channel_kinds, never a guess), the next free
    address on its bus unless one is given, and an id suggested from the
    model. Appended to the project with its points born - the same
    sync_points_for_card() the card registry uses."""
    model = MC.normalize_model(model)
    spec = MC.module_spec(model)
    kinds = dict(spec.channel_kinds) if spec is not None else {}
    card_id = _next_unique({c.id for c in project.cards}, _id_prefix_for_model(model))
    card = Card(id=card_id, model=model, channel_kinds=kinds,
                modbus_unit_id=unit_id if unit_id is not None else next_free_unit_id(project, bus, model),
                bus=str(bus or BUS_A).upper())
    project.cards.append(card)
    sync_points_for_card(project, card)
    project.touch()
    return card


def _fmt_num(value) -> str:
    """Numbers for a cell: whole floats without a trailing .0, the rest
    with one decimal from 10 up and two below."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value == int(value) and abs(value) < 1e12:
            return str(int(value))
        return f"{value:.1f}" if abs(value) >= 10 else f"{value:.2f}"
    return str(value)


def _ro_item(text="", background=None, tooltip=""):
    item = QTableWidgetItem(str(text))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if background is not None:
        item.setBackground(background)
    if tooltip:
        item.setToolTip(tooltip)
    return item


def _spin(lo, hi, suffix="", step=1, width=None):
    spin = QSpinBox()
    spin.setRange(lo, hi)
    spin.setSingleStep(step)
    if suffix:
        spin.setSuffix(suffix)
    if width:
        spin.setFixedWidth(width)
    return spin


def _dspin(lo, hi, decimals=1, suffix=""):
    spin = QDoubleSpinBox()
    spin.setRange(lo, hi)
    spin.setDecimals(decimals)
    if suffix:
        spin.setSuffix(suffix)
    return spin


def _scrolled(parent_layout):
    """A scroll area filling `parent_layout`, returning the inner layout."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.setSpacing(10)
    scroll.setWidget(content)
    parent_layout.addWidget(scroll)
    return layout


# --- RGB rules ---------------------------------------------------------------------------

class _ColourEdit(QWidget):
    """#RRGGBB in a field plus a swatch that opens the colour dialog."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.edit = QLineEdit("#000000")
        self.edit.setFixedWidth(68)
        self.edit.setMaxLength(7)
        self.swatch = QPushButton()
        self.swatch.setFixedSize(20, 20)
        self.swatch.clicked.connect(self._pick)
        self.edit.editingFinished.connect(self._on_edit)
        layout.addWidget(self.edit)
        layout.addWidget(self.swatch)
        self._paint()

    def colour(self) -> tuple:
        value = QColor(self.edit.text().strip())
        if not value.isValid():
            value = QColor(0, 0, 0)
        return value.red(), value.green(), value.blue()

    def set_colour(self, red, green, blue):
        self.edit.blockSignals(True)
        self.edit.setText(QColor(int(red), int(green), int(blue)).name().upper())
        self.edit.blockSignals(False)
        self._paint()

    def _paint(self):
        r, g, b = self.colour()
        self.swatch.setStyleSheet(f"background: rgb({r},{g},{b}); border: 1px solid #404040;")

    def _on_edit(self):
        if not QColor(self.edit.text().strip()).isValid():
            self.set_colour(*self.colour())
        self._paint()
        self.changed.emit()

    def _pick(self):
        current = QColor(*self.colour())
        chosen = QColorDialog.getColor(current, self, tr("assembly.rgb_pick_colour"))
        if chosen.isValid():
            self.set_colour(chosen.red(), chosen.green(), chosen.blue())
            self.changed.emit()


class RgbRulesEditor(QWidget):
    """The RGB LED rules of a module or of the CORE board (project_format.
    RgbRule): per LED a BOOL tag and an effect for each of its two
    values - an empty tag means a constant effect (`on_true`). What the
    LED SHOWS is read back from the module (etap H) - this editor only
    writes the rule the controller will send."""

    changed = Signal()
    _COLS = ("led", "tag", "true_mode", "true_colour", "true_brightness", "true_period",
             "false_mode", "false_colour", "false_brightness", "false_period")

    def __init__(self, count=MC.RGB_COUNT, parent=None):
        super().__init__(parent)
        self._count = count
        self._loading = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        hint = QLabel(tr("assembly.rgb_hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QTableWidget(count, len(self._COLS))
        self.table.setHorizontalHeaderLabels([tr(f"assembly.rgb_col_{c}") for c in self._COLS])
        _prep_table(self.table)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._rows = []
        for n in range(count):
            self.table.setItem(n, 0, _ro_item(f"RGB{n + 1}", _DERIVED_BG))
            tag = QLineEdit()
            tag.setPlaceholderText(tr("assembly.rgb_tag_placeholder"))
            tag.editingFinished.connect(self._emit)
            self.table.setCellWidget(n, 1, tag)
            widgets = {"tag": tag}
            for side, base in (("true", 2), ("false", 6)):
                mode = QComboBox()
                for name in MC.RGB_MODES:
                    mode.addItem(tr(f"assembly.rgb_mode_{name.lower()}"), name)
                mode.currentIndexChanged.connect(self._emit)
                colour = _ColourEdit()
                colour.changed.connect(self._emit)
                brightness = _spin(0, 255, width=56)
                brightness.valueChanged.connect(self._emit)
                period = _spin(50, 60000, " ms", 50, width=84)
                period.valueChanged.connect(self._emit)
                for offset, widget in enumerate((mode, colour, brightness, period)):
                    self.table.setCellWidget(n, base + offset, widget)
                widgets[side] = (mode, colour, brightness, period)
            self._rows.append(widgets)
        self.table.setFixedHeight(self.table.horizontalHeader().height() + count * 30 + 4)
        layout.addWidget(self.table)

    def _emit(self, *_):
        if not self._loading:
            self.changed.emit()

    def set_rules(self, rules):
        self._loading = True
        try:
            for n, widgets in enumerate(self._rows):
                rule = rules[n] if n < len(rules or ()) else RgbRule()
                widgets["tag"].setText(rule.tag or "")
                for side in ("true", "false"):
                    effect = getattr(rule, f"on_{side}")
                    mode, colour, brightness, period = widgets[side]
                    index = mode.findData(str(effect.mode or "OFF").upper())
                    mode.setCurrentIndex(index if index >= 0 else 0)
                    colour.set_colour(effect.red, effect.green, effect.blue)
                    brightness.setValue(int(effect.brightness))
                    period.setValue(max(50, int(effect.period_ms or 1000)))
        finally:
            self._loading = False

    def rules(self) -> list:
        """Every LED row, trailing all-OFF rows dropped - a shorter list
        means "the rest stay off" in the file."""
        out = []
        for widgets in self._rows:
            effects = {}
            for side in ("true", "false"):
                mode, colour, brightness, period = widgets[side]
                r, g, b = colour.colour()
                effects[side] = RgbEffect(mode=mode.currentData(), red=r, green=g, blue=b,
                                          brightness=brightness.value(), period_ms=period.value())
            out.append(RgbRule(tag=widgets["tag"].text().strip(), on_true=effects["true"], on_false=effects["false"]))
        while out and out[-1].tag == "" and out[-1].on_true.mode == "OFF" and out[-1].on_false.mode == "OFF":
            out.pop()
        return out


# --- fronts strip ------------------------------------------------------------------------

class FrontsStrip(QWidget):
    """The installation as it stands in the cabinet: CORE first, then the
    modules of each bus in address order - the SAME ModuleFrontWidget and
    the same led_states_* functions as EPW OS's Device network page, so
    a LED here is what the controller READ, or "nie wiadomo". Without a
    live connection every front is "nie wiadomo" (set_link(None)): Studio
    off-line knows nothing about what is lit, and says so."""

    module_clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._row = QHBoxLayout(self._content)
        self._row.setContentsMargins(6, 4, 6, 4)
        self._row.setSpacing(14)
        self.scroll.setWidget(self._content)
        outer.addWidget(self.scroll)
        self.status_label = QLabel(tr("assembly.fronts_offline"))
        self.status_label.setWordWrap(True)
        outer.addWidget(self.status_label)
        self._fronts = {}
        self._models = {}

    def rebuild(self, cards):
        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._fronts, self._models = {}, {}
        self._add_front(CORE_CARD_ID, MC.FRONT_CORE, None, "")
        for bus, ordered in device_rows(cards):
            separator = QFrame()
            separator.setFrameShape(QFrame.Shape.VLine)
            self._row.addWidget(separator)
            bus_label = QLabel(tr("assembly.fronts_bus", bus=bus))
            self._row.addWidget(bus_label)
            for card in ordered:
                self._add_front(card.id, card.model, card.modbus_unit_id, bus)
        self._row.addStretch(1)
        height = max((w.minimumHeight() for w in self._fronts.values()), default=120)
        self.scroll.setFixedHeight(height + 28)

    def _add_front(self, card_id, model, unit_id, bus):
        widget = ModuleFrontWidget(model, card_id=card_id, unit_id=unit_id, bus=bus)
        widget.set_no_link_text(tr("assembly.fronts_no_link"))
        widget.set_placeholder_text(tr("assembly.fronts_unknown_front"))
        widget.set_inferred_text(tr("assembly.fronts_inferred"))
        widget.clicked.connect(self.module_clicked)
        self._row.addWidget(widget)
        self._fronts[card_id] = widget
        self._models[card_id] = model

    def front_for(self, card_id):
        return self._fronts.get(card_id)

    def module_ids_in_order(self) -> list:
        return list(self._fronts)

    def apply_offline(self, reason=""):
        for widget in self._fronts.values():
            widget.set_link(None)
            widget.set_states({})
        self.status_label.setText(tr("assembly.fronts_offline") if not reason else
                                  tr("assembly.fronts_failed", reason=reason))

    def apply_live(self, modules_body, core_body):
        """`modules_body` is GET /api/v1/modules (buses + modules, each with
        a "front": the driver's LED image - image words, voltages, the LED
        colours READ BACK from the module, bus traffic);
        `core_body` is GET /api/v1/core-board. What a report does not
        carry stays "nie wiadomo"."""
        modules = {}
        if isinstance(modules_body, dict):
            modules = {m.get("id"): m for m in modules_body.get("modules") or [] if isinstance(m, dict)}
        for card_id, widget in self._fronts.items():
            if card_id == CORE_CARD_ID:
                leds = (core_body or {}).get("leds") if isinstance(core_body, dict) else None
                if not isinstance(leds, dict) or not (core_body or {}).get("present"):
                    widget.set_link(False)
                    widget.set_states({})
                    continue
                widget.set_link(True)
                widget.set_states(led_states_for_core(_core_image_from_json(leds)))
                continue
            report = modules.get(card_id)
            front = report.get("front") if isinstance(report, dict) else None
            if not isinstance(front, dict):
                front = {}
            online = bool(report and report.get("online") and front.get("online", True))
            widget.set_link(online)
            if not online or widget.is_placeholder():
                widget.set_states({})
                continue
            widget.set_states(led_states_from_module(
                self._models.get(card_id), image=_int_keys(front.get("image")),
                voltages=_int_keys(front.get("voltages")), leds=_leds_from_json(front.get("leds")),
                traffic=front.get("traffic")))
        online_count = sum(1 for cid, w in self._fronts.items() if cid != CORE_CARD_ID and w.has_link())
        self.status_label.setText(tr("assembly.fronts_live", online=online_count, total=len(self._fronts) - 1))


def _int_keys(mapping):
    if not isinstance(mapping, dict):
        return None
    out = {}
    for key, value in mapping.items():
        try:
            out[int(key)] = value
        except (TypeError, ValueError):
            out[key] = value
    return out


def _leds_from_json(leds):
    """The decoded LED image after a JSON round trip: colour slots keyed
    by strings and colours as lists come back as ints and tuples."""
    if not isinstance(leds, dict):
        return None
    out = dict(leds)
    colours = leds.get("colours")
    if isinstance(colours, dict):
        out["colours"] = {int(k): tuple(v) if isinstance(v, (list, tuple)) else v for k, v in colours.items()}
    return out


def _core_image_from_json(leds):
    out = dict(leds)
    rgb = leds.get("rgb")
    if isinstance(rgb, dict):
        out["rgb"] = {int(k): (tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in rgb.items()}
    return out


# --- one tab per catalogue model -----------------------------------------------------------

_AI_MODE_KEYS = {MC.AI_MODE_OFF: "ai_mode_off", MC.AI_MODE_0_10V: "ai_mode_0_10v", MC.AI_MODE_4_20MA: "ai_mode_4_20ma"}
_LINK_LOSS_KEYS = {MC.LINK_LOSS_OFF: "link_loss_off", MC.LINK_LOSS_HOLD: "link_loss_hold", MC.LINK_LOSS_ON: "link_loss_on"}


def _lines_by_terminal(project, card) -> dict:
    """{terminal 1-24: Line} for the lines bound to this SEC card's DI
    points - the same binding module_catalog.settings_words() uses."""
    prefix = f"{card.id}.DI."
    out = {}
    for line in getattr(project, "lines", ()) or ():
        tag = str(getattr(line, "tag", "") or "")
        if tag.startswith(prefix):
            try:
                out[int(tag[len(prefix):])] = line
            except ValueError:
                continue
    return out


def _points_of(project, card, kind) -> dict:
    prefix = f"{card.id}.{kind}."
    out = {}
    for point in project.points:
        if point.address.startswith(prefix):
            try:
                out[int(point.address[len(prefix):])] = point
            except ValueError:
                continue
    return out


def karis_inputs_without_signal_type(project) -> list:
    """[(card id, channel, address)] for every KARIS-8 input whose point
    has no signal type: the module's AI mode for it is OFF, so the
    reading would be a silent nothing instead of a measurement. A project
    check (validate_project) and the KARIS tab both report it."""
    out = []
    for card in project.cards:
        if MC.normalize_model(card.model) != MC.MODEL_KARIS8:
            continue
        for channel, point in sorted(_points_of(project, card, "AI").items()):
            if not (point.signal_type or "").strip():
                out.append((card.id, channel, point.address))
    return out


class ModelTab(QWidget):
    """The modules of ONE catalogue model: pick one on the left, see and
    edit what is the module's own on the right - its address and bus,
    the settings the controller sends it (link-loss time, DI stretch,
    SEC outputs and jumper declarations), its four RGB LED rules - and
    see, as DERIVED and read-only, what the controller computes from the
    apparatuses and points: a DO's pulse time and link-loss state, an
    AI's mode, a SEC terminal's line type and zone, and the register
    words with their checksum. The signal type and filter of a KARIS
    input ARE edited here, because they are the point's own fields and
    this is where their effect (the module's AI mode) is visible."""

    def __init__(self, studio_window, model, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        self.model = model
        self.spec = MC.module_spec(model)
        self._loading = False
        self._card = None

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(_section_label(tr("assembly.modules_of_model", model=model)))
        self.card_list = QListWidget()
        self.card_list.currentRowChanged.connect(lambda _r: self._show_selected())
        left_layout.addWidget(self.card_list)
        self.add_button = QPushButton(tr("assembly.add_module", model=model))
        self.add_button.clicked.connect(self.add_module)
        left_layout.addWidget(self.add_button)
        self.empty_label = QLabel(tr("assembly.no_modules_of_model", model=model))
        self.empty_label.setWordWrap(True)
        left_layout.addWidget(self.empty_label)
        splitter.addWidget(left)

        right = QWidget()
        right_outer = QVBoxLayout(right)
        right_outer.setContentsMargins(0, 0, 0, 0)
        layout = _scrolled(right_outer)
        splitter.addWidget(right)
        splitter.setSizes([220, 760])

        module_box = QGroupBox(tr("assembly.module_heading"))
        form = QFormLayout(module_box)
        self.id_label = QLabel("")
        form.addRow(tr("assembly.module_id"), self.id_label)
        lo, hi = unit_id_range(model)
        self.unit_spin = _spin(lo, hi)
        self.unit_spin.setToolTip(tr("assembly.unit_range_tooltip", lo=lo, hi=hi))
        form.addRow(tr("assembly.module_unit", lo=lo, hi=hi), self.unit_spin)
        self.bus_combo = QComboBox()
        for bus in BUSES:
            self.bus_combo.addItem(tr("assembly.bus_name", bus=bus), bus)
        form.addRow(tr("assembly.module_bus"), self.bus_combo)
        self.revision_label = QLabel("")
        form.addRow(tr("assembly.module_revision"), self.revision_label)
        layout.addWidget(module_box)

        settings_box = QGroupBox(tr("assembly.settings_heading"))
        settings_form = QFormLayout(settings_box)
        self.link_loss_spin = _spin(0, 6_553_500, " ms", 100)
        self.link_loss_spin.setToolTip(tr("assembly.link_loss_tooltip"))
        settings_form.addRow(tr("assembly.link_loss"), self.link_loss_spin)
        self.link_loss_register_label = QLabel("")
        settings_form.addRow(tr("assembly.link_loss_register"), self.link_loss_register_label)
        self.di_stretch_spin = _spin(0, 65535, " ms", 10)
        if model == MC.MODEL_ADA16:
            settings_form.addRow(tr("assembly.di_stretch"), self.di_stretch_spin)
        else:
            self.di_stretch_spin.setVisible(False)
        self.sec_supply_checks, self.sec_sounder_checks = [], []
        if model == MC.MODEL_SEC:
            supply_row = QHBoxLayout()
            for n in range(MC.SEC_DETECTOR_SUPPLY_COUNT):
                check = QCheckBox(str(n + 1))
                check.toggled.connect(self._apply)
                supply_row.addWidget(check)
                self.sec_supply_checks.append(check)
            supply_row.addStretch(1)
            settings_form.addRow(tr("assembly.sec_detector_supply"), supply_row)
            sounder_row = QHBoxLayout()
            for n, key in enumerate(("sound", "light", "internal")):
                check = QCheckBox(tr(f"assembly.sec_sounder_{key}"))
                check.toggled.connect(self._apply)
                sounder_row.addWidget(check)
                self.sec_sounder_checks.append(check)
            sounder_row.addStretch(1)
            settings_form.addRow(tr("assembly.sec_sounders"), sounder_row)
            self.sec_warmup_spin = _spin(0, 3600, " s")
            self.sec_warmup_spin.valueChanged.connect(self._apply)
            settings_form.addRow(tr("assembly.sec_warmup"), self.sec_warmup_spin)
            self.sec_detector_volts = QComboBox()
            self.sec_sounder_volts = QComboBox()
            for combo in (self.sec_detector_volts, self.sec_sounder_volts):
                combo.addItem(tr("assembly.sec_volts_undeclared"), None)
                combo.addItem("12 V", 12)
                combo.addItem("24 V", 24)
                combo.currentIndexChanged.connect(self._apply)
            settings_form.addRow(tr("assembly.sec_detector_volts"), self.sec_detector_volts)
            settings_form.addRow(tr("assembly.sec_sounder_volts"), self.sec_sounder_volts)
            jumper_note = QLabel(tr("assembly.sec_jumper_note"))
            jumper_note.setWordWrap(True)
            settings_form.addRow("", jumper_note)
        layout.addWidget(settings_box)

        self.unit_spin.valueChanged.connect(self._apply)
        self.bus_combo.currentIndexChanged.connect(self._apply)
        self.link_loss_spin.valueChanged.connect(self._apply)
        self.di_stretch_spin.valueChanged.connect(self._apply)

        channels_box = QGroupBox(tr(f"assembly.channels_heading_{self._channel_key()}"))
        channels_layout = QVBoxLayout(channels_box)
        derived_note = QLabel(tr(f"assembly.channels_note_{self._channel_key()}"))
        derived_note.setWordWrap(True)
        channels_layout.addWidget(derived_note)
        self.channels_table = QTableWidget(0, len(self._channel_columns()))
        self.channels_table.setHorizontalHeaderLabels([tr(f"assembly.ch_col_{c}") for c in self._channel_columns()])
        _prep_table(self.channels_table)
        self.channels_table.verticalHeader().setVisible(False)
        self.channels_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.channels_table.horizontalHeader().setStretchLastSection(True)
        self.channels_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        channels_layout.addWidget(self.channels_table)
        self.channels_warning = QLabel("")
        self.channels_warning.setWordWrap(True)
        self.channels_warning.setStyleSheet("color: #A00000;")
        channels_layout.addWidget(self.channels_warning)
        layout.addWidget(channels_box)

        rgb_box = QGroupBox(tr("assembly.rgb_heading"))
        rgb_layout = QVBoxLayout(rgb_box)
        self.rgb_editor = RgbRulesEditor(MC.RGB_COUNT)
        self.rgb_editor.changed.connect(self._apply_rgb)
        rgb_layout.addWidget(self.rgb_editor)
        layout.addWidget(rgb_box)

        registers_box = QGroupBox(tr("assembly.registers_heading"))
        registers_layout = QVBoxLayout(registers_box)
        registers_note = QLabel(tr("assembly.registers_note"))
        registers_note.setWordWrap(True)
        registers_layout.addWidget(registers_note)
        self.crc_label = QLabel("")
        registers_layout.addWidget(self.crc_label)
        self.registers_table = QTableWidget(0, 2)
        self.registers_table.setHorizontalHeaderLabels([tr("assembly.reg_col_address"), tr("assembly.reg_col_value")])
        _prep_table(self.registers_table)
        self.registers_table.verticalHeader().setVisible(False)
        self.registers_table.horizontalHeader().setStretchLastSection(True)
        self.registers_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.registers_table.setMaximumHeight(220)
        registers_layout.addWidget(self.registers_table)
        layout.addWidget(registers_box)
        layout.addStretch(1)

        self.refresh()

    # -- what the table shows, per model ---------------------------------------------------

    def _channel_key(self) -> str:
        return {MC.MODEL_ADA16: "do", MC.MODEL_KARIS8: "ai", MC.MODEL_SEC: "line"}[self.model]

    def _channel_columns(self) -> tuple:
        if self.model == MC.MODEL_ADA16:
            return ("channel", "point", "description", "apparatus", "pulse_ms", "on_link_loss")
        if self.model == MC.MODEL_KARIS8:
            return ("channel", "point", "description", "signal_type", "filter_ms", "ai_mode")
        return ("channel", "point", "line", "line_type", "zone")

    # -- population ------------------------------------------------------------------------

    def cards(self) -> list:
        return [c for c in self._studio_window._project.cards if MC.normalize_model(c.model) == self.model]

    def refresh(self):
        current = self._card.id if self._card is not None else None
        self._loading = True
        self.card_list.clear()
        for card in self.cards():
            item = QListWidgetItem(self._card_caption(card))
            item.setData(Qt.ItemDataRole.UserRole, card.id)
            self.card_list.addItem(item)
        self._loading = False
        self.empty_label.setVisible(self.card_list.count() == 0)
        if self.card_list.count():
            row = 0
            for index in range(self.card_list.count()):
                if self.card_list.item(index).data(Qt.ItemDataRole.UserRole) == current:
                    row = index
            self.card_list.setCurrentRow(row)
        self._show_selected()

    @staticmethod
    def _card_caption(card) -> str:
        unit = "—" if card.modbus_unit_id is None else str(card.modbus_unit_id)
        return f"{card.id}   {tr('assembly.bus_short', bus=str(getattr(card, 'bus', BUS_A) or BUS_A))} / {unit}"

    def select_card(self, card_id: str):
        for index in range(self.card_list.count()):
            if self.card_list.item(index).data(Qt.ItemDataRole.UserRole) == card_id:
                self.card_list.setCurrentRow(index)
                return

    def selected_card(self):
        return self._card

    def _show_selected(self):
        if self._loading:
            return
        item = self.card_list.currentItem()
        card_id = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        project = self._studio_window._project
        self._card = next((c for c in project.cards if c.id == card_id), None)
        card = self._card
        enabled = card is not None
        for widget in (self.unit_spin, self.bus_combo, self.link_loss_spin, self.di_stretch_spin, self.rgb_editor):
            widget.setEnabled(enabled)
        for check in self.sec_supply_checks + self.sec_sounder_checks:
            check.setEnabled(enabled)
        self._loading = True
        try:
            if card is None:
                self.id_label.setText("")
                self.revision_label.setText("")
                self.channels_table.setRowCount(0)
                self.registers_table.setRowCount(0)
                self.crc_label.setText("")
                self.channels_warning.setText("")
                self.link_loss_register_label.setText("")
                return
            self.id_label.setText(card.id)
            lo, hi = unit_id_range(card.model)
            self.unit_spin.setValue(card.modbus_unit_id if card.modbus_unit_id is not None else lo)
            self.unit_spin.setStyleSheet("" if card.modbus_unit_id is not None else "background: #FDE2E2;")
            index = self.bus_combo.findData(str(getattr(card, "bus", BUS_A) or BUS_A).upper())
            self.bus_combo.setCurrentIndex(index if index >= 0 else 0)
            revision = self.spec.board_revision if self.spec is not None else None
            self.revision_label.setText(
                tr("assembly.revision_value", letter=MC.board_revision_letter(revision)) if revision else "—")
            self.link_loss_spin.setValue(int(card.link_loss_ms or 0))
            self.di_stretch_spin.setValue(int(card.di_stretch_ms or 0))
            if self.model == MC.MODEL_SEC:
                supplies = list(card.sec_detector_supply or [])
                for n, check in enumerate(self.sec_supply_checks):
                    check.setChecked(bool(supplies[n]) if n < len(supplies) else False)
                sounders = list(card.sec_sounders or [])
                for n, check in enumerate(self.sec_sounder_checks):
                    check.setChecked(bool(sounders[n]) if n < len(sounders) else False)
                self.sec_warmup_spin.setValue(int(card.sec_detector_warmup_s or 0))
                for combo, value in ((self.sec_detector_volts, card.sec_detector_volts),
                                     (self.sec_sounder_volts, card.sec_sounder_volts)):
                    idx = combo.findData(value)
                    combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.rgb_editor.set_rules(card.rgb or [])
            self._fill_derived(card)
        finally:
            self._loading = False

    def _fill_derived(self, card):
        project = self._studio_window._project
        self.link_loss_register_label.setText(
            tr("assembly.link_loss_register_value", value=MC.link_loss_register(card)))
        table = self.channels_table
        table.setRowCount(0)
        warnings = []
        if self.model == MC.MODEL_ADA16:
            outputs = _points_of(project, card, "DO")
            for channel in range(1, self.spec.do_count + 1):
                point = outputs.get(channel)
                row = table.rowCount()
                table.insertRow(row)
                table.setItem(row, 0, _ro_item(channel, _DERIVED_BG))
                if point is None:
                    table.setItem(row, 1, _ro_item(tr("assembly.ch_no_point"), _WARN_BG))
                    for col in range(2, 6):
                        table.setItem(row, col, _ro_item("", _DERIVED_BG))
                    continue
                owner = find_point_owner(project, point.address)
                pulse, on_loss = MC.do_output_settings(project, point)
                table.setItem(row, 1, _ro_item(point.address, _DERIVED_BG))
                table.setItem(row, 2, _ro_item(point.description or "", _DERIVED_BG))
                table.setItem(row, 3, _ro_item(owner.id if owner is not None else tr("assembly.ch_no_apparatus"),
                                               _DERIVED_BG))
                table.setItem(row, 4, _ro_item(tr("assembly.ch_level") if pulse == 0 else f"{pulse} ms", _DERIVED_BG,
                                               tr("assembly.ch_pulse_tooltip")))
                table.setItem(row, 5, _ro_item(tr(f"assembly.{_LINK_LOSS_KEYS[on_loss]}"), _DERIVED_BG,
                                               tr("assembly.ch_link_loss_tooltip")))
        elif self.model == MC.MODEL_KARIS8:
            inputs = _points_of(project, card, "AI")
            for channel in range(1, self.spec.ai_count + 1):
                point = inputs.get(channel)
                row = table.rowCount()
                table.insertRow(row)
                table.setItem(row, 0, _ro_item(channel, _DERIVED_BG))
                if point is None:
                    table.setItem(row, 1, _ro_item(tr("assembly.ch_no_point"), _WARN_BG))
                    for col in range(2, 6):
                        table.setItem(row, col, _ro_item("", _DERIVED_BG))
                    continue
                table.setItem(row, 1, _ro_item(point.address, _DERIVED_BG))
                table.setItem(row, 2, _ro_item(point.description or "", _DERIVED_BG))
                combo = QComboBox()
                for value in SIGNAL_TYPES:
                    combo.addItem(value if value else tr("assembly.signal_type_none"), value)
                idx = combo.findData(point.signal_type or "")
                combo.setCurrentIndex(idx if idx >= 0 else 0)
                combo.currentIndexChanged.connect(lambda _i, p=point, c=combo: self._set_signal_type(p, c))
                table.setCellWidget(row, 3, combo)
                filter_spin = _spin(0, 65535, " ms", 10)
                filter_spin.setValue(int(point.filter_ms or 0))
                filter_spin.valueChanged.connect(lambda v, p=point: self._set_filter(p, v))
                table.setCellWidget(row, 4, filter_spin)
                mode = MC.ai_mode(point)
                missing = not (point.signal_type or "").strip()
                table.setItem(row, 5, _ro_item(tr(f"assembly.{_AI_MODE_KEYS[mode]}"), _ERROR_BG if missing else _DERIVED_BG,
                                               tr("assembly.ai_mode_missing_tooltip") if missing else ""))
                if missing:
                    warnings.append(tr("assembly.ai_missing_signal_type", address=point.address))
        else:
            lines = _lines_by_terminal(project, card)
            points = _points_of(project, card, "DI")
            for terminal in range(1, MC.SEC_LINE_COUNT + 1):
                line = lines.get(terminal)
                point = points.get(terminal)
                row = table.rowCount()
                table.insertRow(row)
                table.setItem(row, 0, _ro_item(terminal, _DERIVED_BG))
                table.setItem(row, 1, _ro_item(point.address if point is not None else tr("assembly.ch_no_point"),
                                               _DERIVED_BG if point is not None else _WARN_BG))
                if line is None:
                    table.setItem(row, 2, _ro_item(tr("assembly.sec_no_line"), _DERIVED_BG))
                    table.setItem(row, 3, _ro_item(MC.SEC_LINE_TYPE_CODES[MC.SEC_LINE_NC], _DERIVED_BG,
                                                   tr("assembly.sec_unbound_tooltip")))
                    table.setItem(row, 4, _ro_item("0", _DERIVED_BG))
                    continue
                code = MC.sec_line_type(line)
                zone_number = MC.sec_zone_number(project, line.zone_id)
                zone = f"{line.zone_id} (#{zone_number})" if line.zone_id and zone_number else zone_number
                table.setItem(row, 2, _ro_item(f"{line.id} — {line.name}", _DERIVED_BG))
                table.setItem(row, 3, _ro_item(MC.SEC_LINE_TYPE_CODES[code], _DERIVED_BG))
                table.setItem(row, 4, _ro_item(str(zone), _DERIVED_BG if zone else _WARN_BG,
                                               "" if zone else tr("assembly.sec_zone_unassigned_tooltip")))
                if not zone:
                    warnings.append(tr("assembly.sec_line_without_zone", line=line.id, terminal=terminal))
        self.channels_warning.setText("\n".join(warnings))
        words = MC.settings_words(project, card)
        self.registers_table.setRowCount(0)
        for address in sorted(words):
            row = self.registers_table.rowCount()
            self.registers_table.insertRow(row)
            self.registers_table.setItem(row, 0, _ro_item(address, _DERIVED_BG))
            self.registers_table.setItem(row, 1, _ro_item(words[address], _DERIVED_BG))
        self.crc_label.setText(tr("assembly.registers_crc", crc=MC.settings_crc(words), count=len(words)))

    # -- edits -----------------------------------------------------------------------------

    def _changed(self):
        project = self._studio_window._project
        project.touch()
        self._studio_window._on_project_changed()

    def _apply(self, *_):
        if self._loading or self._card is None:
            return
        card = self._card
        project = self._studio_window._project
        unit = self.unit_spin.value()
        bus = self.bus_combo.currentData()
        clash = [c.id for c in project.cards if c is not card and c.modbus_unit_id == unit
                 and str(getattr(c, "bus", BUS_A) or BUS_A).upper() == bus]
        if clash:
            QMessageBox.warning(self, tr("cards.duplicate_modbus_unit_title"),
                                tr("assembly.duplicate_unit_on_bus", unit=unit, bus=bus, cards=", ".join(clash)))
            self._loading = True
            self.unit_spin.setValue(card.modbus_unit_id if card.modbus_unit_id is not None else unit)
            idx = self.bus_combo.findData(str(getattr(card, "bus", BUS_A) or BUS_A).upper())
            self.bus_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._loading = False
            return
        card.modbus_unit_id = unit
        card.bus = bus
        card.link_loss_ms = self.link_loss_spin.value()
        card.di_stretch_ms = self.di_stretch_spin.value()
        if self.model == MC.MODEL_SEC:
            card.sec_detector_supply = [c.isChecked() for c in self.sec_supply_checks]
            card.sec_sounders = [c.isChecked() for c in self.sec_sounder_checks]
            card.sec_detector_warmup_s = self.sec_warmup_spin.value()
            card.sec_detector_volts = self.sec_detector_volts.currentData()
            card.sec_sounder_volts = self.sec_sounder_volts.currentData()
        self.unit_spin.setStyleSheet("")
        self._changed()
        self._loading = True
        item = self.card_list.currentItem()
        if item is not None:
            item.setText(self._card_caption(card))
        self._loading = False
        self._fill_derived(card)

    def _apply_rgb(self):
        if self._loading or self._card is None:
            return
        self._card.rgb = self.rgb_editor.rules()
        self._changed()

    def _set_signal_type(self, point, combo):
        if self._loading:
            return
        point.signal_type = combo.currentData() or None
        self._changed()
        self._fill_derived(self._card)

    def _set_filter(self, point, value):
        if self._loading:
            return
        point.filter_ms = int(value) if value else None
        self._changed()
        self._fill_derived(self._card)

    def add_module(self):
        project = self._studio_window._project
        bus = self.bus_combo.currentData() if self._card is not None else BUS_A
        card = new_card_for_model(project, self.model, bus=bus or BUS_A)
        self._studio_window._on_project_changed()
        self.refresh()
        self.select_card(card.id)
        return card


# --- the two buses ------------------------------------------------------------------------

class _BusForm(QGroupBox):
    """One RS-485 / TCP bus (project_format.ModbusBusConfig) - exactly the
    fields the controller's driver reads (modbus_driver.py: transport,
    port, baud_rate, parity, data_bits, stop_bits for RTU; host, tcp_port
    for TCP). Nothing the driver does not use is offered."""

    changed = Signal()

    def __init__(self, bus_name, parent=None):
        super().__init__(tr("assembly.bus_heading", bus=bus_name), parent)
        self.bus_name = bus_name
        self._loading = False
        form = QFormLayout(self)
        note = QLabel(tr(f"assembly.bus_note_{bus_name.lower()}"))
        note.setWordWrap(True)
        form.addRow(note)
        self.transport_combo = QComboBox()
        self.transport_combo.addItem(tr("cards.modbus_transport_rtu"), "RTU")
        self.transport_combo.addItem(tr("cards.modbus_transport_tcp"), "TCP")
        form.addRow(tr("cards.modbus_transport"), self.transport_combo)
        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText("/dev/ttySC0")
        form.addRow(tr("cards.modbus_port"), self.port_edit)
        self.baud_combo = QComboBox()
        self.baud_combo.setEditable(True)
        for baud in (9600, 19200, 38400, 57600, 115200, 230400):
            self.baud_combo.addItem(str(baud), baud)
        form.addRow(tr("cards.modbus_baud"), self.baud_combo)
        self.parity_combo = QComboBox()
        for code, key in (("N", "cards.modbus_parity_n"), ("E", "cards.modbus_parity_e"), ("O", "cards.modbus_parity_o")):
            self.parity_combo.addItem(tr(key), code)
        form.addRow(tr("cards.modbus_parity"), self.parity_combo)
        self.data_bits_combo = QComboBox()
        for bits in (7, 8):
            self.data_bits_combo.addItem(str(bits), bits)
        form.addRow(tr("assembly.bus_data_bits"), self.data_bits_combo)
        self.stop_bits_combo = QComboBox()
        for bits in (1, 2):
            self.stop_bits_combo.addItem(str(bits), bits)
        form.addRow(tr("assembly.bus_stop_bits"), self.stop_bits_combo)
        self.host_edit = QLineEdit()
        self.host_edit.setPlaceholderText("192.168.1.20")
        form.addRow(tr("cards.modbus_host"), self.host_edit)
        self.tcp_port_spin = _spin(1, 65535)
        form.addRow(tr("cards.modbus_tcp_port"), self.tcp_port_spin)
        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        form.addRow("", self.summary_label)
        for widget in (self.transport_combo, self.parity_combo, self.data_bits_combo, self.stop_bits_combo):
            widget.currentIndexChanged.connect(self._emit)
        self.baud_combo.currentIndexChanged.connect(self._emit)
        self.baud_combo.lineEdit().editingFinished.connect(self._emit)
        self.port_edit.editingFinished.connect(self._emit)
        self.host_edit.editingFinished.connect(self._emit)
        self.tcp_port_spin.valueChanged.connect(self._emit)

    def load(self, bus: ModbusBusConfig):
        self._loading = True
        try:
            idx = self.transport_combo.findData(bus.transport)
            self.transport_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.port_edit.setText(bus.port or "")
            idx = self.baud_combo.findData(int(bus.baud_rate))
            if idx >= 0:
                self.baud_combo.setCurrentIndex(idx)
            else:
                self.baud_combo.setEditText(str(bus.baud_rate))
            idx = self.parity_combo.findData(bus.parity)
            self.parity_combo.setCurrentIndex(idx if idx >= 0 else 0)
            idx = self.data_bits_combo.findData(int(bus.data_bits))
            self.data_bits_combo.setCurrentIndex(idx if idx >= 0 else 1)
            idx = self.stop_bits_combo.findData(int(bus.stop_bits))
            self.stop_bits_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.host_edit.setText(bus.host or "")
            self.tcp_port_spin.setValue(int(bus.tcp_port or 502))
            self._update_visibility()
        finally:
            self._loading = False

    def config(self) -> ModbusBusConfig:
        try:
            baud = int(self.baud_combo.currentText().strip())
        except ValueError:
            baud = 115200
        return ModbusBusConfig(transport=self.transport_combo.currentData(), port=self.port_edit.text().strip(),
                               baud_rate=baud, parity=self.parity_combo.currentData(),
                               data_bits=self.data_bits_combo.currentData(), stop_bits=self.stop_bits_combo.currentData(),
                               host=self.host_edit.text().strip(), tcp_port=self.tcp_port_spin.value())

    def _update_visibility(self):
        is_rtu = self.transport_combo.currentData() == "RTU"
        for widget in (self.port_edit, self.baud_combo, self.parity_combo, self.data_bits_combo, self.stop_bits_combo):
            widget.setEnabled(is_rtu)
        for widget in (self.host_edit, self.tcp_port_spin):
            widget.setEnabled(not is_rtu)
        config = self.config()
        if not config.configured:
            self.summary_label.setText(tr("assembly.bus_unconfigured"))
        elif is_rtu:
            self.summary_label.setText(tr("assembly.bus_summary_rtu", port=config.port, baud=config.baud_rate,
                                          frame=f"{config.data_bits}{config.parity}{config.stop_bits}"))
        else:
            self.summary_label.setText(tr("assembly.bus_summary_tcp", host=config.host, port=config.tcp_port))

    def _emit(self, *_):
        if self._loading:
            return
        self._update_visibility()
        self.changed.emit()


class BusesTab(QWidget):
    """Bus A (every card ever saved before bus B existed) and bus B
    (CORE01 rev. D's second RS-485 port). A card chooses its bus in its
    own row; a card on a bus that is not configured is reported by the
    project check, not silently polled on the other one."""

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        layout = _scrolled(outer)
        intro = QLabel(tr("assembly.buses_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QHBoxLayout()
        self.form_a = _BusForm(BUS_A)
        self.form_b = _BusForm(BUS_B)
        self.form_a.changed.connect(self._apply)
        self.form_b.changed.connect(self._apply)
        row.addWidget(self.form_a)
        row.addWidget(self.form_b)
        layout.addLayout(row)
        self.cards_label = QLabel("")
        self.cards_label.setWordWrap(True)
        layout.addWidget(self.cards_label)
        layout.addStretch(1)
        self.refresh()

    def refresh(self):
        project = self._studio_window._project
        self.form_a.load(project.modbus_bus)
        self.form_b.load(project.modbus_bus_b)
        counts = {bus: 0 for bus in BUSES}
        for card in project.cards:
            counts[str(getattr(card, "bus", BUS_A) or BUS_A).upper()] = counts.get(
                str(getattr(card, "bus", BUS_A) or BUS_A).upper(), 0) + 1
        self.cards_label.setText(tr("assembly.buses_cards", a=counts.get(BUS_A, 0), b=counts.get(BUS_B, 0)))

    def _apply(self):
        project = self._studio_window._project
        project.modbus_bus = self.form_a.config()
        project.modbus_bus_b = self.form_b.config()
        project.touch()
        self._studio_window._on_project_changed()
        self.refresh()


# --- discovery ----------------------------------------------------------------------------

def discovery_verdicts(project, status: dict) -> list:
    """What the sweep says against the project, as [(kind, unit, text)]:

      foreign        a module answers at an address the project does not use
      type_mismatch  the project has one model at that address, the bus another
      legacy         something answers without IDENT (a first-generation card)
                     at an address the project does not use
      silent         a project card inside the swept range did not answer -
                     reported only once the sweep has FINISHED, because a
                     card not yet reached is not silent
      ok             the module at that address is the one the project expects

    Pure: fed the controller's own discovery status, it touches nothing."""
    bus = str(status.get("bus") or BUS_A).upper()
    first, last = status.get("first"), status.get("last")
    finished = not status.get("running") and status.get("total", 0) > 0
    by_unit = {}
    for card in project.cards:
        if card.modbus_unit_id is not None and str(getattr(card, "bus", BUS_A) or BUS_A).upper() == bus:
            by_unit.setdefault(card.modbus_unit_id, card)
    verdicts = []
    seen = set()
    for found in status.get("found") or []:
        unit = found.get("unit")
        seen.add(unit)
        card = by_unit.get(unit)
        model = found.get("model")
        ident = found.get("ident") or {}
        label = model or (tr("discovery.unknown_module_type", type=ident.get("type")) if ident
                          else tr("discovery.legacy_card"))
        if card is None:
            kind = "legacy" if not ident else "foreign"
            verdicts.append((kind, unit, tr(f"discovery.verdict_{kind}", unit=unit, bus=bus, model=label)))
        elif MC.is_catalog_model(card.model) and MC.normalize_model(card.model) != (model or ""):
            verdicts.append(("type_mismatch", unit, tr("discovery.verdict_type_mismatch", unit=unit, bus=bus,
                                                      card=card.id, expected=card.model, found=label)))
        elif not MC.is_catalog_model(card.model) and ident:
            verdicts.append(("type_mismatch", unit, tr("discovery.verdict_type_mismatch", unit=unit, bus=bus,
                                                      card=card.id, expected=card.model or "?", found=label)))
        else:
            verdicts.append(("ok", unit, tr("discovery.verdict_ok", unit=unit, bus=bus, card=card.id, model=label)))
    if finished and first is not None and last is not None:
        for unit, card in sorted(by_unit.items()):
            if first <= unit <= last and unit not in seen:
                verdicts.append(("silent", unit, tr("discovery.verdict_silent", unit=unit, bus=bus, card=card.id,
                                                   model=card.model or "?")))
    order = {"type_mismatch": 0, "silent": 1, "foreign": 2, "legacy": 3, "ok": 4}
    verdicts.sort(key=lambda v: (order.get(v[0], 9), v[1] or 0))
    return verdicts


class DiscoveryTab(QWidget):
    """Asks the controller what answers on a bus (POST /api/v1/modules/
    discover - the controller's own sweep, read-only on the wire, Engineer
    token) and shows the result against the project. Nothing is swept by
    Studio itself: the controller's driver does it between its normal
    polls, and this tab only reads the progress (GET) once a second.
    A found module the project lacks can be added to it in one move -
    with the catalogue's own channels, the swept bus and the address it
    answered at."""

    _COLS = ("unit", "model", "firmware", "revision", "serial", "in_project", "verdict")
    _KIND_BG = {"type_mismatch": _ERROR_BG, "silent": _ERROR_BG, "foreign": _WARN_BG, "legacy": _WARN_BG,
                "ok": _LIVE_BG}

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        self._status = None
        self._verdicts = []
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.poll)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("discovery.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        controls = QHBoxLayout()
        controls.addWidget(QLabel(tr("discovery.bus")))
        self.bus_combo = QComboBox()
        for bus in BUSES:
            self.bus_combo.addItem(tr("assembly.bus_name", bus=bus), bus)
        controls.addWidget(self.bus_combo)
        controls.addWidget(QLabel(tr("discovery.range")))
        self.first_spin = _spin(MC.MIN_UNIT_ID, MC.MAX_UNIT_ID)
        self.last_spin = _spin(MC.MIN_UNIT_ID, MC.MAX_UNIT_ID)
        self.last_spin.setValue(MC.MAX_UNIT_ID)
        controls.addWidget(self.first_spin)
        controls.addWidget(QLabel("–"))
        controls.addWidget(self.last_spin)
        self.start_button = QPushButton(tr("discovery.start"))
        self.start_button.clicked.connect(self.start)
        controls.addWidget(self.start_button)
        self.refresh_button = QPushButton(tr("discovery.refresh"))
        self.refresh_button.clicked.connect(self.poll)
        controls.addWidget(self.refresh_button)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.status_label = QLabel(tr("discovery.status_idle"))
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, len(self._COLS))
        self.table.setHorizontalHeaderLabels([tr(f"discovery.col_{c}") for c in self._COLS])
        _prep_table(self.table)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._update_add_button)
        layout.addWidget(self.table, 2)

        add_row = QHBoxLayout()
        self.add_button = QPushButton(tr("discovery.add_to_project"))
        self.add_button.setEnabled(False)
        self.add_button.clicked.connect(self.add_selected)
        add_row.addWidget(self.add_button)
        add_row.addStretch(1)
        layout.addLayout(add_row)

        layout.addWidget(_section_label(tr("discovery.verdicts_heading")))
        self.verdict_list = QListWidget()
        self.verdict_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.verdict_list, 1)

    # -- the controller ---------------------------------------------------------------------

    def _link(self):
        return self._studio_window.controller_link()

    def start(self):
        bus = self.bus_combo.currentData()
        payload = {"bus": bus, "first": self.first_spin.value(), "last": self.last_spin.value()}
        ok, body = self._link().request_json("/api/v1/modules/discover", payload)
        if not ok:
            detail = self._link().last_error_detail
            reason = detail.get("reason") if isinstance(detail, dict) and detail.get("reason") else str(body)
            self.status_label.setText(tr("discovery.start_failed", reason=reason))
            return False
        self.apply_status(body if isinstance(body, dict) else {})
        self._timer.start()
        return True

    def poll(self):
        bus = self.bus_combo.currentData()
        ok, body = self._link().request(f"/api/v1/modules/discover?bus={bus}")
        if not ok:
            self._timer.stop()
            self.status_label.setText(tr("discovery.poll_failed", reason=str(body)))
            return
        self.apply_status(body if isinstance(body, dict) else {})
        if not (body or {}).get("running"):
            self._timer.stop()

    def apply_status(self, status: dict):
        """Renders the controller's discovery status (the shape of
        ModbusDriver.discovery_status()) and the verdicts against the
        project - callable without a controller, which is how the tests
        feed it."""
        self._status = dict(status or {})
        project = self._studio_window._project
        total = int(self._status.get("total") or 0)
        progress = int(self._status.get("progress") or 0)
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(min(progress, max(1, total)))
        bus = str(self._status.get("bus") or self.bus_combo.currentData() or BUS_A).upper()
        found = self._status.get("found") or []
        if self._status.get("running"):
            self.status_label.setText(tr("discovery.status_running", bus=bus, progress=progress, total=total,
                                         found=len(found)))
        elif total:
            self.status_label.setText(tr("discovery.status_done", bus=bus, total=total, found=len(found)))
        else:
            self.status_label.setText(tr("discovery.status_idle"))
        self._verdicts = discovery_verdicts(project, self._status)
        by_unit = {v[1]: v for v in self._verdicts}
        self.table.setRowCount(0)
        for entry in sorted(found, key=lambda f: f.get("unit") or 0):
            unit = entry.get("unit")
            ident = entry.get("ident") or {}
            kind, _unit, text = by_unit.get(unit, ("ok", unit, ""))
            background = self._KIND_BG.get(kind)
            in_project = entry.get("in_project") or next(
                (c.id for c in project.cards if c.modbus_unit_id == unit
                 and str(getattr(c, "bus", BUS_A) or BUS_A).upper() == bus), None)
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = (
                unit,
                entry.get("model") or (tr("discovery.unknown_module_type", type=ident.get("type")) if ident
                                       else tr("discovery.legacy_card")),
                ident.get("firmware", ""), ident.get("board_revision_letter", "") if ident else "",
                ident.get("serial", "") if ident else "",
                in_project or tr("discovery.not_in_project"), text,
            )
            for col, value in enumerate(values):
                item = _ro_item(value, background)
                item.setData(Qt.ItemDataRole.UserRole, entry)
                self.table.setItem(row, col, item)
        self.verdict_list.clear()
        for kind, _unit, text in self._verdicts:
            if kind == "ok":
                continue
            item = QListWidgetItem(text)
            item.setBackground(self._KIND_BG.get(kind, _WARN_BG))
            self.verdict_list.addItem(item)
        if self.verdict_list.count() == 0 and total and not self._status.get("running"):
            self.verdict_list.addItem(QListWidgetItem(tr("discovery.no_mismatch")))
        self._update_add_button()

    def verdicts(self) -> list:
        return list(self._verdicts)

    def found_rows(self) -> list:
        return [[self.table.item(r, c).text() for c in range(self.table.columnCount())]
                for r in range(self.table.rowCount())]

    # -- adding a found module --------------------------------------------------------------

    def _selected_entry(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _update_add_button(self):
        entry = self._selected_entry()
        self.add_button.setEnabled(self._can_add(entry))

    def _can_add(self, entry) -> bool:
        if not isinstance(entry, dict) or not entry.get("model"):
            return False
        project = self._studio_window._project
        bus = str((self._status or {}).get("bus") or self.bus_combo.currentData() or BUS_A).upper()
        return not any(c.modbus_unit_id == entry.get("unit")
                       and str(getattr(c, "bus", BUS_A) or BUS_A).upper() == bus for c in project.cards)

    def add_selected(self):
        entry = self._selected_entry()
        if not self._can_add(entry):
            return None
        return self.add_found(entry)

    def add_found(self, entry: dict):
        """A found module -> a card of its model at its address on the
        swept bus, points born. Refuses (None) what it cannot describe:
        a first-generation card has no IDENT, so no model to pick
        channels from - that one is added by hand in the card registry."""
        if not self._can_add(entry):
            return None
        project = self._studio_window._project
        bus = str((self._status or {}).get("bus") or self.bus_combo.currentData() or BUS_A).upper()
        card = new_card_for_model(project, entry["model"], unit_id=int(entry["unit"]), bus=bus)
        self._studio_window._on_project_changed()
        self.apply_status(self._status or {})
        self.status_label.setText(tr("discovery.added", card=card.id, model=card.model, unit=card.modbus_unit_id,
                                     bus=bus))
        return card


# --- the assembly panel -------------------------------------------------------------------

class DeviceAssemblyPanel(QWidget):
    """"Konfiguracja zespołu urządzeń" - the KONFIGURACJA tree's hardware
    page. The fronts on top (FrontsStrip), below them the tabs: the card
    registry (every card, old and new - project_panels.CardsPanel,
    unchanged in meaning and embedded here), one tab per catalogue
    model, the two buses, discovery."""

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.fronts = FrontsStrip()
        self.fronts.module_clicked.connect(self.select_card)
        layout.addWidget(self.fronts)
        self.tabs = QTabWidget()
        self.cards_panel = CardsPanel(studio_window, embedded=True)
        self.tabs.addTab(self.cards_panel, tr("assembly.tab_cards"))
        self.model_tabs = {}
        for model in MODEL_TABS:
            tab = ModelTab(studio_window, model)
            self.model_tabs[model] = tab
            self.tabs.addTab(tab, model)
        self.buses_tab = BusesTab(studio_window)
        self.tabs.addTab(self.buses_tab, tr("assembly.tab_buses"))
        self.discovery_tab = DiscoveryTab(studio_window)
        self.tabs.addTab(self.discovery_tab, tr("assembly.tab_discovery"))
        layout.addWidget(self.tabs, 1)
        self._live_modules = None
        self._live_core = None
        self.refresh()

    def refresh(self):
        project = self._studio_window._project
        self.cards_panel.refresh()
        for tab in self.model_tabs.values():
            tab.refresh()
        self.buses_tab.refresh()
        self.fronts.rebuild(project.cards)
        if self._studio_window.live_enabled() and self._live_modules is not None:
            self.fronts.apply_live(self._live_modules, self._live_core)
        else:
            self.fronts.apply_offline()

    def show_buses(self, _bus=None):
        """Validation navigation target "buses" - the Buses tab."""
        self.tabs.setCurrentWidget(self.buses_tab)

    def select_card(self, card_id: str):
        self.tabs.setCurrentWidget(self.cards_panel)
        self.cards_panel.select_card(card_id)

    def add_card(self):
        self.cards_panel.add_card()
        self.refresh()

    def remove_selected_card(self):
        self.cards_panel.remove_selected_card()
        self.refresh()

    # -- live -------------------------------------------------------------------------------

    def apply_live(self, tags: dict, forces: dict = None):
        """Called with every LiveMonitor tick (main_window._on_live_updated).
        The card registry's "Odpowiada" column comes from the tags; the
        fronts need two more reads, done here: GET /modules (what each
        module's front shows) and GET /core-board (the board's own)."""
        self.cards_panel.apply_live(tags, forces)
        if not self._studio_window.live_enabled():
            self._live_modules, self._live_core = None, None
            self.fronts.apply_offline()
            return
        link = self._studio_window.controller_link()
        ok, modules = link.request("/api/v1/modules")
        if not ok:
            self._live_modules, self._live_core = None, None
            self.fronts.apply_offline(str(modules))
            return
        ok_core, core = link.request("/api/v1/core-board")
        self._live_modules = modules if isinstance(modules, dict) else None
        self._live_core = core if ok_core and isinstance(core, dict) else None
        self.fronts.apply_live(self._live_modules, self._live_core)

    def live_modules(self):
        return self._live_modules


# --- the CORE board -----------------------------------------------------------------------

_CORE_MEASUREMENTS = (
    ("temperature", "°C"), ("humidity", "%"), ("dew_point", "°C"), ("v24", "V"), ("i24", "A"),
    ("psu_temperature", "°C"), ("v5", "V"), ("v3v3", "V"), ("fan_speed", ""), ("fan_rpm", "rpm"),
    ("power_ok", ""), ("on_battery", ""), ("kicking", ""), ("writes_allowed", ""), ("button", ""),
)


class CoreBoardPanel(QWidget):
    """"Płyta CORE" - project_format.CoreBoardConfig on the left (what the
    board is told: thresholds, fan curve, battery time, the four RGB LED
    rules - shared/docs/CORE01_BOARD.md is the source of what the board
    can do) and the board's LIVE picture on the right, over GET /api/v1/
    core-board: its front from what the pins and the LP5012 READ BACK
    (the same led_states_for_core() as the controller's own page), its
    measurements, its alarms and the loops the watchdog supervises.
    A controller without a board says so - no front is invented."""

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        self._loading = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        layout = _scrolled(outer)
        intro = QLabel(tr("core_board.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        columns = QHBoxLayout()
        layout.addLayout(columns)
        config_column = QVBoxLayout()
        columns.addLayout(config_column, 1)
        live_column = QVBoxLayout()
        columns.addLayout(live_column, 1)

        board_box = QGroupBox(tr("core_board.config_heading"))
        form = QFormLayout(board_box)
        self.board_combo = QComboBox()
        self.board_combo.addItem(tr("core_board.board_none"), "")
        self.board_combo.addItem("CORE01-D", "CORE01-D")
        form.addRow(tr("core_board.board"), self.board_combo)
        self.temperature_offset = _dspin(-20.0, 20.0, 1, " °C")
        form.addRow(tr("core_board.temperature_offset"), self.temperature_offset)
        self.temperature_alarm = _dspin(0.0, 120.0, 1, " °C")
        form.addRow(tr("core_board.temperature_alarm"), self.temperature_alarm)
        self.condensation_margin = _dspin(0.0, 20.0, 1, " °C")
        form.addRow(tr("core_board.condensation_margin"), self.condensation_margin)
        self.fan_on = _dspin(0.0, 120.0, 1, " °C")
        form.addRow(tr("core_board.fan_on"), self.fan_on)
        self.fan_full = _dspin(0.0, 120.0, 1, " °C")
        form.addRow(tr("core_board.fan_full"), self.fan_full)
        self.fan_min_rpm = _spin(0, 20000, " rpm", 50)
        form.addRow(tr("core_board.fan_min_rpm"), self.fan_min_rpm)
        self.rail_spins = {}
        for rail, lo, hi in (("v24", 0.0, 40.0), ("v5", 0.0, 10.0), ("v3v3", 0.0, 5.0)):
            row = QHBoxLayout()
            low = _dspin(lo, hi, 2, " V")
            high = _dspin(lo, hi, 2, " V")
            row.addWidget(low)
            row.addWidget(QLabel("–"))
            row.addWidget(high)
            form.addRow(tr(f"core_board.rail_{rail}"), row)
            self.rail_spins[rail] = (low, high)
        self.battery_shutdown = _spin(0, 86400, " s", 10)
        form.addRow(tr("core_board.battery_shutdown"), self.battery_shutdown)
        config_column.addWidget(board_box)

        rgb_box = QGroupBox(tr("core_board.rgb_heading"))
        rgb_layout = QVBoxLayout(rgb_box)
        self.rgb_editor = RgbRulesEditor(MC.RGB_COUNT)
        rgb_layout.addWidget(self.rgb_editor)
        config_column.addWidget(rgb_box)
        config_column.addStretch(1)

        live_box = QGroupBox(tr("core_board.live_heading"))
        live_layout = QVBoxLayout(live_box)
        live_row = QHBoxLayout()
        self.refresh_button = QPushButton(tr("core_board.refresh"))
        self.refresh_button.clicked.connect(self.poll)
        live_row.addWidget(self.refresh_button)
        self.live_status = QLabel(tr("core_board.live_none"))
        self.live_status.setWordWrap(True)
        live_row.addWidget(self.live_status, 1)
        live_layout.addLayout(live_row)
        self.front = ModuleFrontWidget(MC.FRONT_CORE, card_id=CORE_CARD_ID)
        self.front.set_no_link_text(tr("assembly.fronts_no_link"))
        self.front.set_inferred_text(tr("assembly.fronts_inferred"))
        front_row = QHBoxLayout()
        front_row.addWidget(self.front)
        front_row.addStretch(1)
        live_layout.addLayout(front_row)
        self.measurements = QTableWidget(len(_CORE_MEASUREMENTS), 2)
        self.measurements.setHorizontalHeaderLabels([tr("core_board.col_quantity"), tr("core_board.col_value")])
        _prep_table(self.measurements)
        self.measurements.verticalHeader().setVisible(False)
        self.measurements.horizontalHeader().setStretchLastSection(True)
        self.measurements.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for row, (key, _unit) in enumerate(_CORE_MEASUREMENTS):
            self.measurements.setItem(row, 0, _ro_item(tr(f"core_board.m_{key}"), _DERIVED_BG))
            self.measurements.setItem(row, 1, _ro_item(""))
        self.measurements.setMinimumHeight(len(_CORE_MEASUREMENTS) * 24 + 30)
        live_layout.addWidget(self.measurements)
        live_layout.addWidget(_section_label(tr("core_board.alarms_heading")))
        self.alarms_list = QListWidget()
        self.alarms_list.setMaximumHeight(110)
        live_layout.addWidget(self.alarms_list)
        live_layout.addWidget(_section_label(tr("core_board.liveness_heading")))
        self.liveness_label = QLabel("")
        self.liveness_label.setWordWrap(True)
        live_layout.addWidget(self.liveness_label)
        live_column.addWidget(live_box)
        live_column.addStretch(1)

        for widget in (self.temperature_offset, self.temperature_alarm, self.condensation_margin, self.fan_on,
                       self.fan_full, self.battery_shutdown, self.fan_min_rpm):
            widget.valueChanged.connect(self._apply)
        for low, high in self.rail_spins.values():
            low.valueChanged.connect(self._apply)
            high.valueChanged.connect(self._apply)
        self.board_combo.currentIndexChanged.connect(self._apply)
        self.rgb_editor.changed.connect(self._apply)
        self.refresh()
        self.apply_core(None)

    def refresh(self):
        core = self._studio_window._project.core
        self._loading = True
        try:
            idx = self.board_combo.findData(core.board or "")
            self.board_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.temperature_offset.setValue(float(core.temperature_offset_c))
            self.temperature_alarm.setValue(float(core.temperature_alarm_c))
            self.condensation_margin.setValue(float(core.condensation_margin_c))
            self.fan_on.setValue(float(core.fan_on_c))
            self.fan_full.setValue(float(core.fan_full_c))
            self.fan_min_rpm.setValue(int(core.fan_min_rpm))
            for rail, (low, high) in self.rail_spins.items():
                low.setValue(float(getattr(core, f"{rail}_min")))
                high.setValue(float(getattr(core, f"{rail}_max")))
            self.battery_shutdown.setValue(int(core.battery_shutdown_s))
            self.rgb_editor.set_rules(core.rgb or [])
        finally:
            self._loading = False

    def _apply(self, *_):
        if self._loading:
            return
        project = self._studio_window._project
        values = dict(board=self.board_combo.currentData() or "", temperature_offset_c=self.temperature_offset.value(),
                      temperature_alarm_c=self.temperature_alarm.value(),
                      condensation_margin_c=self.condensation_margin.value(), fan_on_c=self.fan_on.value(),
                      fan_full_c=self.fan_full.value(), fan_min_rpm=self.fan_min_rpm.value(),
                      battery_shutdown_s=self.battery_shutdown.value(), rgb=self.rgb_editor.rules())
        for rail, (low, high) in self.rail_spins.items():
            values[f"{rail}_min"], values[f"{rail}_max"] = low.value(), high.value()
        project.core = CoreBoardConfig(**values)
        project.touch()
        self._studio_window._on_project_changed()

    # -- live -------------------------------------------------------------------------------

    def poll(self):
        if not self._studio_window.live_enabled():
            self.live_status.setText(tr("core_board.live_needs_live"))
            self.apply_core(None)
            return
        ok, body = self._studio_window.controller_link().request("/api/v1/core-board")
        if not ok:
            self.live_status.setText(tr("core_board.live_failed", reason=str(body)))
            self.apply_core(None)
            return
        self.apply_core(body if isinstance(body, dict) else None)

    def apply_live(self, _tags=None, _forces=None):
        self.poll()

    def apply_core(self, body):
        """Renders GET /api/v1/core-board - testable without a controller.
        None = no reading: every lamp "nie wiadomo", every cell empty."""
        status = (body or {}).get("status") if isinstance(body, dict) else None
        leds = (body or {}).get("leds") if isinstance(body, dict) else None
        if not isinstance(body, dict) or not body.get("present") or not isinstance(status, dict):
            self.front.set_link(None if body is None else False)
            self.front.set_states({})
            for row in range(self.measurements.rowCount()):
                self.measurements.item(row, 1).setText("")
                self.measurements.item(row, 1).setBackground(QColor(Qt.GlobalColor.white))
            self.alarms_list.clear()
            self.liveness_label.setText("")
            if isinstance(body, dict):
                self.live_status.setText(tr("core_board.live_no_board", board=body.get("board") or "—"))
            return
        self.front.set_link(True)
        self.front.set_states(led_states_for_core(_core_image_from_json(leds or {})))
        for row, (key, unit) in enumerate(_CORE_MEASUREMENTS):
            value = status.get(key)
            item = self.measurements.item(row, 1)
            if value is None:
                item.setText(tr("core_board.value_none"))
                item.setBackground(_LIVE_BAD_BG)
            elif isinstance(value, bool):
                item.setText(tr("core_board.yes") if value else tr("core_board.no"))
                item.setBackground(_LIVE_BG)
            else:
                item.setText(f"{_fmt_num(value)} {unit}".strip())
                item.setBackground(_LIVE_BG)
        self.alarms_list.clear()
        for alarm in status.get("alarms") or []:
            self.alarms_list.addItem(QListWidgetItem(str(alarm)))
        for fault in status.get("sensor_faults") or []:
            self.alarms_list.addItem(QListWidgetItem(tr("core_board.sensor_fault", sensor=str(fault))))
        if self.alarms_list.count() == 0:
            self.alarms_list.addItem(QListWidgetItem(tr("core_board.no_alarms")))
        liveness = status.get("liveness") or {}
        parts = [f"{name}: {tr('core_board.loop_ok') if ok else tr('core_board.loop_hung')}"
                 for name, ok in sorted(liveness.items())]
        self.liveness_label.setText("; ".join(parts) if parts else tr("core_board.liveness_none"))
        self.live_status.setText(tr("core_board.live_ok", board=status.get("board") or body.get("board") or "?",
                                    backend=status.get("backend") or "?"))

    def measurement_text(self, key: str) -> str:
        for row, (name, _unit) in enumerate(_CORE_MEASUREMENTS):
            if name == key:
                return self.measurements.item(row, 1).text()
        raise KeyError(key)


# --- EPW Connect --------------------------------------------------------------------------

class ConnectPanel(QWidget):
    """"EPW Connect" - the project's third-party devices (project_format.
    ConnectConfig): one row per device, picked from a PROFILE (the
    runtime's own runtime/epw_os/connect/profiles/*.json, read by path,
    plus whatever the connected controller lists), with the address the
    profile's protocol needs. Live, GET /api/v1/connect gives each
    device's state and GET /connect/devices/<id>/values the readings of
    the selected one.

    Profiles for real inverters, meters, storage and heat pumps do not
    exist yet - nobody has handed over the manufacturer documents - so
    only the simulator's profiles and the generic SunSpec one are here.
    That is BLOCKED - MISSING SOURCE, said on the panel, not papered
    over with an invented register map. Secrets (passwords, tokens) are
    never part of the project; the controller keeps them."""

    _COLS = ("id", "name", "profile", "protocol", "address", "enabled", "allow_control", "state")

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        self._loading = False
        self._device = None
        self._profiles = {}
        self._live = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        layout = _scrolled(outer)
        intro = QLabel(tr("connect.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.blocked_label = QLabel(tr("connect.profiles_blocked"))
        self.blocked_label.setWordWrap(True)
        self.blocked_label.setStyleSheet("color: #7A4A00;")
        layout.addWidget(self.blocked_label)
        self.enabled_check = QCheckBox(tr("connect.enabled"))
        self.enabled_check.toggled.connect(self._apply_enabled)
        layout.addWidget(self.enabled_check)

        self.table = QTableWidget(0, len(self._COLS))
        self.table.setHorizontalHeaderLabels([tr(f"connect.col_{c}") for c in self._COLS])
        _prep_table(self.table)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._show_selected)
        layout.addWidget(self.table)

        detail_box = QGroupBox(tr("connect.device_heading"))
        form = QFormLayout(detail_box)
        self.id_edit = QLineEdit()
        form.addRow(tr("connect.device_id"), self.id_edit)
        self.name_edit = QLineEdit()
        form.addRow(tr("connect.device_name"), self.name_edit)
        self.profile_combo = QComboBox()
        form.addRow(tr("connect.device_profile"), self.profile_combo)
        self.profile_info = QLabel("")
        self.profile_info.setWordWrap(True)
        form.addRow("", self.profile_info)
        self.device_enabled = QCheckBox(tr("connect.device_enabled"))
        form.addRow("", self.device_enabled)
        self.allow_control = QCheckBox(tr("connect.device_allow_control"))
        form.addRow("", self.allow_control)
        self.transport_combo = QComboBox()
        self.transport_combo.addItem("TCP", "TCP")
        self.transport_combo.addItem("RTU", "RTU")
        form.addRow(tr("connect.conn_transport"), self.transport_combo)
        self.host_edit = QLineEdit()
        form.addRow(tr("connect.conn_host"), self.host_edit)
        self.tcp_port_spin = _spin(1, 65535)
        self.tcp_port_spin.setValue(502)
        form.addRow(tr("connect.conn_tcp_port"), self.tcp_port_spin)
        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText("/dev/ttyUSB0")
        form.addRow(tr("connect.conn_port"), self.port_edit)
        self.unit_spin = _spin(0, 247)
        self.unit_spin.setValue(1)
        form.addRow(tr("connect.conn_unit"), self.unit_spin)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://inverter.local/api")
        form.addRow(tr("connect.conn_url"), self.url_edit)
        self.timeout_spin = _dspin(0.5, 60.0, 1, " s")
        self.timeout_spin.setValue(5.0)
        form.addRow(tr("connect.conn_timeout"), self.timeout_spin)
        self.mqtt_port_spin = _spin(1, 65535)
        self.mqtt_port_spin.setValue(1883)
        form.addRow(tr("connect.conn_mqtt_port"), self.mqtt_port_spin)
        self.prefix_edit = QLineEdit()
        form.addRow(tr("connect.conn_prefix"), self.prefix_edit)
        secret_note = QLabel(tr("connect.secret_note"))
        secret_note.setWordWrap(True)
        form.addRow("", secret_note)
        layout.addWidget(detail_box)
        self._conn_rows = {"transport": self.transport_combo, "host": self.host_edit, "tcp_port": self.tcp_port_spin,
                           "port": self.port_edit, "unit": self.unit_spin, "url": self.url_edit,
                           "timeout_s": self.timeout_spin, "mqtt_port": self.mqtt_port_spin, "prefix": self.prefix_edit}

        live_box = QGroupBox(tr("connect.live_heading"))
        live_layout = QVBoxLayout(live_box)
        live_row = QHBoxLayout()
        self.refresh_button = QPushButton(tr("connect.refresh"))
        self.refresh_button.clicked.connect(self.poll)
        live_row.addWidget(self.refresh_button)
        self.live_status = QLabel(tr("connect.live_none"))
        self.live_status.setWordWrap(True)
        live_row.addWidget(self.live_status, 1)
        live_layout.addLayout(live_row)
        self.values_table = QTableWidget(0, 5)
        self.values_table.setHorizontalHeaderLabels([tr(f"connect.val_col_{c}")
                                                     for c in ("point", "value", "unit", "quality", "age")])
        _prep_table(self.values_table)
        self.values_table.verticalHeader().setVisible(False)
        self.values_table.horizontalHeader().setStretchLastSection(True)
        self.values_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.values_table.setMinimumHeight(160)
        live_layout.addWidget(self.values_table)
        layout.addWidget(live_box)
        layout.addStretch(1)

        self.id_edit.editingFinished.connect(self._apply)
        self.name_edit.editingFinished.connect(self._apply)
        self.profile_combo.currentIndexChanged.connect(self._apply)
        self.device_enabled.toggled.connect(self._apply)
        self.allow_control.toggled.connect(self._apply)
        self.transport_combo.currentIndexChanged.connect(self._apply)
        for widget in (self.host_edit, self.port_edit, self.url_edit, self.prefix_edit):
            widget.editingFinished.connect(self._apply)
        for widget in (self.tcp_port_spin, self.unit_spin, self.mqtt_port_spin):
            widget.valueChanged.connect(self._apply)
        self.timeout_spin.valueChanged.connect(self._apply)
        self.refresh()

    # -- profiles ---------------------------------------------------------------------------

    def _load_profiles(self, from_controller=None):
        """The runtime's profiles (by path) plus the ones the connected
        controller lists - the controller's are remembered, so a refresh
        between two polls does not forget them."""
        profiles = {k: v for k, v in runtime_contracts.connect_profiles().items() if k != "_errors"}
        if from_controller is not None:
            self._controller_profiles = [e for e in from_controller
                                         if isinstance(e, dict) and isinstance(e.get("id"), str)]
        for entry in getattr(self, "_controller_profiles", []):
            profiles.setdefault(entry["id"], entry)
        self._profiles = profiles
        current = self.profile_combo.currentData()
        self._loading = True
        self.profile_combo.clear()
        for pid in sorted(profiles):
            p = profiles[pid]
            self.profile_combo.addItem(f"{pid}  ({p.get('manufacturer', '?')} {p.get('model', '?')}, {p.get('protocol', '?')})", pid)
        if current:
            idx = self.profile_combo.findData(current)
            if idx >= 0:
                self.profile_combo.setCurrentIndex(idx)
        self._loading = False
        if not runtime_contracts.connect_profiles_available():
            self.blocked_label.setText(tr("connect.profiles_unavailable", path=str(runtime_contracts.CONNECT_PROFILES_DIR)))

    def profile_ids(self) -> list:
        return sorted(self._profiles)

    def _protocol_of(self, profile_id) -> str:
        profile = self._profiles.get(profile_id) or {}
        return str(profile.get("protocol") or "modbus").lower()

    # -- population ------------------------------------------------------------------------

    def refresh(self):
        project = self._studio_window._project
        self._load_profiles()
        current = self._device.id if self._device is not None else None
        self._loading = True
        try:
            self.enabled_check.setChecked(bool(project.connect.enabled))
            self.table.setRowCount(0)
            states = {d.get("id"): d for d in ((self._live or {}).get("devices") or []) if isinstance(d, dict)}
            for device in project.connect.devices:
                row = self.table.rowCount()
                self.table.insertRow(row)
                protocol = self._protocol_of(device.profile)
                live = states.get(device.id) or {}
                known = device.profile in self._profiles
                values = (device.id, device.name or "", device.profile, protocol,
                          self._address_text(protocol, device.connection or {}),
                          tr("core_board.yes") if device.enabled else tr("core_board.no"),
                          tr("core_board.yes") if device.allow_control else tr("core_board.no"),
                          live.get("state", "") if live else "")
                for col, value in enumerate(values):
                    background = None
                    if col == 2 and not known:
                        background = _ERROR_BG
                    if col == 7 and live:
                        background = _LIVE_BG if live.get("state") == "ONLINE" else _LIVE_BAD_BG
                    item = _ro_item(value, background,
                                    tr("connect.profile_unknown_tooltip") if col == 2 and not known else "")
                    item.setData(Qt.ItemDataRole.UserRole, device.id)
                    self.table.setItem(row, col, item)
                if device.id == current:
                    self.table.selectRow(row)
        finally:
            self._loading = False
        if self.table.currentRow() < 0 and self.table.rowCount():
            self.table.selectRow(0)
        self._show_selected()

    @staticmethod
    def _address_text(protocol, connection) -> str:
        if protocol in ("modbus", "sunspec"):
            if str(connection.get("transport", "TCP")).upper() == "RTU":
                return f"RTU {connection.get('port', '?')} #{connection.get('unit', '?')}"
            return f"{connection.get('host', '?')}:{connection.get('tcp_port', 502)} #{connection.get('unit', '?')}"
        if protocol == "rest":
            return str(connection.get("url", ""))
        return f"mqtt://{connection.get('host', '?')}:{connection.get('port', 1883)}/{connection.get('prefix', '')}"

    def selected_device(self):
        return self._device

    def select_device(self, device_id: str):
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) == device_id:
                self.table.selectRow(row)
                return

    def _show_selected(self):
        if self._loading:
            return
        row = self.table.currentRow()
        project = self._studio_window._project
        device_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 else None
        self._device = next((d for d in project.connect.devices if d.id == device_id), None)
        device = self._device
        enabled = device is not None
        for widget in (self.id_edit, self.name_edit, self.profile_combo, self.device_enabled, self.allow_control,
                       *self._conn_rows.values()):
            widget.setEnabled(enabled)
        self._loading = True
        try:
            if device is None:
                self.id_edit.setText("")
                self.name_edit.setText("")
                self.profile_info.setText("")
                self.values_table.setRowCount(0)
                return
            self.id_edit.setText(device.id)
            self.name_edit.setText(device.name or "")
            idx = self.profile_combo.findData(device.profile)
            self.profile_combo.setCurrentIndex(idx if idx >= 0 else -1)
            self.device_enabled.setChecked(bool(device.enabled))
            self.allow_control.setChecked(bool(device.allow_control))
            conn = device.connection or {}
            idx = self.transport_combo.findData(str(conn.get("transport", "TCP")).upper())
            self.transport_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.host_edit.setText(str(conn.get("host", "")))
            self.tcp_port_spin.setValue(int(conn.get("tcp_port", 502) or 502))
            self.port_edit.setText(str(conn.get("port", "")))
            self.unit_spin.setValue(int(conn.get("unit", 1) or 0))
            self.url_edit.setText(str(conn.get("url", "")))
            self.timeout_spin.setValue(float(conn.get("timeout_s", 5.0) or 5.0))
            self.mqtt_port_spin.setValue(int(conn.get("port", 1883) if isinstance(conn.get("port"), int) else 1883))
            self.prefix_edit.setText(str(conn.get("prefix", "")))
            self._update_profile_info(device.profile)
        finally:
            self._loading = False
        self.apply_values(None)

    def _update_profile_info(self, profile_id):
        profile = self._profiles.get(profile_id)
        protocol = self._protocol_of(profile_id)
        if profile is None:
            self.profile_info.setText(tr("connect.profile_unknown", profile=profile_id or "—"))
        else:
            verified = tr("connect.profile_verified") if profile.get("verified") else tr("connect.profile_unverified")
            self.profile_info.setText(tr("connect.profile_info", category=profile.get("category", "?"),
                                         source=profile.get("source_document", "?"), verified=verified,
                                         points=len(profile.get("points") or [])))
        wanted = set(PROTOCOL_FIELDS.get(protocol, PROTOCOL_FIELDS["modbus"]))
        if protocol == "mqtt":
            wanted = {"host", "mqtt_port", "prefix"}
        is_rtu = self.transport_combo.currentData() == "RTU"
        for key, widget in self._conn_rows.items():
            visible = key in wanted
            if key in ("host", "tcp_port") and protocol in ("modbus", "sunspec"):
                visible = not is_rtu
            if key == "port" and protocol in ("modbus", "sunspec"):
                visible = is_rtu
            widget.setVisible(visible)
            label = self._form_label(widget)
            if label is not None:
                label.setVisible(visible)

    def _form_label(self, widget):
        form = widget.parentWidget().layout() if widget.parentWidget() is not None else None
        if isinstance(form, QFormLayout):
            return form.labelForField(widget)
        return None

    # -- edits -----------------------------------------------------------------------------

    def _changed(self):
        project = self._studio_window._project
        project.touch()
        self._studio_window._on_project_changed()

    def _apply_enabled(self, checked):
        if self._loading:
            return
        self._studio_window._project.connect.enabled = bool(checked)
        self._changed()

    def _apply(self, *_):
        if self._loading or self._device is None:
            return
        device = self._device
        project = self._studio_window._project
        new_id = self.id_edit.text().strip()
        if new_id != device.id:
            if not _ID_RE.match(new_id) or any(d.id == new_id for d in project.connect.devices if d is not device):
                QMessageBox.warning(self, tr("connect.bad_id_title"), tr("connect.bad_id_text", id=new_id))
                self._loading = True
                self.id_edit.setText(device.id)
                self._loading = False
            else:
                device.id = new_id
        device.name = self.name_edit.text().strip()
        device.profile = self.profile_combo.currentData() or device.profile
        device.enabled = self.device_enabled.isChecked()
        device.allow_control = self.allow_control.isChecked()
        protocol = self._protocol_of(device.profile)
        if protocol in ("modbus", "sunspec"):
            conn = {"transport": self.transport_combo.currentData(), "unit": self.unit_spin.value()}
            if conn["transport"] == "RTU":
                conn["port"] = self.port_edit.text().strip()
            else:
                conn["host"] = self.host_edit.text().strip()
                conn["tcp_port"] = self.tcp_port_spin.value()
        elif protocol == "rest":
            conn = {"url": self.url_edit.text().strip(), "timeout_s": self.timeout_spin.value()}
        else:
            conn = {"host": self.host_edit.text().strip(), "port": self.mqtt_port_spin.value(),
                    "prefix": self.prefix_edit.text().strip()}
        device.connection = conn
        self._changed()
        self._update_profile_info(device.profile)
        self.refresh()

    def add_device(self):
        project = self._studio_window._project
        profile = self.profile_combo.itemData(0) if self.profile_combo.count() else ""
        device_id = _next_unique({d.id for d in project.connect.devices}, "DEV")
        device = ConnectDevice(id=device_id, profile=profile or "", connection={"transport": "TCP", "host": "", "tcp_port": 502, "unit": 1}
                               if self._protocol_of(profile) in ("modbus", "sunspec") else {})
        project.connect.devices.append(device)
        self._device = device
        self._changed()
        self.refresh()
        self.select_device(device.id)
        return device

    def remove_selected_device(self):
        if self._device is None:
            return
        project = self._studio_window._project
        reply = QMessageBox.question(self, tr("connect.confirm_remove_title"),
                                     tr("connect.confirm_remove_text", id=self._device.id))
        if reply != QMessageBox.StandardButton.Yes:
            return
        project.connect.devices = [d for d in project.connect.devices if d is not self._device]
        self._device = None
        self._changed()
        self.refresh()

    # -- live -------------------------------------------------------------------------------

    def poll(self):
        if not self._studio_window.live_enabled():
            self.live_status.setText(tr("connect.live_needs_live"))
            self.apply_status(None)
            return
        link = self._studio_window.controller_link()
        ok, body = link.request("/api/v1/connect")
        if not ok:
            self.live_status.setText(tr("connect.live_failed", reason=str(body)))
            self.apply_status(None)
            return
        ok_p, profiles = link.request("/api/v1/connect/profiles")
        if ok_p and isinstance(profiles, list):
            self._load_profiles(profiles)
        self.apply_status(body if isinstance(body, dict) else None)
        if self._device is not None:
            ok_v, values = link.request(f"/api/v1/connect/devices/{self._device.id}/values")
            self.apply_values(values if ok_v and isinstance(values, list) else None)

    def apply_live(self, _tags=None, _forces=None):
        self.poll()

    def apply_status(self, body):
        """GET /api/v1/connect rendered into the table's state column and
        the status line - testable without a controller."""
        self._live = body if isinstance(body, dict) else None
        if self._live is None:
            self.refresh()
            return
        issues = self._live.get("issues") or []
        devices = self._live.get("devices") or []
        online = sum(1 for d in devices if isinstance(d, dict) and d.get("state") == "ONLINE")
        text = tr("connect.live_ok", enabled=tr("core_board.yes") if self._live.get("enabled") else tr("core_board.no"),
                  online=online, total=len(devices))
        if issues:
            text += "\n" + "\n".join(tr("connect.live_issue", text=str(i)) for i in issues)
        self.live_status.setText(text)
        self.refresh()

    def apply_values(self, values):
        self.values_table.setRowCount(0)
        for reading in values or []:
            if not isinstance(reading, dict):
                continue
            row = self.values_table.rowCount()
            self.values_table.insertRow(row)
            quality = str(reading.get("quality") or "")
            background = _LIVE_BG if quality == "GOOD" else _LIVE_BAD_BG
            age = reading.get("age_s")
            cells = (reading.get("point", ""),
                     "—" if reading.get("value") is None else _fmt_num(reading.get("value")), reading.get("unit") or "",
                     quality + (f" ({reading.get('origin')})" if reading.get("origin") == "CALCULATED" else ""),
                     "" if age is None else f"{age} s")
            for col, value in enumerate(cells):
                self.values_table.setItem(row, col, _ro_item(value, background))

    def live_issues(self) -> list:
        return list((self._live or {}).get("issues") or [])


# --- Energy -------------------------------------------------------------------------------

class EnergyPanel(QWidget):
    """"Energia" - project_format.EnergyConfig: the sources (tag names the
    Energy Manager reads its balance from), the limits (the RUNTIME'S OWN
    table - runtime_contracts.energy_limits(): names, defaults and ranges
    come from runtime/epw_os/energy/config.py, nothing is re-typed here),
    the loads it may switch. Every edit is checked with the runtime's
    normalize(): what the controller would refuse is shown as refused,
    in the runtime's words. Live, GET /api/v1/energy shows the mode, the
    measured balance and each load's state with the engine's reason.
    Studio never switches a load or changes the mode."""

    def __init__(self, studio_window, parent=None):
        super().__init__(parent)
        self._studio_window = studio_window
        self._loading = False
        self._load = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        layout = _scrolled(outer)
        intro = QLabel(tr("energy.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.check_label = QLabel("")
        self.check_label.setWordWrap(True)
        layout.addWidget(self.check_label)

        general_box = QGroupBox(tr("energy.general_heading"))
        general_form = QFormLayout(general_box)
        self.enabled_check = QCheckBox(tr("energy.enabled"))
        general_form.addRow("", self.enabled_check)
        self.resume_check = QCheckBox(tr("energy.resume_automatic"))
        general_form.addRow("", self.resume_check)
        layout.addWidget(general_box)

        columns = QHBoxLayout()
        layout.addLayout(columns)
        sources_box = QGroupBox(tr("energy.sources_heading"))
        sources_form = QFormLayout(sources_box)
        self.source_edits = {}
        for name in runtime_contracts.energy_sources() or ("grid_power", "pv_power", "ess_power", "soc"):
            edit = QLineEdit()
            edit.setPlaceholderText("Ext.MET.GRID.ACTIVE_POWER" if name == "grid_power" else "")
            edit.editingFinished.connect(self._apply)
            sources_form.addRow(tr(f"energy.src_{name}", default=name), edit)
            self.source_edits[name] = edit
        self.voltages_edit = QPlainTextEdit()
        self.voltages_edit.setPlaceholderText(tr("energy.src_voltages_placeholder"))
        self.voltages_edit.setMaximumHeight(60)
        self.voltages_edit.textChanged.connect(self._apply)
        sources_form.addRow(tr("energy.src_voltages"), self.voltages_edit)
        columns.addWidget(sources_box, 1)

        limits_box = QGroupBox(tr("energy.limits_heading"))
        limits_form = QFormLayout(limits_box)
        self.limit_spins = {}
        self.limit_checks = {}
        limits = runtime_contracts.energy_limits()
        if not limits:
            note = QLabel(tr("energy.limits_unavailable", reason=runtime_contracts.energy_config_error() or "?"))
            note.setWordWrap(True)
            limits_form.addRow(note)
        for name, (default, low, high) in limits.items():
            spin = _dspin(float(low), float(high), 0 if float(high) >= 100 else 1)
            spin.setValue(float(default if default is not None else low))
            spin.setToolTip(tr("energy.limit_range", low=low, high=high))
            row = QHBoxLayout()
            if default is None:
                check = QCheckBox(tr("energy.limit_managed"))
                check.toggled.connect(lambda checked, s=spin: s.setEnabled(checked))
                check.toggled.connect(self._apply)
                spin.setEnabled(False)
                row.addWidget(check)
                self.limit_checks[name] = check
            row.addWidget(spin)
            spin.valueChanged.connect(self._apply)
            limits_form.addRow(tr(f"energy.lim_{name}", default=name), row)
            self.limit_spins[name] = spin
        columns.addWidget(limits_box, 1)

        loads_box = QGroupBox(tr("energy.loads_heading"))
        loads_layout = QHBoxLayout(loads_box)
        left = QVBoxLayout()
        self.load_list = QListWidget()
        self.load_list.currentRowChanged.connect(lambda _r: self._show_load())
        left.addWidget(self.load_list)
        buttons = QHBoxLayout()
        self.add_load_button = QPushButton(tr("energy.add_load"))
        self.add_load_button.clicked.connect(self.add_load)
        self.remove_load_button = QPushButton(tr("energy.remove_load"))
        self.remove_load_button.clicked.connect(self.remove_selected_load)
        buttons.addWidget(self.add_load_button)
        buttons.addWidget(self.remove_load_button)
        left.addLayout(buttons)
        loads_layout.addLayout(left, 1)
        load_form = QFormLayout()
        self.load_id = QLineEdit()
        load_form.addRow(tr("energy.load_id"), self.load_id)
        self.load_name = QLineEdit()
        load_form.addRow(tr("energy.load_name"), self.load_name)
        self.load_power = _dspin(1.0, 100_000.0, 0, " W")
        load_form.addRow(tr("energy.load_power"), self.load_power)
        self.load_priority = _spin(0, 1000)
        self.load_priority.setToolTip(tr("energy.load_priority_tooltip"))
        load_form.addRow(tr("energy.load_priority"), self.load_priority)
        self.load_enabled = QCheckBox(tr("energy.load_enabled"))
        load_form.addRow("", self.load_enabled)
        self.load_surplus = QCheckBox(tr("energy.load_surplus"))
        load_form.addRow("", self.load_surplus)
        self.output_kind = QComboBox()
        self.output_kind.addItem(tr("energy.output_target"), "target")
        self.output_kind.addItem(tr("energy.output_command"), "command")
        load_form.addRow(tr("energy.output_kind"), self.output_kind)
        self.output_target = QComboBox()
        self.output_target.setEditable(True)
        load_form.addRow(tr("energy.output_target_address"), self.output_target)
        self.output_device = QLineEdit()
        load_form.addRow(tr("energy.output_device"), self.output_device)
        self.output_command = QLineEdit()
        load_form.addRow(tr("energy.output_command_name"), self.output_command)
        on_off = QHBoxLayout()
        self.output_on = _dspin(-1_000_000.0, 1_000_000.0, 1)
        self.output_off = _dspin(-1_000_000.0, 1_000_000.0, 1)
        on_off.addWidget(QLabel(tr("energy.output_on")))
        on_off.addWidget(self.output_on)
        on_off.addWidget(QLabel(tr("energy.output_off")))
        on_off.addWidget(self.output_off)
        load_form.addRow("", on_off)
        soc_row = QHBoxLayout()
        self.min_soc_check = QCheckBox(tr("energy.load_min_soc_on"))
        self.min_soc = _dspin(0.0, 100.0, 0, " %")
        self.min_soc.setEnabled(False)
        self.min_soc_check.toggled.connect(self.min_soc.setEnabled)
        soc_row.addWidget(self.min_soc_check)
        soc_row.addWidget(self.min_soc)
        load_form.addRow(tr("energy.load_min_soc"), soc_row)
        self.min_run = _spin(0, 86400, " s", 60)
        load_form.addRow(tr("energy.load_min_run"), self.min_run)
        self.min_off = _spin(10, 86400, " s", 60)
        load_form.addRow(tr("energy.load_min_off"), self.min_off)
        self.max_starts = _spin(1, 60)
        load_form.addRow(tr("energy.load_max_starts"), self.max_starts)
        self.sheddable = QCheckBox(tr("energy.load_sheddable"))
        load_form.addRow("", self.sheddable)
        self.allowed_on_backup = QCheckBox(tr("energy.load_allowed_on_backup"))
        load_form.addRow("", self.allowed_on_backup)
        self.protect_min_run = QCheckBox(tr("energy.load_protect_min_run"))
        load_form.addRow("", self.protect_min_run)
        self.feedback_edit = QLineEdit()
        load_form.addRow(tr("energy.load_feedback"), self.feedback_edit)
        comfort_row = QHBoxLayout()
        self.comfort_tag = QLineEdit()
        self.comfort_tag.setPlaceholderText(tr("energy.comfort_tag_placeholder"))
        self.comfort_min = _dspin(-1000.0, 1000.0, 1)
        self.comfort_max = _dspin(-1000.0, 1000.0, 1)
        self.comfort_max.setValue(1.0)
        comfort_row.addWidget(self.comfort_tag, 2)
        comfort_row.addWidget(QLabel(tr("energy.comfort_min")))
        comfort_row.addWidget(self.comfort_min)
        comfort_row.addWidget(QLabel(tr("energy.comfort_max")))
        comfort_row.addWidget(self.comfort_max)
        load_form.addRow(tr("energy.load_comfort"), comfort_row)
        self.schedule_edit = QPlainTextEdit()
        self.schedule_edit.setPlaceholderText(tr("energy.schedule_placeholder"))
        self.schedule_edit.setMaximumHeight(56)
        load_form.addRow(tr("energy.load_schedule"), self.schedule_edit)
        self.schedule_needs_surplus = QCheckBox(tr("energy.load_schedule_needs_surplus"))
        load_form.addRow("", self.schedule_needs_surplus)
        self.require_edit = QPlainTextEdit()
        self.require_edit.setPlaceholderText(tr("energy.require_placeholder"))
        self.require_edit.setMaximumHeight(56)
        load_form.addRow(tr("energy.load_require"), self.require_edit)
        loads_layout.addLayout(load_form, 2)
        layout.addWidget(loads_box)

        live_box = QGroupBox(tr("energy.live_heading"))
        live_layout = QVBoxLayout(live_box)
        live_row = QHBoxLayout()
        self.refresh_button = QPushButton(tr("energy.refresh"))
        self.refresh_button.clicked.connect(self.poll)
        live_row.addWidget(self.refresh_button)
        self.live_status = QLabel(tr("energy.live_none"))
        self.live_status.setWordWrap(True)
        live_row.addWidget(self.live_status, 1)
        live_layout.addLayout(live_row)
        self.values_table = QTableWidget(0, 2)
        self.values_table.setHorizontalHeaderLabels([tr("energy.val_col_name"), tr("energy.val_col_value")])
        _prep_table(self.values_table)
        self.values_table.verticalHeader().setVisible(False)
        self.values_table.horizontalHeader().setStretchLastSection(True)
        self.values_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.values_table.setMaximumHeight(170)
        live_layout.addWidget(self.values_table)
        self.live_loads = QTableWidget(0, 5)
        self.live_loads.setHorizontalHeaderLabels([tr(f"energy.ll_col_{c}") for c in ("id", "on", "reason", "manual", "error")])
        _prep_table(self.live_loads)
        self.live_loads.verticalHeader().setVisible(False)
        self.live_loads.horizontalHeader().setStretchLastSection(True)
        self.live_loads.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.live_loads.setMaximumHeight(140)
        live_layout.addWidget(self.live_loads)
        layout.addWidget(live_box)
        layout.addStretch(1)

        self.enabled_check.toggled.connect(self._apply)
        self.resume_check.toggled.connect(self._apply)
        for widget in (self.load_id, self.load_name, self.output_device, self.output_command, self.feedback_edit,
                       self.comfort_tag):
            widget.editingFinished.connect(self._apply_load)
        self.output_target.lineEdit().editingFinished.connect(self._apply_load)
        self.output_target.currentIndexChanged.connect(self._apply_load)
        for widget in (self.load_power, self.output_on, self.output_off, self.min_soc, self.comfort_min, self.comfort_max):
            widget.valueChanged.connect(self._apply_load)
        for widget in (self.load_priority, self.min_run, self.min_off, self.max_starts):
            widget.valueChanged.connect(self._apply_load)
        for widget in (self.load_enabled, self.load_surplus, self.min_soc_check, self.sheddable, self.allowed_on_backup,
                       self.protect_min_run, self.schedule_needs_surplus):
            widget.toggled.connect(self._apply_load)
        self.output_kind.currentIndexChanged.connect(self._apply_load)
        self.schedule_edit.textChanged.connect(self._apply_load)
        self.require_edit.textChanged.connect(self._apply_load)
        self.refresh()

    # -- population ------------------------------------------------------------------------

    def refresh(self):
        project = self._studio_window._project
        energy = project.energy
        current = self._load.id if self._load is not None else None
        self._loading = True
        try:
            self.enabled_check.setChecked(bool(energy.enabled))
            self.resume_check.setChecked(bool(energy.resume_automatic))
            for name, edit in self.source_edits.items():
                edit.setText(str(energy.sources.get(name) or ""))
            self.voltages_edit.setPlainText("\n".join(energy.sources.get("voltages") or []))
            for name, spin in self.limit_spins.items():
                value = energy.limits.get(name)
                check = self.limit_checks.get(name)
                if check is not None:
                    check.setChecked(value is not None)
                    spin.setEnabled(value is not None)
                if value is not None:
                    spin.setValue(float(value))
            self.output_target.clear()
            for point in project.points:
                if ".DO." in point.address:
                    self.output_target.addItem(point.address, point.address)
            self.load_list.clear()
            for load in energy.loads:
                item = QListWidgetItem(f"{load.id}   {load.name or ''}  ({_fmt_num(load.power_w)} W, p{load.priority})")
                item.setData(Qt.ItemDataRole.UserRole, load.id)
                self.load_list.addItem(item)
        finally:
            self._loading = False
        if self.load_list.count():
            row = 0
            for index in range(self.load_list.count()):
                if self.load_list.item(index).data(Qt.ItemDataRole.UserRole) == current:
                    row = index
            self.load_list.setCurrentRow(row)
        self._show_load()
        self._check()

    def _check(self):
        project = self._studio_window._project
        problem = runtime_contracts.energy_check(energy_section(project))
        if problem is None:
            self.check_label.setStyleSheet("color: #006000;")
            self.check_label.setText(tr("energy.check_ok"))
        else:
            self.check_label.setStyleSheet("color: #A00000;")
            self.check_label.setText(tr("energy.check_failed", text=problem))

    def check_text(self) -> str:
        return self.check_label.text()

    def selected_load(self):
        return self._load

    def _show_load(self):
        if self._loading:
            return
        item = self.load_list.currentItem()
        load_id = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        project = self._studio_window._project
        self._load = next((l for l in project.energy.loads if l.id == load_id), None)
        load = self._load
        self.remove_load_button.setEnabled(load is not None)
        self._loading = True
        try:
            if load is None:
                self.load_id.setText("")
                self.load_name.setText("")
                return
            self.load_id.setText(load.id)
            self.load_name.setText(load.name or "")
            self.load_power.setValue(float(load.power_w or 1))
            self.load_priority.setValue(int(load.priority))
            self.load_enabled.setChecked(bool(load.enabled))
            self.load_surplus.setChecked(bool(load.surplus))
            output = load.output or {}
            if "target" in output or not output:
                self.output_kind.setCurrentIndex(0)
                self.output_target.setEditText(str(output.get("target", "")))
            else:
                self.output_kind.setCurrentIndex(1)
                self.output_device.setText(str(output.get("device", "")))
                self.output_command.setText(str(output.get("command", "")))
                self.output_on.setValue(float(output.get("on", 1)))
                self.output_off.setValue(float(output.get("off", 0)))
            self.min_soc_check.setChecked(load.min_soc is not None)
            self.min_soc.setValue(float(load.min_soc if load.min_soc is not None else 0))
            self.min_run.setValue(int(load.min_run_s))
            self.min_off.setValue(int(load.min_off_s))
            self.max_starts.setValue(int(load.max_starts_per_hour))
            self.sheddable.setChecked(bool(load.sheddable))
            self.allowed_on_backup.setChecked(bool(load.allowed_on_backup))
            self.protect_min_run.setChecked(bool(load.protect_min_run))
            self.feedback_edit.setText(load.feedback or "")
            comfort = load.comfort or {}
            self.comfort_tag.setText(str(comfort.get("tag", "")))
            self.comfort_min.setValue(float(comfort.get("min", 0) or 0))
            self.comfort_max.setValue(float(comfort.get("max", 1) or 1))
            self.schedule_edit.setPlainText("\n".join(
                f"{s.get('from', '')}-{s.get('to', '')} {','.join(str(d) for d in s.get('days', []))}".strip()
                for s in (load.schedule or []) if isinstance(s, dict)))
            self.schedule_needs_surplus.setChecked(bool(load.schedule_needs_surplus))
            self.require_edit.setPlainText("\n".join(f"{r.get('tag', '')}={json.dumps(r.get('equals'))}"
                                                     for r in (load.require or []) if isinstance(r, dict)))
            self._update_output_visibility()
        finally:
            self._loading = False

    def _update_output_visibility(self):
        target = self.output_kind.currentData() == "target"
        for widget in (self.output_target,):
            widget.setVisible(target)
        for widget in (self.output_device, self.output_command, self.output_on, self.output_off):
            widget.setVisible(not target)

    # -- edits -----------------------------------------------------------------------------

    def _changed(self):
        project = self._studio_window._project
        project.touch()
        self._studio_window._on_project_changed()
        self._check()

    def _apply(self, *_):
        if self._loading:
            return
        energy = self._studio_window._project.energy
        energy.enabled = self.enabled_check.isChecked()
        energy.resume_automatic = self.resume_check.isChecked()
        sources = {}
        for name, edit in self.source_edits.items():
            text = edit.text().strip()
            if text:
                sources[name] = text
        voltages = [line.strip() for line in self.voltages_edit.toPlainText().splitlines() if line.strip()]
        if voltages:
            sources["voltages"] = voltages
        energy.sources = sources
        limits = {}
        for name, spin in self.limit_spins.items():
            check = self.limit_checks.get(name)
            if check is not None and not check.isChecked():
                limits[name] = None
                continue
            value = spin.value()
            limits[name] = int(value) if spin.decimals() == 0 else value
        energy.limits = limits
        self._changed()

    @staticmethod
    def parse_schedule(text: str) -> list:
        """"HH:MM-HH:MM 1,2,3" per line -> the runtime's schedule entries."""
        out = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            span, _, days = line.partition(" ")
            start, _, end = span.partition("-")
            entry = {"from": start.strip(), "to": end.strip()}
            day_list = [int(d) for d in re.findall(r"\d", days)] if days.strip() else []
            if day_list:
                entry["days"] = day_list
            out.append(entry)
        return out

    @staticmethod
    def parse_require(text: str) -> list:
        out = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            tag, _, value = line.partition("=")
            try:
                equals = json.loads(value.strip()) if value.strip() else True
            except ValueError:
                equals = value.strip()
            out.append({"tag": tag.strip(), "equals": equals})
        return out

    def _apply_load(self, *_):
        if self._loading or self._load is None:
            return
        load = self._load
        project = self._studio_window._project
        new_id = self.load_id.text().strip()
        if new_id != load.id:
            if not _ID_RE.match(new_id) or any(l.id == new_id for l in project.energy.loads if l is not load):
                QMessageBox.warning(self, tr("energy.bad_id_title"), tr("energy.bad_id_text", id=new_id))
                self._loading = True
                self.load_id.setText(load.id)
                self._loading = False
            else:
                load.id = new_id
        load.name = self.load_name.text().strip()
        load.power_w = self.load_power.value()
        load.priority = self.load_priority.value()
        load.enabled = self.load_enabled.isChecked()
        load.surplus = self.load_surplus.isChecked()
        if self.output_kind.currentData() == "target":
            load.output = {"target": self.output_target.currentText().strip()}
        else:
            load.output = {"device": self.output_device.text().strip(), "command": self.output_command.text().strip(),
                           "on": self.output_on.value(), "off": self.output_off.value()}
        load.min_soc = self.min_soc.value() if self.min_soc_check.isChecked() else None
        load.min_run_s = self.min_run.value()
        load.min_off_s = self.min_off.value()
        load.max_starts_per_hour = self.max_starts.value()
        load.sheddable = self.sheddable.isChecked()
        load.allowed_on_backup = self.allowed_on_backup.isChecked()
        load.protect_min_run = self.protect_min_run.isChecked()
        load.feedback = self.feedback_edit.text().strip() or None
        tag = self.comfort_tag.text().strip()
        load.comfort = {"tag": tag, "min": self.comfort_min.value(), "max": self.comfort_max.value()} if tag else {}
        load.schedule = self.parse_schedule(self.schedule_edit.toPlainText())
        load.schedule_needs_surplus = self.schedule_needs_surplus.isChecked()
        load.require = self.parse_require(self.require_edit.toPlainText())
        self._update_output_visibility()
        self._loading = True
        item = self.load_list.currentItem()
        if item is not None:
            item.setText(f"{load.id}   {load.name or ''}  ({_fmt_num(load.power_w)} W, p{load.priority})")
            item.setData(Qt.ItemDataRole.UserRole, load.id)
        self._loading = False
        self._changed()

    def add_load(self):
        project = self._studio_window._project
        load_id = _next_unique({l.id for l in project.energy.loads}, "LOAD")
        load = EnergyLoad(id=load_id, power_w=1000.0, name="", output={"target": ""})
        project.energy.loads.append(load)
        self._load = load
        self._changed()
        self.refresh()
        return load

    def remove_selected_load(self):
        if self._load is None:
            return
        project = self._studio_window._project
        reply = QMessageBox.question(self, tr("energy.confirm_remove_title"),
                                     tr("energy.confirm_remove_text", id=self._load.id))
        if reply != QMessageBox.StandardButton.Yes:
            return
        project.energy.loads = [l for l in project.energy.loads if l is not self._load]
        self._load = None
        self._changed()
        self.refresh()

    # -- live -------------------------------------------------------------------------------

    def poll(self):
        if not self._studio_window.live_enabled():
            self.live_status.setText(tr("energy.live_needs_live"))
            self.apply_status(None)
            return
        ok, body = self._studio_window.controller_link().request("/api/v1/energy")
        if not ok:
            self.live_status.setText(tr("energy.live_failed", reason=str(body)))
            self.apply_status(None)
            return
        self.apply_status(body if isinstance(body, dict) else None)

    def apply_live(self, _tags=None, _forces=None):
        self.poll()

    def apply_status(self, body):
        """GET /api/v1/energy rendered - testable without a controller."""
        self.values_table.setRowCount(0)
        self.live_loads.setRowCount(0)
        if not isinstance(body, dict):
            return
        text = tr("energy.live_ok", enabled=tr("core_board.yes") if body.get("enabled") else tr("core_board.no"),
                  mode=body.get("mode") or "—", grid=body.get("grid_state") or "—", island=body.get("island_state") or "—")
        for issue in body.get("issues") or []:
            text += "\n" + tr("connect.live_issue", text=str(issue))
        self.live_status.setText(text)
        calculated = set(body.get("calculated") or [])
        for name, value in sorted((body.get("values") or {}).items()):
            row = self.values_table.rowCount()
            self.values_table.insertRow(row)
            label = tr("energy.value_calculated", name=name) if name in calculated else name
            self.values_table.setItem(row, 0, _ro_item(label, _DERIVED_BG))
            self.values_table.setItem(row, 1, _ro_item(tr("core_board.value_none") if value is None else _fmt_num(value),
                                                       _LIVE_BAD_BG if value is None else _LIVE_BG))
        for entry in body.get("loads") or []:
            if not isinstance(entry, dict):
                continue
            row = self.live_loads.rowCount()
            self.live_loads.insertRow(row)
            on = entry.get("on")
            cells = (entry.get("id", ""), tr("core_board.yes") if on else tr("core_board.no"), entry.get("reason") or "",
                     "" if entry.get("manual") is None else str(entry.get("manual")), entry.get("error") or "")
            for col, value in enumerate(cells):
                self.live_loads.setItem(row, col, _ro_item(value, _LIVE_BAD_BG if entry.get("error") else _LIVE_BG))
