"""Derive the truthful `status` of every catalogued tool from evidence.

    .venv/bin/python scripts/derive_status.py            # table: tool id, derived status, evidence
    .venv/bin/python scripts/derive_status.py --write    # rewrite ONLY the `status:` line in each catalog YAML

Vocabulary (the catalog's `status` field is display-only; nothing in engine/, api/ or ui/ reads it):
  live    a line with mode "live" whose tool_id is a catalogued tool exists in the tracked
          file docs/evidence/live-runs.jsonl, and/or in the local (gitignored) logs
          ${GROUNDWORK_DATA:-data}/cost-log.jsonl or var/cost-log.jsonl.
          Mock and temporary demo logs do not count.
  engine  tools/<dept>/<tool>/tool.py exists, engine.registry.discover() loads the tool, and a demo-mode run
          (Engine + Llm(mode="mock"), no key, first sign-off option at every gate) reaches a terminal state
          (done / ended / rejected) or waits at a human gate without raising. A model never produced a figure;
          agent text is the mock wrapper's or canned fixtures'.
  calc    tools/<dept>/<tool>/calc.py exists but the tool does not run through the engine (no tool.py, not
          discovered, or the run fails).
  spec    only the spec (and this catalog entry) exists.
Fast and deterministic: mock mode, temp store and cost log, no network; the run is the same one
tests/test_all_tools_demo.py makes (empty input, fixtures belong to the tool).
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.catalog_status import VOCABULARY  # noqa: E402,F401  (shared vocabulary; also used by /api/tools)
from engine.registry import discover  # noqa: E402
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402

TERMINAL = {"done", "ended", "rejected"}
MAX_GATES = 20


TRACKED_LIVE_RUNS = ROOT / "docs" / "evidence" / "live-runs.jsonl"


def catalog_tool_ids() -> set[str]:
    ids = set()
    for f in (ROOT / "catalog").glob("*/*.yaml"):
        d = yaml.safe_load(f.read_text()) or {}
        if d.get("id"):
            ids.add(d["id"])
    return ids


def live_ids_from(paths, catalog_ids: set[str]) -> set[str]:
    """Return tool ids that have a mode=live line in any of `paths` and are in `catalog_ids`.

    Other modes, missing tool_id, unknown ids, and unreadable lines are ignored.
    """
    ids: set[str] = set()
    for p in paths:
        p = Path(p)
        if not p.is_file():
            continue
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            tid = d.get("tool_id")
            if d.get("mode") == "live" and tid in catalog_ids:
                ids.add(tid)
    return ids


def live_evidence_paths() -> list[Path]:
    data = os.environ.get("GROUNDWORK_DATA", "data")
    return [TRACKED_LIVE_RUNS, ROOT / data / "cost-log.jsonl", ROOT / "var" / "cost-log.jsonl"]


def live_tool_ids() -> set[str]:
    return live_ids_from(live_evidence_paths(), catalog_tool_ids())


def demo_run(tool_id: str) -> str:
    """Run the tool in mock mode; return the evidence string, or raise."""
    with tempfile.TemporaryDirectory(prefix="gw-status-") as tmp:
        eng = Engine(Store(Path(tmp) / "e.db"), Llm(mode="mock", cost_log=Path(tmp) / "c.jsonl"))
        rid = eng.start(tool_id, {})
        run = eng.execute(rid)
        gates = 0
        while run["status"] == "waiting" and gates < MAX_GATES:
            gates += 1
            so = next(s for s in eng.detail(rid)["signoffs"] if s.get("answer") is None)
            run = eng.resume(rid, so["options"][0])
        if run["status"] in TERMINAL:
            return f"demo run ended {run['status']} after {gates} sign-off(s)"
        if run["status"] == "waiting":
            return f"demo run waits at a human gate after {gates} sign-off(s)"
        raise RuntimeError(f"run status {run['status']}")


def derive() -> list[dict]:
    live = live_tool_ids()
    found = discover()
    rows = []
    for f in sorted((ROOT / "catalog").glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text())
        tid, dept, slug = d["id"], f.parent.name, f.stem
        tdir = ROOT / "tools" / dept / slug
        if tid in live:
            st, ev = "live", "live evidence line with mode=live"
        elif (tdir / "tool.py").exists() and tid in found:
            try:
                st, ev = "engine", demo_run(tid)
            except Exception as e:  # noqa: BLE001
                st, ev = ("calc", f"demo run failed: {type(e).__name__}: {e}") if (tdir / "calc.py").exists() \
                    else ("spec", f"demo run failed: {type(e).__name__}: {e}")
        elif (tdir / "calc.py").exists():
            st, ev = "calc", "calc.py exists; tool.py missing or not discovered"
        else:
            st, ev = "spec", "no tool code"
        rows.append({"id": tid, "file": f, "status": st, "evidence": ev})
    return rows


def write(rows: list[dict]) -> int:
    n = 0
    for r in rows:
        text = r["file"].read_text()
        new = re.sub(r"^status:.*$", f"status: {r['status']}   # derived by scripts/derive_status.py; vocabulary there",
                     text, count=1, flags=re.M)
        if new != text:
            r["file"].write_text(new)
            n += 1
    return n


if __name__ == "__main__":
    rows = derive()
    if "--write" in sys.argv:
        print(f"{write(rows)} file(s) changed")
    for r in rows:
        print(f"{r['id']:45} {r['status']:7} {r['evidence']}")
