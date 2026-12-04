<!-- live-run: {"calls": 2, "cost_usd": 0.000194, "date": "2026-12-04T23:11:36", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "e6181dd53978", "status": "done", "tag": "", "tool_id": "site-gate.labour-and-plant-records", "unsupported": ["120"]} -->
# site-gate.labour-and-plant-records: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `e6181dd53978`, started 2026-12-04T23:11:36 (Europe/Berlin box time)
- cost: USD 0.000194 over 2 model call(s); item B1
- run status: done
- sign-off answers given: signoff=confirm
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 120
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft): verified=true unsupported_figures=[] retried=false
- real hit (draft-level, counted): [120]. The model summed 110 + 10 itself; that step's data held only 110 and 10. The engine verdict above says none because code computes the same weekly plant total 120 in an earlier step and the engine counts earlier results as sources. Fixed in run 2 (`site-gate.labour-and-plant-records.run2.md`, no total written).

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `labour_study`

draft-level figure check (not the engine verdict): none

```text
There are no rows with missing hours in the data provided. Therefore, there are no questions to address regarding missing hours.
```

## 2. prompt `labour_flags`

draft-level figure check (not the engine verdict): 120

```text
Here are the details regarding the flags from the Daily Site Reporting:

1. **Idle and Delay Hours Match This Week**:
   - The idle hours and delay hours for this week are both reported as 10. This means that the hours spent due to idleness and those due to delays are equal, allowing us to see both figures clearly.

2. **Register Agrees with Weekly Progress Totals**:
   - The weekly reporting shows a total of 1184 hours for labour and a total of 120 hours for plant, which includes 110 hours of operation and 10 hours of idleness. This confirms that our registers align with the total progress recorded for this week.

Additionally, the report indicates there were 148 people days logged for the week, with 10 hours of plant downtime and 110 hours of active operation. 

Please note that confirming these figures does not authorize payroll or issue any formal notices.
```
