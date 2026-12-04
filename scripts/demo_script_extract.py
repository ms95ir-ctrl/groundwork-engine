#!/usr/bin/env python3
"""Run the starred (flagship) tools through Platform's Engine in mock mode and emit the facts
a war-room demo script must quote: step list, exact sign-off prompts and options, and key figures.

Usage:
    python scripts/demo_script_extract.py            # JSON on stdout
    python scripts/demo_script_extract.py --write docs/demo-script-facts.json

No live model call, no API key. Empty input: each tool's own fixtures are the demo data.
Sign-off choice: an option matching approve / confirm / accept (case-insensitive), else the first option.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402
from engine.registry import discover  # noqa: E402
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402

# War-room picker order (ui/src/departments.js).
DEPT_ORDER = ["planner", "meeting-room", "qs-office", "buyer", "contracts", "site-gate"]
APPROVE = re.compile(r"\b(approve|confirm|accept)", re.I)
MONEY = re.compile(r"(?:EUR|€|\$)?\s*\d{1,3}(?:,\d{3})+\.\d{2}|\b\d{1,3}(?:,\d{3})+\.\d{2}\b|€\s*\d[\d,]*\.\d{2}")
ISO = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
LONG_DATE = re.compile(r"\b\d{1,2}\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}\b")
TEMP = re.compile(r"\b\d+\s*°C\b")
# Distinctive result phrases (from shows / results, not typed from a spec).
PHRASE = re.compile(
    r"\b\d+\s+of\s+\d+\s+checks failed[^.]*\.|"
    r"DAY TOTAL\s+\d+ people\s+\d+ h|"
    r"\d+ actions extracted[^.]+|"
    r"Recommend:\s*\w+\.?",
    re.I,
)
MAX_GATES = 20


def starred_from_catalog(root: Path = ROOT) -> list[str]:
    """Tool ids with catalog `star: true` or `starred: true`, in war-room department order."""
    found = {}
    for p in root.glob("catalog/*/*.yaml"):
        d = yaml.safe_load(p.read_text()) or {}
        if d.get("star") or d.get("starred"):
            found[d["id"]] = d
    def sort_key(tid):
        dept = tid.split(".", 1)[0]
        return (DEPT_ORDER.index(dept) if dept in DEPT_ORDER else 99, tid)
    return sorted(found, key=sort_key)


def catalog_meta(root: Path, tid: str) -> dict:
    dept, name = tid.split(".", 1)
    p = root / "catalog" / dept / f"{name}.yaml"
    d = yaml.safe_load(p.read_text()) if p.exists() else {}
    return d


def pick(options: list[str]) -> str:
    for o in options:
        if APPROVE.search(o):
            return o
    return options[0]


def _flat(o) -> str:
    return json.dumps(o, ensure_ascii=False, default=str)


def harvest_figures(*blobs) -> list[str]:
    """Distinctive figures and phrases from mock output. Order-preserving, de-duplicated."""
    text = "\n".join(_flat(b) for b in blobs if b is not None)
    found: list[str] = []
    seen: set[str] = set()
    def add(s: str):
        s = s.strip()
        if s and s not in seen:
            seen.add(s)
            found.append(s)
    for rx in (PHRASE, MONEY, LONG_DATE, TEMP, ISO):
        for m in rx.finditer(text):
            add(m.group(0).strip())
    # Short headline-like fields
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and k.lower() in {"headline", "summary", "recommended", "status_line", "cover_line"}:
                    if 8 <= len(v) <= 240:
                        add(v)
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    for b in blobs:
        walk(b)
    return found


def compact_shows(shows, limit=1200) -> str:
    if shows is None:
        return ""
    if isinstance(shows, str):
        return shows if len(shows) <= limit else shows[:limit] + "…"
    text = json.dumps(shows, ensure_ascii=False, indent=2, default=str)
    return text if len(text) <= limit else text[:limit] + "…"


def run_tool(tid: str, cls, tmp: Path) -> dict:
    meta = catalog_meta(ROOT, tid)
    inst = cls()
    steps_def = [{"id": s.id, "title": s.title, "kind": s.kind} for s in inst.steps()]
    eng = Engine(Store(tmp / f"{tid.replace('.', '_')}.db"),
                 Llm(mode="mock", cost_log=tmp / f"{tid.replace('.', '_')}.jsonl"),
                 tools={tid: cls})
    rid = eng.start(tid, {})
    run = eng.execute(rid)
    gates = []
    notes = []
    try:
        while run["status"] == "waiting":
            so = next(s for s in eng.detail(rid)["signoffs"] if s.get("answer") is None)
            if len(gates) >= MAX_GATES:
                notes.append(f"stopped after {MAX_GATES} sign-offs")
                break
            choice = pick(so["options"])
            gates.append({
                "step_id": so["step_id"],
                "question": so["question"],
                "options": list(so["options"]),
                "choice": choice,
                "by": so.get("by") or cls.signoff_by,
                "shows": so.get("shows"),
                "shows_text": compact_shows(so.get("shows")),
            })
            run = eng.resume(rid, choice)
    except Exception as e:  # noqa: BLE001
        notes.append(f"resume failed: {type(e).__name__}: {e}")
    detail = eng.detail(rid)
    step_rows = []
    results = {}
    for s in detail["steps"]:
        step_rows.append({
            "id": s["step_id"],
            "kind": s["kind"],
            "status": s.get("status"),
            "title": next((d["title"] for d in steps_def if d["id"] == s["step_id"]), s["step_id"]),
        })
        if s.get("result") is not None and s.get("status") != "skipped":
            results[s["step_id"]] = s["result"]
    figures = harvest_figures([g["shows"] for g in gates], results)
    return {
        "id": tid,
        "name": getattr(cls, "name", None) or meta.get("name") or tid.split(".", 1)[-1].replace("-", " "),
        "department": cls.department,
        "signoff_by": cls.signoff_by,
        "status": run.get("status"),
        "steps": step_rows,
        "gates": [{k: v for k, v in g.items() if k != "shows"} | {"figures": harvest_figures(g.get("shows"))} for g in gates],
        "figures": figures,
        "notes": notes,
        "clean": run.get("status") in {"done", "ended"} and not notes,
    }


def extract(root: Path = ROOT, tmp: Path | None = None) -> dict:
    ids = starred_from_catalog(root)
    found = discover(root / "tools")
    tmp = tmp or Path(tempfile.mkdtemp(prefix="gw-demo-script-"))
    tools = []
    missing = []
    for tid in ids:
        if tid not in found:
            missing.append(tid)
            tools.append({"id": tid, "clean": False, "notes": ["not in the engine registry"], "gates": [], "steps": [], "figures": []})
            continue
        tools.append(run_tool(tid, found[tid], tmp))
    return {
        "framing": "Code calculates, the agent drafts, a person signs off.",
        "deep_link": "/?tool=<id>&run=1",
        "deep_link_note": (
            "The war-room UI (ui/src/App.jsx) reads window.location.search: `tool` must equal a tool id "
            "to preselect it, and `run` must be the exact string '1' to start the run once the tool list "
            "has loaded. The app is served at the site root (ui/scripts/serve.mjs falls back to index.html). "
            "Example: http://127.0.0.1:4173/?tool=contracts.notice-deadline-tracking&run=1"
        ),
        "starred": ids,
        "tools": tools,
        "missing": missing,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path, default=None)
    args = p.parse_args(argv)
    data = extract()
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if args.write:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(text)
    sys.stdout.write(text)
    return 0 if all(t.get("clean") for t in data["tools"]) and data["tools"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
