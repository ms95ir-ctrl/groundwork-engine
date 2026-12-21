import datetime as dt
import json
from types import SimpleNamespace
from models.llm import Llm, night_id, mock_text


def fake_resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def test_mock_is_deterministic_costs_zero_and_uses_litellm(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl")
    a = llm.complete("draft", {"x": 1, "a": 2}, "planner")
    b = llm.complete("draft", {"a": 2, "x": 1}, "planner")
    assert a == b == mock_text("draft", {"a": 2, "x": 1})
    assert llm.total_cost() == 0.0
    assert len(llm._entries()) == 2


def test_default_mode_is_mock(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_LIVE", raising=False)
    assert Llm(cost_log=tmp_path / "c.jsonl").mode == "mock"


def test_cap_enforced_and_falls_back_to_mock(tmp_path):
    calls = []

    def comp(model, messages, mock_response=None, **kw):
        if mock_response is None:
            calls.append(model)
        return fake_resp(mock_response or "LIVE")

    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp,
              cost_fn=lambda r: 2.0, cap_usd=5.0)
    outs = [llm.complete("p", {"n": i}, "buyer") for i in range(5)]
    # 2+2+2 = 6 >= 5 after the third live call; calls 4 and 5 must not reach the provider
    assert outs[:3] == ["LIVE"] * 3
    assert all(o.startswith("[mock draft") for o in outs[3:])
    assert len(calls) == 3  # live calls only
    assert llm.fell_back
    assert llm.spent_tonight() == 6.0  # overshoot limited to the one call that crossed it
    assert sum(e["usd"] for e in llm._entries() if e["mode"] == "live") == 6.0


def test_cap_blocks_when_already_at_cap(tmp_path):
    log = tmp_path / "c.jsonl"
    llm0 = Llm(mode="live", cost_log=log, completion=lambda **k: fake_resp("LIVE"), cost_fn=lambda r: 5.0)
    llm0.complete("p", {}, "demo")
    live_calls = []
    llm = Llm(mode="live", cost_log=log, completion=lambda **k: (live_calls.append(1), fake_resp(k.get("mock_response", "LIVE")))[1],
              cost_fn=lambda r: 1.0, cap_usd=5.0)  # cap pinned: the default became USD 10 total (brief 4 Dec)
    assert llm.complete("p", {}, "demo").startswith("[mock draft")
    assert live_calls == [1]  # only the mock path went through litellm.completion, with a mock_response


def test_night_rolls_at_noon():
    assert night_id(dt.datetime(2026, 12, 3, 2, 0)) == "2026-12-02"
    assert night_id(dt.datetime(2026, 12, 3, 13, 0)) == "2026-12-03"


def test_gw_live_required_even_with_key(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-FAKEKEY123")
    monkeypatch.delenv("GW_LIVE", raising=False)
    assert Llm(cost_log=tmp_path / "c.jsonl").mode == "mock"
    monkeypatch.setenv("GW_LIVE", "1")
    assert Llm(cost_log=tmp_path / "c.jsonl").mode == "live"


def test_cap_with_fake_cost_entry_refuses_live(tmp_path):
    log = tmp_path / "var" / "cost-log.jsonl"
    llm = Llm(mode="live", cost_log=log, cap_usd=5.0,  # cap pinned: the default became USD 10 total (brief 4 Dec)
              completion=lambda **k: (_ for _ in ()).throw(AssertionError("network!")) if "mock_response" not in k else fake_resp(k["mock_response"]))
    llm._log(prompt="fake", department="demo", model="x", mode="live", usd=5.0)  # fake entry, no network
    out = llm.complete("p", {"n": 1}, "demo")
    assert out.startswith("[mock draft") and llm.fell_back
    assert llm.spent_tonight() == 5.0


def test_live_without_key_falls_back_to_mock(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl")  # real litellm, but must not reach the network
    assert llm.complete("p", {"a": 1}, "demo").startswith("[mock draft") and llm.fell_back


def test_key_value_never_in_logs_output_or_cost_log(tmp_path, monkeypatch, capsys, caplog):
    import logging
    secret = "sk-or-FAKEKEY-do-not-leak-999"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret)
    seen = {}

    def comp(model, messages, api_key=None, **k):
        seen["key"] = api_key
        return fake_resp("LIVE")

    log = tmp_path / "c.jsonl"
    llm = Llm(mode="live", cost_log=log, completion=comp, cost_fn=lambda r: 0.01)
    with caplog.at_level(logging.DEBUG):
        llm.complete("p", {"x": 1}, "demo")
    out = capsys.readouterr()
    assert seen["key"] == secret  # read at call time and handed to LiteLLM
    assert secret not in out.out + out.err + caplog.text + log.read_text()
    assert "running total tonight USD 0.0100" in out.err


def test_every_cost_line_has_tool_id_mode_tokens_usd_and_no_key(tmp_path, monkeypatch):
    from engine.runner import Engine
    from engine.store import Store
    secret = "sk-or-FAKEKEY-xyz-123456"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret)
    log = tmp_path / "var" / "cost-log.jsonl"
    # mock call through the run loop: tool_id comes from the run
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=log))
    rid = eng.start("demo.totals"); eng.execute(rid)
    # live call (faked provider) with an explicit tool context
    from models.llm import CURRENT_TOOL
    live = Llm(mode="live", cost_log=log, completion=lambda **k: fake_resp("LIVE"), cost_fn=lambda r: 0.02)
    tok = CURRENT_TOOL.set("qs-office.monthly-valuation-check")
    try:
        live.complete("p", {"a": 1}, "qs-office")
    finally:
        CURRENT_TOOL.reset(tok)
    lines = [json.loads(l) for l in log.read_text().splitlines()]
    assert len(lines) == 2
    for e in lines:
        assert {"tool_id", "mode", "department", "model", "tokens", "usd", "ts"} <= e.keys()
    assert lines[0]["tool_id"] == "demo.totals" and lines[0]["mode"] == "mock" and lines[0]["usd"] == 0.0
    assert lines[1]["tool_id"] == "qs-office.monthly-valuation-check" and lines[1]["mode"] == "live" and lines[1]["usd"] == 0.02
    assert secret not in log.read_text()


def test_gw_mock_refuses_live_even_with_key_and_gw_live(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-FAKEKEY-mockforce")
    monkeypatch.setenv("GW_LIVE", "1")
    monkeypatch.setenv("GW_MOCK", "1")
    calls = []

    def comp(model, messages, mock_response=None, **kw):
        calls.append(mock_response is None)
        return fake_resp(mock_response or "LIVE")

    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp, cost_fn=lambda r: 1.0)
    assert llm.mode == "mock"
    assert llm.complete("p", {}, "demo").startswith("[mock draft")
    llm.mode = "live"  # even if flipped later, each call re-checks
    assert llm.complete("p", {}, "demo").startswith("[mock draft")
    assert calls == [False, False] and llm.total_cost() == 0.0


# ---- risk paths (added without changing behaviour) -------------------------------------

def test_invalid_mode_is_refused():
    import pytest
    with pytest.raises(ValueError, match="mode must be mock or live"):
        Llm(mode="paid")


def test_live_cost_falls_back_to_litellm_price_table_when_no_cost_fn(tmp_path, monkeypatch):
    import litellm
    monkeypatch.setattr(litellm, "completion_cost", lambda completion_response: 0.25)
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=lambda **k: fake_resp("LIVE"))
    assert llm.complete("p", {}, "demo") == "LIVE"
    assert llm.spent_tonight() == 0.25


def test_provider_error_is_not_swallowed_and_nothing_is_logged_as_spend(tmp_path):
    import pytest
    def boom(**k):
        raise ConnectionError("provider down")
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=boom, cost_fn=lambda r: 1.0)
    with pytest.raises(ConnectionError):
        llm.complete("p", {}, "demo")
    assert llm.spent_tonight() == 0.0
def test_default_cost_log_is_repo_var_and_env_override(tmp_path, monkeypatch):
    from models.llm import DEFAULT_COST_LOG
    monkeypatch.delenv("GW_COST_LOG", raising=False)
    assert Llm(mode="mock").cost_log == DEFAULT_COST_LOG
    assert DEFAULT_COST_LOG.parts[-2:] == ("var", "cost-log.jsonl")
    monkeypatch.setenv("GW_COST_LOG", str(tmp_path / "x.jsonl"))
    assert Llm(mode="mock").cost_log == tmp_path / "x.jsonl"


def test_app_default_engine_uses_var_cost_log(tmp_path, monkeypatch):
    from api.app import create_app
    from models.llm import DEFAULT_COST_LOG
    monkeypatch.delenv("GW_COST_LOG", raising=False)
    monkeypatch.setenv("GROUNDWORK_DATA", str(tmp_path / "d"))
    assert create_app().state.engine.llm.cost_log == DEFAULT_COST_LOG


def test_cap_reads_the_same_file_the_log_writes(tmp_path):
    log = tmp_path / "var" / "cost-log.jsonl"
    live = Llm(mode="live", cost_log=log, completion=lambda **k: fake_resp("LIVE"), cost_fn=lambda r: 5.0)
    live.complete("p", {}, "demo")
    again = Llm(mode="live", cost_log=log, cap_usd=5.0,  # cap pinned: the default became USD 10 total (brief 4 Dec)
                completion=lambda **k: fake_resp(k.get("mock_response", "LIVE")))
    assert again.spent_tonight() == 5.0
    assert again.complete("p", {}, "demo").startswith("[mock draft")


# ---- total cap (owner brief 4 Dec: USD 10 for the whole run) -----------------------------

def _live_line(ts, usd, tool="planner.programme-quality-check", tokens=100):
    return {"tool_id": tool, "mode": "live", "model": "openrouter/openai/gpt-4o-mini",
            "tokens": tokens, "usd": usd, "ts": ts}


def _write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _no_network(**k):
    if "mock_response" not in k:
        raise AssertionError("live provider must not be called")
    return fake_resp(k["mock_response"])


def test_default_cap_is_ten_usd_total_and_config_cannot_raise_it(tmp_path):
    from models.llm import TOTAL_CAP_USD
    assert TOTAL_CAP_USD == 10.0
    assert Llm(mode="mock", cost_log=tmp_path / "c.jsonl").cap_usd == 10.0
    cfg = tmp_path / "models.yaml"
    cfg.write_text("default: openrouter/openai/gpt-4o-mini\ntotal_cap_usd: 50\n")
    assert Llm(mode="mock", cost_log=tmp_path / "c.jsonl", config_path=cfg).cap_usd == 10.0
    cfg.write_text("default: openrouter/openai/gpt-4o-mini\ntotal_cap_usd: 2.5\n")
    assert Llm(mode="mock", cost_log=tmp_path / "c.jsonl", config_path=cfg).cap_usd == 2.5


def test_fresh_process_with_prior_spend_at_cap_is_refused(tmp_path):
    # prior spend from earlier days/processes, all in the local cost log; this process has made no call
    log = tmp_path / "var" / "cost-log.jsonl"
    _write_jsonl(log, [_live_line("2026-12-04T21:00:00", 6.0), _live_line("2026-12-05T09:00:00", 4.0)])
    llm = Llm(mode="live", cost_log=log, evidence_log=None, completion=_no_network, cost_fn=lambda r: 0.01)
    assert llm.spent_total() == 10.0
    assert llm.complete("p", {"n": 1}, "planner").startswith("[mock draft") and llm.fell_back


def test_fresh_clone_with_only_tracked_evidence_over_cap_is_refused(tmp_path):
    # no local cost log at all (fresh clone): the tracked evidence alone must keep the cap
    ev = tmp_path / "docs" / "evidence" / "live-runs.jsonl"
    _write_jsonl(ev, [_live_line("2026-12-04T21:00:00", 7.5), _live_line("2026-12-05T10:00:00", 3.0)])
    log = tmp_path / "var" / "cost-log.jsonl"
    llm = Llm(mode="live", cost_log=log, evidence_log=ev, completion=_no_network, cost_fn=lambda r: 0.01)
    assert not log.exists()
    assert llm.spent_total() == 10.5
    assert llm.complete("p", {}, "planner").startswith("[mock draft") and llm.fell_back


def test_spend_spanning_nights_still_counts_total(tmp_path):
    # the old cap reset each night; the total cap must not
    log = tmp_path / "c.jsonl"
    _write_jsonl(log, [dict(_live_line("2026-12-03T23:00:00", 5.0), night="2026-12-03"),
                       dict(_live_line("2026-12-05T13:00:00", 5.0), night="2026-12-05")])
    llm = Llm(mode="live", cost_log=log, evidence_log=None, completion=_no_network,
              now=lambda: dt.datetime(2026, 12, 6, 14, 0))
    assert llm.spent_tonight() == 0.0 and llm.spent_total() == 10.0
    assert llm.complete("p", {}, "planner").startswith("[mock draft")


def test_duplicates_across_evidence_and_cost_log_count_once(tmp_path):
    a = _live_line("2026-12-04T21:56:13", 0.5, tokens=207)
    b = _live_line("2026-12-04T21:56:15", 0.25, tokens=326)
    c = _live_line("2026-12-05T10:00:00", 1.0, tokens=50)      # only in the tracked evidence (another checkout)
    ev = tmp_path / "ev.jsonl"
    log = tmp_path / "c.jsonl"
    _write_jsonl(ev, [a, b, c])
    # the local cost log has the full lines (more fields) for a and b, plus a mock line that never counts
    full = lambda r: dict(r, prompt="x", department="planner", prompt_tokens=1, completion_tokens=2, night="2026-12-04")
    _write_jsonl(log, [full(a), full(b), {"tool_id": a["tool_id"], "mode": "mock", "usd": 9.0,
                                          "tokens": 30, "ts": "2026-12-04T22:00:00"}])
    llm = Llm(mode="live", cost_log=log, evidence_log=ev, completion=_no_network)
    assert llm.spent_total() == 1.75                             # a + b once, plus c; mock ignored
    # the same file passed as both sources is not counted twice either
    assert Llm(mode="live", cost_log=ev, evidence_log=ev, completion=_no_network).spent_total() == 1.75


def test_distinct_calls_in_the_same_second_all_count(tmp_path):
    log = tmp_path / "c.jsonl"
    _write_jsonl(log, [_live_line("2026-12-05T10:00:00", 2.0, tokens=0)] * 3)  # three real calls, one second
    assert Llm(mode="live", cost_log=log, evidence_log=None, completion=_no_network).spent_total() == 6.0


def test_under_cap_with_prior_spend_still_calls_live_and_adds_to_total(tmp_path):
    ev = tmp_path / "ev.jsonl"
    _write_jsonl(ev, [_live_line("2026-12-04T21:00:00", 9.0)])
    calls = []

    def comp(**k):
        if "mock_response" not in k:
            calls.append(1)
        return fake_resp(k.get("mock_response") or "LIVE")

    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", evidence_log=ev, completion=comp, cost_fn=lambda r: 1.5)
    assert llm.complete("p", {}, "planner") == "LIVE"          # 9.0 < 10: allowed
    assert llm.spent_total() == 10.5                           # overshoot limited to the call that crossed it
    assert llm.complete("p", {}, "planner").startswith("[mock draft")
    assert calls == [1]


def test_repo_tracked_evidence_counts_by_default(tmp_path):
    from models.llm import TRACKED_EVIDENCE
    rows = [json.loads(l) for l in TRACKED_EVIDENCE.read_text().splitlines() if l.strip()]
    want = round(sum(r["usd"] for r in rows if r["mode"] == "live"), 6)
    assert want > 0
    assert Llm(mode="mock", cost_log=tmp_path / "c.jsonl").spent_total() == want


# ---- per-phase stop (GW_PHASE + GW_PHASE_CAP_USD) on top of the total ----------------------

def test_phase_cap_stops_live_and_survives_a_fresh_process(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_PHASE", "B1")
    monkeypatch.setenv("GW_PHASE_CAP_USD", "2")
    log = tmp_path / "c.jsonl"
    calls = []

    def comp(**k):
        if "mock_response" not in k:
            calls.append(1)
        return fake_resp(k.get("mock_response") or "LIVE")

    a = Llm(mode="live", cost_log=log, evidence_log=None, completion=comp, cost_fn=lambda r: 0.75)
    outs = [a.complete("p", {"i": i}, "planner") for i in range(4)]
    assert outs[:3] == ["LIVE"] * 3 and outs[3].startswith("[mock draft")   # 0.75*3 = 2.25 >= 2
    assert a.spent_phase() == 2.25
    assert all(json.loads(l).get("phase") == "B1" for l in log.read_text().splitlines())
    b = Llm(mode="live", cost_log=log, evidence_log=None, completion=comp, cost_fn=lambda r: 0.75)
    assert b.complete("p", {}, "planner").startswith("[mock draft") and len(calls) == 3


def test_phase_cap_counts_only_its_own_phase_and_total_cap_still_applies(tmp_path, monkeypatch):
    log = tmp_path / "c.jsonl"
    _write_jsonl(log, [dict(_live_line("2026-12-05T10:00:00", 1.9), phase="A1"),
                       dict(_live_line("2026-12-05T10:00:01", 8.0))])
    monkeypatch.setenv("GW_PHASE", "B1")
    monkeypatch.setenv("GW_PHASE_CAP_USD", "2")
    llm = Llm(mode="live", cost_log=log, evidence_log=None, completion=_no_network)
    assert llm.spent_phase() == 0.0 and llm.spent_phase("A1") == 1.9
    assert llm.spent_total() == 9.9
    # phase B1 has room, but one more call is allowed only while the TOTAL is under USD 10
    calls = []
    ok = Llm(mode="live", cost_log=log, evidence_log=None, cost_fn=lambda r: 0.2,
             completion=lambda **k: (calls.append(1) if "mock_response" not in k else None,
                                     fake_resp(k.get("mock_response") or "LIVE"))[1])
    assert ok.complete("p", {}, "planner") == "LIVE"          # 9.9 < 10
    assert ok.complete("p", {}, "planner").startswith("[mock draft") and calls == [1]   # total 10.1


def test_bad_phase_cap_refuses_live(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_PHASE_CAP_USD", "two dollars")
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", evidence_log=None, completion=_no_network)
    assert llm.complete("p", {}, "planner").startswith("[mock draft")


def test_no_phase_env_means_no_phase_field(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_PHASE", raising=False)
    monkeypatch.delenv("GW_PHASE_CAP_USD", raising=False)
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl")
    llm.complete("p", {}, "planner")
    assert "phase" not in json.loads((tmp_path / "c.jsonl").read_text())


def test_served_app_style_llm_sends_the_running_tools_prompt(tmp_path):
    """Llm() with no prompt_loader (as api/app.py builds it) still sends the tool's prompts.md section."""
    from pathlib import Path
    from models.llm import CURRENT_TOOL
    root = Path(__file__).resolve().parent.parent / "tools"
    md = sorted(root.glob("*/*/prompts.md"))[0]
    tid = f"{md.parent.parent.name}.{md.parent.name}"
    name = next(l[3:].strip() for l in md.read_text().splitlines() if l.startswith("## "))
    seen = []

    def comp(**kw):
        seen.append(kw["messages"][-1]["content"])
        return fake_resp(kw.get("mock_response", "x"))
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", completion=comp)
    assert llm.prompt_loader is None
    tok = CURRENT_TOOL.set(tid)
    try:
        out = llm.complete(name, {"a": 1})
        CURRENT_TOOL.set("no-such.tool")
        llm.complete(name, {"a": 1})
        CURRENT_TOOL.set("../../etc.passwd")
        llm.complete(name, {"a": 1})
    finally:
        CURRENT_TOOL.reset(tok)
    assert out == mock_text(name, {"a": 1})                      # mock output unchanged (byte-identical)
    assert not seen[0].startswith("Task: ") and "DATA:" in seen[0]   # the section text reached the call
    assert seen[1].startswith(f"Task: {name}.") and seen[2].startswith(f"Task: {name}.")


def test_mock_step_lines_say_mock_and_no_total_counts_them(tmp_path, monkeypatch):
    """Mock agent-step calls are logged with mode "mock" (usd 0); spend totals and /api/cost count live lines only,
    even if a mock line carried a usd value."""
    from fastapi.testclient import TestClient
    from api.app import create_app
    from engine.runner import Engine
    from engine.store import Store
    monkeypatch.delenv("GW_LIVE", raising=False)
    log = tmp_path / "c.jsonl"
    llm = Llm(cost_log=log, evidence_log=None)
    eng = Engine(Store(tmp_path / "e.db"), llm)
    rid = eng.start("planner.programme-quality-check")
    eng.execute(rid)
    lines = [json.loads(l) for l in log.read_text().splitlines()]
    assert lines and all(l["mode"] == "mock" and l["model"] == "mock" and l["usd"] == 0.0 for l in lines)
    assert {l["tool_id"] for l in lines} == {"planner.programme-quality-check"}
    llm._log(prompt="odd", department="x", model="mock", mode="mock", usd=0.5)    # a mock line with a usd value
    llm._log(prompt="odd", department="x", model="mock", mode="mock", cost_usd=0.25)
    llm._log(prompt="real", department="x", model="m", mode="live", usd=0.01)
    assert llm.total_cost() == 0.01 and llm.spent_tonight() == 0.01 and llm.spent_total() == 0.01
    c = TestClient(create_app(eng, sync=True)).get("/api/cost").json()
    assert c["total_usd"] == 0.01 and c["tonight_usd"] == 0.01


def test_closed_stderr_does_not_turn_a_billed_live_call_into_an_error(tmp_path, monkeypatch):
    """A3 department runs on 4 Dec: the calls were made and billed, then printing the cost line to a dropped pipe
    raised BrokenPipeError, so the handover fell back and the model text was lost."""
    import sys as _sys

    class Broken:
        def write(self, *_):
            raise BrokenPipeError()

        def flush(self):
            raise BrokenPipeError()
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", evidence_log=None,
              completion=lambda **k: fake_resp(k.get("mock_response") or "model text"), cost_fn=lambda r: 0.0001)
    monkeypatch.setattr(_sys, "stderr", Broken())
    assert llm.complete("p", {"a": 1}, "demo") == "model text"
    line = json.loads((tmp_path / "c.jsonl").read_text().splitlines()[-1])
    assert line["mode"] == "live" and line["usd"] == 0.0001
