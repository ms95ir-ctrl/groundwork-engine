"""Every registered tool, end to end over HTTP, in mock mode with no key.

FastAPI TestClient against api.app.create_app(engine). Each test gets its own Engine/Store/Llm in tmp_path (data dir
and cost log), GW_MOCK=1 and all key/live variables removed.

SSE handling (documented approach in api/test_api.py): /api/runs/<id>/events is a streaming response that stays open while a
run waits for a sign-off, so a plain GET would block. We use the route's own `timeout` and `poll` query parameters and
`after=<last seq>` to read finite slices (TestClient returns the body once the generator ends), parse each slice with the
wire rules (id == seq, event == type), and repeat until run.finished / run.failed. No polling of the run-state endpoint is
needed for the stream, only to wait until a run is 'waiting' before posting a sign-off (the route returns 409 otherwise).

Sign-off choice: the option named approve / confirm / accept (case-insensitive, whole word or word start), else the first
option; the option used per gate is recorded and asserted to be one of the offered options. Tools are run with an empty
input (their fixtures are the demo data).

Output check: the HTTP run's run.finished results and every signoff.requested `shows` payload must equal an in-process
Engine run of the same tool with the same choices (determinism), and the run's cost must be 0. Starred tools also assert
named key figures from the spec demo.
"""
from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm
from tests.demo_run import (choose, demo_output_path, format_demo)

STARRED = {  # CEO's six; the catalog star flags are compared in test_starred_set_vs_catalog_flags
    "buyer.quote-levelling", "contracts.notice-deadline-tracking", "site-gate.daily-site-report",
    "qs-office.monthly-valuation-check", "meeting-room.minutes-action-tracker", "planner.programme-quality-check",
}
MAX_GATES = 20

# xfail table: tool id -> reason (a failure here is a finding, reported, not fixed in another seat's code)
XFAIL: dict[str, str] = {}

import pathlib

import yaml

CATALOG = {yaml.safe_load(p.read_text())["id"]: p for p in pathlib.Path("catalog").glob("*/*.yaml")}
ALL = discover()                                   # includes the engine's own demo.totals, which is not a catalogued tool
REGISTRY = {t: c for t, c in ALL.items() if t in CATALOG}
TOOL_IDS = sorted(REGISTRY, key=lambda t: (t not in STARRED, t))


def _param(tid):
    marks = []
    if tid in STARRED:
        marks.append(pytest.mark.starred)
    if tid in XFAIL:
        marks.append(pytest.mark.xfail(reason=XFAIL[tid], strict=False))
    return pytest.param(tid, id=("STARRED-" if tid in STARRED else "") + tid, marks=marks)


def mk_client(tmp_path, monkeypatch):
    for k in ("GW_LIVE", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GW_MOCK", "1")
    monkeypatch.setenv("GW_MOCK_STEP_MS", "0")
    monkeypatch.setenv("GROUNDWORK_DATA", str(tmp_path))
    eng = Engine(Store(tmp_path / "engine.db"), Llm(cost_log=tmp_path / "cost-log.jsonl"))
    return TestClient(create_app(eng)), eng


def parse_sse(text):
    out = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        d = dict(l.split(": ", 1) for l in block.splitlines())
        ev = json.loads(d["data"])
        assert d["event"] == ev["type"] and int(d["id"]) == ev["seq"], block[:200]
        out.append(ev)
    return out


def drive_http(c, tool_id):
    """POST /api/runs, follow SSE slices, answer every sign-off. Returns (events, choices)."""
    r = c.post("/api/runs", json={"tool_id": tool_id, "input": {}})
    assert r.status_code == 201, r.text
    rid = r.json()["run_id"]
    events, last, choices, used = [], 0, [], {}
    deadline = time.time() + 60
    while time.time() < deadline:
        r = c.get(f"/api/runs/{rid}/events", params={"after": last, "timeout": 0.4, "poll": 0.02})
        assert r.status_code == 200
        new = parse_sse(r.text) if r.text.strip() else []
        events += new
        if new:
            last = new[-1]["seq"]
        types = [e["type"] for e in events]
        if "run.finished" in types or "run.failed" in types:
            return rid, events, choices
        if new and new[-1]["type"] == "run.waiting":
            req = [e for e in events if e["type"] == "signoff.requested"][-1]
            assert len(choices) < MAX_GATES, f"{tool_id}: more than {MAX_GATES} sign-offs"
            choice = choose(req["options"], req["step_id"], tool_id, used)
            for _ in range(100):                                        # the route is 409 until the run reports 'waiting'
                if c.get(f"/api/runs/{rid}").json()["status"] == "waiting":
                    break
                time.sleep(0.02)
            p = c.post(f"/api/runs/{rid}/signoff", json={"signoff_id": req["signoff_id"], "choice": choice})
            assert p.status_code == 200, f"{tool_id}: signoff {req['step_id']} -> {p.status_code} {p.text}"
            choices.append((req["step_id"], choice, req["options"]))
    raise AssertionError(f"{tool_id}: no run.finished within 60 s; events={[e['type'] for e in events][-8:]}")


def drive_inprocess(tmp_path, tool_id, choices):
    eng = Engine(Store(tmp_path / "inproc.db"), Llm(mode="mock", cost_log=tmp_path / "inproc-cost.jsonl"))
    rid = eng.start(tool_id, {})
    run = eng.execute(rid)
    shows, k = [], 0
    while run["status"] == "waiting":
        so = next(s for s in eng.detail(rid)["signoffs"] if s["answer"] is None)
        shows.append(so["shows"])
        run = eng.resume(rid, choices[k][1])
        k += 1
    return run, shows, eng.detail(rid)


def test_registry_has_18_tools_and_lists_them():
    print("\n".join(f"{'STARRED ' if t in STARRED else '        '}{t}" for t in TOOL_IDS))
    assert len(REGISTRY) == 18 and set(CATALOG) == set(REGISTRY), (sorted(REGISTRY), sorted(set(CATALOG) ^ set(REGISTRY)))
    assert set(ALL) - set(REGISTRY) <= {"demo.totals"}
    assert STARRED <= set(REGISTRY)
    assert len({t.split(".")[0] for t in REGISTRY}) == 6                       # six departments, three tools each


def test_starred_set_vs_catalog_flags():
    import pathlib
    import yaml
    flags = {}
    for p in pathlib.Path("catalog").glob("*/*.yaml"):
        d = yaml.safe_load(p.read_text())
        flags[d["id"]] = bool(d.get("star") or d.get("starred"))
    assert set(flags) == set(REGISTRY)
    assert {t for t, v in flags.items() if v} == STARRED, {t for t, v in flags.items() if v} ^ STARRED


@pytest.mark.parametrize("tool_id", [_param(t) for t in TOOL_IDS])
def test_tool_runs_end_to_end_over_http(tool_id, tmp_path, monkeypatch):
    c, eng = mk_client(tmp_path, monkeypatch)
    assert c.get("/api/health").json()["llm_mode"] == "mock"
    assert tool_id in {t["id"] for t in c.get("/api/tools").json()["tools"]}
    rid, events, choices = drive_http(c, tool_id)
    types = [e["type"] for e in events]
    failed = [e for e in events if e["type"] in ("run.failed", "step.failed")]
    assert not failed, f"{tool_id}: {failed[0]['type']} at {failed[0].get('step_id')}: {failed[0]['error']}"
    assert types[0] == "run.started" and types[-1] == "run.finished"
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    reqs = [e for e in events if e["type"] == "signoff.requested"]
    assert len(reqs) == len(choices) >= 1, f"{tool_id}: expected at least one sign-off gate"
    for (step, choice, options), req in zip(choices, reqs):
        assert step == req["step_id"] and choice in options                    # the option used is recorded here
    fin = events[-1]
    run = c.get(f"/api/runs/{rid}").json()
    assert run["status"] in ("done", "ended")
    assert c.get("/api/cost").json()["total_usd"] == 0.0

    # output equals an in-process run of the same tool with the same choices
    ip_run, ip_shows, ip_detail = drive_inprocess(tmp_path, tool_id, choices)
    assert ip_run["status"] == run["status"]
    assert [r["shows"] for r in reqs] == json.loads(json.dumps(ip_shows, default=str))
    for step_id, res in fin["results"].items():
        ip = next((s["result"] for s in ip_detail["steps"] if s["step_id"] == step_id), None)
        assert json.loads(json.dumps(ip, default=str)) == res, f"{tool_id}: result of {step_id} differs between HTTP and in-process run"
    if tool_id in STARRED:
        KEY[tool_id](reqs, fin["results"])

    # run.finished output vs the recorded demo-output.txt (same formatter and normalisation as the recorder).
    live = format_demo(
        tool_id, status=run["status"], steps=ip_detail["steps"], findings=ip_detail["findings"],
        signoffs=ip_detail["signoffs"], choices=choices, cost=0.0,
    )
    rec_path = demo_output_path(tool_id)
    assert rec_path.is_file(), f"{tool_id}: missing {rec_path}"
    assert live == rec_path.read_text(encoding="utf-8"), f"{tool_id}: run.finished transcript differs from {rec_path}"


# ---- key figures of the six starred tools (from the specs' synthetic demos) ----
def _flat(o):
    return json.dumps(o, ensure_ascii=False, default=str)


def _has(tool, reqs, results, *needles):
    blob = _flat([r["shows"] for r in reqs]) + _flat(results)
    miss = [n for n in needles if n not in blob]
    assert not miss, f"{tool}: figures not found in sign-off payload/results: {miss}"


KEY = {
    "buyer.quote-levelling": lambda q, r: _has("quote-levelling", q, r, "75,200.00", "73,900.00", "80,400.00", "1,300.00", "10,200.00"),
    "contracts.notice-deadline-tracking": lambda q, r: _has("notice-deadline-tracking", q, r, "EV-01", "EV-04", "2026-03-03", "2026-03-18"),
    "site-gate.daily-site-report": lambda q, r: _has("daily-site-report", q, r, "DAY TOTAL         30 people        240 h", "28 °C", "34 °C"),
    "qs-office.monthly-valuation-check": lambda q, r: _has("monthly-valuation-check", q, r, "€55,265.30", "€59,892.75", "€4,627.45"),
    "meeting-room.minutes-action-tracker": lambda q, r: _has("minutes-action-tracker", q, r, "4 actions extracted; 2 closed (1 late); 2 open and overdue (21, 14 days)"),
    "planner.programme-quality-check": lambda q, r: _has("programme-quality-check", q, r, "9 of 10 checks failed. Recommend: return."),
}



def _recorded_param(tid):
    marks = [pytest.mark.starred] if tid in STARRED else []
    return pytest.param(tid, id=("STARRED-" if tid in STARRED else "") + tid, marks=marks)


@pytest.mark.parametrize("tool_id", [_recorded_param(t) for t in TOOL_IDS])
def test_run_finished_matches_recorded_demo_output(tool_id, tmp_path, monkeypatch):
    """Compare the HTTP run.finished transcript, formatted like the recorder, with demo-output.txt."""
    c, eng = mk_client(tmp_path, monkeypatch)
    rid, events, choices = drive_http(c, tool_id)
    fin = events[-1]
    assert fin["type"] == "run.finished"
    run = c.get(f"/api/runs/{rid}").json()
    detail = eng.detail(rid)
    live = format_demo(
        tool_id, status=run["status"], steps=detail["steps"], findings=detail["findings"],
        signoffs=detail["signoffs"], choices=choices, cost=0.0,
    )
    rec_path = demo_output_path(tool_id)
    assert rec_path.is_file(), f"{tool_id}: missing {rec_path}"
    assert live == rec_path.read_text(encoding="utf-8"), f"{tool_id}: run.finished transcript differs from {rec_path}"


def test_record_demo_outputs_check():
    """scripts/record_demo_outputs.py --check: no missing files; the only allowed stale files are the 5 existing seat transcripts."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["GW_MOCK"] = "1"
    env["GW_MOCK_STEP_MS"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for k in ("GW_LIVE", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        env.pop(k, None)
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "record_demo_outputs.py"), "--check"],
        cwd=root, env=env, text=True, capture_output=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    missing, stale, ok = [], [], []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in ("missing", "MISSING"):
            missing.append(parts[1])
        elif len(parts) >= 2 and parts[0] in ("stale", "STALE"):
            stale.append(parts[1])
        elif len(parts) >= 2 and parts[0] == "OK":
            ok.append(parts[1])
    assert proc.returncode == 0, f"--check exited {proc.returncode}\n{out[-3000:]}"
    assert not missing, f"missing recorded demo files: {missing}\n{out[-2000:]}"
    assert not stale, f"stale recorded demo files: {stale}\n{out[-2000:]}"
    assert len(ok) == 18, f"expected 18 OK, got {ok}\n{out[-2000:]}"
