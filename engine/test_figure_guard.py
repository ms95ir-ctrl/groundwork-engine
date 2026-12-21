"""engine/figure_guard.py on small purpose-built tools: plain-string drafts, list markers, a failing retry, ordering."""
import json
from types import SimpleNamespace

from engine.contract import RunContext, Step, Tool
from engine.figure_guard import STRICT_INSTRUCTION, _check_agent_output
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm


def model(answers, calls):
    """answers: callable(prompt_name, strict) -> text."""
    def completion(model, messages, mock_response=None, **kw):
        user = messages[-1]["content"]
        name = user.split("Task: ", 1)[1].split(".", 1)[0]
        strict = STRICT_INSTRUCTION in user
        calls.append((name, strict))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answers(name, strict)))], usage=None)
    return completion


def engine(tmp_path, tool, answers):
    calls = []
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", completion=model(answers, calls))
    return Engine(Store(tmp_path / "e.db"), llm, tools={tool.id: tool}), calls


def tool_with(draft_fn, *more):
    class T(Tool):
        id = "x.fg"; department = "x"; signoff_by = "X"
        def steps(self):
            return [Step("calc", "Calc", "code", lambda c: {"days": 10, "date": "2026-07-17"}),
                    Step("draft", "Draft", "agent", draft_fn), *more]
    return T


def draft(c):
    # the step hands the figures it may quote to the model explicitly (5 Dec rule: only the step's own data counts)
    return c.llm("draft", {"days": c.results["calc"]["days"], "date": c.results["calc"]["date"]})


def steps(e, rid):
    return {s["step_id"]: s for s in e.detail(rid)["steps"]}


def test_plain_string_draft_clean_with_list_markers(tmp_path):
    e, calls = engine(tmp_path, tool_with(draft), lambda n, s: "Notes:\n1. Extension is 10 days.\n2) Finish 2026-07-17.\n(3) Done.")
    rid = e.start("x.fg"); assert e.execute(rid)["status"] == "done"
    s = steps(e, rid)["draft"]
    assert s["verified"] is True and s["unsupported_figures"] == [] and s["retried"] is False and len(calls) == 1


def test_invented_number_next_to_list_markers_is_flagged_once_and_retried_once(tmp_path):
    bad = "1. Extension is 10 days.\n2. Delay is 77 days."
    e, calls = engine(tmp_path, tool_with(draft), lambda n, s: bad)
    rid = e.start("x.fg"); e.execute(rid)
    d = e.detail(rid)
    s = steps(e, rid)["draft"]
    assert s["verified"] is False and s["unsupported_figures"] == ["77"] and s["retried"] is True
    assert calls == [("draft", False), ("draft", True)]
    high = [f for f in d["findings"] if f["severity"] == "high"]
    assert [f["code"] for f in high] == ["figure_check"] * 2 and {f["step_id"] for f in high} == {"draft"}
    assert isinstance(s["result"], str)  # type of the output unchanged


def test_retry_with_stricter_instruction_passes(tmp_path):
    e, calls = engine(tmp_path, tool_with(draft), lambda n, strict: "Extension is 10 days." if strict else "Extension is 77 days.")
    rid = e.start("x.fg"); e.execute(rid)
    s = steps(e, rid)["draft"]
    assert s["verified"] is True and s["retried"] is True and s["result"] == "Extension is 10 days."
    evs = e.store.events(rid)
    fin = [x for x in evs if x["type"] == "step.finished" and x.get("step_id") == "draft"][0]
    assert (fin["verified"], fin["unsupported_figures"], fin["retried"]) == (True, [], True)


def test_failing_retry_does_not_fail_the_run(tmp_path):
    n = {"k": 0}
    def flaky(c):
        n["k"] += 1
        if n["k"] > 1:
            raise RuntimeError("model unavailable")
        return c.llm("draft", {})
    e, _ = engine(tmp_path, tool_with(flaky), lambda n_, s: "It slips 88 days.")
    rid = e.start("x.fg")
    assert e.execute(rid)["status"] == "done"
    s = steps(e, rid)["draft"]
    assert s["verified"] is False and s["retried"] is True and s["result"] == "It slips 88 days."


def test_unverified_draft_is_not_a_source_for_a_later_step(tmp_path):
    later = Step("later", "Later", "agent", lambda c: c.llm("later", {}))
    e, _ = engine(tmp_path, tool_with(draft, later), lambda n, s: "It slips 88 days." if n == "draft" else "As drafted, 88 days.")
    rid = e.start("x.fg"); e.execute(rid)
    s = steps(e, rid)
    assert s["draft"]["verified"] is False
    assert s["later"]["verified"] is False and s["later"]["unsupported_figures"] == ["88"]


def test_verified_earlier_draft_is_not_a_source_unless_passed_in_the_data(tmp_path):
    # Was test_verified_draft_is_a_source_for_a_later_step: it pinned the rule removed on 5 Dec (review ccca3a5/edeb2e2
    # item 1): an earlier step's draft no longer counts as a source. It counts only if the next step is given it.
    ans = lambda n, s: "Extension is 10 days." if n == "draft" else "Repeat: 10 days."
    later_bare = Step("later", "Later", "agent", lambda c: c.llm("later", {}))
    e, _ = engine(tmp_path, tool_with(draft, later_bare), ans)
    rid = e.start("x.fg"); e.execute(rid)
    s = steps(e, rid)
    assert s["draft"]["verified"] is True
    assert s["later"]["verified"] is False and s["later"]["unsupported_figures"] == ["10"]
    later_fed = Step("later", "Later", "agent", lambda c: c.llm("later", {"draft": c.results["draft"]}))
    e, _ = engine(tmp_path / "fed", tool_with(draft, later_fed), ans)
    rid = e.start("x.fg"); e.execute(rid)
    assert steps(e, rid)["later"]["verified"] is True


def test_hook_signature_non_agent_step_and_unchanged_output():
    ctx = RunContext()
    code = Step("c", "C", "code", lambda c: {"a": 1})
    assert _check_agent_output(ctx, code, {"a": 99}) == ({"a": 99}, {})
    ag = Step("a", "A", "agent", lambda c: "x")
    out, fig = _check_agent_output(ctx, ag, {"k": "v"})
    assert out == {"k": "v"} and fig == {"verified": True, "unsupported_figures": [], "retried": False}


def test_rerun_clears_checks(tmp_path):
    e, _ = engine(tmp_path, tool_with(draft), lambda n, s: "It slips 88 days.")
    rid = e.start("x.fg"); e.execute(rid)
    e.store.clear_steps(rid)
    assert e.store._all("SELECT * FROM step_checks WHERE run_id=?", (rid,)) == []


def test_finding_without_code_keeps_its_old_shape(tmp_path):
    from engine.contract import Finding
    st = Store(tmp_path / "s.db")
    st.create_run("r", "t", {})
    st.add_finding("r", "s", Finding("low", "t", "d"))
    st.add_finding("r", "s", Finding("high", "t2", "d2", "figure_check"))
    a, b = st.findings("r")
    assert a == {"id": "f1", "step_id": "s", "severity": "low", "title": "t", "detail": "d", "status": "Open"}
    assert b["code"] == "figure_check"


def test_old_database_without_finding_code_column_is_upgraded(tmp_path):
    import sqlite3
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE findings(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, fid TEXT, step_id TEXT, "
                      "severity TEXT, title TEXT, detail TEXT, status TEXT DEFAULT 'Open');"
                      "INSERT INTO findings(run_id,fid,step_id,severity,title,detail) VALUES('r','f1','s','low','t','d');")
    con.commit(); con.close()
    st = Store(db)
    assert st.findings("r") == [{"id": "f1", "step_id": "s", "severity": "low", "title": "t", "detail": "d", "status": "Open"}]
    from engine.contract import Finding
    st.add_finding("r", "s", Finding("high", "t", "d", "figure_check"))
    assert st.findings("r")[1]["code"] == "figure_check"


# ---- 5 Dec: the allowed sources are ONLY the data given to the step (review ccca3a5 / edeb2e2, item 1) ----

def _plant_tool(step_data):
    class T(Tool):
        id = "x.plant"; department = "x"; signoff_by = "X"
        def steps(self):
            return [Step("calc", "Calc", "code", lambda c: {"operating_h": 110, "idle_h": 10, "plant_total_h": 120}),
                    Step("flags", "Flags", "agent", lambda c: c.llm("flags", step_data(c)))]
    return T


def test_model_sum_equal_to_an_earlier_code_figure_is_flagged(tmp_path):
    """Regression (site-gate.labour-and-plant-records verdict): the step's data is {110, 10}; the model writes the
    sum 120, which only an EARLIER step result contains. It must be flagged as a High figure_check finding."""
    e, calls = engine(tmp_path, _plant_tool(lambda c: {"operating_h": 110, "idle_h": 10}),
                      lambda n, s: "Plant ran 110 hours and idled 10 hours, 120 hours in total.")
    rid = e.start("x.plant"); e.execute(rid)
    d = e.detail(rid)
    s = steps(e, rid)["flags"]
    assert s["verified"] is False and s["unsupported_figures"] == ["120"] and s["retried"] is True
    assert calls == [("flags", False), ("flags", True)]  # the one retry, nothing more
    high = [f for f in d["findings"] if f["severity"] == "high"]
    assert high and all(f["code"] == "figure_check" and f["step_id"] == "flags" for f in high)
    assert "120" in high[0]["detail"]


def test_the_same_figure_passed_into_the_step_data_is_accepted(tmp_path):
    e, _ = engine(tmp_path, _plant_tool(lambda c: {"operating_h": 110, "idle_h": 10, "plant_total_h": c.results["calc"]["plant_total_h"]}),
                  lambda n, s: "Plant ran 110 hours and idled 10 hours, 120 hours in total.")
    rid = e.start("x.plant"); e.execute(rid)
    s = steps(e, rid)["flags"]
    assert s["verified"] is True and s["unsupported_figures"] == [] and s["retried"] is False


def test_run_input_is_not_a_source_unless_passed_in(tmp_path):
    tool = _plant_tool(lambda c: {"operating_h": 110, "idle_h": 10})
    e, _ = engine(tmp_path, tool, lambda n, s: "Plant ran 110 hours; the desk date is 2026-03-20.")
    rid = e.start("x.plant", {"desk_date": "2026-03-20"}); e.execute(rid)
    s = steps(e, rid)["flags"]
    assert s["verified"] is False and s["unsupported_figures"] == ["2026-03-20"]
    tool = _plant_tool(lambda c: {"operating_h": 110, "idle_h": 10, "desk_date": c.input["desk_date"]})
    e, _ = engine(tmp_path / "fed", tool, lambda n, s: "Plant ran 110 hours; the desk date is 2026-03-20.")
    rid = e.start("x.plant", {"desk_date": "2026-03-20"}); e.execute(rid)
    assert steps(e, rid)["flags"]["verified"] is True


def test_agent_step_without_an_llm_call_has_no_given_data(tmp_path):
    class T(Tool):
        id = "x.nollm"; department = "x"; signoff_by = "X"
        def steps(self):
            return [Step("calc", "Calc", "code", lambda c: {"days": 10}),
                    Step("note", "Note", "agent", lambda c: f"{c.results['calc']['days']} days")]
    e, _ = engine(tmp_path, T, lambda n, s: "unused")
    rid = e.start("x.nollm"); e.execute(rid)
    s = steps(e, rid)["note"]
    assert s["verified"] is False and s["unsupported_figures"] == ["10"]
