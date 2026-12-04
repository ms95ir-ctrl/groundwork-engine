# Run loop: sign-off, resume, end states, env vars (Platform)

## Resume rule (one rule for every human step)
A human step's function returns `SignOff(...)` while `ctx.answers.get(step_id)` is missing, and
`{"answer": ...}` once it is set. On resume the loop records the choice and re-calls the step with
`ctx.answers[step_id]`, `ctx.notes[step_id]`, `ctx.payloads[step_id]` set. A step that keeps returning
`SignOff` is tolerated (the loop records the answer itself) but does not follow the rule;
`python scripts/check_resume_rule.py` lists those steps.

`ctx.answers[step_id]` is an `Answer`: it equals the option string (`== "Sign off"` works) and has
`.choice`, `.note`, `.payload`.

## What a choice does (explicit outcomes, never the option's name)
`SignOff(outcomes={option: outcome})`. Outcomes: `continue`, `annotate` (continue, keep note),
`send_back` (run ends, status `rejected`, `step.failed` + `run.failed`), `rerun` (restart from step 1),
`end` (stop cleanly, `run.finished`). Defaults: Sign off=continue, Send back=send_back, Annotate=annotate;
any other option is `continue` unless mapped. An option named `reject` ends nothing unless mapped.

## Conditional steps
`Step(id, title, kind, run, when=lambda ctx: bool)`: when it returns False the step is skipped; the loop
emits `node.status {node: "step:<id>", status: "skipped"}` only; `ctx.results[id]` is `None`.

## API (Studio v0 wire format)
`POST /api/runs/:id/signoff {signoff_id, choice, note, payload?}` -> 200 `{ok}`; **409** if the run is not
waiting (for example still running its agent steps: wait for `run.waiting`); 400 if `choice` is not offered.
`payload` is an optional object (e.g. a corrected row) and is echoed in `signoff.resolved`.
`GET /api/runs/:id/events` is SSE (replay from `Last-Event-ID`); it ends on the terminal event, at `timeout`,
or when the client disconnects.

## Environment variables
| Variable | Meaning |
|---|---|
| `GW_LIVE=1` | Only way to turn live (OpenRouter) mode on. Default: mock. |
| `GW_MOCK=1` | Forces mock, refuses live calls even if a key and `GW_LIVE` are set. |
| `GW_PHASE` / `GW_PHASE_CAP_USD` | Optional per-phase live stop on top of the USD 10 total: lines are tagged with the phase; live calls fall back to mock once that phase's live usd reaches the cap. |
| `GW_DEMO_TOOLS=1` | Include the dummy tool `demo.totals` in `GET /api/tools` (and therefore the picker). Default: hidden; the list is the 18 catalogued tools. `POST /api/runs` and `Engine.start` can still run it without the flag. |
| `OPENROUTER_API_KEY` | Read from the environment at call time only; never logged or written. |
| `GW_MOCK_STEP_MS` | Pause after each agent step in mock mode. Served app default 1500; Engine default 0; `0` for tests/smoke. |
| `GW_CORS_ORIGINS` | Comma-separated allowed origins. Default localhost/127.0.0.1 on :5173 and :4173. Never `*`. |
| `GROUNDWORK_DATA` | Data folder for the served app (default `data/`). |
Cost log: `<repo>/var/cost-log.jsonl` (override `GW_COST_LOG`), one line per model call (mock too): `tool_id, mode, department, model, prompt, tokens, usd, ts, night`.
