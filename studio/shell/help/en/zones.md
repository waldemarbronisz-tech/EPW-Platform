# Zones

A zone is a part of the site armed and disarmed as one: the ground
floor, the hall, the garage. Every [supervised line](help://lines)
belongs to exactly one zone.

| Column | Meaning |
|---|---|
| **Id** | unique, e.g. `Z1` — the zone appears under this id in tags and in logic |
| **Name** | readable; this is what the panel shows |
| **Exit delay (s)** | how long you have to leave after arming |
| **Entry delay (s)** | how long you have to disarm after a delayed line is violated |

A zone that still has lines assigned **cannot be removed** — reassign or
remove its lines first.

## Power supervision

Two independent, optional checks: **Mains (230 V)** and **Battery**,
each naming a **logical source** and whether the "OK" state is high.

The controller reads the tag's logical state, so the list offers only such sources:

| Source | What it is |
|---|---|
| **DI** | a digital input of any card — ADA-16, an ADA-SEC line (the mains relay contact on a technical line), an old ELA/ADA card |
| **CORE** | the CORE board's tags, when the project has a board: `Cabinet.Core.PowerOk` (24 V present, OK = high) and `Cabinet.Core.OnBattery` (running from the battery, OK = **low**) |
| **bit** | an internal bit of the logic (BOOL, IN or OUT) — this is how a `PWR.*` register signal from an EPM or from a point role gets here: copy it to a bit in [Logic](help://logic) and pick the bit |
| **other tag** | any tag typed by hand; the controller reads an unknown tag as healthy until such a tag appears |

Analog inputs are not on the list: "Check project" reports one as an error,
and a tag the project does not know as a warning.

The platform's convention: **a healthy signal reads high**, so a severed
cable or a dead module fails low and looks like a fault rather than like
a normal state. An unconfigured check always reads healthy — "no
configuration means no supervision", with no errors.

## Sounder

These are **settings**, not an output. The controller drives no siren —
it publishes state (`SEC.SYSTEM.SIREN_ACTIVE`, `SIREN_TIME_LEFT`,
`STROBE_ACTIVE`, `PANIC`), and you wire the output in
[Logic](help://logic), through whatever interlocks the installation
needs.

| Setting | Meaning |
|---|---|
| **Sound for at most** | after this, `SIREN_ACTIVE` goes false on its own although the alarm carries on; `0` = no limit |
| **A panic line does not sound the siren** | ticked by default — see the [Panic](help://lines) line type |

The light (`STROBE_ACTIVE`) outlives the noise: on from the alarm until
somebody clears the alarm memory, so a person coming back to the site
sees that something happened.
