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
    """A sign flip is a different value and is refused (safe direction: refused, never silently accepted).
    (Until the C&C review of d23ac3a a dropped trailing zero was a documented false positive here; figures are now
    compared by numeric value, so 55,265.3 == 55,265.30 is accepted: see the next test.)"""
    for reply, token in (("Difference -4,627.45.", "-4627.45"),):
        out, p = run.ask("amounts?", reply, reply)
        _caught(out, p, token)


def test_chat_c2_dropped_trailing_zero_is_the_same_value(run):
    out, p = run.ask("amounts?", "Recommended 55,265.3.")
    _passed(out, p)


# Was a strict xfail (context-free matching: 4 = application_no passed as 4%); fixed by figure kinds in lib/common.py.
def test_chat_c2_invented_small_number_that_occurs_elsewhere_in_the_run_is_caught(run):
    out, p = run.ask("what is the retention rate?", "Retention is 4% of gross.", "Retention is 4% of gross.")
    _caught(out, p, "4")


# Was a strict xfail (no German formats); fixed by the separator and date rules in lib/common.py.
def test_chat_c2_german_formatted_figures_from_this_run_are_accepted(run):
    out, p = run.ask("amounts?", "Gefordert 59.892,75 EUR zum 31.10.2026.")
    _passed(out, p)


def test_chat_c2_invented_long_date_in_the_first_draft_is_caught(run):
    out, p = run.ask("when is the valuation?", "Valued on 15 November 2026.", "Valued on 2026-11-15.")
    _caught(out, p, "2026-11-15")


def test_chat_c2_numbered_list_in_a_reply_is_not_flagged(run):
    out, p = run.ask("what changed?", "1. Claimed 59,892.75.\n2. Recommended 55,265.30.\n(3) Difference 4,627.45.")
    _passed(out, p)


def test_chat_c2_rate_field_supports_its_percentage_and_nothing_else(run):
    out, p = run.ask("retention?", "Retention is 5% of gross.")              # retention_rate 0.05 -> 5%
    _passed(out, p)
    out, p = run.ask("retention?", "Retention is 0.05% of gross.", "Retention is 0.05% of gross.")
    _caught(out, p, "0.05")


def test_chat_c2_money_needs_money_not_a_count(run):
    out, p = run.ask("how much?", "The difference is EUR 4.", "The difference is EUR 4.")   # 4 = application_no
    _caught(out, p, "4")
    out, p = run.ask("which application?", "This is application 4.")              # a plain count stays fine
    _passed(out, p)


def test_chat_c2_a_date_needs_a_date_not_a_number(run):
    out, p = run.ask("when?", "Valued on 4.10.2026.", "Valued on 4.10.2026.")      # 4 and 10 occur, the date does not
    _caught(out, p, "2026-10-04")
