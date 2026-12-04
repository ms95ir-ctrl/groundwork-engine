"""Risk-path tests for the run loop and store. They pin today's behaviour; none changes it.
Mock LLM only; no network, no key."""
import json
import sqlite3
import threading

import pytest

from engine.contract import Tool, Step, SignOff, Finding
from engine.runner import Engine, RunError
from engine.store import SchemaVersionError, Store, _event_ts
from models.llm import Llm


def _eng(tmp_path, T):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.t": T})


def _types(e, rid):
    return [ev["type"] for ev in e.store.events(rid)]


def _tool(steps_fn):
    class T(Tool):
        id = "x.t"; department = "x"; signoff_by = "X"
        def steps(self):
            return steps_fn()
    return T


def _ask(ctx):
    if ctx.answers.get("ask"):
        return {"ok": True}
    return SignOff("ok?", options=["yes", "no"])


STD = lambda: [Step("a", "A", "code", lambda c: {"n": 1}), Step("ask", "Ask", "human", _ask),
               Step("z", "Z", "code", lambda c: {"after": c.answers["ask"].choice})]


def test_human_step_that_returns_no_signoff_fails_the_run(tmp_path):
    e = _eng(tmp_path, _tool(lambda: [Step("ask", "Ask", "human", lambda c: {"oops": 1})]))
    rid = e.start("x.t")
    run = e.execute(rid)
    assert run["status"] == "failed"
    last = e.store.events(rid)[-1]
    assert last["type"] == "run.failed" and "human step must return SignOff" in last["error"]
    assert e.store.signoffs(rid) == []


def test_failure_midway_keeps_earlier_results_and_never_finishes(tmp_path):
    def boom(c):
        raise RuntimeError("bad figure")
    e = _eng(tmp_path, _tool(lambda: [Step("a", "A", "code", lambda c: {"n": 1}), Step("b", "B", "code", boom),
                                      Step("c", "C", "code", lambda c: {"never": 1})]))
    rid = e.start("x.t")
    assert e.execute(rid)["status"] == "failed"
    d = e.detail(rid)
    assert [(s["step_id"], s["status"]) for s in d["steps"] if s["step_id"] != "b"] == [("a", "done")]
    assert "c" not in [s["step_id"] for s in d["steps"]]
    t = _types(e, rid)
    assert t[-1] == "run.failed" and "run.finished" not in t
    assert e.execute(rid)["status"] == "failed"          # failed is terminal; no re-run by execute
    assert _types(e, rid) == t


def test_resume_checks_the_step_id_and_accepts_the_so_prefix(tmp_path):
    e = _eng(tmp_path, _tool(STD))
    rid = e.start("x.t")
    e.execute(rid)
    with pytest.raises(RunError, match="waiting at ask, not other"):
        e.resume(rid, "yes", step_id="other")
    assert e.store.get_run(rid)["status"] == "waiting"            # nothing recorded by the refused call
    assert e.store.signoffs(rid)[0]["answer"] is None
    assert e.resume(rid, "yes", step_id="so-ask")["status"] == "done"


def test_unknown_run_and_double_resume_are_refused_without_new_events(tmp_path):
    e = _eng(tmp_path, _tool(STD))
    with pytest.raises(RunError, match="unknown run"):
        e.execute("nope")
    with pytest.raises(RunError, match="unknown run"):
        e.resume("nope", "yes")
    with pytest.raises(RunError, match="unknown run"):
        e.chat("nope", "hi")
    rid = e.start("x.t")
    e.execute(rid)
    e.resume(rid, "yes")
    before = _types(e, rid)
    with pytest.raises(RunError, match="run is done, not waiting"):
        e.resume(rid, "no")
    assert _types(e, rid) == before and e.detail(rid)["signoffs"][0]["answer"] == "yes"


def test_two_simultaneous_resumes_let_exactly_one_through(tmp_path):
    e = _eng(tmp_path, _tool(STD))
    rid = e.start("x.t")
    e.execute(rid)
    res = []
    def go(choice):
        try:
            e.resume(rid, choice)
            res.append("ok")
        except RunError as ex:
            res.append(str(ex))
    ts = [threading.Thread(target=go, args=(c,)) for c in ("yes", "no")]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(r == "ok" for r in res) == [False, True]
    assert _types(e, rid).count("signoff.resolved") == 1


def test_event_sequence_is_gapless_and_ordered_across_pause_and_resume(tmp_path):
    e = _eng(tmp_path, _tool(STD))
    rid = e.start("x.t")
    e.execute(rid)
    e.resume(rid, "yes")
    evs = e.store.events(rid)
    assert [ev["seq"] for ev in evs] == list(range(1, len(evs) + 1))
    t = [ev["type"] for ev in evs]
    assert t.index("run.waiting") < t.index("signoff.resolved") < t.index("run.finished") and t[-1] == "run.finished"
    started = [ev["step_id"] for ev in evs if ev["type"] == "step.started"]
    assert started == ["a", "ask", "z"][:len(started)] and "z" in started
    assert t.count("run.started") == 1                       # resume does not announce a second start


def test_failure_after_resume_marks_run_failed_and_keeps_the_answer(tmp_path):
    def z(c):
        raise ValueError("after sign-off failure")
    e = _eng(tmp_path, _tool(lambda: [Step("ask", "Ask", "human", _ask), Step("z", "Z", "code", z)]))
    rid = e.start("x.t")
    e.execute(rid)
    run = e.resume(rid, "yes")
    assert run["status"] == "failed"
    assert e.detail(rid)["signoffs"][0]["answer"] == "yes"
    assert e.store.events(rid)[-1]["error"] == "after sign-off failure"


def test_findings_status_rules(tmp_path):
    def a(ctx):
        ctx.finding(Finding("high", "t", "d"))
        return {}
    e = _eng(tmp_path, _tool(lambda: [Step("a", "A", "code", a)]))
    rid = e.start("x.t")
    e.execute(rid)
    fid = [k for k in e.detail(rid)["findings"][0] if k in ("fid", "finding_id", "id")][0]
    fid = e.detail(rid)["findings"][0][fid]
    with pytest.raises(RunError, match="status must be"):
        e.set_finding(rid, fid, "Resolved")
    with pytest.raises(RunError, match="unknown finding"):
        e.set_finding(rid, "f999", "Open")
    e.set_finding(rid, fid, "Dismissed")
    assert e.detail(rid)["findings"][0]["status"] == "Dismissed"
    assert _types(e, rid)[-1] == "finding.updated"


# ---- store errors -----------------------------------------------------------------------

def _legacy_events_db(path, rows, cols="id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, type TEXT, data TEXT, ts REAL"):
    db = sqlite3.connect(path)
    db.execute(f"CREATE TABLE events({cols})")
    for r in rows:
        db.execute("INSERT INTO events(" + ",".join(r) + ") VALUES(" + ",".join("?" * len(r)) + ")", list(r.values()))
    db.commit()
    db.close()


def test_event_ts_normalisation():
    assert _event_ts("2027-01-01T00:00:00.000Z") == "2027-01-01T00:00:00.000Z"
    assert _event_ts(0) == "1970-01-01T00:00:00.000Z"
    assert _event_ts(None).endswith("Z") and _event_ts("").endswith("Z")


def test_legacy_events_with_bad_json_are_kept_as_raw_data(tmp_path):
    p = tmp_path / "old.db"
    _legacy_events_db(p, [{"run_id": "r", "type": "x", "data": "{not json", "ts": 5.0},
                          {"run_id": "r", "type": "y", "data": "[1, 2]", "ts": 6.0}])
    s = Store(p)
    evs = s.events("r")
    assert evs[0]["data"] == "{not json" and evs[1]["data"] == [1, 2]
    assert [e["seq"] for e in evs] == [1, 2]


def test_events_row_without_id_or_seq_raises_a_clear_error(tmp_path):
    p = tmp_path / "bad.db"
    _legacy_events_db(p, [{"run_id": "r", "type": "x", "data": "{}", "ts": 1}], cols="run_id TEXT, type TEXT, data TEXT, ts REAL")
    with pytest.raises(SchemaVersionError, match="neither id nor seq"):
        Store(p)
    db = sqlite3.connect(p)           # rolled back: the original table is intact, no half-migrated state
    assert [r[1] for r in db.execute("pragma table_info(events)")] == ["run_id", "type", "data", "ts"]
