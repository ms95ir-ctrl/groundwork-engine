"""Fast checks of scripts/morning_raw.py: headings, missing cost-log, failed-command errors.

Slow sections (full pytest, demo.sh, gh, git log) are stubbed. This file does not start a server.
"""
from __future__ import annotations

import json
from pathlib import Path

import scripts.morning_raw as mr


def test_headings_present_when_slow_sections_are_stubbed(monkeypatch):
    monkeypatch.setattr(mr, "git_log", lambda: mr.section("git log refs/heads/engine --oneline -- | head -60", "stub\n"))
    monkeypatch.setattr(mr, "pytest_tail", lambda: mr.section("pytest -q 2>&1 | tail -25", "stub\n"))
    monkeypatch.setattr(mr, "demo_startup_head", lambda: mr.section(
        "demo.sh on a free PORT (first 20 lines of startup, then process-group TERM)", "stub\n"))
    monkeypatch.setattr(mr, "gh_open_pr_count", lambda: mr.section("gh pr list --state open --limit 100 | wc -l", "stub\n"))
    monkeypatch.setattr(mr, "status_table", lambda: mr.section("scripts/status_table.py", "scripts/status_table.py does not exist\n"))
    monkeypatch.setattr(mr, "cost_total", lambda: mr.section("var/cost-log.jsonl (line count; USD live and mock)", "0 lines\n"))
    out = mr.report()
    for h in (
        "git log refs/heads/engine --oneline -- | head -60",
        "pytest -q 2>&1 | tail -25",
        "demo.sh on a free PORT (first 20 lines of startup, then process-group TERM)",
        "gh pr list --state open --limit 100 | wc -l",
        "scripts/status_table.py",
        "var/cost-log.jsonl (line count; USD live and mock)",
    ):
        assert f"## `{h}`" in out, h


def test_missing_cost_log_prints_zero_lines(tmp_path):
    out = mr.cost_total(tmp_path / "cost-log.jsonl")
    assert "0 lines" in out
    assert "path:" in out and str(tmp_path / "cost-log.jsonl") in out
    assert "file missing" in out


def test_cost_log_sums_live_and_mock_using_both_field_names(tmp_path):
    p = tmp_path / "cost-log.jsonl"
    p.write_text("\n".join([
        json.dumps({"mode": "mock", "usd": 0.0}),
        json.dumps({"mode": "live", "usd": 1.25}),
        json.dumps({"mode": "live", "cost_usd": 0.5}),  # older field name
        json.dumps({"mode": "mock", "cost_usd": 0.0}),
    ]) + "\n")
    out = mr.cost_total(p)
    assert "4 lines" in out
    assert "USD live: 1.75" in out
    assert "USD mock: 0.0" in out


def test_failing_command_shows_error_and_exit_code():
    r = mr.run("sh -c 'echo out; echo err >&2; exit 7'")
    assert r["exit"] == 7 and "out" in r["stdout"] and "err" in r["stderr"]
    body = mr.format_result(r)
    assert "err" in body and "exit code: 7" in body


def test_status_table_missing_is_verbatim(monkeypatch, tmp_path):
    monkeypatch.setattr(mr, "STATUS_TABLE", tmp_path / "status_table.py")
    out = mr.status_table()
    assert "scripts/status_table.py does not exist" in out


def test_gh_failure_does_not_report_a_wc_zero(monkeypatch):
    def fake_run(cmd, timeout=30, **kw):
        return {"cmd": cmd, "exit": 1, "stdout": "",
                "stderr": "You are not logged into any GitHub hosts. To log in, run: gh auth login\n",
                "timed_out": False}
    monkeypatch.setattr(mr, "run", fake_run)
    out = mr.gh_open_pr_count()
    assert "gh exit code: 1" in out
    assert "You are not logged into any GitHub hosts" in out
    # a bare 0 from wc must not stand as the count
    assert "\n0\n" not in out and not out.strip().endswith("\n0")


def test_demo_startup_captures_twenty_lines_and_terms(tmp_path, monkeypatch):
    (tmp_path / "demo.sh").write_text(
        "#!/bin/sh\ni=1\nwhile [ $i -le 25 ]; do echo line$i; i=$((i+1)); done\nsleep 60\n")
    monkeypatch.setattr(mr, "ROOT", tmp_path)
    out = mr.demo_startup_head(timeout=10, wait_after_term=5)
    assert all(f"line{i}" in out for i in range(1, 21))
    assert "line25" not in out  # only the first 20 lines of startup
    assert "port " in out and "free: yes" in out
    assert "exited early" not in out and "still running after TERM" not in out


def test_status_table_present_is_run(monkeypatch, tmp_path):
    fake = tmp_path / "status_table.py"
    fake.write_text("print('FAKE STATUS ROW')\n")
    monkeypatch.setattr(mr, "STATUS_TABLE", fake)
    out = mr.status_table()
    assert "FAKE STATUS ROW" in out
    assert "does not exist" not in out
