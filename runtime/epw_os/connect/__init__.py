"""EPW CONNECT - third-party devices (inverters, storage, heat pumps,
meters) on the controller itself.

A software subsystem of EPW OS, not a separate device. Layers, each one
testable without the others:

    adapters.py  protocol (Modbus RTU/TCP, SunSpec, MQTT, REST)
    profile.py   what one device MODEL offers - data, from its manual
    model.py     the manufacturer-independent points (PV.ACTIVE_POWER...)
    device.py    one device: identity check, polling, backoff, freshness
    commands.py  the only write path: authorization, limits, rate, audit
    manager.py   configuration, threads, tags

Own EPW cards (ADA) stay with drivers/modbus_driver.py. The safety rule
of the platform holds: nothing here is needed for a protection to act.
"""
