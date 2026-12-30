# CORE board

The CORE01 board under the Raspberry Pi: 24 V supply with current
measurement, 5 V and 3.3 V rails, a temperature and humidity sensor,
a fan, a backup battery, a watchdog, status LEDs and four RGB LEDs. The
source of truth on what the board can do is `CORE01_BOARD.md` in the
repository — Studio shows only what is described there.

## Left: settings from the project

The board choice (no board = the controller runs without CORE01 and
measures nothing), temperature offset and alarm threshold, dew-point
margin, the fan curve (from which temperature it starts, from which it
runs at full speed, below how many rpm it alarms), the voltage range of
each rail and the time on battery after which the controller shuts
itself down safely.

The board's four RGB LEDs take rules like the modules' LEDs: a fixed
effect or one driven by a BOOL tag, separately for true and false. **A
tag of unknown value or bad quality turns the LED off** — "no alarm =
green" does not glow green when nobody knows the alarm state.

## Right: the board live

With live view on, Studio asks the controller for the board's state.
The CORE front shows the LEDs in the state **read back** from the pins
and the LP5012 — not the one the controller meant to set. The
measurement table: temperature, humidity, dew point, voltages and
current, fan speed, mains power, battery operation, whether the
watchdog is being kicked and whether disk writes are allowed. No
reading is "no reading", not zero.

Below: board alarms and sensor faults, and the list of loops the
watchdog supervises with whether each is alive. A hung loop stops the
watchdog kicks; after a few seconds the board releases the "CORE
STATE" relay and lights ALARM.

Studio switches nothing on the board — the fan, the LEDs and the
shutdown are the controller's business. On a controller without a
board the page says so plainly.
