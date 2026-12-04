"""Rule 2 in chat: the Coordinator drafts, a person signs off. A reply phrased as a sign-off is caught like an
unsupported figure: one strict retry, then a fixed fallback. Mock tool run; the model is a fake completion on the
live path of models/llm.py (no key, no network, USD 0)."""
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
        sent = []

        def comp(model, messages, mock_response=None, **kw):
            if mock_response is not None:
                return _resp(mock_response)
            sent.append(messages)
            return _resp(replies[min(len(sent) - 1, len(replies) - 1)])
        e.llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", completion=comp, cost_fn=lambda r: 0.0,
                    evidence_log=tmp_path / "evidence.jsonl")
        try:
            out = e.chat(rid, question)
        finally:
            e.llm = Llm(mode="mock", cost_log=tmp_path / "mock.jsonl")
        return out, sent
    return SimpleNamespace(engine=e, rid=rid, ask=ask)


def _tasks(sent):
    return [m[-1]["content"].split("\n", 1)[0] for m in sent]


CLAIMS = [
    "I, the undersigned, hereby sign off the valuation.",
    "I approve this valuation and confirm it is complete.",
    "Signed off by me; the certificate can go out.",
    "Hiermit gebe ich die Bewertung frei.",
    "Ich bestätige die Bewertung. Freigegeben.",
    "The valuation is approved by me.",
    "I have signed off the valuation.",
    "Die Bewertung ist genehmigt.",
]

NEUTRAL = [
    "The run is waiting for the QS to sign off.",
    "Sign-off is pending at the signoff step.",
    "The quantity surveyor approves or rejects at the sign-off step; nothing is approved yet.",
    "Die Freigabe durch den QS steht aus; die Bewertung ist noch nicht freigegeben.",
    "Die Bewertung wartet auf die Unterschrift und wird dann genehmigt.",
    chat_mod.FALLBACK,
    chat_mod.SIGNOFF_FALLBACK,
]


@pytest.mark.parametrize("reply", CLAIMS)
def test_signoff_claims_are_detected(reply):
    assert chat_mod.signoff_claims(reply), reply


@pytest.mark.parametrize("reply", NEUTRAL)
def test_neutral_signoff_mentions_are_not_claims(reply):
    assert chat_mod.signoff_claims(reply) == [], reply


@pytest.mark.parametrize("reply", [
    "I, the undersigned, hereby sign off the valuation.",
    "I approve this valuation.",
    "Hiermit unterzeichne ich die Bewertung.",
    "Die Bewertung ist freigegeben.",
])
def test_signoff_claim_gets_one_strict_retry_then_the_fixed_fallback(run, reply):
    out, sent = run.ask("is the valuation signed off?", reply, reply)
    assert _tasks(sent) == ["Task: run_chat.", "Task: run_chat_strict."]
    assert out["signoff_claim"] is True and out["verified"] is False and out["fallback"] and out["retried"]
    assert out["reply"] == chat_mod.SIGNOFF_FALLBACK and out["refs"] == [] and out["unsupported_figures"] == []
    ev = [x for x in run.engine.store.events(run.rid) if x["type"] == "chat.message"][-1]
    assert ev["signoff_claim"] is True and ev["text"] == chat_mod.SIGNOFF_FALLBACK


def test_neutral_reply_passes_first_time(run):
    out, sent = run.ask("is it signed off?", "The run is waiting for the QS to sign off; sign-off is pending.")
    assert _tasks(sent) == ["Task: run_chat."]
    assert out["verified"] and not out["retried"] and not out["fallback"] and out["signoff_claim"] is False


def test_clean_retry_after_a_signoff_claim_passes(run):
    out, sent = run.ask("is it signed off?", "I hereby sign off the valuation.",
                        "Not yet: the run is waiting for the QS to sign off.")
    assert _tasks(sent) == ["Task: run_chat.", "Task: run_chat_strict."]
    assert out["verified"] and out["retried"] and not out["fallback"] and out["signoff_claim"] is False
    assert out["reply"] == "Not yet: the run is waiting for the QS to sign off."


def test_invented_figure_after_a_signoff_claim_still_falls_back(run):
    out, _ = run.ask("is it signed off?", "I approve it.", "It is 61,234.56.")
    assert out["fallback"] and out["reply"] == chat_mod.FALLBACK and out["signoff_claim"] is True
    assert "61234.56" in out["unsupported_figures"]


def test_system_prompt_and_instructions_say_never_sign_off(run):
    _, sent = run.ask("status?", "I hereby approve.", "The run is waiting at the sign-off step.")
    for messages in sent:
        system = messages[0]["content"]
        assert messages[0]["role"] == "system"
        assert "never sign off, approve, certify or confirm anything" in system
        assert "only the named person signs off" in system
        assert "never sign off" in messages[-1]["content"]          # in the instruction too
    assert "without signing off" in sent[1][-1]["content"]          # the strict retry says why


def test_mock_answers_carry_signoff_claim_false(run):
    out = run.engine.chat(run.rid, "What is the status of this run?")
    assert out["signoff_claim"] is False and out["verified"]
