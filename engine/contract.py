"""Tool contract (brief section 8.1). Fixed: field seats build against these names.

    from engine.contract import Tool, Step, SignOff, Finding, RunContext

Rules baked in:
- Step.kind is "code", "agent" or "human".
- code steps call calc.py and return plain data (dict); no model call.
- agent steps call ctx.llm(prompt_name, data) and may only quote data they are given.
- human steps return SignOff(...) and the run waits for the answer. RESUME RULE: the loop re-calls
  the step after the choice, with ctx.answers[step_id] (option) and ctx.notes[step_id] set. The step
  returns SignOff while ctx.answers has no entry for it and {"answer": ...} once it has. (A step that
  keeps returning SignOff is tolerated: the loop records the answer itself.)
- Any step may call ctx.finding(Finding(severity, title, detail)).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar

STEP_KINDS = ("code", "agent", "human")
SEVERITIES = ("info", "low", "medium", "high")
# Brief 3.3: used when a spec gives no options.
DEFAULT_OPTIONS = ("Sign off", "Send back", "Annotate")
# What a sign-off choice DOES to the run is decided by an explicit outcome, never by the option's name:
#   continue  carry on with the next step
#   annotate  carry on, the note is kept (ctx.notes[step_id])
#   send_back stop; the run ends with status "rejected" (step.failed + run.failed)
#   rerun     start the tool again from step 1 (earlier results discarded)
#   end       stop cleanly; the run ends as ended (run.finished)
OUTCOMES = ("continue", "annotate", "send_back", "rerun", "end")
DEFAULT_OUTCOMES = {"Sign off": "continue", "Send back": "send_back", "Annotate": "annotate"}


class Answer(str):
    """The chosen sign-off option. It IS the option string (so `ctx.answers[step] == "Sign off"` keeps working),
    and also carries .choice, .note and .payload (optional dict, e.g. a corrected value)."""
    note: str
    payload: dict | None

    def __new__(cls, choice: str, note: str = "", payload: dict | None = None):
        o = super().__new__(cls, choice)
        o.note, o.payload = note or "", payload
        return o

    @property
    def choice(self) -> str:
        return str(self)

    def as_dict(self) -> dict:
        return {"choice": str(self), "note": self.note, "payload": self.payload}


@dataclass(frozen=True)
class Finding:
    severity: str
    title: str
    detail: str = ""
    code: str = ""  # optional machine-readable kind, e.g. "figure_check" (engine/figure_guard.py); "" = none

    def __post_init__(self):
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}, got {self.severity!r}")


@dataclass(frozen=True)
class SignOff:
    """A human step returns this; the run pauses until a person answers."""
    question: str
    shows: Any = None  # data shown to the person (dict/list/str), from code results only
    options: list[str] = field(default_factory=lambda: list(DEFAULT_OPTIONS))
    # option -> outcome. A spec's own mapping goes here. Options not mapped use DEFAULT_OUTCOMES
    # for the three default names and "continue" for anything else (so 'reject' alone ends nothing).
    outcomes: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if not self.options:
            raise ValueError("SignOff needs at least one option")
        for opt, out in self.outcomes.items():
            if out not in OUTCOMES:
                raise ValueError(f"outcome for {opt!r} must be one of {OUTCOMES}, got {out!r}")
            if opt not in self.options:
                raise ValueError(f"outcome given for unknown option {opt!r}")

    def outcome_for(self, option: str) -> str:
        return self.outcomes.get(option) or DEFAULT_OUTCOMES.get(option, "continue")


@dataclass
class RunContext:
    """Passed to every step. `results` maps step id -> that step's returned data.

    llm and finding are wired by the engine (run loop); tests may use
    engine.testing.make_context().
    """
    run_id: str = ""
    tool_id: str = ""
    input: dict = field(default_factory=dict)
    results: dict[str, Any] = field(default_factory=dict)
    answers: dict[str, str] = field(default_factory=dict)  # step id -> sign-off option chosen
    notes: dict[str, str] = field(default_factory=dict)  # step id -> note given with the choice
    payloads: dict[str, dict | None] = field(default_factory=dict)  # step id -> optional payload with the choice
    findings: list[Finding] = field(default_factory=list)
    llm_inputs: list = field(default_factory=list)  # data passed to ctx.llm since the last figure check (engine/figure_guard.py)
    llm_outputs: list = field(default_factory=list)  # what ctx.llm returned over the same span
    checks: dict[str, dict] = field(default_factory=dict)  # agent step id -> figure-check verdict (verified, unsupported_figures, retried)
    _llm: Callable[[str, Any], str] | None = None
    _on_finding: Callable[[Finding], None] | None = None

    def llm(self, prompt_name: str, data: Any) -> str:
        if self._llm is None:
            raise RuntimeError("no llm wired into this RunContext")
        self.llm_inputs.append(data)
        out = self._llm(prompt_name, data)
        self.llm_outputs.append(out)
        return out

    def finding(self, f: Finding) -> None:
        self.findings.append(f)
        if self._on_finding:
            self._on_finding(f)


@dataclass
class Step:
    """One row of the spec's step table.

    run(ctx) returns: dict/plain data (code), str draft (agent), or SignOff (human).
    when(ctx) -> bool (optional): the step is skipped when it returns False. The loop emits only
    node.status {node: "step:<id>", status: "skipped"} (no step.started/finished); its result is None.
    """
    id: str
    title: str
    kind: str
    run: Callable[[RunContext], Any]
    when: Callable[[RunContext], bool] | None = None

    def __post_init__(self):
        if self.kind not in STEP_KINDS:
            raise ValueError(f"Step.kind must be one of {STEP_KINDS}, got {self.kind!r}")


class Tool:
    """Subclass per tool in tools/<dept>/<tool>/tool.py."""
    id: ClassVar[str] = ""
    department: ClassVar[str] = ""
    signoff_by: ClassVar[str] = ""

    def steps(self) -> list[Step]:
        raise NotImplementedError
