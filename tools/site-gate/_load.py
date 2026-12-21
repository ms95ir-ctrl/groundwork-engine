"""Load a sibling module of a hyphenated tool directory (directories like daily-site-report are not importable names)."""
import importlib.util
import sys
from pathlib import Path


def load(tool_dir: str, filename: str, modname: str):
    if modname in sys.modules:
        return sys.modules[modname]
    path = Path(__file__).parent / tool_dir / filename
    spec = importlib.util.spec_from_file_location(modname, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod
