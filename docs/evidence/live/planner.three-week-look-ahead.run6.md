<!-- live-run: {"calls": 2, "cost_usd": 0.000695, "date": "2026-12-05T00:37:31", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "cb69ba0b89ae", "status": "done", "tag": "run6", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run6): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `cb69ba0b89ae`, started 2026-12-05T00:37:31 (Europe/Berlin box time)
- cost: USD 0.000695 over 2 model call(s); item B2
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
"No crew: not given"  
"No material: not given"  
"Started before the data date: A005, Inlet chamber walls, 2026-04-23, Formwork, ready-mix"  
"Crew on two activities: MEICA: A008, 2026-05-04; A007, 2026-05-13"  
Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
There are 5 activities in the window, with 4 marked as critical: A005, A007, A009, and A010.

Crew loading by week is as follows:
- W1: Concrete - 5 crew-days (capacity 4, flag OVER)
- W1: MEICA - 4 crew-days (capacity 4, flag ok)
- W2: Concrete - 5 crew-days (capacity 4, flag OVER)
- W2: MEICA - 2 crew-days (capacity 4, flag ok)
- W3: MEICA - 4 crew-days (capacity 4, flag ok)
- W3: Concrete - 3 crew-days (capacity 4, flag ok)
- W3: Electrical - 2 crew-days (capacity 4, flag ok)

The following materials are needed on site:
- Formwork, ready-mix - need-by: 2026-04-23
- Outlet valves - need-by: 2026-05-04
- Inlet pumps, valves - need-by: 2026-05-13
- Precast roof units - need-by: 2026-05-13
- ICA panels - need-by: 2026-05-21

There are no activities that fall outside the cut.

This look-ahead does not change the master programme.
```
