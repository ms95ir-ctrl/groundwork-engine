import pytest
from engine.runner import Engine, RunError
from engine.store import Store
from models.llm import Llm


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


def test_demo_tool_discovered(eng):
    assert "demo.totals" in eng.tools
    t = next(t for t in eng.list_tools() if t["id"] == "demo.totals")
    assert [s["kind"] for s in t["steps"]] == ["code", "agent", "human", "code"]


def test_pauses_at_signoff_then_resumes(eng):
    rid = eng.start("demo.totals", {"numbers": [1, 2, 3]})
    run = eng.execute(rid)
    assert run["status"] == "waiting" and run["next_step"] == 2
    d = eng.detail(rid)
    assert d["signoffs"][0]["answer"] is None and d["signoffs"][0]["shows"]["sum"] == 6
    assert "publish" not in [s["step_id"] for s in d["steps"]]
    # execute again does nothing while waiting
    assert eng.execute(rid)["status"] == "waiting"
    run = eng.resume(rid, "Sign off")
    assert run["status"] == "done"
    d = eng.detail(rid)
    assert d["steps"][-1]["result"] == {"published": True, "sum": 6, "approved_by": "Sign off"}
    assert "[mock draft: summary]" in d["steps"][1]["result"]
    assert [f["severity"] for f in d["findings"]] == ["info"] and d["findings"][0]["id"] == "f1"


def test_reject_ends_run(eng):
    rid = eng.start("demo.totals", {"numbers": [200, 5]})
    eng.execute(rid)
    assert eng.resume(rid, "Send back")["status"] == "rejected"
    assert [e["type"] for e in eng.store.events(rid)][-4:] == ["step.failed", "node.status", "node.status", "run.failed"]
    assert {f["severity"] for f in eng.detail(rid)["findings"]} == {"medium", "info"}


def test_bad_answers(eng):
    rid = eng.start("demo.totals")
    with pytest.raises(RunError):
        eng.resume(rid, "Sign off")  # not waiting yet
    eng.execute(rid)
    with pytest.raises(RunError):
        eng.resume(rid, "maybe")
    with pytest.raises(RunError):
        eng.start("nope.nope")


def test_resume_survives_restart(tmp_path):
    db = tmp_path / "e.db"
    mk = lambda: Engine(Store(db), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    e1 = mk()
    rid = e1.start("demo.totals", {"numbers": [4, 4]})
    e1.execute(rid)
    e2 = mk()  # new process
    assert e2.resume(rid, "Sign off")["status"] == "done"
    assert e2.detail(rid)["steps"][-1]["result"]["sum"] == 8


def test_failed_step_marks_run_failed(tmp_path):
    from engine.contract import Tool, Step
    class Bad(Tool):
        id = "x.bad"; department = "x"; signoff_by = "X"
        def steps(self): return [Step("a", "A", "code", lambda c: 1 / 0)]
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.bad": Bad})
    rid = e.start("x.bad")
    assert e.execute(rid)["status"] == "failed"
    assert any(ev["type"] == "run.failed" for ev in e.store.events(rid))


def test_events_in_order(eng):
    rid = eng.start("demo.totals")
    eng.execute(rid); eng.resume(rid, "Sign off")
    types = [e["type"] for e in eng.store.events(rid)]
    assert types[0] == "run.started" and types[-1] == "run.finished"
    assert types.index("signoff.requested") < types.index("signoff.resolved")


def _tool(options, outcomes=None, calls=None):
    from engine.contract import Tool, Step, SignOff

    class T(Tool):
        id = "x.t"; department = "x"; signoff_by = "X"
        def steps(self):
            def ask(ctx):
                if calls is not None:
                    calls.append(dict(ctx.answers))
                if ctx.answers.get("ask"):
                    return {"answer": ctx.answers["ask"], "note": ctx.notes.get("ask", "")}
                return SignOff("ok?", options=options, outcomes=outcomes or {})
            return [Step("a", "A", "code", lambda c: {"n": 1}), Step("ask", "Ask", "human", ask),
                    Step("z", "Z", "code", lambda c: {"after": c.answers["ask"]})]
    return T


def _eng(tmp_path, T):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.t": T})


def test_option_named_reject_does_not_end_run_unless_mapped(tmp_path):
    e = _eng(tmp_path, _tool(["accept", "reject"]))
    rid = e.start("x.t"); e.execute(rid)
    assert e.resume(rid, "reject")["status"] == "done"  # name alone ends nothing
    assert e.detail(rid)["steps"][-1]["result"] == {"after": "reject"}


def test_reject_mapped_to_end_ends_cleanly(tmp_path):
    e = _eng(tmp_path, _tool(["accept", "reject"], {"reject": "end"}))
    rid = e.start("x.t"); e.execute(rid)
    run = e.resume(rid, "reject")
    assert run["status"] == "ended"
    types = [x["type"] for x in e.store.events(rid)]
    assert types[-1] == "run.finished" and "run.failed" not in types
    assert [s["step_id"] for s in e.detail(rid)["steps"]] == ["a", "ask"]


def test_send_back_name_not_special_when_unmapped_but_default_map_applies(tmp_path):
    # default map: "Send back" -> send_back
    e = _eng(tmp_path, _tool(["Sign off", "Send back", "Annotate"]))
    rid = e.start("x.t"); e.execute(rid)
    assert e.resume(rid, "Send back")["status"] == "rejected"
    # a custom option literally called "Send back" mapped to continue continues
    e = _eng(tmp_path, _tool(["Send back"], {"Send back": "continue"}))
    rid = e.start("x.t"); e.execute(rid)
    assert e.resume(rid, "Send back")["status"] == "done"


def test_annotate_continues_and_keeps_note(tmp_path):
    e = _eng(tmp_path, _tool(["Sign off", "Annotate"]))
    rid = e.start("x.t"); e.execute(rid)
    assert e.resume(rid, "Annotate", note="check item 4")["status"] == "done"
    r = e.detail(rid)["steps"][1]["result"]
    assert r["note"] == "check item 4" and r["outcome"] == "annotate"


def test_rerun_restarts_from_step_one(tmp_path):
    e = _eng(tmp_path, _tool(["again", "ok"], {"again": "rerun"}))
    rid = e.start("x.t"); e.execute(rid)
    run = e.resume(rid, "again")
    assert run["status"] == "waiting" and run["next_step"] == 1
    assert e.resume(rid, "ok")["status"] == "done"
    assert [x["type"] for x in e.store.events(rid)].count("signoff.requested") == 2


def test_resume_rule_recalls_step_with_answer_set(tmp_path):
    calls = []
    e = _eng(tmp_path, _tool(["Sign off"], calls=calls))
    rid = e.start("x.t"); e.execute(rid)
    assert calls == [{}]  # first call: no answer yet, returns SignOff
    e.resume(rid, "Sign off", note="n")
    assert calls[1] == {"ask": "Sign off"}  # re-called with ctx.answers[step_id] set
    assert e.detail(rid)["steps"][1]["result"]["answer"] == "Sign off"


def test_step_that_keeps_returning_signoff_is_tolerated(eng):
    # (tools whose human step ignores ctx.answers still work; reported separately as not following the rule)
    from engine.contract import Tool, Step, SignOff
    class T(Tool):
        id = "x.s"; department = "x"; signoff_by = "X"
        def steps(self): return [Step("h", "H", "human", lambda c: SignOff("q"))]
    e = Engine(eng.store, eng.llm, tools={"x.s": T})
    rid = e.start("x.s"); e.execute(rid)
    assert e.resume(rid, "Sign off")["status"] == "done"


def test_gw_mock_step_ms_delays_agent_steps(tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("GW_MOCK_STEP_MS", "120")
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    assert e.step_delay_ms == 120
    rid = e.start("demo.totals")
    t0 = time.time(); e.execute(rid)  # one agent step in demo.totals
    assert time.time() - t0 >= 0.11
    monkeypatch.setenv("GW_MOCK_STEP_MS", "0")
    e0 = Engine(Store(tmp_path / "f.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e0.start("demo.totals"); t0 = time.time(); e0.execute(rid)
    assert time.time() - t0 < 0.1


def test_payload_travels_with_signoff(tmp_path):
    from engine.contract import Tool, Step, SignOff
    seen = {}

    class T(Tool):
        id = "x.p"; department = "x"; signoff_by = "X"
        def steps(self):
            def ask(ctx):
                a = ctx.answers.get("ask")
                if a:
                    seen["a"] = a
                    return {"answer": a, "fixed": a.payload}
                return SignOff("row ok?", options=["Sign off", "Correct row"])
            return [Step("ask", "Ask", "human", ask),
                    Step("z", "Z", "code", lambda c: {"v": c.answers["ask"].payload["value"], "is": c.answers["ask"] == "Correct row"})]
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.p": T})
    rid = e.start("x.p"); e.execute(rid)
    run = e.resume(rid, "Correct row", note="typo", payload={"value": 42})
    assert run["status"] == "done"
    assert e.detail(rid)["steps"][-1]["result"] == {"v": 42, "is": True}  # still equals the option string
    assert seen["a"].choice == "Correct row" and seen["a"].note == "typo" and seen["a"].as_dict()["payload"] == {"value": 42}
    ev = [x for x in e.store.events(rid) if x["type"] == "signoff.resolved"][0]
    assert ev["payload"] == {"value": 42} and ev["note"] == "typo"


def test_payload_survives_restart_rebuild(tmp_path):
    # after resume, later steps see the payload when the run is rebuilt from SQLite
    from engine.contract import Tool, Step, SignOff

    class T(Tool):
        id = "x.q"; department = "x"; signoff_by = "X"
        def steps(self):
            return [Step("ask", "Ask", "human", lambda c: {"answer": c.answers["ask"]} if c.answers.get("ask") else SignOff("q", options=["ok"])),
                    Step("mid", "Mid", "human", lambda c: {"answer": c.answers["mid"]} if c.answers.get("mid") else SignOff("q2", options=["ok"])),
                    Step("z", "Z", "code", lambda c: {"p": c.answers["ask"].payload})]
    db = tmp_path / "e.db"
    mk = lambda: Engine(Store(db), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.q": T})
    e1 = mk(); rid = e1.start("x.q"); e1.execute(rid); e1.resume(rid, "ok", payload={"k": 1})
    assert mk().resume(rid, "ok")["status"] == "done"
    assert e1.detail(rid)["steps"][-1]["result"] == {"p": {"k": 1}}


def test_conditional_step_is_skipped(tmp_path):
    from engine.contract import Tool, Step, SignOff

    class T(Tool):
        id = "x.w"; department = "x"; signoff_by = "X"
        def steps(self):
            return [Step("calc", "Calc", "code", lambda c: {"flags": c.input.get("flags", 0)}),
                    Step("so1", "Sign-off 1", "human", lambda c: SignOff("fix?", options=["ok"]),
                         when=lambda c: c.results["calc"]["flags"] > 0),
                    Step("z", "Z", "code", lambda c: {"so1": c.results["so1"]})]
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.w": T})
    rid = e.start("x.w", {"flags": 0})
    assert e.execute(rid)["status"] == "done"  # never waited
    types = [(x["type"], x.get("node", x.get("step_id"))) for x in e.store.events(rid)]
    assert ("node.status", "step:so1") in types and ("step.started", "so1") not in types
    assert [x["status"] for x in e.store.events(rid) if x.get("node") == "step:so1"] == ["skipped"]
    assert e.detail(rid)["steps"][-1]["result"] == {"so1": None}
    rid = e.start("x.w", {"flags": 2})
    assert e.execute(rid)["status"] == "waiting"  # condition true: runs normally


def test_exception_in_human_step_on_resume_fails_the_run(tmp_path):
    from engine.contract import Tool, Step, SignOff
    from api.app import create_app
    from fastapi.testclient import TestClient

    class T(Tool):
        id = "x.boom"; department = "x"; signoff_by = "X"
        def steps(self):
            def ask(ctx):
                if ctx.answers.get("ask"):
                    raise ValueError("boom on resume")
                return SignOff("ok?")
            return [Step("ask", "Ask", "human", ask), Step("z", "Z", "code", lambda c: {})]
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools={"x.boom": T})
    rid = e.start("x.boom"); e.execute(rid)
    run = e.resume(rid, "Sign off")
    assert run["status"] == "failed"
    types = [x["type"] for x in e.store.events(rid)]
    assert types[-1] == "run.failed" and "step.failed" in types
    assert e.detail(rid)["signoffs"][0]["answer"] == "Sign off"  # closed
    c = TestClient(create_app(e, sync=True))
    r = c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"})
    assert r.status_code == 409  # clean error, not a 500


def test_provider_exception_in_live_agent_step_fails_run_and_logs(tmp_path):
    from engine.contract import Tool, Step
    import json

    def comp(model, messages, mock_response=None, **kw):
        if mock_response is not None:
            raise AssertionError("mock path must not be used")
        raise RuntimeError("provider said no")

    log = tmp_path / "var" / "cost-log.jsonl"
    llm = Llm(mode="live", cost_log=log, completion=comp, cost_fn=lambda r: 1.0)

    class T(Tool):
        id = "x.live"; department = "x"; signoff_by = "X"
        def steps(self): return [Step("d", "Draft", "agent", lambda c: c.llm("p", {"n": 1}))]
    e = Engine(Store(tmp_path / "e.db"), llm, tools={"x.live": T})
    rid = e.start("x.live")
    assert e.execute(rid)["status"] == "failed"
    assert [x["type"] for x in e.store.events(rid)][-1] == "run.failed"
    line = json.loads(log.read_text().splitlines()[-1])
    assert line["mode"] == "live" and line["usd"] == 0.0 and line["error"] == "RuntimeError"
    assert line["tool_id"] == "x.live" and "provider said no" not in log.read_text()
