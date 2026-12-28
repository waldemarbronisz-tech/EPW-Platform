"""The CORE01 board under the controller - sensors, LEDs, fan, watchdog,
power and battery inputs, the pushbutton - behind one small interface
(backend.py) with two implementations: the real board on a Raspberry
Pi 5 (core01_backend.py, optional system libraries) and an in-memory
double for tests and the bench (fake_backend.py). core_board.py is the
service that runs on top of whichever backend is there.

Without a board (a PC, CI) nothing here is ever started: EPWCore builds
the service only when the project names a board AND a backend opens.
Importing this package must work everywhere - no GPIO, I2C or SPI
library is imported at module level.
"""
