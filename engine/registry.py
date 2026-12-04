"""Finds tools: tools/<dept>/<tool>/tool.py, any Tool subclass with an id."""
from __future__ import annotations

import importlib.util
import inspect
from pathlib import Path

from engine.contract import Tool

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"


def discover(tools_dir: Path = TOOLS_DIR) -> dict[str, type[Tool]]:
    found: dict[str, type[Tool]] = {}
    for f in sorted(tools_dir.glob("*/*/tool.py")):
        name = "gw_tool_" + "_".join(f.relative_to(tools_dir).parts[:-1]).replace("-", "_")
        spec = importlib.util.spec_from_file_location(name, f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for _, cls in inspect.getmembers(mod, inspect.isclass):
            if issubclass(cls, Tool) and cls is not Tool and cls.__module__ == name and cls.id:
                found[cls.id] = cls
    return found


def prompt_loader_for(tool_dir: Path):
    """Reads '## <prompt_name>' sections from prompts.md next to tool.py."""
    def load(name: str):
        p = tool_dir / "prompts.md"
        if not p.exists():
            return None
        out, on = [], False
        for line in p.read_text().splitlines():
            if line.startswith("## "):
                on = line[3:].strip() == name
                continue
            if on:
                out.append(line)
        return "\n".join(out).strip() or None
    return load
