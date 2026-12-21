# A3 agent handovers: live transcript

Recorded 4 Dec 2026, 23:09-23:10 Europe/Berlin (CET), engine 225a757 (integration/next), `GW_LIVE=1 GW_PHASE=A3 GW_PHASE_CAP_USD=0.10`, through the HTTP API (FastAPI TestClient, `sync=True`). Script: a capture script outside the repo; key from the environment only (not shown, not stored). Synthetic demo data only (the tool's bundled sample files). Sign-offs answered with the demo default choice.

Model: `openrouter/openai/gpt-4o-mini`. Live calls: 5. Tokens: 2846. USD: 0.00071760.

## HTTP requests and responses (verbatim)

`POST /api/runs` -> 201

```json
request: {"tool_id": "planner.programme-quality-check", "inputs": {}}
response: {"run_id": "d00be431fe52"}
```

`POST /api/runs/d00be431fe52/signoff` -> 200

```json
request: {"choice": "Confirm thresholds", "note": ""}
response: {"ok": true}
```

`POST /api/runs/d00be431fe52/signoff` -> 200

```json
request: {"choice": "Return", "note": ""}
response: {"ok": true}
```

## Run d00be431fe52 (planner.programme-quality-check): done, 11 findings

Event sequence:

```
run.started > node.status(coordinator:running) > agent.handover > node.status(coordinator:done) > agent.handover > node.status(department:planner:running) > step.started > node.status(step:get-data:running) > agent.message > step.finished > node.status(step:get-data:done) > step.started > node.status(step:normalise:running) > code.result > step.finished > node.status(step:normalise:done) > step.started > node.status(step:study:running) > agent.message > step.finished > node.status(step:study:done) > step.started > node.status(step:thresholds:running) > node.status(step:thresholds:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:thresholds:done) > node.status(department:planner:running) > step.started > node.status(step:calculate:running) > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > code.result > step.finished > node.status(step:calculate:done) > step.started > node.status(step:check:running) > agent.message > step.finished > node.status(step:check:done) > step.started > node.status(step:output:running) > code.result > step.finished > node.status(step:output:done) > step.started > node.status(step:display:running) > code.result > step.finished > node.status(step:display:done) > step.started > node.status(step:signoff:running) > node.status(step:signoff:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:signoff:done) > node.status(department:planner:running) > step.started > node.status(step:record:running) > code.result > step.finished > node.status(step:record:done) > node.status(department:planner:done) > run.finished
```

Handover and agent messages (verbatim, as stored and streamed):

- seq 3 `agent.handover` from `coordinator` to `department:planner`:

  > Please proceed with the Programme quality check. The Planner department will conduct the inspection, and it will be signed off by the Planner.

- seq 5 `agent.handover` from `department:planner` to `step:get-data`:

  > I'll initiate the planner.programme-quality-check tool because it is essential for inspecting the programme for any missing logic and ensuring a solid foundation before moving forward. Please proceed with the Programme quality check. The Planner department will conduct the inspection, and it will be signed off by the Planner.

- seq 9 `agent.message` actor `Planner` step `get-data` verified=True unsupported_figures=[]:

  > I was given the programme file "northgate-submitted-quality.csv" which contains 15 activities and 17 relationships. The contract completion date provided is 2026-05-29, and the default threshold set is in force.

- seq 19 `agent.message` actor `Planner` step `study` verified=True unsupported_figures=[]:

  > - Several calendars are present, with a specific focus on Monday to Friday workdays and no holidays.
  > - Constraints appear to be contractual, notably A010 MSO 2026-07-13 and MS12 FNLT 2026-05-29.
  > - There is a missing resource table in the CSV file.
  > - Certain constructs have been ignored, including P6 XML, MSPDI, MPP, and Asta files; an XER or CSV export is required.

- seq 49 `agent.message` actor `Planner` step `check` verified=True unsupported_figures=[]:

  > 1. 2 of 15 incomplete activities (13.3%) miss a predecessor (1) or a successor (2); limit 5%. Activities A014, A015.  
  > 2. 2 activities have no successor although they are not the project finish: A014, A015.  
  > 3. 1 relationship has a lead (negative lag); limit 0. A005 SS-2 A007.  
  > 4. 1 of 17 relationships (5.9%) have a lag, 0 of them longer than 44 working days; limit 5%. A004 FS+30 A006.  
  > 5. 2 hard constraints (1 looks contractual: MS12; 1 does not: A010 MS 2026-07-13). Non-contractual hard constraints are 6.7% of incomplete activities; limit 5%.  
  > 6. 3 of 15 incomplete activities (20%) have total float above 44 working days; limit 5%. A013 TF=54; A014 TF=104; A015 TF=88.  
  > 7. 11 incomplete activities have negative total float: A001 TF=-42; A002 TF=-42; A003 TF=-42; A004 TF=-42; A005 TF=-42; A006 TF=-20; A008 TF=-19; A009 TF=-42; A010 TF=-43; A011 TF=-43; MS12 TF=-43.  
  > 8. 1 activity (6.7%) has a duration above 44 working days; limit 5%. A005 60 wd.  
  > 9. Adding 10 working days to A001 moved the project finish from 2026-07-29 to 2026-07-29 (0 working days; the path does not carry the delay through). The Must-Start-On on A010 pins the remaining dates, so a delay upstream of that constraint does not move the finish — which is the point of the test.  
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
| 23:09:48 | coordinator.handover | planner.programme-quality-check | 237 | 0.00004725 |
| 23:09:51 | planner.handover | planner.programme-quality-check | 633 | 0.00012015 |
| 23:09:53 | programme-quality-check.get-data | planner.programme-quality-check | 216 | 0.00005355 |
| 23:09:55 | programme-quality-check.study | planner.programme-quality-check | 313 | 0.00009060 |
| 23:10:02 | programme-quality-check.check | planner.programme-quality-check | 1447 | 0.00040605 |

Total: 5 calls, 2846 tokens, USD 0.00071760.

## Figure rule check (rule 2)

`lib.common.unsupported_figures` over every route reason (against its request) and every handover text: no unsupported figures. Agent-step messages carry the engine's own C1 verdict above (verified against the step's own inputs).

## Notes

- One run of planner.programme-quality-check picked by hand (`tool_id`, no route), so the coordinator handover has no route reason to pass on.
- Quality caveat, not a rule break: the department handover repeats the coordinator's sentence after its own; worth tightening the handover prompt (ask for one new sentence) before the demo.
- The cost log is shared with a second worker's B1 calls at the same minutes; only `phase == "A3"` lines count here.

## Code version note (added 4 Dec, 23:30 CET)

Recorded at engine 225a757 (v1).
Checked with `git diff 225a757 2b316f1 -- <file>`: `engine/runner.py`, `engine/departments.py` and `config/departments/` are unchanged. `engine/coordinator.py` changed in 5c9f715, 1e9e514 and f75d7aa, all in the A3 department handover: new task text, no coordinator message in its data, route reason added, the repeat and digit guards, and handover_notes. `route()`, the canned pick, `COORDINATOR_SYSTEM` and the coordinator handover task are byte-identical. `models/llm.py` changed only in f75d7aa (totals count live lines only) and 2b316f1 (closed stderr ignored), neither of which changes what is sent to the model. So this v1 department message (which repeated the coordinator word for word, because the coordinator message was in its data) is NOT what the current code does.
