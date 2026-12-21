"""A2: chat answers from the run's own data. Mock mode and monkeypatched model replies only; no network."""
from types import SimpleNamespace

import pytest

from engine import chat as chat_mod
from engine.contract import Finding, SignOff, Step, Tool
from engine.runner import Engine, RunError
from engine.store import Store
from models.llm import Llm


def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=None)


def _types(e, rid, after=0):
    return [ev["type"] for ev in e.store.events(rid, after)]


def _counting_tool(counts):
    """a -> b -> ask (sign-off) -> z. Each code step counts its calls; b raises a finding."""
    class T(Tool):
        id = "x.chat"; department = "x"; signoff_by = "Reviewer"

        def steps(self):
            def a(ctx):
                counts["a"] += 1
                return {"base": 1200}

            def b(ctx):
                counts["b"] += 1
                ctx.finding(Finding("medium", "Base over limit", "base 1200 is above limit 1000"))
                return {"total_cost": ctx.results["a"]["base"] + 300}

            def ask(ctx):
                if ctx.answers.get("ask"):
                    return {"answer": ctx.answers["ask"].choice}
                return SignOff("Accept?", options=["accept"], shows={"total_cost": ctx.results["b"]["total_cost"]})

            def z(ctx):
                counts["z"] += 1
                return {"published": ctx.results["b"]["total_cost"]}
            return [Step("a", "Load base", "code", a), Step("b", "Add margin", "code", b),
                    Step("ask", "Reviewer signs", "human", ask), Step("z", "Publish", "code", z)]
    return T


@pytest.fixture
def mock_eng(tmp_path):
    counts = {"a": 0, "b": 0, "z": 0}
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"),
               tools={"x.chat": _counting_tool(counts)})
    return e, counts


def _live_eng(tmp_path, monkeypatch, replies, cap_usd=None):
    """Live path of models/llm.py with an injected completion: no key, no network, USD 0 logged.
    The tracked evidence file is swapped for an empty temp path so repo spend never changes the outcome."""
    monkeypatch.delenv("GW_MOCK", raising=False)
    calls = []

    def comp(model, messages, mock_response=None, **kw):
        if mock_response is not None:                      # mock fallback path inside Llm, not used here
            return _resp(mock_response)
        content = messages[-1]["content"]
        if content.split("\n", 1)[0].endswith(".handover."):   # A3 run-start handovers (two per run): not chat calls
            return _resp("Handing over.")
        calls.append(content)
        return _resp(replies[min(len(calls) - 1, len(replies) - 1)])
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp, cost_fn=lambda r: 0.0,
              evidence_log=tmp_path / "evidence.jsonl", cap_usd=cap_usd)
    e = Engine(Store(tmp_path / "e.db"), llm, tools={"x.chat": _counting_tool({"a": 0, "b": 0, "z": 0})})
    return e, calls


# ---- explain finding -------------------------------------------------------------------------

def test_explain_finding_uses_its_own_evidence(mock_eng):
    e, _ = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "explain finding f1")
    assert out["intent"] == "explain_finding" and out["verified"] and not out["retried"]
    assert out["finding"]["id"] == "f1"
    for bit in ("f1", "medium", "Base over limit", "base 1200 is above limit 1000", "step b", "Add margin"):
        assert bit in out["reply"]
    assert e.chat(rid, "please explain the finding base over limit")["finding"]["id"] == "f1"   # by title words
    last = e.store.events(rid)[-1]
    assert last["type"] == "chat.message" and last["actor"] == "Coordinator" and last["intent"] == "explain_finding"


def test_unknown_finding_errors_and_logs_nothing(mock_eng):
    e, _ = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    before = len(e.store.events(rid))
    with pytest.raises(RunError, match="unknown finding 'f9'"):
        e.chat(rid, "explain finding f9")
    assert len(e.store.events(rid)) == before
    with pytest.raises(RunError, match="unknown run"):
        e.chat("nope", "explain finding f1")


# ---- re-run from a step --------------------------------------------------------------------

def test_rerun_from_keeps_earlier_steps_recomputes_later_and_pauses_at_signoff(mock_eng):
    e, counts = mock_eng
    rid = e.start("x.chat"); e.execute(rid); e.resume(rid, "accept")
    assert e.store.get_run(rid)["status"] == "done" and counts == {"a": 1, "b": 1, "z": 1}
    mark = e.store.events(rid)[-1]["seq"]
    out = e.chat(rid, "re-run from step b")
    assert out["intent"] == "rerun_from" and out["run"]["status"] == "waiting"      # sign-off pause respected
    assert counts == {"a": 1, "b": 2, "z": 1}                                       # a kept, b recomputed, z not yet
    assert out["rerun"]["kept"] == ["a"] and out["rerun"]["recomputed"] == ["b", "ask", "z"]
    assert out["rerun"]["superseded_findings"] == ["f1"]
    steps = {s["step_id"]: s for s in e.store.steps(rid)}
    assert steps["a"]["status"] == "done" and steps["b"]["status"] == "done" and steps["ask"]["status"] == "waiting"
    assert "z" not in steps
    so = e.store.signoffs(rid)
    assert len(so) == 1 and so[0]["answer"] is None                                  # sign-off reopened
    t = _types(e, rid, mark)
    assert t[0] == "chat.message" and t[-1] == "chat.message"
    i = t.index("run.rerun")
    assert t.index("finding.updated") < i < t.index("step.started") < t.index("signoff.requested") < t.index("run.waiting")
    assert "run.started" not in t                                                   # same run, not a new start
    started = [ev["step_id"] for ev in e.store.events(rid, mark) if ev["type"] == "step.started"]
    assert started == ["b", "ask"]
    seqs = [ev["seq"] for ev in e.store.events(rid)]
    assert seqs == list(range(1, len(seqs) + 1))
    fs = {f["id"]: f["status"] for f in e.store.findings(rid)}
    assert fs == {"f1": "Superseded", "f2": "Open"}
    e.resume(rid, "accept")
    assert e.store.get_run(rid)["status"] == "done" and counts["z"] == 2


def test_rerun_from_errors(mock_eng):
    e, counts = mock_eng
    rid = e.start("x.chat"); e.execute(rid)                                         # waiting at ask
    with pytest.raises(RunError, match="unknown step 'nope'"):
        e.rerun_from(rid, "nope")
    with pytest.raises(RunError, match="has not run yet"):
        e.rerun_from(rid, "z")
    with pytest.raises(RunError, match="unknown run"):
        e.rerun_from("nope", "a")
    e.store.set_run(rid, status="running")
    with pytest.raises(RunError, match="run is running"):
        e.chat(rid, "re-run from step a")
    assert counts == {"a": 1, "b": 1, "z": 0}


def test_rerun_resolves_step_by_title_and_number(mock_eng):
    e, counts = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    assert e.chat(rid, "rerun from Add margin")["step_id"] == "b"
    assert e.chat(rid, "re-run from step 1")["step_id"] == "a"
    assert counts["a"] == 2 and counts["b"] == 3


# ---- figure check: retry once, then fallback ----------------------------------------------

def test_invented_figure_in_model_reply_retries_once_then_falls_back(tmp_path, monkeypatch):
    e, calls = _live_eng(tmp_path, monkeypatch, ["The total cost is 9999.", "Still 9999 by my count."])
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "what does the total come to?")
    assert len(calls) == 2                                          # first draft + exactly one retry
    assert "Task: run_chat." in calls[0] and "Task: run_chat_strict." in calls[1]
    assert out["fallback"] and out["retried"] and not out["verified"]
    assert out["reply"] == chat_mod.FALLBACK and out["unsupported_figures"] == ["9999"]
    ev = e.store.events(rid)[-1]
    assert ev["text"] == chat_mod.FALLBACK and ev["fallback"] is True and "9999" not in ev["text"]


def test_invented_figure_then_clean_retry_passes(tmp_path, monkeypatch):
    e, calls = _live_eng(tmp_path, monkeypatch, ["It is 9999.", "Total cost is 1500, from step b."])
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "total?")
    assert len(calls) == 2 and out["verified"] and out["retried"] and not out["fallback"]
    assert out["reply"] == "Total cost is 1500, from step b."


def test_clean_model_reply_passes_first_time(tmp_path, monkeypatch):
    e, calls = _live_eng(tmp_path, monkeypatch, ["Total cost is 1500; finding f1 says base 1200 is above limit 1000."])
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "what is the total cost?")
    assert len(calls) == 1 and out["verified"] and not out["retried"] and not out["fallback"]
    assert out["unsupported_figures"] == []


def test_figure_typed_by_the_user_is_not_a_source(tmp_path, monkeypatch):
    e, calls = _live_eng(tmp_path, monkeypatch, ["Yes, 7777.", "Yes, 7777."])
    rid = e.start("x.chat"); e.execute(rid)
    e.chat(rid, "is the total 7777?")
    out = e.chat(rid, "and is it 7777?")                             # an earlier chat line does not launder it
    assert out["fallback"] and out["unsupported_figures"] == ["7777"]


def test_mock_reply_with_an_invented_figure_also_retries_once(mock_eng, monkeypatch):
    e, _ = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    seen = []
    monkeypatch.setattr(chat_mod, "lookup_text", lambda q, fx, data: seen.append(q) or "about 4242")
    out = e.chat(rid, "anything")
    assert len(seen) == 2 and out["fallback"] and out["unsupported_figures"] == ["4242"]


def test_live_chat_uses_the_cost_log(tmp_path, monkeypatch):
    import json
    e, _ = _live_eng(tmp_path, monkeypatch, ["Total cost is 1500."])
    rid = e.start("x.chat"); e.execute(rid)
    e.chat(rid, "total?")
    lines = [json.loads(l) for l in (tmp_path / "c.jsonl").read_text().splitlines()]
    chat_lines = [l for l in lines if l.get("prompt") == "run_chat"]
    assert len(chat_lines) == 1 and chat_lines[0]["mode"] == "live" and chat_lines[0]["usd"] == 0.0


# ---- generic questions in mock mode --------------------------------------------------------

def test_generic_question_is_deterministic_in_mock_mode(mock_eng):
    e, _ = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    a, b = e.chat(rid, "what is the status?"), e.chat(rid, "what is the status?")
    assert a["reply"] == b["reply"] and a["intent"] == "question" and a["verified"]
    assert "waiting" in a["reply"] and "Steps done: 2 of 4" in a["reply"] and "Findings: 1" in a["reply"]
    x, y = e.chat(rid, "what is the total cost?"), e.chat(rid, "what is the total cost?")
    assert x["reply"] == y["reply"] == "From this run's data: b.total_cost = 1500."
    assert e.chat(rid, "show step a")["reply"].startswith("Step a (Load base) is done. Output:")
    assert e.chat(rid, "show step z")["reply"] == "Step z (Publish) has not run yet in this run."


# ---- structured action (Studio) and refs ---------------------------------------------------

def test_structured_action_wins_over_the_text(mock_eng):
    e, counts = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "explain finding f1", action="rerun", step_id="b")         # action decides, not the text
    assert out["intent"] == "rerun_from" and out["step_id"] == "b" and counts["b"] == 2
    out = e.chat(rid, "re-run from step a", action="explain", finding_id="f2")
    assert out["intent"] == "explain_finding" and out["finding"]["id"] == "f2" and counts["a"] == 1
    assert e.chat(rid, "Re-run from step b", action="rerun")["step_id"] == "b"      # text is the fallback for the id
    with pytest.raises(RunError, match="bad request: action 'explain' needs finding_id"):
        e.chat(rid, "why", action="explain")
    with pytest.raises(RunError, match="bad action"):
        e.chat(rid, "x", action="delete")
    with pytest.raises(RunError, match="unknown finding"):
        e.chat(rid, "", action="explain", finding_id="f99")


def test_refs_name_the_steps_and_findings_an_answer_cites(mock_eng):
    e, _ = mock_eng
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "", action="explain", finding_id="f1")
    assert out["refs"] == [{"type": "finding", "id": "f1", "label": "Base over limit"},
                           {"type": "step", "id": "b", "label": "Add margin"}]
    assert e.store.events(rid)[-1]["refs"] == out["refs"]
    assert e.chat(rid, "what is the total cost?")["refs"] == [{"type": "step", "id": "b", "label": "Add margin"}]
    summary = e.chat(rid, "status")["refs"]
    assert {"type": "step", "id": "ask", "label": "Reviewer signs"} in summary
    assert {"type": "finding", "id": "f1", "label": "Base over limit"} in summary


def test_fallback_reply_has_no_refs(tmp_path, monkeypatch):
    e, _ = _live_eng(tmp_path, monkeypatch, ["step b says 9999", "f1 says 9999"])
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "total?")
    assert out["fallback"] and out["refs"] == [] and e.store.events(rid)[-1]["refs"] == []


def test_rerun_from_a_finished_run_emits_step_events_and_run_finished_like_execute(mock_eng):
    e, counts = mock_eng
    rid = e.start("x.chat"); e.execute(rid); e.resume(rid, "accept")
    mark = e.store.events(rid)[-1]["seq"]
    run = e.rerun_from(rid, "z")                                                     # after the sign-off: no pause
    assert run["status"] == "done" and counts["z"] == 2 and run["rerun"]["kept"] == ["a", "b", "ask"]
    t = _types(e, rid, mark)
    assert "run.started" not in t and t[0] == "run.rerun" and t[-1] == "run.finished"
    assert [ev["step_id"] for ev in e.store.events(rid, mark) if ev["type"] == "step.started"] == ["z"]


# Was a strict xfail (store sorted fid text: f1, f10, f2); fixed in engine/store.py findings().
def test_findings_come_back_in_creation_order_past_ten(tmp_path):
    s = Store(tmp_path / "e.db")
    for n in range(11):
        s.add_finding("r", "x", Finding("info", f"t{n + 1}"))
    assert [f["id"] for f in s.findings("r")] == [f"f{n}" for n in range(1, 12)]


def test_live_chat_respects_the_total_cap(tmp_path, monkeypatch):
    """At the cap, Llm falls back to its mock draft: no live call is made, and the reply is still checked."""
    e, calls = _live_eng(tmp_path, monkeypatch, ["Total cost is 9999."], cap_usd=0.0)
    rid = e.start("x.chat"); e.execute(rid)
    out = e.chat(rid, "total?")
    assert calls == [] and e.llm.fell_back
    assert out["verified"] and not out["fallback"] and "9999" not in out["reply"]


def test_findings_order_on_a_migrated_old_file(tmp_path):
    """Old files (no fid column) are migrated with fid = 'f' || id; order is still creation order."""
    import sqlite3
    p = tmp_path / "old.db"
    db = sqlite3.connect(p)
    db.execute("CREATE TABLE findings(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, step_id TEXT, "
               "severity TEXT, title TEXT, detail TEXT)")
    for n in range(12):
        db.execute("INSERT INTO findings(run_id,step_id,severity,title,detail) VALUES('r','x','info',?,'')", (f"t{n + 1}",))
    db.commit(); db.close()
    s = Store(p)
    assert [f["id"] for f in s.findings("r")] == [f"f{n}" for n in range(1, 13)]
    assert [f["title"] for f in s.findings("r")][9:] == ["t10", "t11", "t12"]
