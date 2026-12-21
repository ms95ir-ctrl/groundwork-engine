"""End to end in demo mode (mock model, no key): stops at the Buyer sign-off, figures come from code."""
import importlib.util
import json
from pathlib import Path

import pytest

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
TID = "buyer.quote-levelling"


@pytest.fixture
def eng(tmp_path):
    tools = {k: v for k, v in discover().items() if k == TID}
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)


def test_step_kinds_follow_the_spec(eng):
    steps = eng.list_tools()[0]["steps"]
    assert [s["kind"] for s in steps] == ["agent", "agent", "agent", "code", "agent", "code", "code", "human", "code"]


def test_demo_run_stops_at_signoff_and_shows_spec_figures(eng):
    rid = eng.start(TID, {})
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    so = d["signoffs"][0]
    assert so["shows"]["table"]["rows"][0] == ["NordFit", "60,500.00", "4,800.00", "7,800.00", "2,100.00", "0.00", "75,200.00"]
    assert [r["quoter"] for r in so["shows"]["provisional_ranking"]] == ["WallCraft", "NordFit", "PutzPartner"]
    assert "not an award" in so["shows"]["recommendation"]
    sheet = next(s for s in d["steps"] if s["step_id"] == "output")["result"]["sheet"]
    assert sheet == (HERE / "fixtures/expected_output.txt").read_text()
    # no finding says the agent invented a figure
    assert not [f for f in d["findings"] if f["severity"] == "high"]
    assert eng.resume(rid, "approve")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["signed_off"] is True


def test_clarify_returns_the_sheet_and_reject_ends_the_run(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "clarify")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["signed_off"] is False
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "reject")["status"] == "rejected"


def test_agent_draft_with_an_invented_figure_is_caught(tmp_path):
    class Liar(Llm):
        def complete(self, prompt_name, data, department=""):
            return "WallCraft is 70,000.00" if prompt_name.endswith("check") else super().complete(prompt_name, data, department)
    tools = {k: v for k, v in discover().items() if k == TID}
    eng = Engine(Store(tmp_path / "e.db"), Liar(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)
    rid = eng.start(TID, {})
    eng.execute(rid)
    high = [f for f in eng.detail(rid)["findings"] if f["severity"] == "high"]
    assert high and "70000.00" in high[0]["detail"]


def test_unpriced_gap_is_a_high_finding(eng):
    pack = json.loads((HERE / "fixtures/demo.json").read_text())
    pack["allowances"] = {}
    for q in pack["quotes"]:
        if q["item"] == "PW-05" and q["quoter"] != "WallCraft":
            q["status"], q["amount"] = "excluded", "0.00"
    rid = eng.start(TID, pack)
    eng.execute(rid)
    assert any(f["severity"] == "high" and "Unpriced gap" in f["title"] for f in eng.detail(rid)["findings"])


def test_check_findings_for_alternatives_and_open_clarifications(eng):
    d = json.loads((HERE / "fixtures/demo.json").read_text())
    d["quotes"].append({"quoter": "WallCraft", "item": "PW-01", "status": "alternative", "amount": "1000.00"})
    d["clarifications"] = [{"quoter": "NordFit", "item": "PW-03", "status": "open", "text": "fire stopping scope"}]
    rid = eng.start(TID, d)
    eng.execute(rid)
    f = eng.detail(rid)["findings"]
    alt = next(x for x in f if x["title"] == "Alternatives are still outside the comparison")
    assert alt["severity"] == "info" and "WallCraft PW-01 1,000.00 (alternative)" in alt["detail"]
    prov = next(x for x in f if "ranking provisional" in x["title"])
    assert prov["title"].startswith("NordFit:") and prov["severity"] == "medium" and "PW-03 fire stopping scope" in prov["detail"]
    assert not [x for x in f if x["title"].startswith(("Plug without a rule", "Alternatives inside"))]


def test_demo_pack_raises_no_check_findings(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    titles = [x["title"] for x in eng.detail(rid)["findings"]]
    assert not [t for t in titles if "provisional" in t or "outside the comparison" in t or t.startswith("Plug without")]



def test_study_data_contains_the_code_computed_shortfall(tmp_path):
    """The study step is given qty_gap 100 for the demo (NordFit PW-01: 1200 - 1100), computed in code."""
    seen = {}

    class Spy(Llm):
        def complete(self, name, data, *a, **k):
            seen[name] = data
            return super().complete(name, data, *a, **k)

    tools = {k: v for k, v in discover().items() if k == TID}
    e = Engine(Store(tmp_path / "e.db"), Spy(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)
    e.execute(e.start(TID, {}))
    data = seen["quote-levelling.study"]
    short = [g for g in data["gaps"] if g["gap"] == "short quantity"]
    assert short == [{"quoter": "NordFit", "item": "PW-01", "gap": "short quantity",
                      "quoted_qty": "1100", "scope_qty": "1200", "qty_gap": "100", "unit": "m2"}]
    assert data["shortfalls"] == [{k: short[0][k] for k in ("quoter", "item", "quoted_qty", "scope_qty", "qty_gap", "unit")}]
    assert data["shortfalls"][0]["qty_gap"] == "100"


def test_study_prompt_copies_qty_gap_and_forbids_arithmetic():
    """The study section tells the model to copy the code-computed shortfall and never subtract or add."""
    from engine.registry import prompt_loader_for
    text = prompt_loader_for(HERE)("quote-levelling.study")
    compact = " ".join(text.split())
    assert "DATA.shortfalls" in text and "qty_gap" in text
    assert "copy qty_gap" in compact or "copy DATA.shortfalls" in compact
    assert "exactly as given" in compact
    assert "Do not subtract, add or otherwise compute a figure" in compact
    assert "code already computed qty_gap" in compact
