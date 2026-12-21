"""5 Dec (figure guard counts only a step's own given data): steps whose prompt asks the model for a figure or date
must hand that figure to ctx.llm in their own data. New tests only; no existing test changed."""
import json

from engine.contract import RunContext
from engine.figure_guard import _bad, _check_agent_output
from lib import common as C
from tools.contracts import run_demo

DATES = {"C-044": "2026-02-16", "ENG-012": "2026-02-12", "MOM-014": "2026-02-13"}


def _ctx(tool_id, answer):
    ctx = RunContext(run_id="t", tool_id=tool_id, input={})
    seen = []
    ctx._llm = lambda name, data: (seen.append((name, data)), answer)[1]
    return ctx, seen


def _tool(t):
    return getattr(C.load(t, "tool"), run_demo.TOOLS[t])()


def test_change_register_source_dates_are_read_in_code():
    mod = C.load("change-register", "tool")
    texts = C.demo_input("change-register")["source_texts"]
    assert mod.source_dates(texts) == DATES
    assert mod.source_dates({"X-1": "no date in this text"}) == {"X-1": "not given"}
    assert mod.source_dates({"X-2": "Letter 2026-03-05 and 1 April 2026"}) == {"X-2": "2026-03-05"}
    assert mod.source_dates({"X-3": "Sent 1 April 2026, copy 2026-03-05"}) == {"X-3": "2026-04-01"}


def test_change_register_gather_hands_texts_and_dates_to_the_model_and_a_dated_draft_passes():
    answer = json.dumps({"files": [{"source_id": k, "date": v, "type": "letter", "file": k} for k, v in DATES.items()],
                         "missing": []})
    ctx, seen = _ctx("contracts.change-register", answer)
    tool = _tool("change-register")
    C.with_demo_defaults(ctx, "change-register")
    step = next(s for s in tool.steps() if s.id == "get_data")
    out = step.run(ctx)
    name, data = seen[0]
    assert name == "gather" and set(data["source_texts"]) == set(DATES) and data["source_dates"] == DATES
    assert {f["date"] for f in out["files"]} == set(DATES.values())
    kept, verdict = _check_agent_output(ctx, step, out)
    assert verdict["verified"] is True and verdict["unsupported_figures"] == [] and verdict["retried"] is False


def test_change_register_gather_without_the_wiring_would_have_been_flagged():
    """The guard's view of the old data (ids and desk date only): the same dated draft is unsupported."""
    answer = json.dumps({"files": [{"source_id": "ENG-012", "date": "2026-02-12"}], "missing": []})
    ctx, _ = _ctx("contracts.change-register", answer)
    ctx.llm("gather", {"files": ["ENG-012"], "desk_date": "2026-03-20"})
    bad = _bad(ctx, json.loads(answer), list(ctx.llm_inputs), list(ctx.llm_outputs))
    assert bad == ["2026-02-12"]


def test_notice_gather_hands_timezone_to_the_model():
    ctx, seen = _ctx("contracts.notice-deadline-tracking", json.dumps({"files": [], "rule_packs_loaded": [], "notices_already_sent": [],
                                                                       "desk_date": "2026-03-20", "timezone": "Europe/Berlin"}))
    C.with_demo_defaults(ctx, "notice-deadline-tracking")
    next(s for s in _tool("notice-deadline-tracking").steps() if s.id == "get_data").run(ctx)
    assert seen[0][0] == "gather" and seen[0][1]["timezone"] == ctx.input["timezone"]


def test_delay_claim_draft_case_gets_the_event_in_its_own_data():
    ctx, seen = _ctx("contracts.delay-claim-build-up", "Draft case header.")
    C.with_demo_defaults(ctx, "delay-claim-build-up")
    tool = _tool("delay-claim-build-up")
    ctx.results["calculate"] = tool.calculate(ctx)
    tool.produce(ctx)
    name, data = seen[-1]
    assert name == "draft_case" and data["event"] == ctx.input["event"]
    ev_dates = C.figures_in(json.dumps(ctx.input["event"], default=str))
    assert ev_dates and ev_dates <= C.figures_in(json.dumps(data, default=str))
