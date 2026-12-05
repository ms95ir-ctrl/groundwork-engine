"""Live→mock fallback announces itself (llm.mode event + persisted step fields). No network."""
from fastapi.testclient import TestClient

from api.app import create_app
from engine.contract import Step, Tool
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm


class DraftTool(Tool):
    id = "x.draft"
    department = "demo"
    signoff_by = "X"

    def steps(self):
        return [Step("write", "Write", "agent", lambda c: c.llm("draft", {"n": 1}))]


def _live_engine(tmp_path, monkeypatch, **llm_kw):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GW_MOCK", raising=False)
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", **llm_kw)
    return Engine(Store(tmp_path / "e.db"), llm, tools={"x.draft": DraftTool})


def _run(eng):
    rid = eng.start("x.draft")
    assert eng.execute(rid)["status"] == "done"
    return rid


def _assert_fallback(eng, rid, reason):
    evs = [e for e in eng.store.events(rid) if e["type"] == "llm.mode"]
    assert evs, "expected llm.mode"
    assert all(e["mode"] == "mock" and e["reason"] == reason for e in evs)
    assert any(e["step_id"] == "write" for e in evs)
    for e in evs:
        assert e["step_id"] in ("write", None)
    agent = next(e for e in eng.store.events(rid) if e["type"] == "agent.message" and e.get("step_id") == "write")
    assert agent["llm_mode"] == "mock" and agent["llm_mode_reason"] == reason
    fin = next(e for e in eng.store.events(rid) if e["type"] == "step.finished" and e.get("step_id") == "write")
    assert fin["llm_mode"] == "mock" and fin["llm_mode_reason"] == reason
    step = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "write")
    assert step["llm_mode"] == "mock" and step["llm_mode_reason"] == reason


def test_llm_mode_event_cap_reached(tmp_path, monkeypatch):
    eng = _live_engine(tmp_path, monkeypatch, cap_usd=0)
    _assert_fallback(eng, _run(eng), "cap reached")


def test_llm_mode_event_phase_cap_reached(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_PHASE", "LLM-MODE-TEST")
    monkeypatch.setenv("GW_PHASE_CAP_USD", "0")
    eng = _live_engine(tmp_path, monkeypatch)
    _assert_fallback(eng, _run(eng), "phase cap reached")


def test_llm_mode_event_no_key(tmp_path, monkeypatch):
    eng = _live_engine(tmp_path, monkeypatch)
    _assert_fallback(eng, _run(eng), "no key")


def test_llm_mode_fields_on_get_run(tmp_path, monkeypatch):
    eng = _live_engine(tmp_path, monkeypatch)
    c = TestClient(create_app(eng, sync=True))
    rid = c.post("/api/runs", json={"tool_id": "x.draft"}).json()["run_id"]
    body = c.get(f"/api/runs/{rid}").json()
    assert body["status"] == "done"
    step = next(s for s in body["steps"] if s["step_id"] == "write")
    assert step["llm_mode"] == "mock" and step["llm_mode_reason"] == "no key"
    evs = [e for e in eng.store.events(rid) if e["type"] == "llm.mode"]
    assert evs and all(e["mode"] == "mock" and e["reason"] == "no key" for e in evs)
