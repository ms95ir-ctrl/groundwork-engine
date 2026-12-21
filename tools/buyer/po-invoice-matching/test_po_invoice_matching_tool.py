"""End to end in demo mode (mock model, no key): stops at Accounts' sign-off."""
from decimal import Decimal
from pathlib import Path

import pytest

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
TID = "buyer.po-invoice-matching"


@pytest.fixture
def eng(tmp_path):
    tools = {k: v for k, v in discover().items() if k == TID}
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)


def test_step_kinds_follow_the_spec(eng):
    assert [s["kind"] for s in eng.list_tools()[0]["steps"]] == ["agent", "agent", "agent", "code", "agent", "code", "code", "human", "code"]


def test_demo_run_report_findings_and_signoff(eng):
    rid = eng.start(TID, {})
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    assert next(s for s in d["steps"] if s["step_id"] == "output")["result"]["report"] == (HERE / "fixtures/expected_output.txt").read_text()
    assert d["signoffs"][0]["shows"]["total_recommended"] == "3362.50"
    sev = {(f["severity"], f["title"].split(":")[0]) for f in d["findings"]}
    assert ("high", "INV-9001 (2026-10-23)") in sev and ("medium", "INV-9002 (2026-10-30)") in sev
    assert not [f for f in d["findings"] if "did not produce" in f["title"]]
    assert eng.resume(rid, "approve")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["amount_released_to_payment_run"] == "3362.50"


def test_part_pay_releases_price_held_matched_amount(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "part-pay")
    assert eng.detail(rid)["steps"][-1]["result"]["amount_released_to_payment_run"] == str(Decimal("3362.50") + Decimal("2867.50"))


def test_hold_and_reject(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "hold")
    assert eng.detail(rid)["steps"][-1]["result"]["amount_released_to_payment_run"] == "0.00"
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "reject")["status"] == "rejected"


def test_invented_figure_is_caught(tmp_path):
    class Liar(Llm):
        def complete(self, prompt_name, data, department=""):
            return "pay 9,999.99" if prompt_name.endswith("check") else super().complete(prompt_name, data, department)
    tools = {k: v for k, v in discover().items() if k == TID}
    eng = Engine(Store(tmp_path / "e.db"), Liar(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert any(f["severity"] == "high" and "figure the code did not produce" in f["title"] for f in eng.detail(rid)["findings"])


def test_held_invoice_still_occupies_its_claimed_quantity(eng):
    """Spec Check: INV-9002 is held for a price flag but its quantities stay claimed, so no second invoice can be paid for them."""
    rid = eng.start(TID, {})
    eng.execute(rid)
    d = eng.detail(rid)
    held = [f for f in d["findings"] if "held invoice still occupies its claimed quantity" in f["title"]]
    assert {f["title"].split(":")[0] for f in held} == {"INV-9002"} and len(held) == 3
    assert all(f["severity"] == "info" and "cannot be paid for the same goods" in f["detail"] for f in held)
    l1 = next(f for f in held if f["title"].endswith("on L1"))
    assert "claimed quantity 15" in l1["detail"] and "total claimed 45" in l1["detail"] and "room left 0" in l1["detail"]
    calc_res = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    assert [(h["invoice"], h["line"], h["occupied"], h["room_left"]) for h in calc_res["held_claims"]] == [
        ("INV-9002", "L1", "15", "0"), ("INV-9002", "L2", "1", "0"), ("INV-9002", "L3", "15", "0")]
