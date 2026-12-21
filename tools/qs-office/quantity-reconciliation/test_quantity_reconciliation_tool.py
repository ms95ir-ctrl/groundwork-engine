"""Tool steps through the real run loop, demo mode (LiteLLM mock, no key)."""
from engine.contract import RunContext

TID = "qs-office.quantity-reconciliation"


def test_steps_and_stop(run_tool, make_engine):
    t = next(x for x in make_engine().list_tools() if x["id"] == TID)
    assert [s["kind"] for s in t["steps"]] == ["agent", "code", "agent", "code", "code", "agent", "code", "human", "code"]
    _, _, d = run_tool(TID)
    assert d["status"] == "waiting" and d["signoffs"][0]["answer"] is None


def test_signoff_shows(run_tool):
    s = run_tool(TID)[2]["signoffs"][0]["shows"]
    assert [r["item"] for r in s["needs_decision"]] == ["1.1.10", "3.1.10", "3.2.05", "4.1.10", "4.2.05"]
    assert "method: none" in s["method_line"]
    assert all(r["method"] == "none" for r in s["needs_decision"])
    assert s["summary"] == {"rows": 9, "needs_decision": 5, "within": 4}


def test_findings(run_tool):
    f = run_tool(TID)[2]["findings"]
    needs = [x for x in f if x["title"].startswith("Surveyor decision needed")]
    assert len(needs) == 5
    assert next(x for x in needs if "1.1.10" in x["title"])["severity"] == "high"  # price-band flag on
    assert next(x for x in needs if "3.1.10" in x["title"])["severity"] == "medium"
    assert not any(x["title"].startswith("Draft wording rejected") for x in f)
    remain = [x for x in f if x["title"].startswith("Remaining work on")]
    assert {x["title"] for x in remain} == {
        "Remaining work on in-progress item 1.2.20",
        "Remaining work on in-progress item 1.3.15",
        "Remaining work on in-progress item 2.1.05",
        "Remaining work on not-started item 4.2.05",
    }
    assert all(x["severity"] == "info" for x in remain)
    wall = next(x for x in remain if "1.2.20" in x["title"])
    assert "38.50" in wall["detail"] and "40.00" in wall["detail"]


def test_draft_wording(run_tool, step_result):
    text = step_result(run_tool(TID)[2], "summary")
    assert '"needs": 5' in text and "1.1.10" in text


def test_invented_figure_rejected(run_tool):
    eng, rid, d = run_tool(TID)
    ctx = RunContext(_llm=lambda p, data: "Surveyor should note a 7.77% gap.")
    ctx.results = {s["step_id"]: s["result"] for s in d["steps"]}
    assert "7.77" not in eng.tools[TID]().summary(ctx)
    assert any(f.severity == "high" for f in ctx.findings)


def test_accept_record(run_tool, step_result):
    assert step_result(run_tool(TID, "Accept within-band rows")[2], "record")["status"] == "within_band_rows_accepted"
