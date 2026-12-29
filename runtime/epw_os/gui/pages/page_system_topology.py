from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QTableWidget, QTableWidgetItem, QSpacerItem, QSizePolicy, QSplitter
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush
from epw_os.gui.widgets.industrial_labels import StatusLabel
from epw_os.gui.widgets.topology_canvas import TopologyCanvas
from epw_os.gui.table_helpers import set_resizable_columns
from epw_os.i18n import tr
from epw_os.gui.pages.topology_model import CORE_NODE_NAME, build_topology

class PageSystemTopology(QWidget):
    """The device tree, built from the PROJECT (Etap A).

    It used to be four nodes written into this constructor - EPW
    Controller, ELA-01, ADA-01, EPM-01 - identical on every
    installation, named after hardware the project need not contain, and
    unable to show a card it did. The project already knows how the
    modules hang together (id, model, unit id, bus), so that is drawn.
    """

    def __init__(self, tag_manager, parent=None, project_manager=None):
        super().__init__(parent)
        self.tag_manager = tag_manager
        self.project_manager = project_manager
        self.topology = build_topology(self._project_devices())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        title = QLabel(tr("nav.system_topology"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("PageHeader")
        layout.addWidget(title)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        # stretch=1 so the splitter eats all remaining vertical space -
        # without it a QVBoxLayout can hand that space to the PageHeader
        # label instead, which then balloons into a big empty navy bar
        # while tree + diagram get squashed at the bottom.
        layout.addWidget(main_splitter, stretch=1)

        # Left Column (Tree + Info Panel) - a vertical splitter, not a plain
        # QVBoxLayout, so the operator can also drag the boundary between
        # the device tree and the info panel to resize their heights
        # (the horizontal main_splitter already gives width control).
        left_splitter = QSplitter(Qt.Orientation.Vertical)

        # Left Tree
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(250)
        self.tree.setMinimumHeight(100)

        self._build_tree_from_project()
        self.tree.expandAll()
        self.tree.itemSelectionChanged.connect(self.on_tree_selection_changed)
        left_splitter.addWidget(self.tree)

        # Information Panel
        info_frame = QFrame()
        info_frame.setObjectName("SunkenFrame")
        info_frame.setMinimumHeight(180)

        info_layout = QVBoxLayout(info_frame)
        info_layout.setContentsMargins(5, 5, 5, 5)
        
        self.lbl_info_title = QLabel(tr("pages.system_topology.info_title"))
        self.lbl_info_title.setObjectName("SectionHeader")
        self.lbl_info_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_layout.addWidget(self.lbl_info_title)
        
        self.info_table = QTableWidget(0, 2)
        self.info_table.setHorizontalHeaderLabels([tr("pages.system_topology.col_property"), tr("pages.common.col_value")])
        set_resizable_columns(self.info_table.horizontalHeader(), [170, 240])
        self.info_table.verticalHeader().setVisible(False)
        self.info_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        
        info_layout.addWidget(self.info_table)
        left_splitter.addWidget(info_frame)

        # Tree gets roughly 2x the info panel's height by default, but the
        # operator can drag the handle between them to any split they like.
        left_splitter.setSizes([400, 200])
        left_splitter.setStretchFactor(0, 2)
        left_splitter.setStretchFactor(1, 1)
        left_splitter.setCollapsible(0, False)
        left_splitter.setCollapsible(1, False)

        main_splitter.addWidget(left_splitter)

        # Right Diagram
        # The SAME Topology object the tree was built from (A1) - not a
        # second list that could drift from it.
        self.canvas = TopologyCanvas(topology=self.topology)
        # Task: podpowiedzi - "wskazniki stanu i kolorowe oznaczenia".
        # One tooltip for the whole hand-drawn canvas (RX/TX LEDs and
        # node status colors are painted pixels, not separate widgets a
        # per-element tooltip could attach to) rather than none at all.
        self.canvas.setToolTip(tr("pages.system_topology.tooltip_canvas"))
        self.canvas.node_selected.connect(self.on_diagram_clicked)
        
        main_splitter.addWidget(self.canvas)
        main_splitter.setSizes([320, 700])
        # Extra width from a wider window goes mostly to the diagram.
        main_splitter.setStretchFactor(0, 1)
        main_splitter.setStretchFactor(1, 3)
        main_splitter.setCollapsible(0, False)
        main_splitter.setCollapsible(1, False)

        # Node status (top-level ONLINE/OFFLINE, both the diagram's status
        # chip and the info table's "Status" row) is wired to the exact
        # same live source as the Main View Device Status panel
        # (DeviceStatusPanel in page_entry_gate.py) - the Device.*.Status
        # tags DeviceManager/EPWCore keep real. Everything ELSE in
        # sim_data below (CPU Load, Frames RX/TX, Serial Number,
        # Temperature, per-subsystem statuses...) has no corresponding
        # tag anywhere in the system and stays a clearly-fabricated
        # placeholder - see SESSION_REPORT.md's WYMAGA DECYZJI section
        # rather than inventing fake-but-plausible telemetry.
        #
        # Etap A: the "EPM-01" -> Device.Modbus.Status row is gone. It
        # showed a PROTOCOL's status under a device's name, because that
        # device had no status tag of its own - a node reporting someone
        # else's health, which is the one thing a status column must
        # never do.
        #
        # Every card points at its OWN tag now, Device.<id>.Status, built
        # from the project. A card whose tag does not exist has no live
        # status and says so; it does not borrow one.
        self._device_status_tags = {CORE_NODE_NAME: "Device.OrangePi.Status"}
        for card in self.topology.all_cards():
            self._device_status_tags[card.label()] = f"Device.{card.card_id}.Status"

        self.tag_manager.tag_changed.connect(self._on_device_status_tag_changed)
        self._seed_device_statuses()

        # Task (Part 3b): every field below except "Status" (live-overridden
        # in on_tree_selection_changed(), see the comment above
        # _device_status_tags) and "Device" (just repeats the node's own
        # name, not fabricated telemetry) used to hold a permanently
        # hardcoded, plausible-looking number (CPU Load, Temperature,
        # Frames RX/TX, Serial Number, ...) with no live source anywhere
        # in the system - indistinguishable on screen from real
        # diagnostics. NO_DATA replaces every one of those: an operator
        # sees plainly that nothing is behind the field, instead of a
        # number that looks measured. The dict is still named sim_data and
        # still keyed the same way on purpose - see on_tree_selection_changed(),
        # which cross-references these exact keys/names elsewhere in this
        # file and in topology_canvas.py.
        # A2: this used to be a literal dict holding ELA-01, ADA-01 and
        # EPM-01 - three devices no project need contain - each with
        # "Status": "ONLINE" written in, every other field already
        # NO_DATA. The numbers were gone and the fictional devices
        # stayed, reporting themselves healthy.
        #
        # An invented STATUS is worse than an invented temperature: a
        # person reads ONLINE and concludes the module is answering.
        # Nobody acts on 42 C.
        #
        # Built from the topology now. The key is still the node label,
        # which is what on_tree_selection_changed() and the canvas match
        # on, so the consumer below is unchanged.
        self.sim_data = self._build_device_rows()

        # Default selection: the CORE node, which is the one node every
        # installation has. `pi` - the old hardcoded "EPW Controller"
        # item - went with the hardcoded tree.
        root = self.tree.topLevelItem(0)
        if root is not None:
            self.tree.setCurrentItem(root)

    def _build_device_rows(self) -> dict:
        """{node label: {field: value}} for the CORE node and every card
        in the project.

        Every value is NO_DATA except the ones that are genuinely known:
        a card's model and its declared channel counts, which come from
        the project itself. STATUS IS NOT SET HERE AT ALL - it is filled
        from the node's live tag in on_tree_selection_changed(), and a
        card with no tag keeps NO_DATA. That is the whole point of A2:
        no status in this file is a literal.
        """
        no_data = tr("pages.system_topology.no_data")
        rows = {}

        rows[self.topology.core_name] = {
            "Status": no_data,
            "CPU Load": no_data,
            "Memory Usage": no_data,
            "Communication Threads": no_data,
            "Protection Engine Status": no_data,
            "Logic Engine Status": no_data,
            "Event Recorder Status": no_data,
            "Database Status": no_data,
            "Runtime": no_data,
            "Temperature": no_data,
        }

        for card in self.topology.all_cards():
            entry = {
                "Device": card.card_id,
                "Status": no_data,
                # From the project, so not NO_DATA - but never guessed:
                # an unknown model shows the string the project holds.
                "Model": card.model or no_data,
                "Address": str(card.unit_id) if card.unit_id is not None else no_data,
                "Bus": card.bus,
            }
            for kind, count in card.channel_kinds:
                entry[kind] = str(count)
            entry.update({
                "Firmware": no_data,
                "Hardware Revision": no_data,
                "Serial Number": no_data,
                "Supply Voltage": no_data,
                "Temperature": no_data,
                "Frames RX": no_data,
                "Frames TX": no_data,
                "CRC Errors": no_data,
                "Timeouts": no_data,
                "Last Communication": no_data,
            })
            rows[card.label()] = entry

        return rows

    def _project_devices(self) -> list:
        """ProjectManager.config["devices"] - one row per (card, kind).
        An absent project manager (isolated widget tests) is an EMPTY
        controller, not a default one."""
        config = getattr(self.project_manager, "config", None)
        return list(config.get("devices", [])) if isinstance(config, dict) else []

    def _build_tree_from_project(self):
        """EPW CORE, its buses, and the cards on each - nothing else.

        A controller with no cards gets the CORE node alone. That is the
        honest picture of an empty project; the four default devices
        this used to draw were not.
        """
        root = QTreeWidgetItem(self.tree, [self.topology.core_name])
        for bus in self.topology.buses:
            bus_item = QTreeWidgetItem(root, [bus.label()])
            for card in bus.cards:
                QTreeWidgetItem(bus_item, [card.label()])

    def _seed_device_statuses(self):
        """Read each Device.*.Status tag's *current* value directly,
        rather than relying solely on a future tag_changed event - the
        same 'seed from current value, don't just wait for a signal'
        pattern used to fix the Main View Device Status panel's identical
        bug (a one-shot ONLINE transition can fire on SimulatorDriver's
        background thread before this page even exists, and would
        otherwise be missed forever)."""
        for key, tag in self._device_status_tags.items():
            value = self.tag_manager.get_value(tag)
            if value is not None:
                self._apply_device_status(key, value, "GOOD")

    def _on_device_status_tag_changed(self, tag_name, value, quality):
        for key, tag in self._device_status_tags.items():
            if tag == tag_name:
                self._apply_device_status(key, value, quality)
                return

    def _apply_device_status(self, node_key, value, quality):
        node = next((n for n in self.canvas.nodes if n.key == node_key), None)
        if node is None:
            return
        # Same OFFLINE-on-bad-quality rule as DeviceStatusPanel.update_label
        # in page_entry_gate.py, for consistency between the two views.
        node.status = "OFFLINE" if (quality == "BAD" or value == "OFFLINE") else value
        self.canvas.update()
        # If this node's details happen to be the ones on screen right
        # now, refresh the info table's Status row too instead of leaving
        # it showing a stale value until the operator reselects the node.
        selected = self.tree.selectedItems()
        if selected and node_key in selected[0].text(0):
            self.on_tree_selection_changed()

    def on_diagram_clicked(self, name):
        # Find matching node in tree and select it (this will trigger on_tree_selection_changed)
        iterator = QTreeWidgetItemIterator(self.tree)
        while iterator.value():
            item = iterator.value()
            if name in item.text(0):
                self.tree.setCurrentItem(item)
                return
            iterator += 1

    def on_tree_selection_changed(self):
        items = self.tree.selectedItems()
        if not items:
            return
            
        node_name = items[0].text(0)
        # node_name itself (device/subsystem name) is intentionally left
        # untranslated - see SESSION_REPORT.md: it's cross-referenced by
        # exact-string matching against the tree, the diagram canvas node
        # keys/names, and self.sim_data's dict keys, so translating it
        # would require touching matching logic in this file and in
        # topology_canvas.py, which is out of this task's scope.
        self.lbl_info_title.setText(tr("pages.system_topology.info_title_for", name=node_name.upper()))
        
        # Highlight diagram widget
        for n in self.canvas.nodes:
            n.selected = (n.name in node_name or n.key in node_name)
        self.canvas.update()
        
        # Fallback to ELA-01, ADA-01, EPM-01 prefix matching
        lookup_key = None
        for k in self.sim_data.keys():
            if k in node_name:
                lookup_key = k
                break
                
        # Clear existing rows
        self.info_table.setRowCount(0)
            
        if lookup_key:
            # Copy so the live status override below never mutates
            # sim_data itself - the fabricated placeholder fields
            # (Firmware, Frames RX/TX, Temperature, ...) stay as they
            # were for next time, only the exact top-level "Status" key
            # gets replaced with the real, live value from the node this
            # info table row set mirrors.
            data = dict(self.sim_data[lookup_key])
            node = next((n for n in self.canvas.nodes if n.key == lookup_key), None)
            if node is not None and "Status" in data:
                data["Status"] = node.status
            for k, val in data.items():
                row = self.info_table.rowCount()
                self.info_table.insertRow(row)
                self.info_table.setItem(row, 0, QTableWidgetItem(k))
                
                if "Status" in k:
                    lbl = StatusLabel(val)
                    self.info_table.setCellWidget(row, 1, lbl)
                else:
                    self.info_table.setItem(row, 1, QTableWidgetItem(val))
        else:
            # Generic/Future devices
            self.info_table.insertRow(0)
            self.info_table.setItem(0, 0, QTableWidgetItem(tr("pages.system_topology.fallback_property")))
            self.info_table.setItem(0, 1, QTableWidgetItem(tr("pages.system_topology.fallback_value")))
