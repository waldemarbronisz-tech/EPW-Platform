"""Energy: flows, loads and connected devices on one page.

Shows what EPW CONNECT reads and what the ENERGY MANAGER does with it.
Measured and calculated values are told apart ("*" and dashed frame =
calculated), and a value that is not fresh is shown as "-", never as its
last number. Everything that changes state asks for the access level
first, exactly like the Control Outputs page.
"""
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from epw_os.gui.table_helpers import apply_table_button_style, set_resizable_columns
from epw_os.gui.theme_manager import current_colors, neutral_text_style
from epw_os.i18n import tr

REFRESH_INTERVAL_MS = 1000
MODES = ("MONITOR_ONLY", "MANUAL", "AUTOMATIC", "SAFE")
ENGINEER, OPERATOR = "Engineer", "Operator"


def fmt_power(w) -> str:
    if w is None:
        return "-"
    return f"{w / 1000:.2f} kW" if abs(w) >= 1000 else f"{w:.0f} W"


class FlowWidget(QWidget):
    """PV, grid and storage around the house; an arrow follows the sign
    of the measured power, no arrow = no fresh measurement."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values, self.grid_state, self.has = {}, "UNKNOWN", {"pv": True, "ess": True}
        self.setMinimumHeight(170)

    def set_data(self, values, grid_state, has):
        self.values, self.grid_state, self.has = values, grid_state, has
        self.update()

    def paintEvent(self, _):
        p, c = QPainter(self), current_colors()
        ink, w, h = QColor(c["text"]), self.width(), self.height()
        bw, bh = min(190, w * 0.27), 50
        home = QRectF((w - bw) / 2, h - bh - 8, bw, bh)
        boxes = [("grid", QRectF(8, 8, bw, bh), self.values.get("grid_w")), ("pv", QRectF((w - bw) / 2, 8, bw, bh), self.values.get("pv_w")),
                 ("ess", QRectF(w - bw - 8, 8, bw, bh), self.values.get("ess_w"))]
        p.setFont(self.font())
        for key, r, value in boxes:
            if not self.has.get(key, True):
                continue
            text = fmt_power(None if value is None else abs(value))
            if key == "ess" and self.values.get("soc") is not None:
                text += f"  {self.values['soc']:.0f} %"
            if key == "grid":
                text += "  " + tr(f"pages.energy.grid_{self.grid_state.lower()}")
            self._box(p, r, tr(f"pages.energy.{key}"), text, ink, False)
            if value is not None and abs(value) >= 10:
                self._arrow(p, r, home, value > 0, ink)
        self._box(p, home, tr("pages.energy.home") + " *", fmt_power(self.values.get("load_w")), ink, True)
        p.end()

    @staticmethod
    def _box(p, r, title, text, ink, calculated):
        p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine if calculated else Qt.PenStyle.SolidLine))
        p.drawRect(r)
        p.drawText(r.adjusted(4, 4, -4, -r.height() / 2), Qt.AlignmentFlag.AlignCenter, title)
        p.drawText(r.adjusted(4, r.height() / 2, -4, -4), Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def _arrow(p, box, home, to_home, ink):
        x0, y0 = box.center().x(), box.bottom()
        x1, y1 = home.center().x() + (x0 - home.center().x()) * 0.15, home.top()
        if not to_home:
            x0, y0, x1, y1 = x1, y1, x0, y0
        p.setPen(QPen(ink, 2))
        p.drawLine(int(x0), int(y0), int(x1), int(y1))
        n = max(1.0, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
        ux, uy = (x1 - x0) / n, (y1 - y0) / n
        for s in (1, -1):
            p.drawLine(int(x1), int(y1), int(x1 - 9 * ux + s * 5 * uy), int(y1 - 9 * uy - s * 5 * ux))


class PageEnergy(QWidget):
    def __init__(self, connect_manager, energy_manager, access_manager, parent=None):
        super().__init__(parent)
        self.connect, self.energy, self.access_manager = connect_manager, energy_manager, access_manager
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        title = QLabel(tr("pages.energy.title"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("PageHeader")
        layout.addWidget(title)
        self.lbl_state = QLabel("")
        self.lbl_state.setWordWrap(True)
        self.lbl_state.setStyleSheet(neutral_text_style())
        layout.addWidget(self.lbl_state)

        row = QHBoxLayout()
        self.mode_buttons = {}
        for mode in MODES:
            b = QPushButton(tr(f"pages.energy.mode_{mode.lower()}"))
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, m=mode: self._set_mode(m))
            self.mode_buttons[mode] = b
            row.addWidget(b)
        row.addStretch()
        layout.addLayout(row)

        self.flow = FlowWidget()
        layout.addWidget(self.flow)
        self.loads = self._table(["load", "power", "state", "reason", "control"], [190, 80, 80, 260, 220])
        layout.addWidget(self.loads, stretch=1)
        self.devices = self._table(["device", "model", "link", "last", "message"], [150, 190, 130, 90, 330])
        self.devices.itemSelectionChanged.connect(self.refresh_values)
        layout.addWidget(self.devices, stretch=1)
        self.values = self._table(["point", "value", "quality", "age", "origin"], [260, 130, 100, 80, 120])
        layout.addWidget(self.values, stretch=1)
        self._control_ids = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_INTERVAL_MS)
        self.refresh()

    def _table(self, columns, widths):
        t = QTableWidget(0, len(columns))
        t.setHorizontalHeaderLabels([tr(f"pages.energy.col_{c}") for c in columns])
        set_resizable_columns(t.horizontalHeader(), widths)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        return t

    @staticmethod
    def _put(table, row, texts):
        for col, text in enumerate(texts):
            item = table.item(row, col)
            if item is None:
                table.setItem(row, col, QTableWidgetItem(str(text)))
            elif item.text() != str(text):
                item.setText(str(text))

    # --- changing state ---------------------------------------------------------------

    def _allowed(self, level) -> bool:
        if self.access_manager.has_access(level):
            return True
        ask = getattr(self.window(), "request_access", None)
        return bool(ask(level)) if ask is not None else False

    def _actor(self):
        return "Panel:" + str(getattr(self.access_manager, "level", ""))

    def _set_mode(self, mode):
        if self.energy is not None and self._allowed(ENGINEER if mode == "AUTOMATIC" else OPERATOR):
            self.energy.set_mode(mode, actor=self._actor(), level=self.access_manager.level)
        self.refresh()

    def _set_load(self, load_id, value):
        if self.energy is not None and self._allowed(OPERATOR):
            self.energy.set_load(load_id, value, actor=self._actor(), level=self.access_manager.level)
        self.refresh()

    # --- showing ------------------------------------------------------------------------

    def refresh(self, *_):
        energy = self.energy.status() if self.energy is not None else {"enabled": False, "issues": [], "mode": "MONITOR_ONLY", "values": {}, "loads": [], "grid_state": "UNKNOWN"}
        connect = self.connect.status() if self.connect is not None else {"enabled": False, "issues": [], "devices": []}
        issues = energy["issues"] + connect["issues"]
        text = "\n".join(issues) if issues else tr("pages.energy.not_configured") if not energy["enabled"] and not connect["enabled"] else tr("pages.energy.legend")
        if energy.get("day", {}).get("covered_s"):
            d = energy["day"]
            text += "\n" + tr("pages.energy.today", pv=f"{d['pv']:.1f}", imported=f"{d['import']:.1f}", exported=f"{d['export']:.1f}", load=f"{d['load']:.1f}", hours=f"{d['covered_s'] / 3600:.1f}")
        self.lbl_state.setText(text)
        for mode, b in self.mode_buttons.items():
            b.setEnabled(energy["enabled"])
            b.setChecked(energy["enabled"] and energy["mode"] == mode)
        sources = self.energy.cfg["sources"] if self.energy is not None else {}
        self.flow.set_data(energy["values"], energy["grid_state"], {"pv": bool(sources.get("pv_power")), "ess": bool(sources.get("ess_power"))})

        ids = [l["id"] for l in energy["loads"]]
        self.loads.setRowCount(len(ids))
        if ids != self._control_ids:
            self._control_ids = ids
            for r, i in enumerate(ids):
                box = QWidget()
                h = QHBoxLayout(box)
                h.setContentsMargins(2, 2, 2, 2)
                for key, value in (("on", True), ("off", False), ("auto", None)):
                    b = QPushButton(tr(f"pages.energy.btn_{key}"))
                    apply_table_button_style(b)
                    b.clicked.connect(lambda _=False, load=i, v=value: self._set_load(load, v))
                    h.addWidget(b)
                self.loads.setCellWidget(r, 4, box)
        for r, l in enumerate(energy["loads"]):
            reason = tr(f"pages.energy.reason_{l['reason'].lower()}", l["reason"])
            self._put(self.loads, r, [l["name"], fmt_power(l["power_w"]), tr("pages.energy.on" if l["on"] else "pages.energy.off"), reason + (f": {l['error']}" if l["error"] else "")])
            w = self.loads.cellWidget(r, 4)
            if w is not None:
                w.setEnabled(energy["mode"] in ("MANUAL", "AUTOMATIC"))

        self.devices.setRowCount(len(connect["devices"]))
        now = self.connect.clock() if self.connect is not None else 0
        for r, d in enumerate(connect["devices"]):
            last = "-" if d["last_success"] is None else f"{max(0, now - d['last_success']):.0f} s"
            self._put(self.devices, r, [d["name"], f"{d['manufacturer']} {d['model']}", tr(f"pages.energy.link_{d['state'].lower()}", d["state"]), last, d["last_error"] or d["identity"]])
        self._device_ids = [d["id"] for d in connect["devices"]]
        self.refresh_values()

    def refresh_values(self):
        row = self.devices.currentRow()
        ids = getattr(self, "_device_ids", [])
        rows = self.connect.values(ids[row if 0 <= row < len(ids) else 0]) if ids else []
        self.values.setRowCount(len(rows))
        for r, v in enumerate(rows):
            shown = v["value"]
            shown = "-" if shown is None else f"{shown:g}" if isinstance(shown, float) else str(shown)
            self._put(self.values, r, [v["point"], f"{shown} {v['unit']}".strip(), tr(f"pages.energy.quality_{v['quality'].lower()}"), "-" if v["age_s"] is None else f"{v['age_s']:.0f} s",
                                       tr(f"pages.energy.origin_{v['origin'].lower()}")])

    def shutdown(self):
        self._timer.stop()
