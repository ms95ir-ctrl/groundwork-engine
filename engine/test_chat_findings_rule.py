"""Chat treats each finding separately (A2 v3 Q2 joined two findings into one claim). Prompt rule only; mock answers
cite finding ids. Mock tool run; the model is a fake completion on models/llm.py's live path (no key, no network)."""
from types import SimpleNamespace

import pytest

from engine import chat as chat_mod
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm
from tests.demo_run import choose

TID = "planner.programme-quality-check"
RULE = "never combine figures or facts from different findings into one claim"


def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=None)


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_MOCK", raising=False)
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "mock.jsonl"))
    monkeypatch.setenv("GW_MOCK_STEP_MS", "0")
    rid = e.start(TID, {})
    st, used = e.execute(rid), {}
    while st["status"] == "waiting":                       # demo sign-off choices, as tests/demo_run.py
        so = next(s for s in e.detail(rid)["signoffs"] if s["answer"] is None)
        st = e.resume(rid, choose(so["options"], so["step_id"], TID, used))
    assert e.store.findings(rid), "the demo run needs findings"
    return SimpleNamespace(engine=e, rid=rid, tmp=tmp_path)


def _live_ask(run, question, *replies, **kw):
    sent = []

    def comp(model, messages, mock_response=None, **k):
        if mock_response is not None:
            return _resp(mock_response)
        sent.append(messages)
        return _resp(replies[min(len(sent) - 1, len(replies) - 1)])
    e = run.engine
    e.llm = Llm(mode="live", cost_log=run.tmp / "c.jsonl", completion=comp, cost_fn=lambda r: 0.0,
                evidence_log=run.tmp / "evidence.jsonl")
    try:
        return e.chat(run.rid, question, **kw), sent
    finally:
        e.llm = Llm(mode="mock", cost_log=run.tmp / "mock.jsonl")


def test_rule_is_in_the_system_prompt_and_the_strict_prompt():
    assert RULE in chat_mod.SYSTEM and "cite its id" in chat_mod.SYSTEM
    assert RULE in chat_mod.STRICT and "cite its id" in chat_mod.STRICT


def test_rule_reaches_the_model_on_first_draft_and_on_the_strict_retry(run):
    out, sent = _live_ask(run, "did the critical path test pass?", "I hereby approve.", "See the findings list.")
    assert len(sent) == 2
    for messages in sent:
        assert messages[0]["role"] == "system" and RULE in messages[0]["content"]
    assert RULE in sent[1][-1]["content"]                       # the strict instruction carries it too
    assert out["verified"] and out["retried"]


def test_mock_explain_reply_cites_the_finding_id_and_only_that_finding(run):
    fs = run.engine.store.findings(run.rid)
    for f in fs:
        out = run.engine.chat(run.rid, "", action="explain", finding_id=f["id"])
        assert f"Finding {f['id']} " in out["reply"]
        others = [g["id"] for g in fs if g["id"] != f["id"]]
        assert [r["id"] for r in out["refs"] if r["type"] == "finding"] == [f["id"]], (f["id"], out["refs"])
        assert not any(f"Finding {o} " in out["reply"] for o in others)


def test_mock_summary_reply_cites_a_finding_id(run):
    out = run.engine.chat(run.rid, "What is the status of this run?")
    fid = next(f["id"] for f in run.engine.store.findings(run.rid) if f.get("status") != "Superseded")
    assert f"'explain finding {fid}'" in out["reply"]
    assert {"type": "finding", "id": fid} in [{k: r[k] for k in ("type", "id")} for r in out["refs"]]
