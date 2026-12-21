import pytest
from engine.contract import Tool, Step, SignOff, Finding, RunContext


def test_step_kind_validated():
    for k in ("code", "agent", "human"):
        Step("s", "t", k, lambda ctx: {})
    with pytest.raises(ValueError):
        Step("s", "t", "robot", lambda ctx: {})


def test_finding_and_signoff():
    with pytest.raises(ValueError):
        Finding("catastrophic", "x")
    assert Finding("high", "t", "d").severity == "high"
    s = SignOff("ok?", shows={"a": 1})
    assert s.options == ["Sign off", "Send back", "Annotate"]
    with pytest.raises(ValueError):
        SignOff("q", options=[])


def test_context_finding_and_llm():
    seen = []
    ctx = RunContext(_llm=lambda p, d: f"{p}:{d}", _on_finding=seen.append)
    ctx.finding(Finding("info", "hi"))
    assert ctx.findings == seen and len(seen) == 1
    assert ctx.llm("p", 1) == "p:1"
    with pytest.raises(RuntimeError):
        RunContext().llm("p", 1)


def test_tool_subclass():
    class T(Tool):
        id = "x.y"; department = "x"; signoff_by = "X"
        def steps(self): return [Step("a", "A", "code", lambda c: {"n": 1})]
    t = T()
    assert t.steps()[0].run(RunContext()) == {"n": 1}
    with pytest.raises(NotImplementedError):
        Tool().steps()
