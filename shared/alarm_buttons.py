"""Etap E, "pięć płytek": the alarm buttons of a synoptic screen.

A `scada.push_button` has had one job since 2026-09-24: write one of
the logic's IN bits (`bindings.command.tag`). This module adds its
second job - an ALARM ACTION (`bindings.command.action`) on a zone or a
line of the intrusion system (`bindings.command.target`): arm, disarm,
bypass, lift the bypass, start or stop a walk test, silence the sounder.

Studio and EPW OS read the same vocabulary from here so a button drawn
in one is understood by the other. The names are the ADA Secure
command names (`module_catalog.SEC_CMD_NAMES`) on purpose: with an
`ADA-SEC` module in the project every one of these leaves EPW OS as a
request through `CommandManager` to that module, and without one the
intrusion manager in software does the same thing under the same name.

A button that names an action is an alarm button; a button that names
a bit is a bit button. One button does one of the two.
"""

ARM_FULL = "ARM_FULL"
ARM_NIGHT = "ARM_NIGHT"
DISARM = "DISARM"
BYPASS_LINE = "BYPASS_LINE"
UNBYPASS_LINE = "UNBYPASS_LINE"
WALK_TEST_START = "WALK_TEST_START"
WALK_TEST_STOP = "WALK_TEST_STOP"
SILENCE = "SILENCE"

# In the order the editor offers them.
ALARM_ACTIONS = (ARM_FULL, ARM_NIGHT, DISARM, BYPASS_LINE, UNBYPASS_LINE,
                 WALK_TEST_START, WALK_TEST_STOP, SILENCE)

# What the target names: a zone id, a line id, or nothing (the whole system).
ZONE_ACTIONS = frozenset({ARM_FULL, ARM_NIGHT, DISARM, WALK_TEST_START, WALK_TEST_STOP})
LINE_ACTIONS = frozenset({BYPASS_LINE, UNBYPASS_LINE})
SYSTEM_ACTIONS = frozenset({SILENCE})

# Who may press it - the same levels the intrusion page asks for:
# arming, disarming and silencing are an operator's; a bypass and a
# walk test change what the system watches, so they are an engineer's.
ENGINEER_ACTIONS = frozenset({BYPASS_LINE, UNBYPASS_LINE, WALK_TEST_START, WALK_TEST_STOP})


def alarm_button_action(obj) -> tuple:
    """`(action, target)` of a push button, `("", "")` for a button that
    is not an alarm button. The action is upper-cased; it is NOT checked
    against ALARM_ACTIONS here, so a misspelt one reaches the project
    check and the panel's refusal with its own name, not as nothing."""
    if not isinstance(obj, dict) or obj.get("type") != "scada.push_button":
        return "", ""
    bindings = obj.get("bindings") or {}
    command = bindings.get("command") if isinstance(bindings, dict) else None
    if not isinstance(command, dict):
        return "", ""
    action = str(command.get("action") or "").strip().upper()
    target = str(command.get("target") or "").strip()
    return action, target


def target_kind(action: str) -> str:
    """"zone", "line", "system" or "" for an action nobody knows."""
    if action in ZONE_ACTIONS:
        return "zone"
    if action in LINE_ACTIONS:
        return "line"
    if action in SYSTEM_ACTIONS:
        return "system"
    return ""


def required_level(action: str) -> str:
    """"Engineer" or "Operator" - the access level the panel asks for."""
    return "Engineer" if action in ENGINEER_ACTIONS else "Operator"
