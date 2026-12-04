"""Tool steps through the real run loop, demo mode (LiteLLM mock, no key)."""
from engine.contract import RunContext

TID = "qs-office.budget-against-forecast"


def test_steps_and_stop(run_tool, make_engine):
    t = next(x for x in make_engine().list_tools() if x["id"] == TID)
    assert t["signoff_by"] == "Commercial manager"
    assert [s["kind"] for s in t["steps"]] == ["agent", "code", "agent", "code", "code", "agent", "code", "human", "code"]
    _, _, d = run_tool(TID)
    assert d["status"] == "waiting" and d["signoffs"][0]["answer"] is None


def test_signoff_shows(run_tool):
    s = run_tool(TID)[2]["signoffs"][0]["shows"]
    assert s["portfolio"]["eac_commit_recommended"] == "€480,400.00"
    assert s["portfolio"]["eac_cpi_comparison_only"] == "€376,833.36"
    assert s["portfolio"]["vac_commit"] == "-€15,000.00"
    assert s["totals_with_both_risks"]["eac_commit"] == "€498,900.00"
    assert [r["status"] for r in s["risks_unaccepted"]] == ["unaccepted", "unaccepted"]
    assert len(s["packages"]) == 5


def test_findings(run_tool):
    f = run_tool(TID)[2]["findings"]
    titles = [x["title"] for x in f]
    assert "Commitment-based overrun: P-CON" in titles
    assert sum(t.startswith("Forecast divergence") for t in titles) == 4
    assert not any(t.startswith("Draft wording rejected") for t in titles)


def test_draft_wording_figures(run_tool, step_result):
    text = step_result(run_tool(TID)[2], "summary")
    assert "480,400.00" in text and "376,833.36" in text


def test_invented_figure_rejected(run_tool):
    eng, rid, d = run_tool(TID)
    ctx = RunContext(_llm=lambda p, data: "EAC is €123,456.78.")
    ctx.results = {s["step_id"]: s["result"] for s in d["steps"]}
    assert "123,456.78" not in eng.tools[TID]().summary(ctx)
    assert any(f.severity == "high" for f in ctx.findings)


def test_accept_record(run_tool, step_result):
    _, _, d = run_tool(TID, "Accept commitment forecast")
    rec = step_result(d, "record")
    assert rec["status"] == "accepted_by_commercial_manager" and "Not a revised budget" in rec["note"]


def test_send_back_ends_run(run_tool):
    assert run_tool(TID, "Send back")[2]["status"] == "rejected"
