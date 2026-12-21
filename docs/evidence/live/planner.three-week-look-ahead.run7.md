<!-- live-run: {"calls": 2, "cost_usd": 0.000668, "date": "2026-12-05T00:54:10", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "144849de690a", "status": "done", "tag": "run7", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run7): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `144849de690a`, started 2026-12-05T00:54:10 (Europe/Berlin box time)
- cost: USD 0.000668 over 2 model call(s); item B2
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
Started before the data date: none  
Crew on two activities: MEICA: A008, A007  
Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
There are 5 activities in the window, and the critical activities are: A005, A007, A009, A010.

Crew loading by week is as follows:

W1:
- Crew: Concrete
  - Crew-days: 5
  - Capacity: 4
  - Flag: OVER 
- Crew: MEICA
  - Crew-days: 4
  - Capacity: 4
  - Flag: ok 

W2:
- Crew: Concrete
  - Crew-days: 5
  - Capacity: 4
  - Flag: OVER 
- Crew: MEICA
  - Crew-days: 2
  - Capacity: 4
  - Flag: ok 

W3:
- Crew: MEICA
  - Crew-days: 4
  - Capacity: 4
  - Flag: ok 
- Crew: Concrete
  - Crew-days: 3
  - Capacity: 4
  - Flag: ok 
- Crew: Electrical
  - Crew-days: 2
  - Capacity: 4
  - Flag: ok 

This look-ahead does not change the master programme.

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```
