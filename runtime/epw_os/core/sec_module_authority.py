"""ADA Secure is the authority over the alarm; EPW OS reads it and asks.

Etap C of "pięć płytek". Until now this controller WAS the alarm system:
`intrusion_manager.py` counts line violations from DI tags, holds each
zone's arming and each line's bypass, writes them to `runtime_state.json`
and restores them after a restart. SEC01 rev. A is a standalone panel -
it runs the alarm without CORE at all, keeps arming and a running alarm
in its own Flash, and neither a restart of this controller nor losing it
entirely ever disarms anything.

Two owners of one state is the failure here. A Raspberry Pi coming back
from a power cut would re-apply what IT remembered and could arm or
disarm against the module. So:

**When the project has an `ADA-SEC` card, the module decides.** This
controller stops computing and stops storing. Arming, disarming, bypass,
unbypass and the walk test leave as REQUESTS through `CommandManager`,
exactly like every other command, and the module's own report is the only
state anything here displays.

WHY BYPASS MAY NOT LIVE IN runtime_state.json
---------------------------------------------
EPW OS is one of the askers, never the only road: with it dead, the alarm
must still be operable - armed, disarmed, bypassed and **unbypassed** -
from a keypad on the alarm bus. A bypass recorded on this side would be
impossible to lift at precisely the moment it needs lifting. So for an
`ADA-SEC` project this module holds no arming and no bypass; it reads
them and sends requests.

A bypass drops at disarm (Waldek's decision, one arming cycle). The
module enforces that, not this file - a forgotten bypass is the classic
alarm-system failure and the place to prevent it is the panel's own
Flash, which outlives the controller.

WHAT "I DO NOT KNOW" LOOKS LIKE
-------------------------------
Losing the module does not make the site calm. Every tag this module
publishes goes to BAD quality on link loss and keeps its last value;
nothing is zeroed and nothing reads SECURE. Absence of data is not
absence of an event - the screen says "no data", never "secure".

A difference between what the module reports and what was asked of it is
an ALARM, not a quiet correction - the same stance the settings checksum
already takes.

Nothing here energizes an output. Nothing here imports `safety_kernel`.
"""
import threading
import time

from epw_os.core.logging import log
from epw_os.core.tag_manager import TagQuality, TagType

try:  # the controller runs with the repository root on sys.path
    from shared import module_catalog as MC
except ImportError:  # pragma: no cover - packaged runtime loads it by path
    import module_catalog as MC  # type: ignore


MODEL_SEC = MC.MODEL_SEC
TAG_PREFIX = "Security.Module"

# How long the module may take to show the state that was asked of it
# before the difference counts as a discrepancy. An arm with an exit
# delay legitimately takes the delay plus a poll, so this is deliberately
# generous: a false discrepancy alarm teaches operators to ignore the
# real one.
DISCREPANCY_GRACE_SECONDS = 120.0

DISCREPANCY_ALARM_ID = "SEC_MODULE_DISCREPANCY"
LINK_ALARM_ID = "SEC_MODULE_LINK_LOST"


def sec_card_ids(project_manager) -> list:
    """The ids of the project's `ADA-SEC` cards, in project order.

    Read from `ProjectManager.config["devices"]` - the list runtime
    already builds from `projekt.epw` - so there is no second opinion
    about which modules a project has. One card produces one entry per
    channel kind there, so the ids are de-duplicated here."""
    config = getattr(project_manager, "config", None) or {}
    seen = []
    for record in config.get("devices", ()) or ():
        if str((record or {}).get("model", "") or "").strip().upper() != MODEL_SEC:
            continue
        card_id = (record or {}).get("id")
        if card_id and card_id not in seen:
            seen.append(card_id)
    return seen


def module_is_authority(project_manager) -> bool:
    """Whether the alarm belongs to a module rather than to this software.

    `False` for every project without an `ADA-SEC` card - and then
    `intrusion_manager.py` keeps working exactly as it always did, on DI
    from an ADA-16. Two modes, one screen; the older mode is not weakened
    to make room for this one."""
    return bool(sec_card_ids(project_manager))


def command_tag(card_id: str) -> str:
    """The tag one ADA Secure module's requests are written to. The
    Modbus driver turns a write of this tag into the FC16 of
    COMMAND_BLOCK_SEC; the simulator (etap F) answers it the same way."""
    return f"{TAG_PREFIX}.{card_id}.CommandRequest"


def sec_command_definitions(card_ids, driver_for_tag=None) -> dict:
    """`CommandManager.load_definitions()` entries for every ADA Secure
    module: `<card>.SEC.ARM_FULL`, `.DISARM`, `.BYPASS_LINE` and the rest.

    Every operator action on the alarm is a command definition like any
    other, so it passes the Safety Kernel, the logic interlock, LOCAL/
    REMOTE, the permissions and training mode on exactly the same
    footing - there is no second, shorter road for "just the alarm".

    No `feedback_tag`: the module answers in its own result register and
    this controller judges the outcome from the module's reported STATE
    (SecModuleAuthority._evaluate_discrepancy()), not from a coil
    reading back. A command that reported SUCCESS here means "the
    request went out", never "the alarm is now armed".
    """
    driver_for_tag = driver_for_tag or (lambda tag: "SIM_DRIVER")
    definitions = {}
    for card_id in card_ids or ():
        tag = command_tag(card_id)
        for code, action in sorted(MC.SEC_CMD_NAMES.items()):
            definitions[f"{card_id}.SEC.{action}"] = {
                "driver_id": driver_for_tag(tag),
                "output_tag": tag,
                "output_value": code,
            }
    return definitions


class SecModuleAuthority:
    """The module's reported alarm state as tags, and operator actions as
    requests through `CommandManager`.

    `command_manager` may be None (the composition has no command path
    yet): every request is then refused with a reason, which is right -
    an operator must not be shown a button that silently does nothing.
    """

    def __init__(self, tag_manager, card_id, command_manager=None, audit_logger=None,
                 alarm_manager=None, zone_numbers=None, line_numbers=None):
        self.tag_manager = tag_manager
        self.card_id = card_id
        self.command_manager = command_manager
        self.audit_logger = audit_logger
        self.alarm_manager = alarm_manager
        # {zone_id: register number} and {line_id: 1..24} - the project's
        # own names mapped onto what the module's registers hold, built by
        # whoever owns the project (shared.module_catalog.sec_zone_number).
        self.zone_numbers = dict(zone_numbers or {})
        self.line_numbers = dict(line_numbers or {})

        self._lock = threading.RLock()
        self._sequence = 0
        self._link_ok = False
        self._state = {}            # the module's last report, as read
        self._bypassed = set()      # line numbers, from the module - never a local record
        self._pending = None        # {"code", "argument", "sequence", "asked_at", "user"}
        self._outgoing = None       # (code, argument, sequence) of the request being handed to the driver
        self._discrepancy = None

    # --- tags ------------------------------------------------------------

    def _tag(self, suffix: str) -> str:
        return f"{TAG_PREFIX}.{self.card_id}.{suffix}"

    def register_tags(self):
        """Every tag starts at BAD quality: before the first read, this
        controller genuinely does not know what the module is doing, and
        a tag that starts GOOD at DISARMED would be a lie told at every
        boot."""
        add = self.tag_manager.add_tag
        add(self._tag("SystemState"), "UNKNOWN", TagType.STRING, quality=TagQuality.BAD,
            description="The module's own alarm state - DISARMED / ARMED / ENTRY_DELAY / "
                        "EXIT_DELAY / ALARM. Read from the module, never decided here.")
        add(self._tag("Alarm"), False, TagType.BOOL, quality=TagQuality.BAD,
            description="The module reports an alarm (any of its alarm flags).")
        add(self._tag("AlarmFlags"), 0, TagType.INT, quality=TagQuality.BAD,
            description="The module's raw alarm flag word (SEC_ALARM_*).")
        add(self._tag("BypassedLines"), "", TagType.STRING, quality=TagQuality.BAD,
            description="Which lines the MODULE reports as bypassed, comma separated. "
                        "This is the module's state, not a record kept here.")
        add(self._tag("BypassedCount"), 0, TagType.INT, quality=TagQuality.BAD,
            description="How many lines the module reports as bypassed - shown at all times, "
                        "never behind a subpage.")
        # Etap F: what the module answered in 403 for the last request.
        add(self._tag("LastRequestResult"), "", TagType.STRING,
            description="The module's answer to the last request: ACCEPTED, REFUSED_NOT_READY, "
                        "REFUSED_UNKNOWN, REFUSED_LOCAL - as read from register 403, never assumed.")
        add(self._tag("DetectorWarmupRemaining"), 0, TagType.INT, quality=TagQuality.BAD,
            description="Seconds of detector warm-up left, as the module reports it. "
                        "A warm-up is a visible state, not silence.")
        add(self._tag("LinkOk"), False, TagType.BOOL, quality=TagQuality.BAD,
            description="Whether the module answered the last poll. False means "
                        "'no data', which is not the same as 'secure'.")
        add(self._tag("Discrepancy"), False, TagType.BOOL, quality=TagQuality.BAD,
            description="The module's state differs from what was asked of it - an alarm, "
                        "never a quiet correction.")
        add(self._tag("CommandRequest"), 0, TagType.INT, quality=TagQuality.GOOD,
            description="The last request code written towards the module (SEC_CMD_*). A request, "
                        "not a state - the module's own report is the state.")
        for line in range(1, MC.SEC_LINE_COUNT + 1):
            add(self._tag(f"Line.{line}.State"), "UNDETERMINED", TagType.STRING, quality=TagQuality.BAD,
                description=f"Line {line} as the module classifies it - SECURE / VIOLATED / TAMPER / "
                            f"SHORT / FAULT_OPEN / UNDETERMINED.")
            add(self._tag(f"Line.{line}.Bypassed"), False, TagType.BOOL, quality=TagQuality.BAD,
                description=f"Line {line} is bypassed in the MODULE.")

    def _publish(self, suffix, value, quality=TagQuality.GOOD):
        self.tag_manager.update_tag(self._tag(suffix), value, quality)

    # --- reading the module ----------------------------------------------

    def apply_module_image(self, words: dict):
        """One poll's answer: `{register address: value}` covering
        `IMAGE_BLOCK_SEC`. Publishes everything the module said, at GOOD
        quality, and nothing it did not say."""
        def word(address, default=0):
            value = words.get(address, words.get(str(address), default))
            try:
                return int(value)
            except (TypeError, ValueError):
                return default

        state_code = word(MC.IMAGE_SEC_SYSTEM_STATE, -1)
        flags = word(MC.IMAGE_SEC_ALARM_FLAGS)
        bypass_low = word(MC.IMAGE_SEC_BYPASS_LOW)
        bypass_high = word(MC.IMAGE_SEC_BYPASS_HIGH)
        warmup = word(MC.IMAGE_SEC_WARMUP_REMAINING)
        bypassed = MC.sec_bypassed_lines(bypass_low, bypass_high)

        with self._lock:
            self._link_ok = True
            self._bypassed = bypassed
            self._state = {
                "system_state": MC.SEC_SYSTEM_STATE_NAMES.get(state_code, "UNKNOWN"),
                "system_state_code": state_code,
                "alarm_flags": flags,
                "warmup_remaining": warmup,
            }

        self._publish("LinkOk", True)
        self._publish("SystemState", MC.SEC_SYSTEM_STATE_NAMES.get(state_code, "UNKNOWN"))
        # "Alarm" is any flag the module raised, not only the ALARM state:
        # a tamper with the system disarmed is an alarm and must not read
        # as calm because the state word says DISARMED.
        self._publish("Alarm", bool(flags) or state_code == MC.SEC_SYSTEM_ALARM)
        self._publish("AlarmFlags", flags)
        self._publish("BypassedLines", ",".join(str(n) for n in sorted(bypassed)))
        self._publish("BypassedCount", len(bypassed))
        self._publish("DetectorWarmupRemaining", warmup)
        for line in range(1, MC.SEC_LINE_COUNT + 1):
            code = word(MC.IMAGE_SEC_LINE_STATE_BASE + line - 1, MC.SEC_STATE_UNDETERMINED)
            name = MC.SEC_STATE_NAMES.get(code, "UNDETERMINED")
            # An unrecognised code is NOT silently SECURE: a firmware this
            # controller does not understand is a thing it does not know.
            quality = TagQuality.GOOD if code in MC.SEC_STATE_NAMES else TagQuality.BAD
            self._publish(f"Line.{line}.State", name, quality)
            self._publish(f"Line.{line}.Bypassed", line in bypassed)

        if self.alarm_manager is not None:
            self.alarm_manager.clear_alarm(self._alarm_id(LINK_ALARM_ID))
        self._apply_command_answer(words)
        self._evaluate_discrepancy()

    def _apply_command_answer(self, words: dict):
        """Etap F: registers 402/403 as the driver read them back. The
        module answers in 403 for the sequence in 402; an answer for
        another sequence is not ours, and 0 (PENDING) is not an answer.
        A refusal ends the request here - audited, published, never
        turned into a local change - and is NOT a discrepancy: the
        module said no, which is its right."""
        if MC.COMMAND_SEC_SEQUENCE not in words and str(MC.COMMAND_SEC_SEQUENCE) not in words:
            return
        sequence = words.get(MC.COMMAND_SEC_SEQUENCE, words.get(str(MC.COMMAND_SEC_SEQUENCE)))
        result = words.get(MC.COMMAND_SEC_RESULT, words.get(str(MC.COMMAND_SEC_RESULT)))
        try:
            sequence, result = int(sequence), int(result)
        except (TypeError, ValueError):
            return
        with self._lock:
            pending = dict(self._pending) if self._pending else None
        if pending is None or pending["sequence"] != sequence or result == MC.SEC_CMD_RESULT_PENDING:
            return
        name = MC.SEC_CMD_RESULT_NAMES.get(result, f"RESULT_{result}")
        asked = MC.SEC_CMD_NAMES.get(pending["code"], pending["code"])
        if result in MC.SEC_CMD_REFUSALS or result not in MC.SEC_CMD_RESULT_NAMES:
            with self._lock:
                self._pending = None
            detail = (f"ADA Secure {self.card_id}: {asked} (argument {pending['argument']}, sequence {sequence}) "
                      f"refused by the module: {name}")
            log.warning(detail)
            if self.audit_logger is not None:
                self.audit_logger.record("SEC_MODULE_REFUSED", pending.get("user", "SYSTEM"), detail, success=False)
            self._publish("LastRequestResult", name)
            return
        # ACCEPTED: the state is still judged from the module's report
        # (_evaluate_discrepancy); only the answer itself is published.
        self._publish("LastRequestResult", name)

    def mark_link_lost(self, reason: str = ""):
        """The module did not answer. Every tag keeps its last value and
        goes to BAD quality - no zeroing, no SECURE, no "calm"."""
        with self._lock:
            was_ok = self._link_ok
            self._link_ok = False
        self._publish("LinkOk", False, TagQuality.BAD)
        for suffix in ("SystemState", "Alarm", "AlarmFlags", "BypassedLines",
                       "BypassedCount", "DetectorWarmupRemaining", "Discrepancy"):
            tag = self.tag_manager.get_tag(self._tag(suffix))
            # Keep the value, drop the quality. get_tag() returning None
            # (tags not registered) must not crash a poll failure path.
            if tag is not None:
                self.tag_manager.update_tag(self._tag(suffix), tag.value, TagQuality.BAD)
        for line in range(1, MC.SEC_LINE_COUNT + 1):
            for suffix in (f"Line.{line}.State", f"Line.{line}.Bypassed"):
                tag = self.tag_manager.get_tag(self._tag(suffix))
                if tag is not None:
                    self.tag_manager.update_tag(self._tag(suffix), tag.value, TagQuality.BAD)
        if was_ok:
            detail = f"ADA Secure {self.card_id}: no answer{' - ' + reason if reason else ''}. " \
                     f"The alarm state is now unknown, not calm."
            log.warning(detail)
            if self.audit_logger is not None:
                self.audit_logger.record("SEC_MODULE_LINK_LOST", "SYSTEM", detail, success=False)
        if self.alarm_manager is not None:
            self.alarm_manager.trigger_alarm(
                self._alarm_id(LINK_ALARM_ID),
                f"ADA Secure {self.card_id}: link lost - the alarm state is unknown",
                source_tag=self._tag("LinkOk"), priority=1,
            )

    # --- asking the module -------------------------------------------------

    def _alarm_id(self, base: str) -> str:
        return f"{base}_{self.card_id}"

    def request(self, action: str, target_id=None, user: str = "Operator") -> tuple:
        """Ask the module to do something. Returns `(accepted, reason)`.

        `action` is a `SEC_CMD_*` name (ARM_FULL, DISARM, BYPASS_LINE...),
        `target_id` the project's own zone id or line id. The request goes
        out through `CommandManager.request_command_ex()` and nowhere
        else: no output is written here, and there is no second path for
        "just this one".
        """
        code = MC.SEC_CMD_CODES.get(str(action or "").upper())
        if code is None:
            return False, f"ADA Secure: unknown action {action!r}"

        if code in MC.SEC_CMD_LINE_SCOPED:
            argument = self.line_numbers.get(target_id)
            if argument is None:
                return False, (f"ADA Secure: line {target_id!r} is not one of this module's 24 lines "
                               f"- a bypass must name a real circuit")
        elif code in MC.SEC_CMD_ZONE_SCOPED:
            if target_id in (None, "", "*"):
                argument = 0          # the whole system
            else:
                argument = self.zone_numbers.get(target_id)
                if argument is None:
                    return False, f"ADA Secure: zone {target_id!r} has no number in this project"
        else:
            argument = 0

        if self.command_manager is None:
            return False, ("ADA Secure: no command path in this composition - the request was NOT sent. "
                           "Nothing here writes an output directly.")

        with self._lock:
            self._sequence = (self._sequence + 1) & 0xFFFF
            sequence = self._sequence or 1
            self._sequence = sequence

        # Raises for a code/argument pair the module could not act on -
        # better here than as a word that bypasses a circuit nobody meant.
        MC.sec_command_words(code, argument, sequence)

        # Etap F: the driver asks for these three (outgoing_request()) when
        # CommandManager hands it the request, so 400-402 go out as one
        # FC16. Not tags: the request is not a state of anything.
        with self._lock:
            self._outgoing = (code, argument, sequence)
        target = f"{self.card_id}.SEC"
        record = self.command_manager.request_command_ex(
            target, MC.SEC_CMD_NAMES[code], user=user, source="GUI")
        state = getattr(record, "state", "")
        accepted = state not in ("BLOCKED", "FAILED", "TIMEOUT")
        reason = getattr(record, "reason", "") or ""

        if accepted:
            with self._lock:
                self._pending = {"code": code, "argument": argument, "sequence": sequence,
                                 "asked_at": time.monotonic(), "user": user}
        detail = (f"ADA Secure {self.card_id}: {MC.SEC_CMD_NAMES[code]} "
                  f"{'zone' if code in MC.SEC_CMD_ZONE_SCOPED else 'line'} {target_id or 'ALL'} "
                  f"-> {state}{(' - ' + reason) if reason else ''}")
        log.info(detail)
        if self.audit_logger is not None:
            self.audit_logger.record("SEC_MODULE_REQUEST", user, detail, success=accepted)
        return accepted, reason

    def outgoing_request(self):
        """`(code, argument, sequence)` of the request CommandManager is
        handing to the bus driver right now - what the driver writes to
        400-402 as one FC16. None when nothing is being asked."""
        with self._lock:
            return self._outgoing

    # --- the module's word against what was asked ---------------------------

    def _expected_state_code(self, code):
        """Which system state an accepted request should produce, or None
        for a request that does not change the system state (a bypass, a
        silence)."""
        if code == MC.SEC_CMD_DISARM:
            return MC.SEC_SYSTEM_DISARMED
        if code in (MC.SEC_CMD_ARM_FULL, MC.SEC_CMD_ARM_NIGHT):
            return MC.SEC_SYSTEM_ARMED
        return None

    def _evaluate_discrepancy(self):
        """A request this controller sent, accepted, and the module still
        does not show - after the grace period that is a DISCREPANCY and
        an alarm. Called from the poll path, so it is judged against a
        fresh report rather than on a timer of its own."""
        with self._lock:
            pending = dict(self._pending) if self._pending else None
            state_code = self._state.get("system_state_code")
        if pending is None:
            return
        expected = self._expected_state_code(pending["code"])
        if expected is None:
            with self._lock:
                self._pending = None
            return
        if state_code == expected:
            with self._lock:
                self._pending = None
                self._discrepancy = None
            self._publish("Discrepancy", False)
            if self.alarm_manager is not None:
                self.alarm_manager.clear_alarm(self._alarm_id(DISCREPANCY_ALARM_ID))
            return
        # An arm legitimately passes through EXIT_DELAY on the way.
        if expected == MC.SEC_SYSTEM_ARMED and state_code in (MC.SEC_SYSTEM_EXIT_DELAY,
                                                              MC.SEC_SYSTEM_ALARM):
            return
        if time.monotonic() - pending["asked_at"] < DISCREPANCY_GRACE_SECONDS:
            return
        asked = MC.SEC_CMD_NAMES.get(pending["code"], pending["code"])
        shows = MC.SEC_SYSTEM_STATE_NAMES.get(state_code, "UNKNOWN")
        detail = (f"ADA Secure {self.card_id}: {asked} was accepted, the module still reports "
                  f"{shows}. The module's state wins; this is reported, not corrected.")
        with self._lock:
            already = self._discrepancy == detail
            self._discrepancy = detail
            self._pending = None
        self._publish("Discrepancy", True)
        if not already:
            log.error(detail)
            if self.audit_logger is not None:
                self.audit_logger.record("SEC_MODULE_DISCREPANCY", pending.get("user", "SYSTEM"),
                                         detail, success=False)
        if self.alarm_manager is not None:
            self.alarm_manager.trigger_alarm(self._alarm_id(DISCREPANCY_ALARM_ID), detail,
                                             source_tag=self._tag("SystemState"), priority=1)

    # --- what the screen asks ------------------------------------------------

    def bypassed_lines(self) -> set:
        """The line numbers the MODULE reports as bypassed. Always
        available, so the "what is bypassed right now" list can be on
        screen at all times rather than behind a subpage."""
        with self._lock:
            return set(self._bypassed)

    def link_ok(self) -> bool:
        with self._lock:
            return self._link_ok

    def module_state(self) -> dict:
        """The module's last report plus whether it is current. `link_ok`
        False means every value here is stale - the caller must show "no
        data", not the values."""
        with self._lock:
            snapshot = dict(self._state)
            snapshot["link_ok"] = self._link_ok
            snapshot["bypassed_lines"] = sorted(self._bypassed)
            snapshot["discrepancy"] = self._discrepancy
            return snapshot
