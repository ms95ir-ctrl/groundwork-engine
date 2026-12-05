<!-- live-run: {"calls": 2, "cost_usd": 0.001439, "date": "2026-12-05T05:56:59", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "2c494df88447", "status": "done", "tag": "fallback1", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `2c494df88447`, started 2026-12-05T05:56:59 (Europe/Berlin box time)
- cost: USD 0.001439 over 2 model call(s); item F
- run status: done
- sign-off answers given: confirm_assignments=Confirm assignments, site_manager_signs=Sign look-ahead as working list
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft_note): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `study`

draft-level figure check (not the engine verdict): none

```text
No crew: none
No material: none
Started before the data date: id A005, name Inlet chamber walls, early start 2026-04-23, material Formwork, ready-mix
Crew on two activities: crew Concrete, id A005, early start 2026-04-23, id A009, early start 2026-05-13, crew MEICA, id A008, early start 2026-05-04, id A007, early start 2026-05-13
Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
There are 5 activities in the window, of which 4 are critical. 
Critical (copy ids as given): ["A005", "A007", "A009", "A010"]
Crew loading for the weeks: 
W1: Concrete, 5 crew-days, capacity 4, flag: OVER
W1: MEICA, 4 crew-days, capacity 4, flag: ok
W2: Concrete, 5 crew-days, capacity 4, flag: OVER
W2: MEICA, 2 crew-days, capacity 4, flag: ok
W3: MEICA, 4 crew-days, capacity 4, flag: ok
W3: Concrete, 3 crew-days, capacity 4, flag: ok
W3: Electrical, 2 crew-days, capacity 4, flag: ok
Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
This look-ahead does not change the master programme.
```
