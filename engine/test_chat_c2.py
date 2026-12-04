"""C2 for chat (brief line 34): a reply with an invented figure is caught, on a real tool run.

The tool runs in mock mode; only chat's model is swapped for the live path of models/llm.py with an injected
completion (no key, no network, USD 0, temp cost and evidence logs). Figures in the demo run
(qs-office.monthly-valuation-check): claimed 59,892.75 (5989275 cents), recommended 55,265.30, difference
4,627.45, valuation date 2026-10-31, retention_rate 0.05, application_no 4.
"""
import json
from types import SimpleNamespace

import pytest

from engine import chat as chat_mod
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

TID = "qs-office.monthly-valuation-check"


def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=None)


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_MOCK", raising=False)
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "mock.jsonl"))
    rid = e.start(TID)
    assert e.execute(rid)["status"] == "waiting"

    def ask(question, *replies):
        prompts = []

        def comp(model, messages, mock_response=None, **kw):
            if mock_response is not None:
                return _resp(mock_response)
            prompts.append(messages[-1]["content"].split("\n", 1)[0])
            return _resp(replies[min(len(prompts) - 1, len(replies) - 1)])
        e.llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp, cost_fn=lambda r: 0.0,
                    evidence_log=tmp_path / "evidence.jsonl")
        out = e.chat(rid, question)
        e.llm = Llm(mode="mock", cost_log=tmp_path / "mock.jsonl")
        return out, prompts
    return SimpleNamespace(engine=e, rid=rid, ask=ask)


def _caught(out, prompts, *figures):
    assert prompts == ["Task: run_chat.", "Task: run_chat_strict."]       # one draft, exactly one strict retry
    assert out["verified"] is False and out["fallback"] is True and out["retried"] is True
    assert out["reply"] == chat_mod.FALLBACK and out["refs"] == []
    for f in figures:
        assert f in out["unsupported_figures"]


def _passed(out, prompts):
    assert prompts == ["Task: run_chat."] and out["verified"] and not out["fallback"] and not out["retried"]


def test_chat_c2_demo_run_data_has_the_figures_these_tests_rely_on(run):
    blob = json.dumps(chat_mod.run_data(run.engine, run.rid), default=str)
    for s in ("59,892.75", "5989275", "55,265.30", "4,627.45", "2026-10-31", '"retention_rate": "0.05"', '"application_no": 4'):
        assert s in blob


def test_chat_c2_invented_money_figure_is_caught(run):
    out, p = run.ask("what is the claimed amount?", "The claimed amount is EUR 61,234.56.", "It is 61,234.56.")
    _caught(out, p, "61234.56")


def test_chat_c2_invented_percentage_is_caught(run):
    out, p = run.ask("what is the retention rate?", "Retention is 7.5% of gross.", "Retention: 7.5 %.")
    _caught(out, p, "7.5")


def test_chat_c2_invented_iso_and_long_dates_are_caught(run):
    out, p = run.ask("when is the valuation?", "Valued on 2026-11-15.", "Valued on 15 November 2026.")
    _caught(out, p, "2026-11-15")


def test_chat_c2_correct_figure_plus_one_invented_still_fails(run):
    out, p = run.ask("claimed and recommended?",
                     "Claimed 59,892.75; recommended 55,111.00.", "Claimed 59,892.75; recommended 55,111.00.")
    _caught(out, p, "55111.00")
    assert "59892.75" not in out["unsupported_figures"]


def test_chat_c2_figure_only_in_another_runs_data_is_not_accepted(run):
    e = run.engine
    other = e.start("demo.totals", {"numbers": [8123, 7001]})
    e.execute(other)
    assert "15124" in json.dumps(chat_mod.run_data(e, other), default=str)       # the other run's sum
    out, p = run.ask("what is the total?", "The total is 15124.", "The total is 15124.")
    _caught(out, p, "15124")


def test_chat_c2_reformatted_figures_from_this_run_are_accepted(run):
    # thousands commas dropped or added, currency symbols, and the cents form the calc also stores
    for reply in ("Claimed EUR 59892.75, difference 4627.45.",
                  "Claimed €59,892.75 (5,989,275 cents); recommended 55,265.30 on 31 October 2026."):
        out, p = run.ask("amounts?", reply)
        _passed(out, p)


def test_chat_c2_documented_false_positives_fall_back_safely(run):
    """Re-formats unsupported_figures does NOT normalise (safe direction: refused, never silently accepted):
    a dropped trailing zero and a sign flip. German formats: see the strict xfail below."""
    for reply, token in (("Recommended 55,265.3.", "55265.3"), ("Difference -4,627.45.", "-4627.45")):
        out, p = run.ask("amounts?", reply, reply)
        _caught(out, p, token)


@pytest.mark.xfail(strict=True, reason="GAP in lib/common.py unsupported_figures (C1 territory, not changed here): the "
                   "check is context-free, so an invented figure that happens to equal any other number in the run data "
                   "passes. Here 'retention 4%' is invented (the run has retention_rate 0.05), but 4 occurs as "
                   "application_no, so the reply is accepted. Expected: caught.")
def test_chat_c2_invented_small_number_that_occurs_elsewhere_in_the_run_is_caught(run):
    out, p = run.ask("what is the retention rate?", "Retention is 4% of gross.", "Retention is 4% of gross.")
    _caught(out, p, "4")


@pytest.mark.xfail(strict=True, reason="KNOWN GAP (lib/common.py figures_in has no German formats; C1 territory, not "
                   "changed here): this run's own figures written the German way, 59.892,75 and 31.10.2026, are read as "
                   "tokens '59.892' / '75' and '31.10' and refused (safe false positive). Expected: accepted.")
def test_chat_c2_german_formatted_figures_from_this_run_are_accepted(run):
    out, p = run.ask("amounts?", "Gefordert 59.892,75 EUR zum 31.10.2026.")
    _passed(out, p)
