<!-- live-run: {"calls": 3, "cost_usd": 0.003107, "date": "2026-12-05T06:16:26", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "a7b27c259f70", "status": "done", "tag": "fallback2", "tool_id": "planner.monthly-update-review", "unsupported": []} -->
# planner.monthly-update-review (fallback2): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `a7b27c259f70`, started 2026-12-05T06:16:26 (Europe/Berlin box time)
- cost: USD 0.003107 over 3 model call(s); item F
- run status: done
- sign-off answers given: signoff=Sign off, pm_ack=Acknowledge
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (narrative): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

```text
{"files":["rev02 logic", "rev03 progress", "rev04 progress"],"data_dates":{"rev03_data_date":"2026-04-03","rev04_data_date":"2026-05-01"},"missing":["rev01 logic", "rev01 progress", "rev02 progress", "rev03 baseline", "rev04 baseline", "rev01 baseline"]}
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
{"changes":{"only_in_one_file":[],"likely_key_date_milestones":["2026-05-29"],"out_of_sequence_progress":[]},"requests":["retained logic versus progress override when out-of-sequence progress exists","sectional-completion milestone if not marked"]}
```

## 3. prompt `narrative`

draft-level figure check (not the engine verdict): none

```text
The forecast finish this month is 2026-06-08 and last month was 2026-06-01, with a slip of 7 calendar days and 5 working days. The margin to the key date 2026-05-29 is -10 calendar days. The driving path includes A005, A007, A010, A011, and MS12, with the largest slip on A005 of 7 calendar days. Most of the new slip sits in 1.2 Civils. The earned time measures are SPI(t) of 0.79 and SV(t) of -9.5 working days, which are not a finish forecast. This comparison is not a determination of entitlement.
```
