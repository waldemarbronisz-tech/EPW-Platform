# The One-Line Diagram

Main View is the program's starting page — a one-line diagram of a
sample installation, on the left side of the screen.

Layout (top to bottom): Incoming supply → **Q1** (breaker, DO01) →
**KMG** (generator contactor, DO02) → busbar → two feeders: **KM1**
(contactor, DO03) feeding "HOUSE" and **KM2** (contactor, DO04) feeding
"WORKSHOP".

Each device is drawn in a color showing its current state
(open/closed) and reacts to clicking — see
[Controlling Devices and Required Permissions](help://mv_control).
The "HOUSE"/"WORKSHOP" labels and device descriptions come from the
same descriptions set in Control Outputs — a description change there
will show up here the next time the program is opened.

## Push buttons

A screen may carry **push buttons** (the "Push Button" symbol in the
editor). A button does not command an apparatus — it writes one of the
logic's **IN internal bits** (e.g. `M.START`), which the logic reads with
its "Bit input" block. The cap shows the bit's value: green = TRUE. The
designer picks the mode: **toggle** (each click flips the bit) or
**pulse** (TRUE, then FALSE after the set time). The write follows the
same rules as the [Internal bits](help://dio_internal_bits) page: the
access level from the bit's registry entry, an audit entry, and a bit
forced from Studio cannot be switched — a refusal shows the reason.

## Alarm buttons

A push button may instead carry an **alarm action**: arm, arm at night,
disarm, bypass a line, lift the bypass, start or stop a walk test,
silence the sounder — on the zone or line the designer named in Studio.
The click asks first, then goes as a **request** to the alarm system:
with an `ADA-SEC` module in the project the request leaves through the
command manager to the module, which decides in its own firmware; without
one the alarm system in software decides. The panel never changes the
alarm itself. A refusal (a level too low, a zone this person may not
operate, the module saying no) shows its reason; an arm that meets an
open line asks "arm anyway?" with the lines named. The cap lights when
the action holds (an armed zone for "arm"); a bypass has no such reading,
so its cap stays dark.

## Replay (the black box)

The controller keeps a **black box**: the state of every tag at every
moment of the recent run (a ring buffer of 100,000 changes; when it is
full the oldest changes drop and the earliest available moment moves
forward). The **Replay** button turns on a time slider: the screen draws
the state of the chosen moment exactly as it drew it then — the same
symbols, the same colours, from the same values and qualities. A yellow
band with the time says this is the past. While replaying, **buttons and
devices take no commands** — a click does nothing and no request leaves.
**Live** (pressing the button again) returns to the present.

**Black box dump** (Operator) writes the whole buffer to a JSON file in
the controller's `blackbox/` folder; the controller also does this by
itself when an alarm appears, at most once a minute, keeping the last 20
files. A file replays through the same mechanism as the slider, but the
panel cannot open a file yet — that is a separate task. The black box
only reads: it is no road to the outputs.
