"""Tool-level tests: steps follow the engine contract, run in demo mode (canned answers, no key), stop at human steps,
fail closed, and every output carries the aid-not-legal-determination wording and the example-date label."""
import json

import pytest

from engine.contract import SignOff, Step
from lib import common as C
from tools.contracts import run_demo

ALL = ["change-register", "notice-deadline-tracking", "delay-claim-build-up"]
EXPECT_STEPS = {
    "change-register": ["get_data", "normalise", "study", "calculate", "check", "produce", "decision"],
    "notice-deadline-tracking": ["get_data", "normalise", "study", "confirm_awareness", "calculate", "check", "produce", "decision"],
    "delay-claim-build-up": ["get_data", "normalise", "study", "calculate", "check", "produce", "review"],
}
GATES = {"change-register": ("decision", {}),
         "notice-deadline-tracking": ("decision", {"confirm_awareness": "confirm"}),
         "delay-claim-build-up": ("review", {})}


@pytest.mark.parametrize("t", ALL)
def test_steps_shape(t):
    tool = getattr(C.load(t, "tool"), run_demo.TOOLS[t])()
    st = tool.steps()
    assert [s.id for s in st] == EXPECT_STEPS[t] and all(isinstance(s, Step) for s in st)
    assert tool.id == f"contracts.{t}" and tool.department == "contracts" and tool.signoff_by
    assert st[-1].kind == "human"
    assert all(s.kind in ("code", "agent", "human") for s in st)


@pytest.mark.parametrize("t", ALL)
def test_demo_run_stops_at_signoff_and_carries_disclaimer(t):
    gate, ans = GATES[t]
    status, ctx, at = run_demo.run(t, ans, log=lambda *_: None)
    assert status == "waiting" and at == gate
    shows = json.dumps(ctx.results[at]["shows"], ensure_ascii=False)
    assert "not a legal determination" in shows.lower() or "not an expert determination" in shows.lower() or "legal determination" in shows.lower()
    assert "Example dates" in shows
    assert ctx.results[at]["options"]


def test_notice_fails_closed_without_confirmation():
    status, ctx, at = run_demo.run("notice-deadline-tracking", {}, log=lambda *_: None)
    assert status == "waiting" and at == "confirm_awareness"
    assert "calculate" not in ctx.results  # nothing computed before the person answers
    status, ctx, at = run_demo.run("notice-deadline-tracking", {"confirm_awareness": "reject"}, log=lambda *_: None)
    sheet = ctx.results["calculate"]
    assert all(c["deadline"] is None for c in sheet["clocks"])
    assert any(f.title == "No deadline calculated" for f in ctx.findings)


def test_notice_demo_result_and_drafts():
    status, ctx, at = run_demo.run("notice-deadline-tracking", {"confirm_awareness": "confirm"}, log=lambda *_: None)
    sheet = ctx.results["calculate"]
    got = {(c["event_id"], c["deadline"], c["slack_days"]) for c in sheet["clocks"] if c["deadline"]}
    assert got == {("EV-01", "2026-03-31", 11), ("EV-01", "2026-05-26", 67), ("EV-02", "2026-03-03", -17)}
    d = ctx.results["produce"]["drafts"]
    assert d["EV-01 | Notice, 28 calendar days"]["source"].startswith("agent (figure check passed)")
    assert d["EV-02 | Compensation-event notice, 8 weeks"]["draft"] is None
    for v in d.values():
        if v["draft"]:
            assert "not sent" in v["draft"] and "not a legal determination" in v["draft"].replace("\n", " ")
    sev = {(f.severity, f.title.split(":")[0]) for f in ctx.findings}
    assert ("high", "EV-02 Compensation-event notice, 8 weeks") in sev


def test_figure_check_blocks_invented_figures():
    assert C.unsupported_figures("deadline is 31 March 2026, 11 days", {"d": "2026-03-31", "s": 11}) == set()
    assert C.unsupported_figures("deadline is 30 March 2026, 12 days", {"d": "2026-03-31", "s": 11}) == {"2026-03-30", "12"}


def test_agent_draft_with_invented_figure_is_replaced():
    mod = C.load("notice-deadline-tracking", "tool")
    base = C.canned_llm("notice-deadline-tracking")
    llm = lambda n, d: base(n, d).replace("31 March 2026", "30 March 2026") if n == "draft_notice" else base(n, d)
    from engine.contract import RunContext
    tool = mod.NoticeDeadlineTracking()
    ctx = RunContext(_llm=llm)
    ctx.answers["confirm_awareness"] = "confirm"
    status, ctx, at = C.run_steps(tool, ctx)
    assert ctx.results["produce"]["drafts"]["EV-01 | Notice, 28 calendar days"]["source"] == "code-template"
    assert any("quoted figures not in the code result" in f.title for f in ctx.findings)


def test_register_and_delay_numbers_through_tools():
    _, ctx, _ = run_demo.run("change-register", {}, log=lambda *_: None)
    assert ctx.results["calculate"]["total_eur"] == "41,500.00"
    assert ctx.results["produce"]["note_source"] == "agent"
    assert set(ctx.results["produce"]["estimate_sheets"]) == {"CR-001", "CR-002"}
    _, ctx, _ = run_demo.run("delay-claim-build-up", {}, log=lambda *_: None)
    assert ctx.results["calculate"]["total_eur"] == "15,100.00"
    assert ctx.results["produce"]["draft_source"].startswith("agent")


def test_catalog_matches_tools():
    import yaml
    from pathlib import Path
    for t in ALL:
        y = yaml.safe_load((Path(__file__).resolve().parents[2] / "catalog" / "contracts" / f"{t}.yaml").read_text())
        tool = getattr(C.load(t, "tool"), run_demo.TOOLS[t])()
        assert y["id"] == tool.id and y["department"] == "contracts"
        assert [s["id"] for s in y["steps"]] == [s.id for s in tool.steps()]
        assert [s["kind"] for s in y["steps"]] == [s.kind for s in tool.steps()]
        assert y["assumptions"] and "disclaimer" in y and "legal_content" in y


def test_scanned_specs_still_carry_the_demo_numbers():
    """Drift guard: the Consultant's name-scanned specs must still contain the numbers our tests reproduce."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "specs" / "contracts"
    need = {"change-register": ["34,000.00", "7,500.00", "41,500.00"],
            "notice-deadline-tracking": ["2026-03-31", "2026-05-26", "2026-03-03", "11 calendar days remaining"],
            "delay-claim-build-up": ["2026-07-17", "11,500.00", "3,600.00", "15,100.00"]}
    for t, toks in need.items():
        text = (root / f"{t}.md").read_text()
        assert all(x in text for x in toks), t


def test_works_through_the_real_engine_in_mock_mode(tmp_path):
    """Platform's Engine, mock Llm: agent steps get '[mock draft ...]' echoes; our tools fall back to replay answers."""
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = eng.start("contracts.notice-deadline-tracking", {})
    assert eng.execute(rid)["status"] == "waiting"
    assert eng.detail(rid)["signoffs"][0]["step_id"] == "confirm_awareness"
    assert eng.detail(rid)["signoffs"][0]["options"] == ["confirm", "correct", "reject"]
    assert not any(s["step_id"] == "calculate" for s in eng.detail(rid)["steps"])  # fail closed
    run = eng.resume(rid, "confirm")
    assert run["status"] == "waiting" and eng.detail(rid)["signoffs"][1]["step_id"] == "decision"
    ca = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "confirm_awareness")["result"]["answer"]
    assert ca == "confirm"  # Answer equals the option string
    calc = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "calculate")["result"]
    assert {c["deadline"] for c in calc["clocks"] if c["deadline"]} == {"2026-03-31", "2026-05-26", "2026-03-03"}
    assert eng.resume(rid, "take_advice")["status"] == "done"
    dec = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "decision")["result"]["answer"]
    assert dec == "take_advice"
    for t, answers in (("contracts.change-register", ["pursue"]), ("contracts.delay-claim-build-up", ["ready_to_issue"])):
        r = eng.start(t, {})
        assert eng.execute(r)["status"] == "waiting"
        assert eng.resume(r, answers[0])["status"] == "done"
        step = {"contracts.change-register": "decision", "contracts.delay-claim-build-up": "review"}[t]
        ans = next(s for s in eng.detail(r)["steps"] if s["step_id"] == step)["result"]["answer"]
        assert ans == answers[0]  # Answer equals the option string
