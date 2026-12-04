"""Generate docs/tools.md from every catalog YAML under catalog/.

Deterministic: tools and departments in sorted order, no timestamps.
If a field is missing, it is rendered as 'not specified'. Nothing is invented.
usage: python scripts/tool_docs.py [repo_root]
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import yaml

NOT_SPECIFIED = "not specified"
DOC_REL = Path("docs") / "tools.md"


def repo_root(start: Path | None = None) -> Path:
    here = (start or Path(__file__).resolve()).resolve()
    if here.is_file():
        here = here.parent
    for p in [here, *here.parents]:
        if (p / "catalog").is_dir() and (p / "scripts").is_dir():
            return p
    raise SystemExit("could not find the repo root (catalog/ and scripts/)")


def catalog_paths(root: Path) -> list[Path]:
    return sorted((root / "catalog").rglob("*.yaml"), key=lambda p: p.as_posix())


def load_tools(root: Path) -> list[tuple[Path, dict]]:
    out: list[tuple[Path, dict]] = []
    for path in catalog_paths(root):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if data is None:
            data = {}
        if not isinstance(data, dict):
            data = {}
        out.append((path, data))
    return out


def _text(value) -> str:
    if value is None or value == "":
        return NOT_SPECIFIED
    if isinstance(value, (list, tuple)):
        parts = [_text(x) for x in value]
        return ", ".join(parts) if parts else NOT_SPECIFIED
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value).strip() if isinstance(value, str) else str(value)


def purpose_of(data: dict) -> str:
    for key in ("purpose", "summary", "line"):
        if key in data and data[key] not in (None, ""):
            return _text(data[key])
    return NOT_SPECIFIED


def render_input(item) -> str:
    if item is None or item == "":
        return NOT_SPECIFIED
    if isinstance(item, str):
        return item.strip() or NOT_SPECIFIED
    if not isinstance(item, dict) or not item:
        return _text(item)
    if "id" in item or "desc" in item or "description" in item or "kind" in item or "file" in item:
        ident = item.get("id")
        desc = item.get("desc", item.get("description"))
        extras = []
        for key, val in item.items():
            if key in ("id", "desc", "description"):
                continue
            extras.append(f"{key}: {_text(val)}")
        head = _text(ident) if ident not in (None, "") else NOT_SPECIFIED
        if desc not in (None, ""):
            head = f"{head}: {_text(desc)}"
        if extras:
            head = f"{head} ({', '.join(extras)})"
        return head
    if len(item) == 1:
        key, val = next(iter(item.items()))
        return f"{key}: {_text(val)}"
    return "; ".join(f"{key}: {_text(val)}" for key, val in item.items())


def render_inputs(data: dict) -> list[str]:
    items = data.get("inputs")
    if items is None or items == [] or items == "":
        return [NOT_SPECIFIED]
    if not isinstance(items, list):
        return [render_input(items)]
    return [render_input(item) for item in items] or [NOT_SPECIFIED]


def render_step(step) -> str:
    if not isinstance(step, dict):
        return f"{_text(step)} ({NOT_SPECIFIED})"
    title = step.get("title")
    ident = step.get("id")
    label = title if title not in (None, "") else ident
    if label in (None, ""):
        label = NOT_SPECIFIED
    else:
        label = _text(label)
    kind = step.get("kind")
    kind_s = _text(kind) if kind not in (None, "") else NOT_SPECIFIED
    return f"{label} ({kind_s})"


def render_steps(data: dict) -> list[str]:
    steps = data.get("steps")
    if steps is None or steps == [] or steps == "":
        return [NOT_SPECIFIED]
    if not isinstance(steps, list):
        return [f"1. {render_step(steps)}"]
    return [f"{i}. {render_step(step)}" for i, step in enumerate(steps, start=1)] or [NOT_SPECIFIED]


def _render_mapping(obj: dict) -> str:
    return "; ".join(f"{key}: {_text(val)}" for key, val in obj.items())


def render_signoffs(data: dict) -> list[str]:
    lines: list[str] = []
    if "signoff_by" in data and data["signoff_by"] not in (None, ""):
        lines.append(f"signoff_by: {_text(data['signoff_by'])}")
    if "signoff" in data:
        so = data["signoff"]
        if so in (None, "", []):
            lines.append(f"signoff: {NOT_SPECIFIED}")
        elif isinstance(so, dict):
            if so:
                for key, val in so.items():
                    lines.append(f"{key}: {_text(val)}")
            else:
                lines.append(f"signoff: {NOT_SPECIFIED}")
        else:
            lines.append(f"signoff: {_text(so)}")
    if "signoffs" in data:
        sos = data["signoffs"]
        if sos in (None, "", []):
            lines.append(f"signoffs: {NOT_SPECIFIED}")
        elif isinstance(sos, list):
            for item in sos:
                if isinstance(item, dict):
                    lines.append(_render_mapping(item) if item else NOT_SPECIFIED)
                else:
                    lines.append(_text(item))
        elif isinstance(sos, dict):
            lines.append(_render_mapping(sos) if sos else f"signoffs: {NOT_SPECIFIED}")
        else:
            lines.append(f"signoffs: {_text(sos)}")
    if "signoff_options" in data:
        opts = data["signoff_options"]
        lines.append(f"signoff_options: {_text(opts)}")
    steps = data.get("steps") or []
    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict) and step.get("kind") == "human":
                title = step.get("title") or step.get("id") or NOT_SPECIFIED
                ident = step.get("id")
                bit = _text(title)
                if ident not in (None, "") and ident != title:
                    bit = f"{bit} ({ident}, human)"
                else:
                    bit = f"{bit} (human)"
                if "options" in step:
                    bit = f"{bit}; options: {_text(step.get('options'))}"
                lines.append(bit)
    return lines or [NOT_SPECIFIED]


def render_assumptions(data: dict) -> list[str]:
    items = data.get("assumptions")
    if items is None or items == [] or items == "":
        return [NOT_SPECIFIED]
    if not isinstance(items, list):
        return [_text(items)]
    return [_text(item) for item in items] or [NOT_SPECIFIED]


def _bullet_block(heading: str, lines: list[str]) -> list[str]:
    out = [f"**{heading}:**"]
    if len(lines) == 1 and lines[0] == NOT_SPECIFIED:
        out.append(NOT_SPECIFIED)
    else:
        for line in lines:
            out.append(f"- {line}")
    out.append("")
    return out



def _numbered_or_missing(heading: str, lines: list[str]) -> list[str]:
    out = [f"**{heading}:**"]
    if lines == [NOT_SPECIFIED]:
        out.append(NOT_SPECIFIED)
    else:
        out.extend(lines)
    out.append("")
    return out


def generate(root: Path) -> str:
    loaded = load_tools(root)
    grouped: dict[str, list[tuple[Path, dict]]] = defaultdict(list)
    for path, data in loaded:
        dept = data.get("department")
        key = dept if dept not in (None, "") else NOT_SPECIFIED
        grouped[key].append((path, data))
    for key in grouped:
        grouped[key].sort(key=lambda t: (str(t[1].get("id") or ""), t[0].as_posix()))

    n_tools = len(loaded)
    n_dept = len(grouped)
    parts: list[str] = [
        "# Tools",
        "",
        "Generated from catalog YAML by `scripts/tool_docs.py`. Do not edit this file by hand.",
        "",
        f"{n_tools} tools in {n_dept} departments.",
        "",
    ]
    for dept in sorted(grouped):
        parts.append(f"## {dept}")
        parts.append("")
        for path, data in grouped[dept]:
            name = data.get("name")
            ident = data.get("id")
            name_s = _text(name) if name not in (None, "") else NOT_SPECIFIED
            id_s = _text(ident) if ident not in (None, "") else NOT_SPECIFIED
            parts.append(f"### {name_s} (`{id_s}`)")
            parts.append("")
            parts.append(f"**Purpose:** {purpose_of(data)}")
            parts.append("")
            parts.extend(_bullet_block("Inputs", render_inputs(data)))
            parts.extend(_numbered_or_missing("Steps", render_steps(data)))
            parts.extend(_bullet_block("Sign-offs", render_signoffs(data)))
            parts.extend(_bullet_block("ASSUMPTION lines", render_assumptions(data)))
    text = "\n".join(parts)
    if not text.endswith("\n"):
        text += "\n"
    return text


def write_docs(root: Path, text: str | None = None) -> Path:
    if text is None:
        text = generate(root)
    dest = root / DOC_REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]).resolve() if args else repo_root()
    path = write_docs(root)
    print(path.as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
