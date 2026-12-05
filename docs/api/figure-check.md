# Figure check on agent steps

`engine/figure_guard.py`, `_check_agent_output(ctx, step, output) -> (output, verdict)`, is called once in
`Engine.execute()` after every agent step (resume continues through `execute()`). A model never produces a figure or a date.

## What counts as a source (changed 5 Dec 2026)

**Only the data the step itself handed to `ctx.llm`** (`RunContext.llm_inputs`; the retry's added instruction is not counted).
Earlier step results, earlier drafts and `ctx.input` are **not** sources. Model arithmetic that happens to equal some earlier
code figure (110 + 10 = 120, with 120 in an earlier result) is therefore flagged. A tool whose draft legitimately quotes an
earlier figure or a run-input field must put that figure into the step's `ctx.llm` data explicitly. A step that makes no
`ctx.llm` call has no given data: every figure in a plain-string draft of it is unsupported.

- Plain-string draft: checked whole.
- Structured draft (dict/list): only the figures the model itself wrote count (what `ctx.llm` returned, not supported by the data,
  and surviving into the output); code-written parts such as loaded rows or rendered packs are not checked.
- Matching is `lib/common.unsupported_figures` (kind-aware, German formats, numbered-list markers ignored in the draft).

## Result

An unsupported figure raises a High finding (`code: "figure_check"`, `step_id` = the step), marks the step unverified and
triggers exactly one automatic retry with `_instruction` (the stricter text) added to the data. A clean retry gives
`verified: true, retried: true` plus an Info finding; otherwise the step stays unverified (second High finding).

Fields, on `agent.message` and `step.finished` events and on the agent step record in `GET /api/runs/{id}`:
`verified: bool`, `unsupported_figures: [str]` (sorted), `retried: bool`. Code and human steps carry none of them.

When a **live** call for that step fell back to mock, the same records also carry `llm_mode: "mock"` and
`llm_mode_reason` (`"cap reached"` | `"phase cap reached"` | `"no key"`). The run also emits an `llm.mode`
event. See [llm-mode.md](llm-mode.md). These fields are absent in plain mock mode.
