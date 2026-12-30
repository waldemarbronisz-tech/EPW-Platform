"""THE Main View: the screen Studio embedded in projekt.epw, live.

This page used to sit next to a second one - a hand-built drawing of one
particular entry gate, with a measurement panel whose voltages, currents
and power were invented by a 250 ms timer and a device-feedback path that
succeeded 95% of the time by random(). That page is gone (owner's
instruction: "main view ma mieć tylko obraz z synoptic - tam umieszczamy
wizualizację pomiarów"), and this is what the operator sees instead. A
real measurement reaches them the way every other value does: drawn on
the screen in the Synoptic editor, bound to a real point.

Shows why when there is nothing to draw (no screens in the project, a
refused document, the symbol geometry file missing) instead of a blank
canvas, and offers a selector when the project carries several screens.

A click on a symbol bound to a SWITCHED apparatus takes the ordinary
command path: Operator access, a confirmation popup, then
CommandManager.request_command(<apparatus id>, CLOSE|OPEN) - the
apparatus's own command definitions (apparatus.py's
apparatus_command_definitions()) decide what that does on the outputs.

A click on a push button (scada.push_button, owner 2026-09-24: "Przycisk
robimy - robota synoptyki, ale w logice też chcę bity") writes one of the
logic's IN bits through the one door every outside write takes,
InternalBitGate (the bit's own panel level, audit, a forced bit
refuses): TOGGLE flips it, PULSE sets it and clears it pulse_ms later.
No confirmation popup - a push button IS the confirmation.
"""
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

from epw_os.core.access_manager import AccessLevel
from epw_os.core.logging import log
from epw_os.core.screen_set import has_screen, initial_screen_id, screen_document, screen_list
from epw_os.gui.synoptic.screen_state import BUTTON_MODE_PULSE, command_for_toggle, push_button_mode
from shared import alarm_buttons as AB
from epw_os.gui.synoptic.screen_widget import SynopticScreenWidget
from epw_os.i18n import tr


class PageSynoptic(QWidget):
    def __init__(self, tag_manager, project_manager=None, apparatus_registry=None, access_manager=None,
                 command_manager=None, parent=None, internal_bits=None, intrusion_manager=None,
                 black_box=None):
        super().__init__(parent)
        self.tag_manager = tag_manager
        self.black_box = black_box                  # Etap G: the time slider reads the past from it
        self.intrusion_manager = intrusion_manager  # Etap E: the alarm buttons ask it, it asks CommandManager
        self.project_manager = project_manager
        self.apparatus_registry = apparatus_registry
        self.access_manager = access_manager
        self.command_manager = command_manager
        self.internal_bits = internal_bits          # InternalBitGate - the push buttons write through it
        self._pulse_timers = {}                     # bit id -> QTimer clearing a PULSE

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        title = QLabel(tr("nav.main_diagram"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("PageHeader")
        layout.addWidget(title)

        # One project can carry several screens (SPEC: "screens: name,
        # kolejność przełączania"); the row appears only when there is
        # more than one to switch between.
        self.screen_row = QWidget(self)
        row_layout = QHBoxLayout(self.screen_row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.addWidget(QLabel(tr("pages.synoptic.screen_label")))
        self.screen_selector = QComboBox()
        self.screen_selector.setMinimumWidth(220)
        self.screen_selector.currentIndexChanged.connect(self._on_screen_selected)
        row_layout.addWidget(self.screen_selector)
        row_layout.addStretch()
        layout.addWidget(self.screen_row)
        self.screen_row.setVisible(False)
        self._document = {}

        self.status_label = QLabel("")
        self.status_label.setObjectName("SynopticStatus")
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        # Etap G: the black box's time slider. Replay shows a past moment
        # through the same widget and the same TagReader; every control
        # is inactive until "Live". Hidden on a core without a box.
        self.replay_row = QWidget(self)
        replay_layout = QHBoxLayout(self.replay_row)
        replay_layout.setContentsMargins(0, 0, 0, 0)
        self.replay_button = QPushButton(tr("pages.synoptic.replay_button"))
        self.replay_button.setCheckable(True)
        self.replay_button.toggled.connect(self._toggle_replay)
        replay_layout.addWidget(self.replay_button)
        self.replay_slider = QSlider(Qt.Orientation.Horizontal)
        self.replay_slider.setEnabled(False)
        self.replay_slider.valueChanged.connect(self._on_replay_slider)
        replay_layout.addWidget(self.replay_slider, stretch=1)
        self.replay_time = QLabel("")
        self.replay_time.setMinimumWidth(150)
        replay_layout.addWidget(self.replay_time)
        self.replay_dump_button = QPushButton(tr("pages.synoptic.replay_dump"))
        self.replay_dump_button.clicked.connect(self.dump_black_box)
        replay_layout.addWidget(self.replay_dump_button)
        layout.addWidget(self.replay_row)
        self.replay_row.setVisible(black_box is not None)
        self._replay_start = 0.0

        self.screen = SynopticScreenWidget(self)
        self.screen.object_clicked.connect(self._on_object_clicked)
        layout.addWidget(self.screen, stretch=1)

        self.reload()

    # -- data -------------------------------------------------------------------------

    def reload(self):
        """Re-reads the embedded screens and the analog units from the
        project manager - call after a project (re)load. Opens the screen
        the panel had open before the restart when the project still has
        it, otherwise the one the editor left active."""
        screens = {}
        analog_units = {}
        if self.project_manager is not None:
            getter = getattr(self.project_manager, "get_embedded_screens", None)
            screens = getter() if callable(getter) else {}
            points = getattr(self.project_manager, "get_analog_points", None)
            for point in (points() if callable(points) else []) or []:
                if isinstance(point, dict) and point.get("tag"):
                    analog_units[point["tag"]] = point.get("unit") or ""
        self._document = screens or {}
        if self.replay_button.isChecked():
            self.replay_button.setChecked(False)    # a new project is read live
        self.screen.set_sources(self.tag_manager, self.apparatus_registry, analog_units)

        entries = screen_list(self._document) if self._document else []
        remembered = None
        if self.project_manager is not None:
            getter = getattr(self.project_manager, "get_last_synoptic_screen", None)
            remembered = getter() if callable(getter) else None
        chosen = remembered if (remembered and has_screen(self._document, remembered))             else initial_screen_id(self._document)

        self.screen_selector.blockSignals(True)
        self.screen_selector.clear()
        for entry in entries:
            self.screen_selector.addItem(entry["name"] or entry["id"], entry["id"])
        index = self.screen_selector.findData(chosen)
        if index >= 0:
            self.screen_selector.setCurrentIndex(index)
        self.screen_selector.blockSignals(False)
        self.screen_row.setVisible(len(entries) > 1)

        self._show_screen(chosen, remember=False)

    def _on_screen_selected(self, index: int):
        screen_id = self.screen_selector.itemData(index)
        if screen_id is not None:
            self._show_screen(screen_id)

    def _show_screen(self, screen_id, remember: bool = True):
        """Draws one screen of the document and (unless this is the
        restore at load) remembers it in runtime_state.json."""
        self.screen.set_screen(screen_document(self._document, screen_id) if self._document else {})
        if remember and self.project_manager is not None:
            setter = getattr(self.project_manager, "set_last_synoptic_screen", None)
            if callable(setter):
                setter(screen_id)
        self._update_status(bool(self._document))

    def _update_status(self, has_section: bool):
        messages = []
        if not has_section:
            messages.append(tr("pages.synoptic.no_screens"))
        elif self.screen.load_error:
            messages.append(tr("pages.synoptic.screen_refused", reason=self.screen.load_error))
        if self.screen.geometry_problem:
            messages.append(tr("pages.synoptic.geometry_missing", reason=self.screen.geometry_problem))
        elif self.screen.document is not None and self.screen.document.warnings:
            messages.append(tr("pages.synoptic.screen_warnings", count=len(self.screen.document.warnings)))
        self.status_label.setText("\n".join(messages))
        self.status_label.setVisible(bool(messages))

    def shutdown(self):
        for timer in self._pulse_timers.values():
            timer.stop()
        self.screen.shutdown()

    # -- Etap G: replay ----------------------------------------------------------------

    @property
    def replaying(self) -> bool:
        return self.screen.replaying

    def _toggle_replay(self, checked: bool):
        if not checked:
            self.replay_slider.setEnabled(False)
            self.replay_time.setText("")
            self.replay_button.setText(tr("pages.synoptic.replay_button"))
            self.screen.set_replay(None)
            self._update_status(bool(self._document))
            return
        span = self.black_box.span() if self.black_box is not None else None
        if span is None or span[1] - span[0] < 1.0:
            self.replay_button.blockSignals(True)
            self.replay_button.setChecked(False)
            self.replay_button.blockSignals(False)
            self.status_label.setText(tr("pages.synoptic.replay_empty"))
            self.status_label.setVisible(True)
            return
        self._replay_start = span[0]
        seconds = int(span[1] - span[0])
        self.replay_slider.blockSignals(True)
        self.replay_slider.setRange(0, seconds)
        self.replay_slider.setValue(seconds)
        self.replay_slider.blockSignals(False)
        self.replay_slider.setEnabled(True)
        self.replay_button.setText(tr("pages.synoptic.replay_live"))
        self._on_replay_slider(seconds)

    def show_moment(self, at: float):
        """Replays the moment `at` (epoch seconds): the slider moves there
        and the screen reads the black box's snapshot of it."""
        if not self.replay_button.isChecked():
            self.replay_button.setChecked(True)
        if not self.replay_button.isChecked():
            return
        self.replay_slider.setValue(int(round(at - self._replay_start)))

    def _on_replay_slider(self, value: int):
        if not self.replay_button.isChecked() or self.black_box is None:
            return
        snapshot = self.black_box.state_at(self._replay_start + value)
        if snapshot is None:
            return
        self.screen.set_replay(snapshot)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(snapshot.at))
        self.replay_time.setText(stamp)
        self.status_label.setText(tr("pages.synoptic.replay_status", time=stamp))
        self.status_label.setVisible(True)

    def dump_black_box(self) -> str:
        """Writes the box to a file (Operator). Returns the path, or ""."""
        if self.black_box is None:
            return ""
        main_window = self.window()
        access = self.access_manager or getattr(main_window, "access_manager", None)
        if access is not None and not access.has_access(AccessLevel.OPERATOR):
            deny = getattr(main_window, "deny_access", None)
            if callable(deny):
                deny(AccessLevel.OPERATOR, tr("pages.synoptic.replay_access_purpose"))
            return ""
        actor, _user_id, _level = self._who(access)
        try:
            path = self.black_box.dump(reason="panel", actor=actor)
        except Exception as exc:  # noqa: BLE001 - the reason goes to the person, never a traceback
            QMessageBox.warning(self, tr("pages.synoptic.replay_dumped_title"),
                                tr("pages.synoptic.replay_dump_failed", reason=str(exc)))
            return ""
        events = self.black_box.status().get("events", 0)
        QMessageBox.information(self, tr("pages.synoptic.replay_dumped_title"),
                                tr("pages.synoptic.replay_dumped", events=events, path=path))
        return path

    # -- commands ----------------------------------------------------------------------

    def _on_object_clicked(self, obj, presentation, global_pos):
        if self.replaying:
            return                                  # etap G: the past takes no commands
        if presentation is None or not presentation.commandable:
            return
        if presentation.action:
            self.press_alarm_button(obj, presentation.action, presentation.target)
            return
        if presentation.bit:
            self.press_button(obj, presentation.bit)
            return
        apparatus = presentation.apparatus
        main_window = self.window()
        access = self.access_manager or getattr(main_window, "access_manager", None)
        if access is not None and not access.has_access(AccessLevel.OPERATOR):
            deny = getattr(main_window, "deny_access", None)
            if callable(deny):
                deny(AccessLevel.OPERATOR, "Device control from the Synoptic screen")
            return
        action = command_for_toggle(apparatus, self.screen._tag_reader)
        if action is None:
            QMessageBox.information(self, tr("pages.synoptic.state_unknown_title"),
                                    tr("pages.synoptic.state_unknown", device=apparatus.id))
            return
        if not self.confirm_command(apparatus, action, global_pos):
            return
        self.send_command(apparatus.id, action)

    # -- push buttons ------------------------------------------------------------------

    def press_button(self, obj, bit_id: str) -> bool:
        """One click of a push button: TOGGLE writes the opposite of the
        bit's value (an unreadable bit counts as FALSE, so the first
        click sets it); PULSE writes TRUE and, pulse_ms later, FALSE.
        Every write goes through InternalBitGate - the level the bit's
        registry entry asks for, the audit trail, the refusal while a
        force holds it - and a refusal is shown with the gate's reason."""
        gate = self.internal_bits or getattr(self.window(), "internal_bits", None)
        if gate is None:
            log.error("Synoptic page: no internal-bit gate - push button not written.")
            return False
        mode, pulse_ms = push_button_mode(obj)
        if mode == BUTTON_MODE_PULSE:
            if not self._write_bit(gate, bit_id, True):
                return False
            timer = self._pulse_timers.get(bit_id)
            if timer is None:
                timer = QTimer(self)
                timer.setSingleShot(True)
                timer.timeout.connect(lambda b=bit_id: self._end_pulse(b))
                self._pulse_timers[bit_id] = timer
            timer.start(pulse_ms)
            return True
        current = self.tag_manager.get_value(bit_id) if self.tag_manager is not None else None
        return self._write_bit(gate, bit_id, not bool(current))

    # -- alarm buttons (Etap E) --------------------------------------------------------

    def press_alarm_button(self, obj, action: str, target: str) -> bool:
        """One click of an alarm button: ask the intrusion system for
        `action` on `target` (a zone or line id of the project).

        The level is the one the intrusion page asks for the same action
        (Operator to arm, disarm, silence; Engineer to bypass or walk-
        test), the person confirms first, and the request goes to
        IntrusionManager.request_action() - with an ADA-SEC module that
        is a request through CommandManager to the module, never a
        write of an output from here. A refusal is shown with its
        reason; an arm that meets an open line asks "arm anyway?" with
        the lines named, exactly as the intrusion page does."""
        main_window = self.window()
        access = self.access_manager or getattr(main_window, "access_manager", None)
        needed = AccessLevel.ENGINEER if action in AB.ENGINEER_ACTIONS else AccessLevel.OPERATOR
        if access is not None and not access.has_access(needed):
            deny = getattr(main_window, "deny_access", None)
            if callable(deny):
                deny(needed, tr("pages.synoptic.alarm_access_purpose", action=self._alarm_action_label(action)))
            return False
        manager = self.intrusion_manager or getattr(main_window, "intrusion_manager", None)
        if manager is None:
            self._refuse_alarm(action, target, tr("pages.synoptic.alarm_no_intrusion"))
            return False
        target_name = self._alarm_target_name(manager, action, target)
        if not self.confirm_alarm_action(action, target_name):
            return False
        actor, user, level = self._who(access)
        result = manager.request_action(action, target or None, actor=actor, level=level, user=user)
        if result.needs_confirmation:
            if not self.confirm_arm_anyway(manager, target, target_name, result):
                return False
            result = manager.request_action(action, target or None, actor=actor, level=level, user=user, force=True)
        if not result.accepted:
            self._refuse_alarm(action, target_name, result.reason or "?")
            return False
        return True

    def _who(self, access) -> tuple:
        """(actor for the register, signed-in user id or None, level) -
        the same three the intrusion page passes."""
        getter = getattr(access, "current_actor", None)
        level = getattr(access, "level", None) or AccessLevel.OPERATOR
        actor = getter() if callable(getter) else level
        user_getter = getattr(access, "current_user_id", None)
        user = user_getter() if callable(user_getter) else None
        return actor, user, level

    @staticmethod
    def _alarm_action_label(action: str) -> str:
        return tr(f"pages.synoptic.alarm_action_{action.lower()}") if action in AB.ALARM_ACTIONS else action

    @staticmethod
    def _alarm_target_name(manager, action: str, target: str) -> str:
        kind = AB.target_kind(action)
        if kind == "zone":
            zone = next((z for z in manager.get_zones() if z["id"] == target), None)
            return zone["name"] if zone else (target or "?")
        if kind == "line":
            line = next((l for l in manager.get_lines() if l["id"] == target), None)
            return line["name"] if line else (target or "?")
        return tr("pages.synoptic.alarm_target_system")

    def confirm_alarm_action(self, action: str, target_name: str) -> bool:
        """"Arm 'Parter'?" before anything is asked - a subclass or a test
        can replace it."""
        answer = QMessageBox.question(
            self, tr("pages.synoptic.alarm_confirm_title"),
            tr("pages.synoptic.alarm_confirm_text", action=self._alarm_action_label(action), target=target_name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def confirm_arm_anyway(self, manager, zone_id: str, zone_name: str, result) -> bool:
        """The intrusion page's own ArmConfirmPopup, naming the open and
        faulted lines - never a silent force."""
        from epw_os.gui.pages.page_intrusion import ArmConfirmPopup
        lines_by_id = {l["id"]: l for l in manager.get_lines()}
        violated = [lines_by_id[lid]["name"] for lid in result.violated_line_ids if lid in lines_by_id]
        faulted = [lines_by_id[lid]["name"] for lid in result.fault_line_ids if lid in lines_by_id]
        popup = ArmConfirmPopup(zone_name, violated, faulted, self)
        return bool(popup.exec())

    def _refuse_alarm(self, action: str, target_name: str, reason: str):
        log.warning(f"Synoptic alarm button {action} {target_name!r} refused: {reason}")
        QMessageBox.warning(self, tr("pages.synoptic.alarm_refused_title"),
                            tr("pages.synoptic.alarm_refused_text", action=self._alarm_action_label(action),
                               target=target_name, reason=reason))

    def _end_pulse(self, bit_id: str):
        gate = self.internal_bits or getattr(self.window(), "internal_bits", None)
        if gate is not None:
            self._write_bit(gate, bit_id, False, quiet=True)

    def _write_bit(self, gate, bit_id: str, value: bool, quiet: bool = False) -> bool:
        access = self.access_manager or getattr(self.window(), "access_manager", None)
        actor = getattr(access, "level", None) or "Operator"
        ok, reason = gate.write(bit_id, value, actor=actor, source="PANEL")
        if not ok and not quiet:
            QMessageBox.warning(self, tr("pages.synoptic.button_refused_title"),
                                tr("pages.synoptic.button_refused_text", bit=bit_id, reason=reason))
        return bool(ok)

    def confirm_command(self, apparatus, action: str, global_pos=None) -> bool:
        """The same ConfirmationPopup the Main View uses; a subclass or a
        test can replace it."""
        from epw_os.gui.widgets.popups import ConfirmationPopup
        current = tr("pages.common.state_open") if action == "CLOSE" else tr("pages.common.state_closed")
        popup = ConfirmationPopup(apparatus.id, current, action, tr("access.operator"), self)
        if global_pos is not None:
            popup.move(global_pos)
        return bool(popup.exec())

    def send_command(self, apparatus_id: str, action: str) -> bool:
        command_manager = self.command_manager or getattr(self.window(), "command_manager", None)
        if command_manager is None:
            log.error("Synoptic page: no command manager - command not sent.")
            return False
        permitted, reasons = command_manager.request_command(apparatus_id, action)
        if not permitted:
            QMessageBox.warning(self, tr("pages.synoptic.command_rejected_title"),
                                tr("pages.synoptic.command_rejected_text", reason=(reasons or ["?"])[0]))
        return bool(permitted)
