"""Punkt 0: "u mnie działało" stops being invisible.

requirements.txt pins what the controller runs. Nobody installs it: in
the course of one review this repository produced a machine on
SQLAlchemy 2.0.52 against a pinned 2.0.30, and another on FastAPI
0.169.1 against a pinned 0.111.0. Both were green, and both were green
about something other than what ships.

The FastAPI drift was not harmless. 0.111 flattens included routers into
`app.routes`, 0.170 does not - so the security test that walks every
route demanding a login read three routes on one machine and one on the
other, silently. The enumerator in _route_table.py now handles both, but
the general problem remains: a test suite that runs on versions nobody
deploys tells you about a system nobody runs.

This test does not pin anything, choose anything, or install anything -
versions are the owner's decision. It states the difference, with the
numbers, so it is read rather than discovered.

ON CI it passes: CI installs `-r requirements.txt` and gets exactly
that. On a development machine that cannot install the pinned set - the
pinned SQLAlchemy 2.0.30 will not build on Python 3.13+ - it fails, and
the failure is the message: the numbers from this machine do not
describe the controller.
"""
import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest

_REQUIREMENTS = Path(__file__).resolve().parents[2] / "requirements.txt"

# `pip` names and import names differ; only needed where they do.
_PIN = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*([^\s#;]+)")


def _pinned() -> dict:
    """{distribution: exact version} for every `name==version` line."""
    pins = {}
    for line in _REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("#"):
            continue
        match = _PIN.match(line)
        if match:
            pins[match.group(1)] = match.group(2)
    return pins


def test_requirements_txt_is_where_this_thinks_it_is():
    """A passing empty walk would prove nothing at all."""
    assert _REQUIREMENTS.is_file(), _REQUIREMENTS
    assert _pinned(), "no `name==version` line was parsed out of requirements.txt"


@pytest.mark.parametrize("distribution,pinned", sorted(_pinned().items()))
def test_the_installed_version_is_the_pinned_one(distribution, pinned):
    try:
        installed = version(distribution)
    except PackageNotFoundError:
        pytest.fail(
            f"{distribution} is pinned at {pinned} in runtime/requirements.txt and is not "
            f"installed at all. Nothing in this suite is exercising it."
        )

    assert installed == pinned, (
        f"{distribution}: this machine runs {installed}, the controller runs {pinned} "
        f"(runtime/requirements.txt).\n"
        f"Test results from here do not describe the controller. Either install the "
        f"pinned set (pip install -r runtime/requirements.txt) or change the pin - "
        f"which is the owner's decision, not this test's.\n"
        f"This has already mattered once: FastAPI 0.111 flattens included routers into "
        f"app.routes and 0.170 does not, so the route-table security walk covered three "
        f"routes on one machine and one on another, with no warning either way."
    )
