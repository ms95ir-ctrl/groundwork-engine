<!-- live-run: {"calls": 2, "cost_usd": 0.000643, "date": "2026-12-05T01:16:58", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "c554286789c3", "status": "done", "tag": "run8", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run8): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `c554286789c3`, started 2026-12-05T01:16:58 (Europe/Berlin box time)
- cost: USD 0.000643 over 2 model call(s); item B2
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
Started before the data date: A005, Inlet chamber walls, 2026-04-23, Formwork, ready-mix  
Crew on two activities: Concrete: A005, 2026-04-23; A009, 2026-05-13; MEICA: A008, 2026-05-04; A007, 2026-05-13  
Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
There are 5 activities in the window, with 4 being critical: A005 (Inlet chamber walls), A007 (Install inlet MEICA), A009 (Cast wet well roof), and A010 (Electrical and ICA).

The following crew weeks are identified as OVER:

- W1: Concrete, crew-days: 5, assumed capacity: 4, flag: OVER
- W2: Concrete, crew-days: 5, assumed capacity: 4, flag: OVER

This look-ahead does not change the master programme.
```
