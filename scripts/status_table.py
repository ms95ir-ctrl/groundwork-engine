#!/usr/bin/env python3
"""Morning 18-row status table (brief 8.5). Computed from the repo, never hand-typed.

Usage:
    python scripts/status_table.py              # print the markdown table
    python scripts/status_table.py --record-demo  # also run each tool with a mock
                                                  # engine and write tools/<dept>/<tool>/demo-output.json

Columns (each cell is only ✅ or ❌):

    tool id    <department>.<tool> from the brief's 18, then any extra catalog YAML
    YAML       catalog/<dept>/<tool>.yaml exists and parses as a mapping
    calc       tools/<dept>/<tool>/calc.py exists
    tests      subprocess pytest on tools/<dept>/<tool>/ exits 0 (exit 5 = no tests = ❌)
    steps      tools/<dept>/<tool>/tool.py defines Step(...) of kinds code, agent AND human
               (AST parse; the file is not imported)
    demo run   a recorded mock demo exists at tools/<dept>/<tool>/demo-output.json
               with mode=mock and status in {done, waiting}, OR (CLI default) a cheap
               in-process Engine run in mock mode reaches waiting or done
    live run   docs/evidence/live-runs.jsonl (tracked) or var/cost-log.jsonl has an
               entry whose tool_id (or "tool") equals this tool id AND mode is "live".
               Mock lines do not count.

The tests column and the optional engine demo are skipped when this module is used
from its own pytest (see build(..., run_tests=, run_engine=)), so that test stays
fast and does not recurse into the real suite.
"""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

# Brief section 8 / docs/plans/engine.md — the 18 workflows, in table order.
BRIEF_TOOLS: list[tuple[str, str]] = [
    ("planner", "monthly-update-review"),
    ("planner", "programme-quality-check"),
    ("planner", "three-week-look-ahead"),
    ("meeting-room", "decision-trail"),
    ("meeting-room", "handover-pack"),
    ("meeting-room", "minutes-action-tracker"),
    ("qs-office", "monthly-valuation-check"),
    ("qs-office", "budget-against-forecast"),
    ("qs-office", "quantity-reconciliation"),
    ("buyer", "quote-levelling"),
    ("buyer", "procurement-schedule"),
    ("buyer", "po-invoice-matching"),
    ("contracts", "change-register"),
    ("contracts", "notice-deadline-tracking"),
    ("contracts", "delay-claim-build-up"),
    ("site-gate", "daily-site-report"),
    ("site-gate", "weekly-progress-report"),
    ("site-gate", "labour-and-plant-records"),
]

YES, NO = "✅", "❌"
HEADER = ["tool id", "YAML", "calc", "tests", "steps", "demo run", "live run"]
DEMO_STATUSES = {"done", "waiting"}
# Default continue-named options, used if the contract cannot be imported.
CONTINUE_NAMES = {"sign", "Sign off", "approve", "issue", "confirm", "Accept",
                  "Accept commitment forecast", "Accept within-band rows"}


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def tool_id(dept: str, name: str) -> str:
    return f"{dept}.{name}"


def catalog_tools(root: Path) -> list[tuple[str, str]]:
    """Extra catalog entries not in the brief, so a new YAML is never silently dropped."""
    extra = []
    cat = root / "catalog"
    if not cat.is_dir():
        return extra
    for f in sorted(cat.glob("*/*.yaml")):
        pair = (f.parent.name, f.stem)
        if pair not in BRIEF_TOOLS:
            extra.append(pair)
    return extra


def all_tools(root: Path) -> list[tuple[str, str]]:
    return list(BRIEF_TOOLS) + catalog_tools(root)


def yaml_ok(root: Path, dept: str, name: str) -> bool:
    path = root / "catalog" / dept / f"{name}.yaml"
    if not path.is_file():
        return False
    try:
        import yaml
        data = yaml.safe_load(path.read_text())
    except Exception:
        return False
    return isinstance(data, dict)


def calc_ok(root: Path, dept: str, name: str) -> bool:
    return (root / "tools" / dept / name / "calc.py").is_file()


def tests_ok(root: Path, dept: str, name: str, python: str | None = None) -> bool:
    tool_dir = root / "tools" / dept / name
    if not tool_dir.is_dir():
        return False
    if not any(tool_dir.glob("test_*.py")) and not any(tool_dir.glob("*_test.py")):
        return False
    py = python or sys.executable
    r = subprocess.run(
        [py, "-m", "pytest", str(tool_dir), "-q", "--tb=no", "-p", "no:cacheprovider"],
        cwd=root, capture_output=True, text=True, timeout=180,
    )
    return r.returncode == 0


def _step_kinds(source: str) -> set[str]:
    tree = ast.parse(source)
    kinds: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else None)
        if name != "Step":
            continue
        if len(node.args) >= 3 and isinstance(node.args[2], ast.Constant) and isinstance(node.args[2].value, str):
            kinds.add(node.args[2].value)
        for kw in node.keywords:
            if kw.arg == "kind" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                kinds.add(kw.value.value)
    return kinds


def steps_ok(root: Path, dept: str, name: str) -> bool:
    path = root / "tools" / dept / name / "tool.py"
    if not path.is_file():
        return False
    try:
        kinds = _step_kinds(path.read_text())
    except SyntaxError:
        return False
    return {"code", "agent", "human"} <= kinds


def _demo_record(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text())
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    return data.get("mode") == "mock" and data.get("status") in DEMO_STATUSES


def recorded_demo_ok(root: Path, dept: str, name: str) -> bool:
    return _demo_record(root / "tools" / dept / name / "demo-output.json")


def _continue_option(options: list[str], outcomes: dict | None) -> str | None:
    outcomes = outcomes or {}
    try:
        from engine.contract import DEFAULT_OUTCOMES, SignOff
        # Build a throwaway SignOff to use outcome_for when we have the mapping.
        so = SignOff("?", options=list(options) or ["Sign off"], outcomes=outcomes)
        for o in options:
            if so.outcome_for(o) == "continue":
                return o
    except Exception:
        pass
    for o in options:
        if o in CONTINUE_NAMES:
            return o
        if outcomes.get(o) == "continue":
            return o
    return None


def run_engine_demo(root: Path, dept: str, name: str, write_record: bool = False) -> bool:
    """Cheap mock run: start, execute, resume one continue option if waiting."""
    tid = tool_id(dept, name)
    tool_py = root / "tools" / dept / name / "tool.py"
    if not tool_py.is_file():
        return False
    # Keep imports inside so unit tests that never call this stay light.
    sys.path.insert(0, str(root))
    try:
        import tempfile
        from engine.registry import discover
        from engine.runner import Engine
        from engine.store import Store
        from models.llm import Llm
    except Exception:
        return False
    try:
        found = discover(root / "tools")
        if tid not in found:
            return False
        tmp = Path(tempfile.mkdtemp(prefix="gw-status-"))
        llm = Llm(mode="mock", cost_log=tmp / "cost.jsonl")
        eng = Engine(Store(tmp / "e.db"), llm, tools={tid: found[tid]})
        rid = eng.start(tid)
        run = eng.execute(rid)
        if run["status"] == "waiting":
            d = eng.detail(rid)
            so = d["signoffs"][0]
            ans = _continue_option(so.get("options") or [], so.get("outcomes") or {})
            if ans is None:
                status = "waiting"  # reached sign-off; still a successful demo stop
            else:
                run = eng.resume(rid, ans)
                status = run["status"]
                # Some tools have more than one human step; walk continue until stop.
                while status == "waiting":
                    d = eng.detail(rid)
                    pending = next((s for s in d["signoffs"] if s.get("answer") is None), None)
                    if not pending:
                        break
                    ans = _continue_option(pending.get("options") or [], pending.get("outcomes") or {})
                    if ans is None:
                        break
                    run = eng.resume(rid, ans)
                    status = run["status"]
        else:
            status = run["status"]
        ok = status in DEMO_STATUSES
        if write_record and ok:
            rec = {"tool_id": tid, "mode": "mock", "status": status,
                   "steps": [s["step_id"] for s in eng.detail(rid)["steps"]]}
            (root / "tools" / dept / name / "demo-output.json").write_text(
                json.dumps(rec, indent=2) + "\n"
            )
        return ok
    except Exception:
        return False


def live_run_ok(root: Path, dept: str, name: str, cost_log: Path | None = None) -> bool:
    paths = []
    if cost_log is not None:
        paths.append(Path(cost_log))
    else:
        paths.append(root / "var" / "cost-log.jsonl")
    tracked = root / "docs" / "evidence" / "live-runs.jsonl"
    if tracked not in paths:
        paths.append(tracked)
    tid = tool_id(dept, name)
    for path in paths:
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                e = json.loads(line)
            except Exception:
                continue
            if not isinstance(e, dict):
                continue
            if e.get("mode") != "live":
                continue
            if e.get("tool_id") == tid or e.get("tool") == tid:
                return True
    return False


def demo_ok(root: Path, dept: str, name: str, run_engine: bool, write_record: bool = False) -> bool:
    if recorded_demo_ok(root, dept, name):
        return True
    if run_engine:
        return run_engine_demo(root, dept, name, write_record=write_record)
    return False


def assess_one(root: Path, dept: str, name: str, *, run_tests: bool, run_engine: bool,
               write_record: bool = False, cost_log: Path | None = None, python: str | None = None) -> dict:
    return {
        "tool id": tool_id(dept, name),
        "YAML": YES if yaml_ok(root, dept, name) else NO,
        "calc": YES if calc_ok(root, dept, name) else NO,
        "tests": YES if (run_tests and tests_ok(root, dept, name, python=python)) else NO,
        "steps": YES if steps_ok(root, dept, name) else NO,
        "demo run": YES if demo_ok(root, dept, name, run_engine, write_record) else NO,
        "live run": YES if live_run_ok(root, dept, name, cost_log) else NO,
    }


def build(root: Path, *, run_tests: bool = True, run_engine: bool = False,
          write_record: bool = False, cost_log: Path | None = None, python: str | None = None) -> list[dict]:
    return [assess_one(root, d, n, run_tests=run_tests, run_engine=run_engine,
                       write_record=write_record, cost_log=cost_log, python=python)
            for d, n in all_tools(root)]


def render(rows: list[dict]) -> str:
    def line(cells):
        return "| " + " | ".join(cells) + " |"
    out = [line(HEADER), line(["---"] * len(HEADER))]
    for r in rows:
        out.append(line([r[h] for h in HEADER]))
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    p.add_argument("--root", type=Path, default=None, help="repo root (default: this script's parent)")
    p.add_argument("--record-demo", action="store_true",
                   help="run mock engine demos and write tools/<dept>/<tool>/demo-output.json")
    p.add_argument("--no-engine", action="store_true",
                   help="do not run the engine; only recorded demo-output.json counts")
    p.add_argument("--no-tests", action="store_true", help="leave the tests column ❌ (debug only)")
    args = p.parse_args(argv)
    root = (args.root or repo_root()).resolve()
    run_engine = args.record_demo or not args.no_engine
    rows = build(root, run_tests=not args.no_tests, run_engine=run_engine, write_record=args.record_demo)
    sys.stdout.write(render(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
