"""Engine-wide figure rule (brief 2026-12-04, C1): a model never produces a figure or a date.

`_check_agent_output(ctx, step, output)` is called by Engine.execute() right after every agent step returns
(resume() carries on through execute(), so one call covers both). It compares the figures and dates in the
draft with what the step was given and returns the output to keep. Nothing else in the engine changes shape.

Allowed figures (5 Dec, review ccca3a5/edeb2e2 item 1): ONLY the data the step itself handed to ctx.llm
(ctx.llm_inputs; the retry's added instruction is not counted). Earlier step results, earlier drafts and ctx.input are
NOT sources: model arithmetic that happens to equal some earlier code figure (110 + 10 = 120 while 120 is in an earlier
result) must be flagged. A tool whose draft legitimately quotes an earlier figure or a run-input field passes that
figure into this step's ctx.llm data explicitly. A step that makes no ctx.llm call has no given data, so every figure
in a plain-string draft of it is unsupported.

A plain-string draft is checked whole. A structured draft (dict/list) mixes code-written parts (rows a step loaded,
rendered packs, disclaimers) with model text, so for it only figures the model itself wrote count (see _bad).

Unsupported figure(s) found:
  1. one High finding ("Unsupported figure in agent draft"), the step is marked unverified;
  2. exactly ONE automatic retry: the step is run again with the same data plus STRICT_INSTRUCTION appended;
  3. retry clean  -> verified, retried (an Info finding notes the retry);
     retry not clean -> stays unverified, retried, a second High finding says so, and the latest draft is kept.
The verdict {verified, unsupported_figures (sorted), retried} is returned (and kept in ctx.checks[step.id]); the runner puts
it on the step record and on the agent.message / step.finished events. Every finding raised here has code "figure_check". Mock mode stays deterministic: the mock model
echoes its data, the retry changes only the instruction text (no digits), and every list here is sorted.

Per-tool checks (lib.common.unsupported_figures inside a tool) still run first and may swap in code-written
wording; whatever they hand back is what is checked here, so the engine is the backstop for every tool.
"""
from __future__ import annotations

import json
from typing import Any

from engine.contract import Finding
from lib.common import figures_in, unsupported_figures

CODE = "figure_check"  # Finding.code on every finding this module raises
STRICT_INSTRUCTION = ("Use only figures and dates that appear in the given data. Do not calculate, round, "
                      "estimate or invent any number or date. Quote a figure exactly as given, or leave it out.")


def _with_instruction(data: Any) -> Any:
    if isinstance(data, dict):
        return {**data, "_instruction": STRICT_INSTRUCTION}
    return {"data": data, "_instruction": STRICT_INSTRUCTION}


def _sources(ctx, given: list) -> list:
    """The ONLY allowed sources: the data this step handed to ctx.llm. Earlier step results, earlier drafts and
    ctx.input do not count unless the tool passed that figure into this step's data."""
    return list(given)


def _bad(ctx, output: Any, given: list, model_text: list) -> list[str]:
    """Figures in the draft that are not in the data given to the step (`given`, see _sources).

    A draft that is a plain string is checked whole. A structured draft (dict/list) is also made of code-written
    parts (rows a step loaded, rendered packs, disclaimers), so there only the figures the MODEL wrote count: those
    in what ctx.llm returned that are not supported and that survive into the output.
    """
    sources = _sources(ctx, given)
    if isinstance(output, str):
        return sorted(unsupported_figures(output, *sources))
    said = set()
    for m in model_text:
        said |= unsupported_figures(m if isinstance(m, str) else json.dumps(m, default=str, ensure_ascii=False), *sources)
    return sorted(said & figures_in(json.dumps(output, default=str, ensure_ascii=False)))


def _verdict(ctx, step, verified: bool, bad: list[str], retried: bool) -> dict:
    fig = {"verified": verified, "unsupported_figures": bad, "retried": retried}
    ctx.checks[step.id] = fig
    return fig


def _check_agent_output(ctx, step, output) -> tuple[Any, dict]:
    """Return (output to keep, verdict). Non-agent steps: (output, {}). The output keeps its type (it is the
    retry's output if a retry ran); later steps read it from ctx.results."""
    if step.kind != "agent":
        return output, {}
    given, said = list(ctx.llm_inputs), list(ctx.llm_outputs)
    ctx.llm_inputs, ctx.llm_outputs = [], []
    bad = _bad(ctx, output, given, said)
    if not bad:
        return output, _verdict(ctx, step, True, [], False)
    ctx.finding(Finding("high", "Unsupported figure in agent draft",
                        f"Step '{step.title}' wrote figure(s) that are not in its data: {', '.join(bad)}. "
                        "A model never produces a figure; the draft is marked unverified.", CODE))
    first, orig = bad, ctx._llm
    ctx._llm = lambda name, data: orig(name, _with_instruction(data))
    try:
        retry_out = step.run(ctx)  # the one automatic retry, stricter prompt
    except Exception as e:  # noqa: BLE001  a failing retry must not fail the run: keep the first draft, unverified
        ctx.llm_inputs, ctx.llm_outputs = [], []
        ctx.finding(Finding("high", "Figure-check retry failed",
                            f"Step '{step.title}': the one automatic retry raised {type(e).__name__}; "
                            "the first draft stays unverified.", CODE))
        return output, _verdict(ctx, step, False, first, True)
    finally:
        ctx._llm = orig
    retry_given, retry_said = list(ctx.llm_inputs), list(ctx.llm_outputs)
    ctx.llm_inputs, ctx.llm_outputs = [], []
    bad = _bad(ctx, retry_out, retry_given or given, retry_said)
    if not bad:
        ctx.finding(Finding("info", "Agent draft passed the figure check on retry",
                            f"The first draft of '{step.title}' had unsupported figure(s) ({', '.join(first)}); "
                            "one automatic retry with a stricter prompt used only the given data.", CODE))
        return retry_out, _verdict(ctx, step, True, [], True)
    ctx.finding(Finding("high", "Unsupported figure remains after retry",
                        f"Step '{step.title}' still has figure(s) not in its data after one retry: {', '.join(bad)}. "
                        "The draft stays unverified; a person must check every figure before sign-off.", CODE))
    return retry_out, _verdict(ctx, step, False, bad, True)
