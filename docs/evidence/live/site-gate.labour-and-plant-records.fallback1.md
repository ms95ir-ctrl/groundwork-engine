<!-- live-run: {"calls": 2, "cost_usd": 0.0007, "date": "2026-12-05T05:57:15", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "28f2a9ea645c", "status": "done", "tag": "fallback1", "tool_id": "site-gate.labour-and-plant-records", "unsupported": []} -->
# site-gate.labour-and-plant-records (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `28f2a9ea645c`, started 2026-12-05T05:57:15 (Europe/Berlin box time)
- cost: USD 0.000700 over 2 model call(s); item F
- run status: done
- sign-off answers given: signoff=confirm
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `labour_study`

draft-level figure check (not the engine verdict): none

```text
There are no rows with missing hours as "rows_missing_hours" is an empty list.
```

## 2. prompt `labour_flags`

draft-level figure check (not the engine verdict): none

```text
The delay hours are 10. 
The plant idle hours are 10. 
There are 148 people days. 
The plant operating hours are 110. 
The week hours are 1184. 

There are flags to report. 
One flag has a code of idle_delay_match, a severity of info and a title of Idle and delay hours match this week. 
Its detail is 10 = 10. Both stay visible. 
Another flag has a code of agrees_with_weekly, a severity of info and a title of Register agrees with weekly progress totals. 
Its detail is Labour 1184 h and plant 110 + 10 h. 

There are rates to report for this week. 
One rate is for Rebar soffit Shaft 4 with hours of 400, a qty of 60.4, a rate of 6.62 and a unit of m2. 
Another rate is for Pipe jacking Drive 4 with hours of 320, a qty of 49.2, a rate of 6.50 and a unit of m. 
A third rate is for Concrete Column A1 with hours of 464, a qty of 80, a rate of 5.80 and a unit of m3.
```
