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
              cost_fn=lambda r: 1.0)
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
    llm = Llm(mode="live", cost_log=log, completion=lambda **k: (_ for _ in ()).throw(AssertionError("network!")) if "mock_response" not in k else fake_resp(k["mock_response"]))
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
    again = Llm(mode="live", cost_log=log, completion=lambda **k: fake_resp(k.get("mock_response", "LIVE")))
    assert again.spent_tonight() == 5.0
    assert again.complete("p", {}, "demo").startswith("[mock draft")
