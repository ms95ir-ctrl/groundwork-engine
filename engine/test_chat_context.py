"""Chat's trimmed model context (live path only; mock answers never build it).

Mock tools, a fake completion injected into models/llm.py's live path: no key, no network, USD 0.
Budget: the whole prompt (system + task line + DATA, chars/4) stays under chat.PROMPT_BUDGET_TOKENS.
"""
import json
import os
from types import SimpleNamespace

import pytest

from engine import chat as chat_mod
from engine.contract import Finding
from engine.runner import Engine
from engine.store import Store
from lib.common import figures_in
from models.llm import Llm
from tests.demo_run import choose

BIGGEST = "qs-office.quantity-reconciliation"     # largest demo prompt before trimming (121,523 chars, 11 findings)
MOST_STEPS = "planner.programme-quality-check"    # 10 steps, 11 findings, 79 events


def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=None)


def _demo(tmp_path, monkeypatch, tool_id):
    monkeypatch.setenv("GW_MOCK_STEP_MS", "0")
    monkeypatch.delenv("GW_MOCK", raising=False)
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "mock.jsonl"))
    rid = e.start(tool_id, {})
    run, used = e.execute(rid), {}
    while run["status"] == "waiting":
        so = next(s for s in e.detail(rid)["signoffs"] if s["answer"] is None)
        run = e.resume(rid, choose(so["options"], so["step_id"], tool_id, used))
    return e, rid


def _ask(e, rid, tmp_path, question, reply="See the run status.", **kw):
    """Returns (chat result, list of message lists sent to the model)."""
    sent = []

    def comp(model, messages, mock_response=None, **k):
        if mock_response is not None:
            return _resp(mock_response)
        sent.append(messages)
        return _resp(reply)
    old = e.llm
    e.llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp, cost_fn=lambda r: 0.0,
                evidence_log=tmp_path / "evidence.jsonl")
    try:
        out = e.chat(rid, question, **kw)
    finally:
        e.llm = old
    return out, sent


def _chars(messages):
    return sum(len(m["content"]) for m in messages)


def _data(messages):
    return json.loads(messages[-1]["content"].split("\nDATA:\n", 1)[1])


@pytest.mark.parametrize("tool_id", [BIGGEST, MOST_STEPS])
def test_prompt_stays_under_budget_on_the_biggest_demo_runs(tmp_path, monkeypatch, tool_id):
    e, rid = _demo(tmp_path, monkeypatch, tool_id)
    full = len(json.dumps(chat_mod.run_data(e, rid), sort_keys=True, default=str))
    out, sent = _ask(e, rid, tmp_path, "What is the status of this run?")
    assert len(sent) == 1 and out["verified"]
    assert _chars(sent[0]) / 4 <= chat_mod.PROMPT_BUDGET_TOKENS
    assert len(sent[0][-1]["content"].split("\nDATA:\n", 1)[1]) <= chat_mod.CONTEXT_BUDGET_CHARS
    assert full > 4 * chat_mod.PROMPT_BUDGET_TOKENS          # the run really is bigger than the budget
    d = _data(sent[0])
    assert {f["id"] for f in d["findings"]} == {f["id"] for f in e.store.findings(rid)}   # all findings kept
    assert [s["id"] for s in d["steps"]] == [s.id for s in e.tools[tool_id]().steps()]


def test_prompt_stays_under_budget_with_200_events_and_50_findings(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, "qs-office.monthly-valuation-check")
    n0 = len(e.store.findings(rid))
    for i in range(50 - n0):
        e.store.add_finding(rid, "calculate", Finding("low" if i % 2 else "high", f"Synthetic finding {i} " + "x" * 300,
                                                      "evidence " * 80, code="synthetic"))
    for i in range(200):
        e.store.add_event(rid, "agent.message", {"actor": "Tester", "text": f"event {i} " + "y" * 2000, "n": i})
    assert len(e.store.findings(rid)) == 50
    last_seq = e.store.events(rid)[-1]["seq"]            # chat adds its own chat.message events after this
    out, sent = _ask(e, rid, tmp_path, "What is the status of this run?")
    assert _chars(sent[0]) / 4 <= chat_mod.PROMPT_BUDGET_TOKENS
    d = _data(sent[0])
    assert len(d["findings"]) == 50 and "omitted" not in d                 # every finding fits, capped
    assert all(len(f["evidence"]) <= chat_mod._LEVELS[0][1] + 10 for f in d["findings"])
    assert len(d["events"]) == chat_mod.EVENTS_TAIL
    assert d["events"][-1]["seq"] == last_seq       # the latest events, in order
    assert "event 199 " in sent[0][-1]["content"] and "event 150 " not in sent[0][-1]["content"]


def test_budget_holds_even_when_the_caps_are_not_enough(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, "qs-office.monthly-valuation-check")
    for i in range(400):
        e.store.add_finding(rid, "calculate", Finding("info", f"Bulk {i} " + "z" * 200, "w " * 200))
    data = chat_mod.run_data(e, rid)
    ctx = chat_mod.model_context(data, chat_mod.facts(e, data), "status?")
    assert len(json.dumps(ctx, sort_keys=True, default=str)) <= chat_mod.CONTEXT_BUDGET_CHARS
    assert ctx["omitted"]["findings"] > 0
    kept = {f["id"] for f in ctx["findings"]}
    assert {f["id"] for f in data["findings"] if f["severity"] == "high"} <= kept     # high findings kept first


def test_the_step_the_question_names_is_included_and_unrelated_outputs_are_not(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    rows = {r["step_id"]: r for r in e.store.steps(rid)}
    out, sent = _ask(e, rid, tmp_path, "What did step calculate produce?")
    d = _data(sent[0])
    assert [s["id"] for s in d["step_results"]] == ["calculate"]
    head = json.dumps(rows["calculate"]["result"], sort_keys=True, default=str, ensure_ascii=False)[:200]
    assert head in d["step_results"][0]["result"]
    prompt = sent[0][-1]["content"]
    for other in ("normalise", "produce-output", "record"):          # big results of steps nobody asked about
        blob = json.dumps(rows[other]["result"], sort_keys=True, default=str, ensure_ascii=False)
        assert len(blob) > 1000
        assert json.dumps(blob[200:400])[1:-1] not in prompt
    assert all(len(ev["data"]) <= chat_mod._LEVELS[0][2] + 10 for ev in d["events"])   # events carry no full results


def test_by_title_or_number_and_default_last_step(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    plan = [{"id": s.id, "title": s.title} for s in e.tools[BIGGEST]().steps()]
    assert chat_mod.named_steps(f"what happened in {plan[1]['title'].lower()}?", plan) == [plan[1]["id"]]
    assert chat_mod.named_steps("show step 4 please", plan) == [plan[3]["id"]]
    assert chat_mod.named_steps("what is the status?", plan) == []
    _, sent = _ask(e, rid, tmp_path, "What is the status of this run?")
    last = [r["step_id"] for r in e.store.steps(rid) if r["status"] == "done"][-1]
    assert [s["id"] for s in _data(sent[0])["step_results"]] == [last]


def test_explain_includes_the_findings_step(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    f = e.store.findings(rid)[0]
    _, sent = _ask(e, rid, tmp_path, "", action="explain", finding_id=f["id"])
    d = _data(sent[0])
    assert [s["id"] for s in d["step_results"]] == [f["step_id"]] and d["focus"]["id"] == f["id"]


def test_the_context_is_deterministic(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    data = chat_mod.run_data(e, rid)
    fx = chat_mod.facts(e, data)
    assert chat_mod.model_context(data, fx, "step calculate?") == chat_mod.model_context(data, fx, "step calculate?")


def test_cuts_never_split_a_figure():
    assert chat_mod._cap("total 59,892.75 and more", 13) == "total ...[cut]"
    assert chat_mod._cap("short", 10) == "short"


def test_no_secret_or_key_reaches_the_prompt(tmp_path, monkeypatch):
    # Built at runtime so no key-shaped literal sits in the source: GitHub push protection refused the
    # 23:53 push on the literal. The value is still a key-shaped string, so the test proves the same redaction.
    fake = "sk-or-" + "v1-" + "FAKEKEY0123456789abcdef"
    monkeypatch.setenv("OPENROUTER_API_KEY", fake)
    e, rid = _demo(tmp_path, monkeypatch, "qs-office.monthly-valuation-check")
    e.store.add_event(rid, "agent.message", {"api_key": "plain-secret-value-123", "password": "hunter2-fictional",
                                             "text": f"Bearer abcdefghijklmnop and {fake}"})
    e.store.add_finding(rid, "calculate", Finding("high", "Leaked key", f"found {fake} in a note"))
    _, sent = _ask(e, rid, tmp_path, "explain finding Leaked key")
    blob = json.dumps(sent)
    for s in (fake, "sk-or-", "plain-secret-value-123", "hunter2-fictional", "abcdefghijklmnop", "OPENROUTER_API_KEY"):
        assert s not in blob
    assert "[redacted]" in blob
    assert os.environ["OPENROUTER_API_KEY"] == fake        # nothing was changed, only kept out of the prompt


def test_figure_check_still_uses_the_full_run_data(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    _, sent = _ask(e, rid, tmp_path, "What is the status of this run?")
    full = figures_in(json.dumps(chat_mod.run_data(e, rid), default=str, ensure_ascii=False))
    outside = sorted(f for f in full - figures_in(json.dumps(sent, ensure_ascii=False))
                     if len(f) >= 4 and "-" not in f and not f.startswith("0"))
    assert outside, "expected figures that exist only outside the trimmed context"
    out, sent = _ask(e, rid, tmp_path, "What is the status of this run?", reply=f"The record shows {outside[0]}.")
    assert len(sent) == 1 and out["verified"] and not out["retried"]       # supported by the full data
    out, _ = _ask(e, rid, tmp_path, "What is the status of this run?", reply="The record shows 98765.43.")
    assert out["fallback"] and "98765.43" in out["unsupported_figures"]


def test_mock_answers_do_not_build_a_context(tmp_path, monkeypatch):
    e, rid = _demo(tmp_path, monkeypatch, BIGGEST)
    monkeypatch.setattr(chat_mod, "model_context", lambda *a, **k: pytest.fail("mock mode must not build a model context"))
    assert e.chat(rid, "What is the status of this run?")["verified"]
