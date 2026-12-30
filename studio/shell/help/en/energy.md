# Energy

The Energy Manager's settings — the part of the controller that
balances PV production, the grid, storage and loads. Studio **adds no
function here**: the source names, the limit names and ranges and the
load fields come from the runtime (`epw_os/energy/config.py`) and are
read from there, and every edit is checked with the same function the
controller uses on its section at start. What the controller would
refuse, Studio shows as refused — in its words, in red, at the top.

## Sources

The tags the Energy Manager reads its balance from: grid power
(positive = import), PV power, storage power, state of charge, grid
present, frequency, island mode, emergency stop, phase voltages.
Usually tags of [EPW Connect](help://connect) devices.

## Limits

Maximum grid import (optional — unticked means "no limit"), storage
reserve and hysteresis, surplus margin and deficit tolerance, switch-on
and switch-off delays, settle time, reaction to stale data, grid loss
and return confirmation, voltage and frequency thresholds, manual
override time. Each field's range is in its tooltip; it comes from the
runtime.

## Loads

What the Energy Manager may switch: power, priority (lower number =
more important — switched on first, shed last), surplus-only, the
output (a controller DO point or a command to an EPW Connect device),
minimum SOC, minimum run and off times, start limit, shedding on
deficit, operation on backup power, feedback tag, comfort range,
schedule and conditions.

## Live

With live view on, Studio shows the mode, grid and island state, the
measured quantities (calculated ones are labelled) and every load with
the reason for its state — the one the engine gives. Studio switches
nothing and changes no mode; that is done from the panel, through the
Command Manager.
