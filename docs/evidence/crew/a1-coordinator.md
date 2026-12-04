# A1 Coordinator routing: live transcript

Recorded 4 Dec 2026, 23:09-23:09 Europe/Berlin (CET), engine 225a757 (integration/next), `GW_LIVE=1 GW_PHASE=A1 GW_PHASE_CAP_USD=0.10`, through the HTTP API (FastAPI TestClient, `sync=True`). Script: a capture script outside the repo; key from the environment only (not shown, not stored). Synthetic demo data only (the tool's bundled sample files). Sign-offs answered with the demo default choice.

Model: `openrouter/openai/gpt-4o-mini`. Live calls: 8. Tokens: 7575. USD: 0.00151740.

## HTTP requests and responses (verbatim)

`POST /api/route` -> 200

```json
request: {"text": "Please check the submitted programme for missing logic and open ends before it goes to the client"}
response: {"route_id": "rt-6150e041bf14", "tool_id": "planner.programme-quality-check", "department": "planner", "reason": "The request is to inspect a submitted programme for missing logic and open ends."}
```

`POST /api/route` -> 200

```json
request: {"text": "Level the supplier quotes for the steel package like for like and price the gaps"}
response: {"route_id": "rt-480564a1fd91", "tool_id": "buyer.quote-levelling", "department": "buyer", "reason": "The request is for leveling supplier quotes like-for-like, which matches the purpose of the Quote levelling tool."}
```

`POST /api/route` -> 200

```json
request: {"text": "Book a table for dinner on Friday"}
response: {"route_id": "rt-ca4526be5954", "tool_id": null, "department": null, "reason": "No tool fits the request to book a table for dinner."}
```

`POST /api/runs` -> 201

```json
request: {"tool_id": "planner.programme-quality-check", "route_id": "rt-6150e041bf14", "inputs": {}}
response: {"run_id": "70eaeb380af3"}
```

`POST /api/runs/70eaeb380af3/signoff` -> 200

```json
request: {"choice": "Confirm thresholds", "note": ""}
response: {"ok": true}
```

`POST /api/runs/70eaeb380af3/signoff` -> 200

```json
request: {"choice": "Return", "note": ""}
response: {"ok": true}
```

## Run 70eaeb380af3 (planner.programme-quality-check): done, 11 findings

Event sequence:

```
run.started > node.status(coordinator:running) > agent.handover > node.status(coordinator:done) > agent.handover > node.status(department:planner:running) > step.started > node.status(step:get-data:running) > agent.message > step.finished > node.status(step:get-data:done) > step.started > node.status(step:normalise:running) > code.result > step.finished > node.status(step:normalise:done) > step.started > node.status(step:study:running) > agent.message > step.finished > node.status(step:study:done) > step.started > node.status(step:thresholds:running) > node.status(step:thresholds:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:thresholds:done) > node.status(department:planner:running) > step.started > node.status(step:calculate:running) > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > finding.created > code.result > step.finished > node.status(step:calculate:done) > step.started > node.status(step:check:running) > agent.message > step.finished > node.status(step:check:done) > step.started > node.status(step:output:running) > code.result > step.finished > node.status(step:output:done) > step.started > node.status(step:display:running) > code.result > step.finished > node.status(step:display:done) > step.started > node.status(step:signoff:running) > node.status(step:signoff:waiting) > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status(step:signoff:done) > node.status(department:planner:running) > step.started > node.status(step:record:running) > code.result > step.finished > node.status(step:record:done) > node.status(department:planner:done) > run.finished
```

Handover and agent messages (verbatim, as stored and streamed):

- seq 3 `agent.handover` from `coordinator` to `department:planner`:

  > Please check the submitted programme for missing logic and open ends before it goes to the client. This request is to be signed off by the Planner department.

- seq 5 `agent.handover` from `department:planner` to `step:get-data`:

  > I will use the planner.programme-quality-check tool because it ensures that the submitted programme is free from missing logic and open ends before it is shared with the client. Please check the submitted programme for missing logic and open ends before it goes to the client. This request is to be signed off by the Planner department.

- seq 9 `agent.message` actor `Planner` step `get-data` verified=True unsupported_figures=[]:

  > I was given the programme file named "northgate-submitted-quality.csv" with 15 activities and 17 relationships. The contract completion date supplied is 2026-05-29, and the default threshold set is in force.

- seq 19 `agent.message` actor `Planner` step `study` verified=True unsupported_figures=[]:

  > - Several calendars are present, limiting the working days to Monday to Friday with no holidays.
  > - Constraints appear to have a contractual nature, highlighting specific dates.
  > - A resource table is missing from the provided CSV file.
  > - Certain constructs have been ignored in the data handling.

- seq 49 `agent.message` actor `Planner` step `check` verified=True unsupported_figures=[]:

  > 1. **Missing logic**: For activities A014 and A015, "2 of 15 incomplete activities (13.3%) miss a predecessor (1) or a successor (2); limit 5%. Natural open start A001 and natural open finish MS12 are excluded."
  > 
  > 2. **Open ends (not the project finish)**: For activities A014 and A015, "2 activities have no successor although they are not the project finish."
  > 
  > 3. **Leads (negative lags)**: For the relationship A005→A007, "1 relationship has a lead (negative lag); limit 0."
  > 
  > 4. **Lags**: For the relationship A004→A006, "1 of 17 relationships (5.9%) have a lag, 0 of them longer than 44 working days; limit 5%."
  > 
  > 5. **Hard constraints (non-contractual share)**: For activities A010 and MS12, "2 hard constraints (1 looks contractual: MS12; 1 does not: A010 MS 2026-07-13). Non-contractual hard constraints are 6.7% of incomplete activities; limit 5%."
  > 
  > 6. **High total float**: For activities A013, A014, and A015, "3 of 15 incomplete activities (20%) have total float above 44 working days; limit 5%. A013 TF=54; A014 TF=104; A015 TF=88."
  > 
  > 7. **Negative total float**: For activities A001, A002, A003, A004, A005, A006, A008, A009, A010, A011, and MS12, "11 incomplete activities have negative total float: A001 TF=-42; A002 TF=-42; A003 TF=-42; A004 TF=-42; A005 TF=-42; A006 TF=-20; A008 TF=-19; A009 TF=-42; A010 TF=-43; A011 TF=-43; MS12 TF=-43."
  > 
  > 8. **High duration**: For activity A005, "1 activity (6.7%) has a duration above 44 working days; limit 5%. A005 60 wd."
  > 
  > 9. **Critical path test**: For activity A001, "Adding 10 working days to A001 moved the project finish from 2026-07-29 to 2026-07-29 (0 working days; the path does not carry the delay through). The Must-Start-On on A010 pins the remaining dates, so a delay upstream of that constraint does not move the finish — which is the point of the test."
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
| 23:09:15 | coordinator.route | coordinator | 1532 | 0.00024375 |
| 23:09:16 | coordinator.route | coordinator | 1537 | 0.00024765 |
| 23:09:17 | coordinator.route | coordinator | 1514 | 0.00023745 |
| 23:09:18 | coordinator.handover | planner.programme-quality-check | 274 | 0.00005460 |
| 23:09:19 | planner.handover | planner.programme-quality-check | 644 | 0.00012495 |
| 23:09:21 | programme-quality-check.get-data | planner.programme-quality-check | 216 | 0.00005355 |
| 23:09:22 | programme-quality-check.study | planner.programme-quality-check | 270 | 0.00006480 |
| 23:09:30 | programme-quality-check.check | planner.programme-quality-check | 1588 | 0.00049065 |

Total: 8 calls, 7575 tokens, USD 0.00151740.

## Figure rule check (rule 2)

`lib.common.unsupported_figures` over every route reason (against its request) and every handover text: no unsupported figures. Agent-step messages carry the engine's own C1 verdict above (verified against the step's own inputs).

## Notes

- 3 routing requests: 2 matched (programme-quality-check, quote-levelling), 1 no-match (`tool_id: null`). The first was confirmed with `route_id` and run to the end; its two run-start handovers (A3) were also live, in the same phase.
- The cost log is shared: a second worker's B1 calls (phase `B1`) ran at the same minutes and are excluded here; only `phase == "A1"` lines count.
- Routing calls are logged with `tool_id: "coordinator"` (no tool is chosen yet); handover and step calls carry the run's tool id.

## Code version note (added 4 Dec, 23:30 CET)

Recorded at engine 225a757.
Checked with `git diff 225a757 2b316f1 -- <file>`: `engine/runner.py`, `engine/departments.py` and `config/departments/` are unchanged. `engine/coordinator.py` changed in 5c9f715, 1e9e514 and f75d7aa, all in the A3 department handover: new task text, no coordinator message in its data, route reason added, the repeat and digit guards, and handover_notes. `route()`, the canned pick, `COORDINATOR_SYSTEM` and the coordinator handover task are byte-identical. `models/llm.py` changed only in f75d7aa (totals count live lines only) and 2b316f1 (closed stderr ignored), neither of which changes what is sent to the model. For this A1 transcript: the routing calls would be the same today; the two run-start handovers in it came from the v1 department handover, which has since changed (see a3-handover-v3.md).
