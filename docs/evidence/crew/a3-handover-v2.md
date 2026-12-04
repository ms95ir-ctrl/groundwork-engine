# A3 agent handovers: live transcript v2 (tightened department prompt)

Recorded 4 Dec 2026, 23:17-23:18 Europe/Berlin (CET), seat/platform/engine 5c9f715 (engine 4f1ce1e + the A3 prompt change), `GW_LIVE=1 GW_PHASE=A3 GW_PHASE_CAP_USD=0.10`, through the HTTP API (FastAPI TestClient, `sync=True`). Script: a capture script outside the repo; key from the environment only (not shown, not stored). Synthetic demo data only (the tool's bundled sample files). Sign-offs answered with the demo default choice.

Model: `openrouter/openai/gpt-4o-mini`. Live calls: 5. Tokens: 3079. USD: 0.00082545.

## HTTP requests and responses (verbatim)

`POST /api/runs` -> 201

```json
request: {"tool_id": "planner.programme-quality-check", "inputs": {}}
response: {"run_id": "826f9aedc6d9"}
```

`POST /api/runs/826f9aedc6d9/signoff` -> 200

```json
request: {"choice": "Confirm thresholds", "note": ""}
response: {"ok": true}
```

`POST /api/runs/826f9aedc6d9/signoff` -> 200

```json
request: {"choice": "Return", "note": ""}
response: {"ok": true}
```

## Run 826f9aedc6d9 (planner.programme-quality-check): done, 11 findings

Event sequence:

```
run.started > node.status(coordinator:running) > agent.handover > node.status(coordinator:done) > agent.handover > node.status(department:planner:running) > step.started > node.status(step:get-data:running) > agent.message > step.finished > node.status(step:get-data:done) > step.started > node.status(step:normalise:running) > code.result > step.finished > node.status(step:normalise:done) > step.started > node.status(step:study:running) > agent.message > step.finished > node.status(step:study:done) > step.started > node.status(step:thresholds:running) > node.status(step:thresholds:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:thresholds:done) > node.status(department:planner:running) > step.started > node.status(step:calculate:running) > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > code.result > step.finished > node.status(step:calculate:done) > step.started > node.status(step:check:running) > agent.message > step.finished > node.status(step:check:done) > step.started > node.status(step:output:running) > code.result > step.finished > node.status(step:output:done) > step.started > node.status(step:display:running) > code.result > step.finished > node.status(step:display:done) > step.started > node.status(step:signoff:running) > node.status(step:signoff:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:signoff:done) > node.status(department:planner:running) > step.started > node.status(step:record:running) > code.result > step.finished > node.status(step:record:done) > node.status(department:planner:done) > run.finished
```

Handover and agent messages (verbatim, as stored and streamed):

- seq 3 `agent.handover` from `coordinator` to `department:planner`:

  > Please proceed with the Programme quality check for the submitted programme, ensuring that any missing logic, open ends, odd constraints, and unrealistic durations are reviewed. This request is to be signed off by the Planner.

- seq 5 `agent.handover` from `department:planner` to `step:get-data`:

  > Planner takes planner.programme-quality-check: starting with Get data (agent). The tool's job: a reviewer inspects a submitted programme for missing logic, open ends, odd constraints and unrealistic durations, then decides what to return to the planner. Planner signs off.

- seq 9 `agent.message` actor `Planner` step `get-data` verified=True unsupported_figures=[]:

  > I was given the programme file "northgate-submitted-quality.csv" which contains 15 activities and 17 relationships. The contract completion date supplied is 2026-05-29, and the threshold set in force is default.

- seq 19 `agent.message` actor `Planner` step `study` verified=True unsupported_figures=[]:

  > - Watch for the several calendars indicating operational days from Monday to Friday, excluding holidays.  
  > - Be aware of constraints that resemble contractual obligations, such as A010 MSO dated 2026-07-13 and MS12 FNLT dated 2026-05-29.  
  > - Note the absence of a resource table in the CSV file.  
  > - Look out for constructs that have been ignored, including various file formats like P6 XML, MSPDI, MPP, and Asta.

- seq 49 `agent.message` actor `Planner` step `check` verified=True unsupported_figures=[]:

  > Return Comment List:
  > 
  > 1. For activity IDs A014 and A015: "2 of 15 incomplete activities (13.3%) miss a predecessor (1) or a successor (2); limit 5%. Natural open start A001 and natural open finish MS12 are excluded."
  > 2. For activity IDs A014 and A015: "2 activities have no successor although they are not the project finish: A014, A015."
  > 3. For activity IDs A005→A007: "1 relationship has a lead (negative lag); limit 0. A005 SS-2 A007."
  > 4. For activity IDs A004→A006: "1 of 17 relationships (5.9%) have a lag, 0 of them longer than 44 working days; limit 5%. A004 FS+30 A006."
  > 5. For activity IDs A010 and MS12: "2 hard constraints (1 looks contractual: MS12; 1 does not: A010 MS 2026-07-13). Non-contractual hard constraints are 6.7% of incomplete activities; limit 5%."
  > 6. For activity IDs A013, A014, and A015: "3 of 15 incomplete activities (20%) have total float above 44 working days; limit 5%. A013 TF=54; A014 TF=104; A015 TF=88."
  > 7. For activity IDs A001, A002, A003, A004, A005, A006, A008, A009, A010, A011, and MS12: "11 incomplete activities have negative total float: A001 TF=-42; A002 TF=-42; A003 TF=-42; A004 TF=-42; A005 TF=-42; A006 TF=-20; A008 TF=-19; A009 TF=-42; A010 TF=-43; A011 TF=-43; MS12 TF=-43."
  > 8. For activity ID A005: "1 activity (6.7%) has a duration above 44 working days; limit 5%. A005 60 wd."
  > 9. For activity ID A001: "Adding 10 working days to A001 moved the project finish from 2026-07-29 to 2026-07-29 (0 working days; the path does not carry the delay through). The Must-Start-On on A010 pins the remaining dates, so a delay upstream of that constraint does not move the finish — which is the point of the test."
  > 
  > Scheduling code is our own and not verified against P6.

Agent step verdicts (GET /api/runs/{id}):

| step | kind | status | verified | unsupported_figures | retried |
|---|---|---|---|---|---|
| get-data | agent | done | True | [] | False |
| normalise | code | done | None | None | None |
| study | agent | done | True | [] | False |
| thresholds | human | done | None | None | None |
| calculate | code | done | None | None | None |
| check | agent | done | True | [] | False |
| output | code | done | None | None | None |
| display | code | done | None | None | None |
| signoff | human | done | None | None | None |
| record | code | done | None | None | None |

## Model calls (cost log, this phase only)

| ts (CET) | prompt | tool_id | tokens | usd |
|---|---|---|---|---|
| 23:17:54 | coordinator.handover | planner.programme-quality-check | 252 | 0.00005625 |
| 23:17:55 | planner.handover | planner.programme-quality-check | 736 | 0.00015000 |
| 23:17:57 | programme-quality-check.get-data | planner.programme-quality-check | 216 | 0.00005355 |
| 23:17:59 | programme-quality-check.study | planner.programme-quality-check | 317 | 0.00009300 |
| 23:18:06 | programme-quality-check.check | planner.programme-quality-check | 1558 | 0.00047265 |

Total: 5 calls, 3079 tokens, USD 0.00082545.

## Figure rule check (rule 2)

`lib.common.unsupported_figures` over every route reason (against its request) and every handover text: no unsupported figures. Agent-step messages carry the engine's own C1 verdict above (verified against the step's own inputs).

## Notes

- v1 is kept unchanged in `a3-handover.md` (B2 style: both runs kept). The change: the department call now gets the tool's purpose, the first step and the step list, NOT the coordinator's message. Its task says to name the tool and step, say what the step checks and who signs off, and not repeat the coordinator. A live text that repeats the coordinator (contains it, or reuses 60% or more of its content words) or has any digit is replaced by the canned text.
- **Result of this run: the department message is the canned text, not the model's.** Both live calls were made (2 handover lines below). The model's department text was rejected by the guard and not stored, so its wording is not available. The likely cause is the repeat test: this time the coordinator's message itself quoted the tool's purpose (missing logic, open ends, odd constraints, unrealistic durations), so any department text naming what the step checks shares most of those words. The two texts differ and the department one adds the tool id, the first step and the sign-off, which is the brief's aim. But the live wording was lost.
- Possible next step, not done here: leave the tool's purpose words out of the overlap test, and keep a rejected draft somewhere a transcript can show it (not on the event, whose shape is fixed). Then make one more live run.
- The cost log is shared with the other worker's B1 calls; only `phase == "A3"` lines from this run count here.

## Code version note (added 4 Dec, 23:30 CET)

Not recorded at 225a757: v2 ran on seat/platform/engine 5c9f715 (engine 4f1ce1e plus the first department-prompt change), as its header says. Against 225a757, the same file check applies:
Checked with `git diff 225a757 2b316f1 -- <file>`: `engine/runner.py`, `engine/departments.py` and `config/departments/` are unchanged. `engine/coordinator.py` changed in 5c9f715, 1e9e514 and f75d7aa, all in the A3 department handover: new task text, no coordinator message in its data, route reason added, the repeat and digit guards, and handover_notes. `route()`, the canned pick, `COORDINATOR_SYSTEM` and the coordinator handover task are byte-identical. `models/llm.py` changed only in f75d7aa (totals count live lines only) and 2b316f1 (closed stderr ignored), neither of which changes what is sent to the model. Since v2, 1e9e514 and f75d7aa changed the repeat test that rejected v2's department text.
