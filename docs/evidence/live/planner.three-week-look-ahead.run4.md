<!-- live-run: {"calls": 2, "cost_usd": 0.000719, "date": "2026-12-05T00:13:37", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "a42806035535", "status": "done", "tag": "run4", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run4): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `a42806035535`, started 2026-12-05T00:13:37 (Europe/Berlin box time)
- cost: USD 0.000719 over 2 model call(s); item B2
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
There are potential make-ready issues identified in the activities data:

1. The material "Formwork, ready-mix" is needed for the activity "Inlet chamber walls" which has an early start on "2026-04-23", a date that is before the data date of "2026-05-01".

2. The crew "MEICA" is scheduled for two activities: "Install outlet MEICA" on "2026-05-04" and "Install inlet MEICA" on "2026-05-13".

3. The activity "Cast wet well roof" does not have a clearly assigned material listed, as it references "Precast roof units" which is not classified as a missing material, so that is noted as "not given".

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
**Make-Ready Note for Site Manager**

There are 5 activities in the window, with 4 critical activities identified: A005, A007, A009, and A010.

Crew loading by week:
- W1: Concrete: 5 crew-days, capacity: 4, flag: OVER
- W1: MEICA: 4 crew-days, capacity: 4, flag: ok
- W2: Concrete: 5 crew-days, capacity: 4, flag: OVER
- W2: MEICA: 2 crew-days, capacity: 4, flag: ok
- W3: MEICA: 4 crew-days, capacity: 4, flag: ok
- W3: Concrete: 3 crew-days, capacity: 4, flag: ok
- W3: Electrical: 2 crew-days, capacity: 4, flag: ok

There are 2 crew weeks flagged as OVER:
- W1: Concrete has 5 crew-days with assumed capacity of 4.
- W2: Concrete has 5 crew-days with assumed capacity of 4.

Materials that need to be checked for availability on site before the data date:
- Formwork, ready-mix, need by 2026-04-23
  
Activities outside the cut include activity A011.

This look-ahead does not change the master programme.  
Site Manager
```
