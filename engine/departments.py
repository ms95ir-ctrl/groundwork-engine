"""Department agent prompts: config/departments/<dept>.md, plain markdown, no front matter.

File shape: a '# <Name>' title, a line 'Department id: `<id>`' (must equal the file name), then the system prompt.
The tools are the '<dept>.<tool>' ids found in the prompt text (one source of truth: the text itself).
Standalone: only the standard library. Mock mode does not need these files.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPT_DIR = ROOT / "config" / "departments"
RULE = "Code calculates every figure and date. You introduce the work and hand it to the tool; the named person signs off later, outside your message. Never write, draft or claim a sign-off, approval or result, and never state a figure or date. Never quote clause, section or item numbers that are not in the run data."
_TITLE = re.compile(r"^# (.+)$", re.M)
_ID_LINE = re.compile(r"^Department id: `([a-z0-9-]+)`\s*$", re.M)


@dataclass(frozen=True)
class Department:
    id: str
    name: str
    system_prompt: str
    tools: tuple[str, ...]

    @property
    def words(self) -> int:
        return len(self.system_prompt.split())


def parse_department(text: str, stem: str | None = None) -> Department:
    title, ident = _TITLE.search(text), _ID_LINE.search(text)
    if not title or not ident:
        raise ValueError("department file needs a '# Name' title and a 'Department id: `id`' line")
    if stem is not None and ident.group(1) != stem:
        raise ValueError(f"department id {ident.group(1)!r} does not match file name {stem!r}")
    prompt = (text[: title.start()] + text[title.end(): ident.start()] + text[ident.end():]).strip()
    found = re.findall(rf"\b{re.escape(ident.group(1))}\.[a-z0-9]+(?:-[a-z0-9]+)*", prompt)
    return Department(ident.group(1), title.group(1).strip(), prompt, tuple(dict.fromkeys(found)))


def load_departments(directory: Path | str | None = None) -> dict[str, Department]:
    d = Path(directory) if directory else DEPT_DIR
    return {p.stem: parse_department(p.read_text(encoding="utf-8"), p.stem) for p in sorted(d.glob("*.md"))}


def system_prompt(dept_id: str, directory: Path | str | None = None) -> str:
    return load_departments(directory)[dept_id].system_prompt
