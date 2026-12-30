# EPW Connect

Third-party devices the controller polls and whose values become tags:
an inverter, an energy meter, storage, a heat pump, ventilation. Each
device is created from a **profile** — a map of registers or endpoints
describing one model — and gets the address its profile's protocol
needs.

## Where the profiles come from

Profiles live in the runtime (`epw_os/connect/profiles`) and Studio
reads them from there; a controller in live view adds its own. Today
they are **only the simulator's profiles and the generic SunSpec
profile**. Profiles for real devices — a specific inverter, meter,
storage, heat pump — **do not exist**, because their manufacturer
documents are not available. That is **BLOCKED — MISSING SOURCE**, said
plainly on the page; no register is invented. A profile also shows
whether it was verified on hardware — today none was.

## A device

Identifier (letters, digits, underscore), name, profile, whether it is
enabled and whether the controller may **write** to it. Writes go only
through the Command Manager — like every command from the panel — so
the logic's interlocks apply here too. The address depends on the
protocol: Modbus TCP (host, port, unit address), Modbus RTU (serial
port, address), REST (URL, timeout), MQTT (broker, port, topic prefix).

**Logins, passwords and tokens are never part of the project.** They
are entered on the controller, in a local file; the project file does
not contain them and they are stripped on save.

## Live

With live view on, the "State" column shows whether the controller has
a link to the device, and the readings table the selected device's
values with quality and age. If a local file on the controller
overrides the project's section, the controller reports it and Studio
shows that note.

## Project check

[Check Project](help://validation) reports a device with an unknown
profile and an RTU device on the same serial port as the card bus —
two masters on one wire.
