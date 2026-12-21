# Calling the model inside a Step (mock wrapper)

Import path: `models.llm.Llm`. Tools do not import it: the run loop wires it into the context.

```python
def draft(ctx: RunContext) -> str:          # an "agent" step
    return ctx.llm("summary", ctx.results["calc"])   # ctx.llm(prompt_name: str, data: Any) -> str
```
Signature of the wrapper: `Llm.complete(prompt_name: str, data: Any, department: str = "") -> str`.
- `prompt_name` selects a `## <prompt_name>` section of the tool's `prompts.md` (if an `Llm(prompt_loader=...)` is set; otherwise a generic task line).
- `data` must be only what the step was given; the system prompt forbids new figures or dates.
- Mock mode (default): deterministic text `[mock draft: <prompt_name>] Based on the supplied data only: <sorted JSON of data>`, produced through `litellm.completion(mock_response=...)`; no key, no network, usd 0. Same input, same output.
- Tests that need other wording subclass `Llm` and override `complete` (several seats do); keep that signature.
- Every call is logged to `<repo>/var/cost-log.jsonl` (gitignored; `GW_COST_LOG` overrides; the USD 10 total cap reads that same file plus tracked docs/evidence/live-runs.jsonl, de-duplicated; GW_PHASE / GW_PHASE_CAP_USD add an optional per-phase stop) with `tool_id` (set by the run loop), `mode`, tokens and usd. A failed live call also leaves a line (usd 0, `error` = exception class name only) and the exception still propagates, so the run ends as run.failed. `GW_MOCK=1` forces mock.
- Tests: `Engine(Store(tmp/"e.db"), Llm(mode="mock", cost_log=tmp/"c.jsonl"), tools)`.
See docs/resume.md for sign-off and resume.
