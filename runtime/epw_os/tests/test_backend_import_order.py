"""Punkt 0: the API's modules may be imported in any order.

WHY A SUBPROCESS, AND WHY THIS CANNOT BE DONE IN-PROCESS.

The cycle this guards against (see backend/deps.py) only shows itself
when backend/connect_api.py or backend/modules_api.py is imported BEFORE
backend/api.py. Inside one pytest run that never happens: pytest
collects test modules alphabetically, test_api.py sorts first, and it
imports `app` on its first line - so by the time anything else looks,
epw_os.backend.api is already in sys.modules and every later import
resolves against a fully executed module.

That is not a detail. It is the reason CI never saw the bug: on a run
where api.py is imported first the route table is complete and the
login guard covers all 54 routes, so the suite is green while the very
same code, imported the other way round, raises ImportError and leaves
/api/v1/connect, /energy and /modules outside the guard entirely.

An in-process test cannot reproduce it, because the first import in the
process has already happened. `importlib.reload` does not help either -
the partially-initialised module state that breaks is created during the
FIRST execution, and reload runs against modules that are already there.
So each case gets a fresh interpreter, with nothing of ours imported
yet, and asks for the awkward module first.

What each subprocess checks is not "did the import work" but "is the
route table complete afterwards" - an import that succeeds while
quietly attaching fewer routers is the failure that actually hurt.
"""
import subprocess
import sys
from pathlib import Path

import pytest

_RUNTIME = Path(__file__).resolve().parents[2]

# Paths that must exist however the modules were loaded. Deliberately one
# per router module, named here rather than counted: a count passes on a
# truncated table, which is the whole history of this bug.
_REQUIRED = ("/api/v1/tags", "/api/v1/connect", "/api/v1/energy", "/api/v1/modules")

_PROBE = """
import sys
sys.path.insert(0, {runtime!r})

# The point of the exercise: this one first, before anything pulls in
# backend.api.
import {first}

from epw_os.backend.api import app
from fastapi.routing import APIRoute

paths = sorted({{route.path for route in app.routes if isinstance(route, APIRoute)}})
missing = [p for p in {required!r} if p not in paths]
print("MISSING=" + ",".join(missing))
print("COUNT=%d" % len(paths))
"""


def _probe(first_module: str):
    """Import `first_module` in a clean interpreter, then report the route
    table. Returns (missing_paths, route_count)."""
    code = _PROBE.format(runtime=str(_RUNTIME), first=first_module, required=_REQUIRED)
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(_RUNTIME))
    if result.returncode != 0:
        pytest.fail(
            f"importing {first_module} first did not even work:\n{result.stderr[-2000:]}"
        )
    missing, count = "", 0
    for line in result.stdout.splitlines():
        if line.startswith("MISSING="):
            missing = line[len("MISSING="):]
        elif line.startswith("COUNT="):
            count = int(line[len("COUNT="):])
    return [p for p in missing.split(",") if p], count


@pytest.mark.parametrize("first_module", [
    "epw_os.backend.api",
    "epw_os.backend.connect_api",
    "epw_os.backend.modules_api",
    "epw_os.backend.deps",
])
def test_the_route_table_is_complete_whichever_module_loads_first(first_module):
    missing, count = _probe(first_module)

    assert not missing, (
        f"with {first_module} imported first, these routes are absent: {missing}. "
        f"The import cycle is back - see backend/deps.py. Nothing crashes; the "
        f"login guard simply stops covering them."
    )
    assert count > 40, f"only {count} routes after importing {first_module} first"


def test_every_order_produces_the_same_table():
    """Not just "complete enough" - IDENTICAL. A table that differs by
    order is a table somebody has to reason about per machine."""
    counts = {module: _probe(module)[1] for module in (
        "epw_os.backend.api", "epw_os.backend.connect_api", "epw_os.backend.modules_api")}

    assert len(set(counts.values())) == 1, f"the route table depends on import order: {counts}"
