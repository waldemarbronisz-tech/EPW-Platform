"""EPW ENERGY MANAGER - balance and coordinated use of energy.

A supervisory layer of EPW OS. It decides WHEN a permitted load may run;
it never replaces the inverter's anti-islanding, the BMS, the heat
pump's own controls or any protection, and never tries to create island
operation.

    config.py   validation of the configuration (loads, limits)
    engine.py   the decision - pure functions of a snapshot, no I/O
    manager.py  sources, timers, execution, modes, persistence, tags

Every output goes through a path that already guards itself: a switched
load through CommandManager (safety kernel, forces, logic, permission
bit), a device command through connect.commands.CommandGateway.
"""
