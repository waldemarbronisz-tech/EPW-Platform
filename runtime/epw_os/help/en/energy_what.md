# Energy and devices

This page shows what **EPW Connect** reads from the connected devices
(inverter, meter, storage, heat pump) and what the **Energy Manager**
does with it. Both are off until they are configured.

## Modes

- **Monitor only** — calculates and shows, switches nothing. The
  controller starts this way after a restart.
- **Manual** — a person switches the loads. Limits and minimum times
  still apply.
- **Automatic** — the controller switches them. Requires Engineer level.
- **Safe state** — every load controlled from here is switched off. Only
  a person can leave it.

## Where the numbers come from

An asterisk and a dashed frame mark a **calculated** value (home power =
grid + solar + storage). The others are measured. A dash means there is
no fresh measurement — the last number is not drawn on the diagram and
starts nothing.

## Why a load does not start

The **Reason** column says it directly: minimum off time, too little
surplus, storage reserve, grid power limit, no measurement, output
refused.

## What it does not do

It does not replace protections, the inverter, the BMS or the heat
pump's own controls, and it never creates island operation. It only
reports an island when the inverter does.
