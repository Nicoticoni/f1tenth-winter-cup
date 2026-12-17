"""Finding and loading team drivers from drivers/<team>/driver.py."""
import importlib
import os
import re
import sys
from dataclasses import dataclass

from .track import REPO

DRIVERS_DIR = os.path.join(REPO, "drivers")
NOT_RACERS = {"template"}
SAMPLES = {"gap_follow", "wall_follow"}   # the kit's examples: not entries unless asked for
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass
class LoadedDriver:
    name: str        # folder name, e.g. "gap_follow"
    display: str     # NAME from driver.py if set, else the folder name
    instance: object


def list_drivers(include_samples=True):
    names = []
    for d in sorted(os.listdir(DRIVERS_DIR)):
        if d in NOT_RACERS or d.startswith((".", "_")) or (not include_samples and d in SAMPLES):
            continue
        if os.path.isfile(os.path.join(DRIVERS_DIR, d, "driver.py")):
            names.append(d)
    return names


def load_driver(name):
    """Import drivers/<name>/driver.py and build its Driver(). Helper files in the
    same folder can be imported with relative imports: ``from .helpers import x``."""
    if not NAME_RE.match(name):
        raise ValueError(f"Driver folder '{name}' must be lowercase letters, digits and _ (start with a letter).")
    if not os.path.isfile(os.path.join(DRIVERS_DIR, name, "driver.py")):
        raise FileNotFoundError(f"No drivers/{name}/driver.py. Available: {', '.join(list_drivers())}")
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    # Import fresh every time, so nothing a driver kept in module-level variables
    # (a map of the track, say) carries over from one race to the next.
    package = f"drivers.{name}"
    for key in [k for k in sys.modules if k == package or k.startswith(package + ".")]:
        del sys.modules[key]
    module = importlib.import_module(f"drivers.{name}.driver")
    if not hasattr(module, "Driver"):
        raise AttributeError(f"drivers/{name}/driver.py has no class called Driver.")
    display = str(getattr(module, "NAME", name))[:24]
    return LoadedDriver(name=name, display=display, instance=module.Driver())
