"""Tool steps through the real run loop, demo mode (LiteLLM mock, no key). Figures in drafts come from code."""
import pytest

from engine.contract import RunContext

TID = "qs-office.monthly-valuation-check"


@pytest.fixture
def stopped(run_tool):
    return run_tool(TID)


def test_discovered_with_spec_steps(make_engine):
    eng = make_engine()
    t = next(x for x in eng.list_tools() if x["id"] == TID)
    assert t["department"] == "qs-office" and t["starred"] is True and t["signoff_by"] == "Quantity surveyor"
    assert [s["kind"] for s in t["steps"]] == ["agent", "code", "agent", "code", "code", "agent", "code", "human", "code"]


def test_run_stops_at_signoff(stopped):
    eng, rid, d = stopped
    assert d["status"] == "waiting" and d["steps"][-1]["step_id"] == "signoff" and d["steps"][-1]["status"] == "waiting"
    assert d["signoffs"][0]["answer"] is None
    assert d["signoffs"][0]["options"] == ["Accept", "Amend quantity", "Reject line", "Send back"]


def test_signoff_shows_spec_contents(stopped):
    s = stopped[2]["signoffs"][0]["shows"]
    assert s["recommended_amount_due"] == "€55,265.30"
    assert s["claimed_amount_due"] == "€59,892.75"
    assert s["difference"] == "€4,627.45"
    assert set(s["heads_recommended"]) >= {"measured_works", "variations", "materials_on_site", "retention"}
    assert s["heads_recommended"]["materials_on_site"] == "€7,425.00"
    assert s["previous_certified_net"] == "€136,016.25"
    assert any(l["line"] == "MOS-1" and l["gap"] == "€2,475.00" for l in s["disagreed_lines"])
    assert "not a certificate" in s["footer"]
    assert "Engineer certifies" in stopped[2]["signoffs"][0]["question"]


def test_findings_have_severity(stopped):
    f = stopped[2]["findings"]
    assert {x["severity"] for x in f} >= {"high", "medium", "info"}
    assert any("€4,627.45" in x["detail"] for x in f)
    assert not any(x["title"].startswith("Draft wording rejected") for x in f)


def test_draft_wording_only_uses_given_figures(stopped, step_result):
    text = step_result(stopped[2], "summary")
    assert text.startswith("[mock draft: summary]")
    assert "55,265.30" in text and "59,892.75" in text and "4,627.45" in text


def test_invented_figure_is_rejected_and_replaced(stopped):
    eng, rid, d = stopped
    tool = eng.tools[TID]()
    ctx = RunContext(_llm=lambda p, data: "Recommended amount due is €99,999.99 and the Engineer certifies.")
    ctx.results = {s["step_id"]: s["result"] for s in d["steps"]}
    text = tool.summary(ctx)
    assert "99,999.99" not in text and "55,265.30" in text
    assert any(f.severity == "high" and "rejected" in f.title for f in ctx.findings)


def test_accept_record_is_a_draft_not_a_certificate(run_tool, step_result):
    _, _, d = run_tool(TID, "Accept")
    rec = step_result(d, "record")
    assert d["status"] == "done"
    assert rec["status"] == "accepted_by_qs"
    assert "Ready for the Engineer to certify." in rec["note"] and "Not a certificate" in rec["note"]
    assert rec["recommended_amount_due_cents"] == 5526530


def test_send_back_ends_run(run_tool):
    _, _, d = run_tool(TID, "Send back")
    assert d["status"] == "rejected"


def test_amend_is_recorded_not_recomputed(run_tool, step_result):
    _, _, d = run_tool(TID, "Amend quantity")
    assert step_result(d, "record")["status"] == "needs_rework"
