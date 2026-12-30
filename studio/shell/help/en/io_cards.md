# Device assembly configuration

This controller's hardware: ADA-16, KARIS-8 and ADA-SEC modules on two
RS-485 buses, the legacy ELA/ADA/EPM cards, the bus parameters and the
discovery of what really answers on the wire. The **only** place where
points come into existence.

## The fronts at the top

The strip draws every module of the project as it looks in the cabinet
— with the same implementation the controller's own panel uses. Without
live view the fronts are grey. With live view every LED shows the state
**read from the module**: an RGB LED's colour is what the module reports
in its image, never what we meant to set. An LED without a reading is
"unknown", not off. TX/RX blink with the frames — polling cannot show
that, so they appear as "bus traffic" inferred from polling and are
labelled as such.

## The "Card registry" tab

One row = one physical module:

| Column | Meaning |
|---|---|
| **Id** | the first segment of every address on this card (`ADA-1` → `ADA-1.DI.1`). No dot, no space |
| **Model** | `ADA-16`, `KARIS-8`, `ADA-SEC` or a legacy card model |
| **Channels** | kinds and counts; for catalogue models the counts are bounded by the hardware |
| **Modbus address** | the range depends on the model: ADA-SEC 1–7 (DIP switches), ADA-16 and KARIS-8 1–127, legacy cards 1–247. Unique **on one bus** |
| **Location** | where it sits; all of its points inherit it |
| **Responds** | in Live mode only: whether the controller is getting readings from it |
| **Bus** | A or B. The same address on A and on B is two wires — allowed |

Points appear immediately in the [Point Registry](help://points).
Reducing the channel count deletes the surplus points with their
descriptions, removing a card removes all of its points. The same
happens on the controller when the [project is
reloaded](help://controller).

## The ADA-16, KARIS-8, ADA-SEC tabs

Each model has its own tab with its modules and the settings of the
selected one: link-loss time (after this many milliseconds without a
frame from CORE the module enters its safe state on its own), DI pulse
stretching, four RGB LEDs. Below it, the channel table.

**Derived values are shown grey and cannot be edited here.** A DO's
pulse time and its state after link loss come from the apparatus bound
to the point — edited in the [Apparatus registry](help://devices). A
KARIS-8 input's mode comes from the point's signal type (0–10 V or
4–20 mA): **a channel without a signal type is switched off in the
module and never read** — Studio shows it red and [Check
Project](help://validation) reports an error. An ADA-SEC terminal's type
comes from its [alarm line](help://lines).

At the bottom: the settings image (registers 900+), exactly what the
controller sends to the module, reads back and compares by CRC.

## The "Buses" tab

Bus A is the existing card bus, B is optional. A new project gets
115200 8E1. The parameters are the ones the runtime really supports:
transport, port, speed, parity, data and stop bits. A card on bus B
while B is unconfigured is a project-check error.

## The "Discovery" tab

The controller sweeps the chosen bus over the given address range
(IDENT reads only, between its regular polls, writes nothing). Needs
live view and the Engineer level. The result is compared with the
project and every mismatch listed: a module in the project that **does
not answer**; a module on the bus that is **not in the project**; a
**different type** at an address than the project says. A found module
is added to the project with one button — it gets the catalogue's
channels and the address and bus from the result.
