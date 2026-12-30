"""Lets the runtime suites start from the repository root
(`python -m pytest runtime/epw_os/tests`), not only from runtime/.

epw_os/tests/ has no __init__.py, so pytest's default import mode puts
that test directory - not runtime/ - on sys.path, and the suite's own
conftest.py then fails on `from epw_os.tests import _db_guard` with
"No module named 'epw_os'". Being a conftest in runtime/ itself, this
file is loaded first for every test below it and puts runtime/ on the
path explicitly.
"""
import sys
from pathlib import Path

_RUNTIME_ROOT = str(Path(__file__).resolve().parent)
if _RUNTIME_ROOT not in sys.path:
    sys.path.insert(0, _RUNTIME_ROOT)

# The repository root too, APPENDED (never inserted, so it can never
# shadow a runtime module): runtime modules import `shared` by package
# name (intrusion_manager, modbus_driver, device_signals, ...) and rely
# on epw_os/core/logic_runtime.py having appended the root first - true
# in the controller (epw_core imports the logic engine early), false for
# a test module collected before anything imported logic_runtime. CI
# runs `pytest -q gui_smoke/` from runtime/ with PYTHONPATH=. and the
# first two gui_smoke modules alphabetically after the etap C/E work
# import intrusion_manager -> `from shared import alarm_buttons` ->
# ModuleNotFoundError at collection. Same rule as logic_runtime's own.
_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.append(_REPO_ROOT)
