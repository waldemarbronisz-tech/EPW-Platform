"""What Studio needs to know about the controller's OWN rules without
re-typing them (etap D).

Two things the "Energia" and "EPW Connect" pages validate against are
defined in the runtime and nowhere else: the Energy Manager's limits
(names, defaults, allowed ranges - runtime/epw_os/energy/config.py) and
the device profiles EPW Connect ships with (runtime/epw_os/connect/
profiles/*.json). Copying either table into Studio would be the kind of
parallel definition that drifts - a limit added to the runtime and not
here would be refused on the controller and accepted in Studio.

So Studio reads the runtime's files BY PATH, the same way the runtime
reads shared/project_format.py by path (runtime/epw_os/core/
project_format.py). energy/config.py imports only the standard library,
so it loads on its own without the rest of the runtime package. When the
runtime tree is not next to Studio (a Studio shipped alone), both
functions say so instead of guessing: an empty limits table and no
profiles, and the pages show the reason.

Profiles for real hardware (a particular inverter, meter, heat pump) are
NOT here: there is none in the runtime either. That is BLOCKED - MISSING
SOURCE until the manufacturer documents arrive - the pages say so too.
"""
import importlib.util
import json
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_ROOT = _REPO_ROOT / "runtime"
ENERGY_CONFIG_PATH = RUNTIME_ROOT / "epw_os" / "energy" / "config.py"
CONNECT_PROFILES_DIR = RUNTIME_ROOT / "epw_os" / "connect" / "profiles"

_energy_module = None
_energy_error = None


def energy_config_module():
    """The runtime's energy/config.py as a module (LIMITS, SOURCES,
    LOAD_DEFAULTS, normalize), or None with the reason in
    energy_config_error()."""
    global _energy_module, _energy_error
    if _energy_module is not None or _energy_error is not None:
        return _energy_module
    if not ENERGY_CONFIG_PATH.exists():
        _energy_error = f"runtime energy rules not found: {ENERGY_CONFIG_PATH}"
        return None
    try:
        spec = importlib.util.spec_from_file_location("epw_runtime_energy_config", ENERGY_CONFIG_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as e:  # noqa: BLE001 - "cannot read the rules" is the message, not a crash
        _energy_error = f"runtime energy rules could not be loaded: {e}"
        return None
    _energy_module = module
    return module


def energy_config_error():
    energy_config_module()
    return _energy_error


def energy_limits() -> dict:
    """{name: (default, low, high)} - the runtime's own table, or {}."""
    module = energy_config_module()
    return dict(getattr(module, "LIMITS", {})) if module is not None else {}


def energy_sources() -> tuple:
    module = energy_config_module()
    return tuple(getattr(module, "SOURCES", ())) if module is not None else ()


def energy_load_defaults() -> dict:
    module = energy_config_module()
    return dict(getattr(module, "LOAD_DEFAULTS", {})) if module is not None else {}


def energy_check(section: dict):
    """The runtime's normalize() on a project's energy section: None when
    the controller would accept it, otherwise the runtime's own list of
    faults (one per line). With no runtime at hand the answer is the
    reason why nothing could be checked."""
    module = energy_config_module()
    if module is None:
        return energy_config_error()
    try:
        module.normalize(section)
    except ValueError as e:
        return str(e)
    return None


def connect_profiles() -> dict:
    """{profile id: profile dict} shipped with the runtime; {} when the
    runtime tree is not next to Studio. A damaged file is skipped and
    named under "_errors"."""
    out = {}
    if not CONNECT_PROFILES_DIR.is_dir():
        return out
    errors = []
    for path in sorted(CONNECT_PROFILES_DIR.glob("*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("id"), str):
                out[data["id"]] = data
            else:
                errors.append(f"{path.name}: not a profile")
        except (OSError, ValueError) as e:
            errors.append(f"{path.name}: {e}")
    if errors:
        out["_errors"] = errors
    return out


def connect_profiles_available() -> bool:
    return CONNECT_PROFILES_DIR.is_dir()
