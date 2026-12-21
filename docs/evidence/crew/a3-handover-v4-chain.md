# A3 agent handovers: live transcript v4 (full chain: plain request, confirm, department handover with route reason)

Recorded 5 Dec 2026, 00:22 Europe/Berlin (CET), engine 2d45284 + the sign-off timing guard (uncommitted worktree, committed in the same change as this file), `GW_LIVE=1 GW_PHASE=A3 GW_PHASE_CAP_USD=0.10`, through the HTTP API (FastAPI TestClient, `sync=True`). Script: a capture script outside the repo (the A1 capture path); key from the environment only (not shown, not stored). Synthetic demo data only. Sign-offs answered with the demo default choice. Earlier a3 files are kept.

Model: `openrouter/openai/gpt-4o-mini`. Live calls: 8. Tokens: 7444. USD: 0.00147885.

Note: the capture script also routed a second plain request (steel quote levelling, a leftover from the A1 script; 1 route call, USD 0.00024885) and sent one empty request (400, no call). No run was started for it.

## HTTP requests and responses (verbatim)

`POST /api/route` -> 200

```json
request: {"text": "Please check the submitted programme for missing logic and open ends before it goes to the client"}
response: {"route_id": "rt-20403acffe99", "tool_id": "planner.programme-quality-check", "department": "planner", "reason": "This tool is designed to inspect a submitted programme for missing logic and open ends."}
```

`POST /api/route` -> 200

```json
request: {"text": "Level the supplier quotes for the steel package like for like and price the gaps"}
response: {"route_id": "rt-42c323a1a6c8", "tool_id": "buyer.quote-levelling", "department": "buyer", "reason": "The request involves a like-for-like comparison of supplier quotes, which is the exact purpose of the Quote levelling tool."}
```

`POST /api/route` -> 400

```json
request: {"text": ""}
response: {"detail": "text is required"}
```

`POST /api/runs` -> 201

```json
request: {"tool_id": "planner.programme-quality-check", "route_id": "rt-20403acffe99", "inputs": {}}
response: {"run_id": "e4ece3e856bb"}
```

`POST /api/runs/e4ece3e856bb/signoff` -> 200

```json
request: {"choice": "Confirm thresholds", "note": ""}
response: {"ok": true}
```

`POST /api/runs/e4ece3e856bb/signoff` -> 200

```json
request: {"choice": "Return", "note": ""}
response: {"ok": true}
```

## Run e4ece3e856bb (planner.programme-quality-check): done, 11 findings

Route row linked to the run (store `routes`, read after the run): route_id `rt-20403acffe99`, source `model`, reason:

  > This tool is designed to inspect a submitted programme for missing logic and open ends.

That reason is passed as `route_reason` in the data of both the coordinator handover and the department handover (engine/coordinator.py `handover`).

Handovers (verbatim, as stored and streamed):

- seq 3 from `coordinator` to `department:planner`:

  > Please check the submitted programme for missing logic and open ends before it goes to the client. This request should be handled by the Planner department and signed off by the designated person in that department.

- seq 5 from `department:planner` to `step:get-data`:

  > Running tool planner.programme-quality-check, starting with the step "Get data (agent)," which will check for available data related to the submitted programme. The Planner will sign off at the end of the process.

## Guard record (store `handover_notes`, not on the wire)

```json
[
 {
  "run_id": "e4ece3e856bb",
  "seq": 5,
  "src": "department:planner",
  "dst": "step:get-data",
  "fallback": false,
  "rejected": "planner.programme-quality-check runs, starting with the Get data (agent) step, which will check for the completeness and accuracy of the submitted programme data. The Planner will sign off on this step.",
  "reason": "puts the sign-off on this step or now ('sign off on this step'); sign-off happens at the end of the run",
  "retried": true,
  "retry_rejected": null,
  "retry_reason": null
 }
]
```

- Guard: the department's first draft said 'The Planner will sign off on this step.' The new sign-off timing check rejected it; the one retry passed ('The Planner will sign off at the end of the process.'), so no canned fallback. Coordinator draft passed first time.
- Read by hand: the department text paraphrases the route reason ('check for available data related to the submitted programme') rather than quoting it; the coordinator text repeats the plain request. No figures, dates or claimed results in either handover.

## Cost lines (cost log, phase A3)

```
{"completion_tokens": 32, "department": "coordinator", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "coordinator.route", "prompt_tokens": 1501, "tokens": 1533, "tool_id": "coordinator", "ts": "2026-12-05T00:22:03", "usd": 0.00024435}
{"completion_tokens": 40, "department": "coordinator", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "coordinator.route", "prompt_tokens": 1499, "tokens": 1539, "tool_id": "coordinator", "ts": "2026-12-05T00:22:04", "usd": 0.00024885}
{"completion_tokens": 38, "department": "coordinator", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "coordinator.handover", "prompt_tokens": 269, "tokens": 307, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:05", "usd": 6.315e-05}
{"completion_tokens": 40, "department": "planner", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "planner.handover", "prompt_tokens": 770, "tokens": 810, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:06", "usd": 0.0001395}
{"completion_tokens": 42, "department": "planner", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "planner.handover", "prompt_tokens": 870, "tokens": 912, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:07", "usd": 0.0001557}
{"completion_tokens": 65, "department": "planner", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "programme-quality-check.get-data", "prompt_tokens": 275, "tokens": 340, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:09", "usd": 8.025e-05}
{"completion_tokens": 114, "department": "planner", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "programme-quality-check.study", "prompt_tokens": 322, "tokens": 436, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:11", "usd": 0.0001167}
{"completion_tokens": 434, "department": "planner", "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "night": "2026-12-04", "phase": "A3", "prompt": "programme-quality-check.check", "prompt_tokens": 1133, "tokens": 1567, "tool_id": "planner.programme-quality-check", "ts": "2026-12-05T00:22:16", "usd": 0.00043035}
```
