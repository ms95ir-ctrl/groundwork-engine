"""C2: the engine's figure rule on a REAL tool (planner.monthly-update-review, its `study` agent step), mock mode only.

The model is the mock layer with an injected completion function (no network, no key, usd 0): it answers the `study`
prompt with an invented figure, and answers the retry (recognised by the stricter instruction in the data) as we choose.
Checked over the API and the event stream: High finding (code figure_check, step_id study), verified/unsupported_figures
on agent.message and step.finished, the step record, and exactly one retry.
"""
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from api.app import create_app
from engine.figure_guard import CODE, STRICT_INSTRUCTION
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

TOOL = "planner.monthly-update-review"
CLEAN = {"changes": {"only_in_one_file": [], "likely_key_date_milestones": ["MS12"], "out_of_sequence_progress": []}, "requests": []}
INVENTED = {**CLEAN, "note": "The finish slips by 913 calendar days."}


def fake_model(first, retry, calls):
    """completion(model, messages, mock_response): `study` answers `first`, then `retry` once the instruction is present."""
    def completion(model, messages, mock_response=None, **kw):
        user = messages[-1]["content"]
        text = mock_response
        if "Task: study." in user:
            strict = STRICT_INSTRUCTION in user
            calls.append("retry" if strict else "first")
            text = json.dumps(retry if strict else first)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=None)
    return completion


def mk(tmp_path, first, retry, name="e"):
    calls = []
    # prompt_loader returning None keeps the generic "Task: <step>." user prompt, which fake_model keys on; since B1 the
    # Llm otherwise sends the running tool's prompts.md text instead (same data, same strict instruction on retry)
    llm = Llm(mode="mock", cost_log=tmp_path / f"{name}.jsonl", completion=fake_model(first, retry, calls),
              prompt_loader=lambda name: None)
    eng = Engine(Store(tmp_path / f"{name}.db"), llm)
    return TestClient(create_app(eng, sync=True)), eng, calls


def events(c, rid):
    return [json.loads(l[6:]) for l in c.get(f"/api/runs/{rid}/events", params={"timeout": 0.2, "poll": 0.02}).text.splitlines()
            if l.startswith("data: ")]


def run_to_gate(c):
    rid = c.post("/api/runs", json={"tool_id": TOOL, "input": {}}).json()["run_id"]
    d = c.get(f"/api/runs/{rid}").json()
    assert d["status"] == "waiting", d["status"]
    return rid, d


def for_step(evs, type_, step):
    return [e for e in evs if e["type"] == type_ and e.get("step_id") == step]


def test_invented_number_retry_still_wrong_stays_unverified(tmp_path):
    c, eng, calls = mk(tmp_path, INVENTED, INVENTED)
    rid, d = run_to_gate(c)
    assert calls == ["first", "retry"]  # exactly one automatic retry, never a second
    evs = events(c, rid)
    # events: verified + unsupported_figures on BOTH agent.message and step.finished
    for t in ("agent.message", "step.finished"):
        (e,) = for_step(evs, t, "study")
        assert e["verified"] is False and e["unsupported_figures"] == ["913"] and e["retried"] is True, (t, e)
    # High finding: finding.created carries step_id and code
    high = [e for e in for_step(evs, "finding.created", "study") if e["finding"].get("code") == CODE]
    assert [h["finding"]["severity"] for h in high] == ["high", "high"]  # first draft, then "remains after retry"
    assert all(h["finding"]["step_id"] == "study" and h["step_id"] == "study" for h in high)
    # stored finding / API
    fs = [f for f in d["findings"] if f.get("code") == CODE]
    assert fs and all(f["step_id"] == "study" and f["severity"] in ("high", "info") for f in fs)
    assert sum(f["severity"] == "high" for f in fs) == 2
    # step record over the API
    step = next(s for s in d["steps"] if s["step_id"] == "study")
    assert step["verified"] is False and step["unsupported_figures"] == ["913"] and step["retried"] is True
    # other agent step is untouched
    other = next(s for s in d["steps"] if s["step_id"] == "get_data")
    assert other["verified"] is True and other["unsupported_figures"] == [] and other["retried"] is False
    # code steps carry no verdict
    assert "verified" not in next(s for s in d["steps"] if s["step_id"] == "normalise")
    # the draft keeps its type (dict), later steps read it
    assert isinstance(step["result"], dict)
    assert eng.llm.total_cost() == 0.0


def test_retry_that_passes_is_verified_and_noted(tmp_path):
    c, eng, calls = mk(tmp_path, INVENTED, CLEAN)
    rid, d = run_to_gate(c)
    assert calls == ["first", "retry"]
    evs = events(c, rid)
    for t in ("agent.message", "step.finished"):
        (e,) = for_step(evs, t, "study")
        assert e["verified"] is True and e["unsupported_figures"] == [] and e["retried"] is True
    fs = [f for f in d["findings"] if f.get("code") == CODE]
    assert sorted(f["severity"] for f in fs) == ["high", "info"]  # the High for the first draft, an Info noting the retry
    step = next(s for s in d["steps"] if s["step_id"] == "study")
    assert step["verified"] is True and step["retried"] is True and "913" not in json.dumps(step["result"])


def test_verdict_survives_resume_and_unverified_draft_is_no_source(tmp_path):
    c, eng, calls = mk(tmp_path, INVENTED, INVENTED)
    rid, d = run_to_gate(c)
    so = d["signoffs"][0]
    c.post(f"/api/runs/{rid}/signoff", json={"choice": so["options"][0]})
    d2 = c.get(f"/api/runs/{rid}").json()
    step = next(s for s in d2["steps"] if s["step_id"] == "study")
    assert step["verified"] is False  # rebuilt from the store after resume
    assert calls == ["first", "retry"]  # resume did not re-run or re-retry the study step
    # the later narrative step ran its own (mock) draft; it is clean and verified
    assert next(s for s in d2["steps"] if s["step_id"] == "narrative")["verified"] is True


def test_clean_mock_run_is_verified_and_deterministic(tmp_path):
    def one(name):
        c, eng, calls = mk(tmp_path, CLEAN, CLEAN, name)
        rid, d = run_to_gate(c)
        evs = events(c, rid)
        shape = [{k: v for k, v in e.items() if k not in ("ts", "run_id")} for e in evs]
        return d, shape, calls
    d1, ev1, calls1 = one("a")
    d2, ev2, calls2 = one("b")
    agent = [s for s in d1["steps"] if s["kind"] == "agent"]
    assert agent and all(s["verified"] is True and s["unsupported_figures"] == [] and s["retried"] is False for s in agent)
    assert calls1 == calls2 == ["first"]  # no retry on a clean run
    assert not [f for f in d1["findings"] if f.get("code") == CODE]
    assert ev1 == ev2  # same events, same order, same fields
    assert [(s["step_id"], s["status"], s.get("verified"), s["result"]) for s in d1["steps"]] == \
           [(s["step_id"], s["status"], s.get("verified"), s["result"]) for s in d2["steps"]]
    for t in ("agent.message", "step.finished"):
        assert all(e["verified"] is True for e in ev1 if e["type"] == t and e.get("step_id") == "study")
