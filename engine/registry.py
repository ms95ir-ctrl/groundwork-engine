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
    """Reads '## <prompt_name>' sections from prompts.md next to tool.py. The file's preamble (text above the first
    '## ', without the '# ' title line) holds rules for every prompt, so it is prepended to each section."""
    def load(name: str):
        p = tool_dir / "prompts.md"
        if not p.exists():
            return None
        pre, out, on, seen = [], [], False, False
        for line in p.read_text().splitlines():
            if line.startswith("## "):
                seen = True
                on = line[3:].strip() == name
                continue
            if on:
                out.append(line)
            elif not seen and not line.startswith("# "):
                pre.append(line)
        body = "\n".join(out).strip()
        if not body:
            return None
        head = "\n".join(pre).strip()
        return f"{head}\n\n{body}" if head else body
    return load
