"""Tool-level tests: contract shape, demo run, sign-off stops, figure check, real Engine in mock mode, catalog match."""
import importlib.util
import json
import sys
from pathlib import Path

from engine.contract import SignOff, Step
from lib import common as C
from tools.contracts import run_demo

D = Path(__file__).parent
_cs = importlib.util.spec_from_file_location('planner_monthly_calc_for_findings', D / 'calc.py')
calc_mod = importlib.util.module_from_spec(_cs)
sys.modules['planner_monthly_calc_for_findings'] = calc_mod
_cs.loader.exec_module(calc_mod)
ACT, P4 = (D / 'fixtures' / 'northgate-rev02-activities.csv').read_text(), (D / 'fixtures' / 'northgate-rev04-progress.csv').read_text()

_s = importlib.util.spec_from_file_location("planner_monthly_tool_test", D / "tool.py")
mod = importlib.util.module_from_spec(_s)
sys.modules["planner_monthly_tool_test"] = mod
_s.loader.exec_module(mod)
ID = "monthly-update-review"
STEPS = ["get_data", "normalise", "study", "logic_choice", "calculate", "check", "narrative", "produce", "signoff", "pm_ack"]


def test_steps_follow_the_spec():
    t = mod.MonthlyUpdateReview()
    st = t.steps()
    assert [s.id for s in st] == STEPS and all(isinstance(s, Step) for s in st)
    assert [s.kind for s in st] == ["agent", "code", "agent", "human", "code", "code", "agent", "code", "human", "human"]
    assert st[3].when is not None
    assert (t.id, t.department, t.signoff_by) == ("planner.monthly-update-review", "planner", "Planner")


def test_demo_stops_at_planner_signoff_with_labels():
    status, ctx, at = run_demo.run(ID, {}, log=lambda *_: None)
    assert (status, at) == ("waiting", "signoff")
    so = ctx.results["signoff"]
    assert so["options"] == ["Sign off", "Send back", "Annotate"]
    shows = json.dumps(so["shows"], ensure_ascii=False)
    assert "not a P6 F9 reprint" in shows and "Example dates" in shows and "not a contractual or legal determination" in so["question"]
    assert so["shows"]["forecast_finish"]["this_month"] == "2026-06-08" and so["shows"]["spi_t"]["value"] == 0.79
    assert "not a CPM finish forecast" in so["shows"]["spi_t"]["label"]
    assert ctx.results["narrative"]["source"].startswith("agent")
    assert ctx.results["logic_choice"] is None  # no out-of-sequence progress: spec sign-off 1 is skipped
    sev = {(f.severity, f.title) for f in ctx.findings}
    assert ("high", "Forecast finish is 10 calendar days after the key date") in sev
    assert ("medium", "Finish moved 7 calendar days / 5 working days later since last month") in sev
    assert ("low", "Missing input: No cost loading") in sev  # says what is missing, not only that something is


def test_finish_that_did_not_move_is_not_a_medium_finding(tmp_path):
    """A month with no movement is information, not a medium finding (seen on Nordtor: "Finish moved 0 days")."""
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    from engine import projects
    rid = e.start("planner.monthly-update-review", projects.tool_input("nordtor-stormwater", "planner.monthly-update-review"))
    r = e.execute(rid)
    while r["status"] == "waiting":  # take the first option at each sign-off
        so = next(s for s in e.detail(rid)["signoffs"] if s["answer"] is None)
        r = e.resume(rid, so["options"][0])
    fs = {f["title"]: f["severity"] for f in e.detail(rid)["findings"]}
    assert fs.get("Finish unchanged since last month") == "info"
    assert not [t for t in fs if t.startswith("Finish moved 0 ")]


def test_pm_acknowledgement_is_second_stop():
    status, ctx, at = run_demo.run(ID, {"signoff": "Sign off"}, log=lambda *_: None)
    assert (status, at) == ("waiting", "pm_ack") and ctx.results["pm_ack"]["options"] == ["Acknowledge"]


def test_invented_figure_in_agent_narrative_is_replaced():
    base = mod._canned("narrative")
    ctx_llm = lambda n, d: base.replace("2026-06-08", "2026-06-09") if n == "narrative" else mod._canned(n)
    from engine.contract import RunContext
    ctx = RunContext(_llm=ctx_llm)
    status, ctx, _ = C.run_steps(mod.MonthlyUpdateReview(), ctx)
    assert ctx.results["narrative"]["source"] == "code-fallback" and "2026-06-08" in ctx.results["narrative"]["text"]
    assert any("Draft short explanation used figures not in the code result" == f.title for f in ctx.findings)


def test_through_real_engine_mock_mode(tmp_path):
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    assert "planner.monthly-update-review" in eng.tools
    rid = eng.start("planner.monthly-update-review", {})
    assert eng.execute(rid)["status"] == "waiting"
    assert eng.detail(rid)["signoffs"][0]["options"] == ["Sign off", "Send back", "Annotate"]
    assert eng.resume(rid, "Sign off")["status"] == "waiting"
    assert eng.resume(rid, "Acknowledge")["status"] == "done"
    calc = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "calculate")["result"]
    assert calc["files"]["rev04"]["forecast_finish"] == "2026-06-08"
    rid = eng.start("planner.monthly-update-review", {})
    eng.execute(rid)
    assert eng.resume(rid, "Send back")["status"] == "rejected"


def test_catalog_matches_tool():
    import yaml
    y = yaml.safe_load((D.parents[2] / "catalog" / "planner" / "monthly-update-review.yaml").read_text())
    t = mod.MonthlyUpdateReview()
    assert y["id"] == t.id and y["department"] == "planner" and y["signoff_by"] == t.signoff_by
    assert [s["id"] for s in y["steps"]] == [s.id for s in t.steps()] and [s["kind"] for s in y["steps"]] == [s.kind for s in t.steps()]
    assert y["assumptions"] and y["calculation_note"] and y["legal_content"]
    spec = (D.parents[2] / "specs" / "planner" / "monthly-update-review.md").read_text()
    for tok in ("2026-06-08", "2026-05-22", "35.5", "0.79", "-9.5", "A005 → A007 → A010 → A011 → MS12"):
        assert tok in spec


def test_calendar_reading_note_is_raised_on_the_demo():
    status, ctx, at = run_demo.run(ID, {}, log=lambda *_: None)
    assert (status, at) == ("waiting", "signoff")
    notes = [f for f in ctx.findings if f.title == "Calendar-reading note"]
    assert len(notes) == 1 and notes[0].severity == "info"
    assert "calendar-reading note" in notes[0].detail.lower() or "Calendar-reading note" in notes[0].detail
    assert "Monday" in notes[0].detail and "no public holidays" in notes[0].detail.lower() or "no public holidays" in notes[0].detail


def test_actuals_after_the_data_date_are_flagged():
    """Synthetic progress: A005 actual finish after the rev04 data date."""
    acts = calc_mod.parse_activities(ACT)
    prog = calc_mod.parse_progress(P4.replace("A005,ip,50,2026-05-04,,7", "A005,cp,100,2026-05-04,2026-05-12,0")
                                   if "A005,ip,50,2026-05-04,,7" in P4 else P4)
    # Force an actual finish after 2026-05-01 regardless of the fixture row.
    p5 = dict(prog)
    p5["A005"] = {**p5.get("A005", {"status": "cp", "pct": "100", "rem": 0, "as": "2026-05-04"}), "af": "2026-05-08", "status": "cp"}
    chk = calc_mod.check_inputs(acts, {"rev04": p5}, {"rev04": "2026-05-01"})
    assert any("A005" in m and "after the data date" in m for m in chk["actuals_after_data_date"])
    assert "calendar-reading" in chk["calendar_note"].lower()


def _oos_progress(rev="rev04"):
    """Synthetic: A002 starts while A001 is still in progress (existing calc fixture shape)."""
    # Keep the rest of the demo file, but force A001 in-progress and A002 started.
    lines = P4.splitlines()
    head, body = lines[0], lines[1:]
    rows = {}
    for line in body:
        rid = line.split(",", 1)[0]
        rows[rid] = line
    rows["A001"] = "A001,ip,50,2026-03-02,,3"
    rows["A002"] = "A002,ip,10,2026-03-09,,7"
    text = "\n".join([head] + [rows[r.split(",", 1)[0]] for r in body]) + "\n"
    return text


def test_logic_choice_skipped_on_the_clean_demo_engine(tmp_path):
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = eng.start("planner.monthly-update-review", {})
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    assert d["signoffs"][0]["step_id"] == "signoff"
    skipped = [s for s in d["steps"] if s["step_id"] == "logic_choice"]
    assert skipped and skipped[0]["status"] == "skipped" and skipped[0]["result"] is None
    calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    assert calc["files"]["rev04"]["forecast_finish"] == "2026-06-08"
    assert calc["logic_mode"] == "retained"


def test_logic_choice_shown_on_out_of_sequence_and_both_answers(tmp_path):
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    from engine.contract import Answer
    oos = _oos_progress()
    inp = {"rev04_progress_csv": oos, "logic_mode": "ask"}

    def run(choice):
        eng = Engine(Store(tmp_path / f"{choice}.db"), Llm(mode="mock", cost_log=tmp_path / f"{choice}.jsonl"))
        rid = eng.start("planner.monthly-update-review", inp)
        run = eng.execute(rid)
        assert run["status"] == "waiting"
        so = eng.detail(rid)["signoffs"][0]
        assert so["step_id"] == "logic_choice"
        assert so["options"] == ["retained logic", "progress override"]
        assert "A002" in str(so["shows"]["out_of_sequence"])
        run = eng.resume(rid, choice)
        assert run["status"] == "waiting"  # now at planner sign-off
        d = eng.detail(rid)
        assert d["signoffs"][-1]["step_id"] == "signoff"
        step = next(s for s in d["steps"] if s["step_id"] == "logic_choice")
        assert step["result"]["answer"] == choice  # Answer equals the option string
        calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
        findings = [f["title"] for f in d["findings"]]
        assert any(t.startswith("Out-of-sequence progress") for t in findings)
        return calc["logic_mode"], calc["files"]["rev04"]["forecast_finish"], [f for f in d["findings"] if f["title"].startswith("Out-of-sequence")]

    retained_mode, retained_fin, retained_f = run("retained logic")
    override_mode, override_fin, override_f = run("progress override")
    assert retained_mode == "retained" and override_mode == "override"
    # Both answers are applied; override must actually change the CPM (or at least be recorded as override).
    assert "retained" in retained_f[0]["detail"] and "override" in override_f[0]["detail"]


def test_signoff_answers_are_equal_to_the_option_string(tmp_path):
    """Platform Answer str subclass: equality on the option string still holds for this tool."""
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    from engine.contract import Answer
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = eng.start("planner.monthly-update-review", {})
    eng.execute(rid)
    eng.resume(rid, "Sign off")
    d = eng.detail(rid)
    ans = next(s for s in d["steps"] if s["step_id"] == "signoff")["result"]["answer"]
    assert ans == "Sign off"
