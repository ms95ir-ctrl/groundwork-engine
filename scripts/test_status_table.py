"""Fast tests for scripts/status_table.py. Uses a temp repo only; does not run the real suite."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.status_table import (  # noqa: E402
    BRIEF_TOOLS, HEADER, NO, YES, all_tools, build, render, tool_id,
)


def _write(p: Path, text: str = ""):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _install_tool(root: Path, dept: str, name: str, *,
                  yaml: str | None = "id: x\nname: x\n",
                  calc: bool = True,
                  test: str | None = "def test_ok():\n    assert True\n",
                  steps: bool = True,
                  demo: bool = True,
                  tool_py: str | None = None):
    if yaml is not None:
        _write(root / "catalog" / dept / f"{name}.yaml", yaml)
    if calc:
        _write(root / "tools" / dept / name / "calc.py", "VALUE = 1\n")
    if test is not None:
        _write(root / "tools" / dept / name / "test_dummy.py", test)
    if steps or tool_py is not None:
        src = tool_py or (
            "from engine.contract import Tool, Step\n"
            "class T(Tool):\n"
            "    def steps(self):\n"
            "        return [Step('a', 'A', 'code', None),\n"
            "                Step('b', 'B', kind='agent', run=None),\n"
            "                Step('c', 'C', 'human', None)]\n"
        )
        _write(root / "tools" / dept / name / "tool.py", src)
    if demo:
        _write(root / "tools" / dept / name / "demo-output.json",
               json.dumps({"tool_id": tool_id(dept, name), "mode": "mock", "status": "done"}) + "\n")


def _row(rows, dept, name):
    tid = tool_id(dept, name)
    return next(r for r in rows if r["tool id"] == tid)


@pytest.fixture
def tmp_root(tmp_path):
    return tmp_path


def test_brief_list_is_18_and_table_has_those_rows(tmp_root):
    assert len(BRIEF_TOOLS) == 18
    rows = build(tmp_root, run_tests=False, run_engine=False)
    assert [r["tool id"] for r in rows] == [tool_id(d, n) for d, n in BRIEF_TOOLS]
    assert len(rows) == 18


def test_all_green_and_all_red(tmp_root):
    dept, name = "planner", "monthly-update-review"
    _install_tool(tmp_root, dept, name)
    _write(tmp_root / "var" / "cost-log.jsonl",
           json.dumps({"tool_id": "planner.monthly-update-review", "mode": "live", "cost_usd": 0.01}) + "\n")
    rows = build(tmp_root, run_tests=True, run_engine=False)
    green = _row(rows, dept, name)
    assert all(green[h] == YES for h in HEADER if h != "tool id")
    red = _row(rows, "buyer", "quote-levelling")
    assert all(red[h] == NO for h in HEADER if h != "tool id")


def test_mixed_cells(tmp_root):
    # YAML parses, no calc, failing tests, only code steps, no demo, mock (not live) cost entry
    _install_tool(tmp_root, "planner", "programme-quality-check",
                  calc=False,
                  test="def test_bad():\n    assert False\n",
                  steps=False,
                  demo=False,
                  tool_py="from engine.contract import Step\nStep('a', 'A', 'code', None)\n")
    _write(tmp_root / "var" / "cost-log.jsonl",
           json.dumps({"tool_id": "planner.programme-quality-check", "mode": "mock", "cost_usd": 0}) + "\n")
    rows = build(tmp_root, run_tests=True, run_engine=False)
    r = _row(rows, "planner", "programme-quality-check")
    assert r["YAML"] == YES
    assert r["calc"] == NO
    assert r["tests"] == NO
    assert r["steps"] == NO
    assert r["demo run"] == NO
    assert r["live run"] == NO  # mock line must not count


def test_tracked_live_runs_count_without_var_cost_log(tmp_root):
    _install_tool(tmp_root, "planner", "programme-quality-check")
    _write(tmp_root / "docs" / "evidence" / "live-runs.jsonl",
           json.dumps({"tool_id": "planner.programme-quality-check", "mode": "live",
                       "model": "openrouter/openai/gpt-4o-mini", "tokens": 1, "usd": 0.01,
                       "ts": "2026-12-04T00:00:00"}) + "\n")
    rows = build(tmp_root, run_tests=False, run_engine=False)
    assert _row(rows, "planner", "programme-quality-check")["live run"] == YES
    assert _row(rows, "buyer", "quote-levelling")["live run"] == NO


def test_invalid_yaml_is_cross(tmp_root):
    _write(tmp_root / "catalog" / "planner" / "three-week-look-ahead.yaml", ":\n  - [")
    r = _row(build(tmp_root, run_tests=False, run_engine=False), "planner", "three-week-look-ahead")
    assert r["YAML"] == NO


def test_waiting_demo_record_counts(tmp_root):
    _install_tool(tmp_root, "site-gate", "daily-site-report", yaml=None, calc=False, test=None, steps=False, demo=False)
    _write(tmp_root / "tools" / "site-gate" / "daily-site-report" / "demo-output.json",
           json.dumps({"tool_id": "site-gate.daily-site-report", "mode": "mock", "status": "waiting"}) + "\n")
    r = _row(build(tmp_root, run_tests=False, run_engine=False), "site-gate", "daily-site-report")
    assert r["demo run"] == YES


def test_extra_catalog_tool_is_appended(tmp_root):
    _write(tmp_root / "catalog" / "demo" / "echo.yaml", "id: demo.echo\n")
    ids = [t for t, _ in [(tool_id(d, n), None) for d, n in all_tools(tmp_root)]]
    # all_tools returns pairs; check last
    tools = all_tools(tmp_root)
    assert tools[-1] == ("demo", "echo")
    assert len(tools) == 19


def test_render_cells_are_only_marks_and_18_data_rows(tmp_root):
    table = render(build(tmp_root, run_tests=False, run_engine=False))
    lines = [ln for ln in table.strip().splitlines() if ln.startswith("|")]
    assert lines[0] == "| tool id | YAML | calc | tests | steps | demo run | live run |"
    assert len(lines) == 20  # header + sep + 18
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        assert cells[0]  # tool id
        assert all(c in (YES, NO) for c in cells[1:])


def test_build_does_not_touch_the_real_repo(tmp_root):
    """Guard: this test's build() is pointed at tmp_root, not the worktree."""
    real = Path(__file__).resolve().parent.parent
    assert tmp_root != real
    # A real catalog file must not be required for 18 ❌ rows
    rows = build(tmp_root, run_tests=False, run_engine=False)
    assert {r["YAML"] for r in rows} == {NO}
