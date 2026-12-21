# Live→mock fallback (`llm.mode`)

When a run is in **live** mode but a model call cannot go live, the engine falls back to mock
(demo text) and says so. Plain mock mode (the default, or `GW_MOCK=1`) is unchanged: it does
not emit `llm.mode` and does not set the fields below.

## SSE event `llm.mode`

Emitted through the run event stream (`GET /api/runs/{id}/events`) at the moment of the
fallback, including during handover before the first step. Payload (plus the usual
`type`, `run_id`, `seq`, `ts`):

| Field     | Type         | Meaning |
|-----------|--------------|---------|
| `mode`    | `'mock'`     | The call used mock text. `'model'` is reserved and is not emitted here. |
| `reason`  | `str`        | One of `'cap reached'`, `'phase cap reached'`, `'no key'`. |
| `step_id` | `str` or `null` | The agent (or current) step when the switch happened inside a step; `null` at run level (for example coordinator/department handover). |

## Draft / step fields (`llm_mode`, `llm_mode_reason`)

When an agent step's resulting draft came from this fallback, the same values are stored as
flat fields:

- `llm_mode`: `'mock'`
- `llm_mode_reason`: the `reason` string above

They appear on:

- the `agent.message` event for that step
- the `step.finished` event for that step
- the step object in `GET /api/runs/{id}` (persisted, so a reopen still shows them)

They are omitted on plain mock-mode runs and on agent steps whose calls did not fall back.
Studio can use them for a “Synthetic text, not a model” badge.
