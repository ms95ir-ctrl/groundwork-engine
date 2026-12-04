<!-- live-run: {"calls": 2, "cost_usd": 0.000754, "date": "2026-12-05T00:28:07", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "6f675bae6951", "status": "done", "tag": "run5", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run5): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `6f675bae6951`, started 2026-12-05T00:28:07 (Europe/Berlin box time)
- cost: USD 0.000754 over 2 model call(s); item B2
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
The following likely make-ready issues have been identified:

1. There is no activity listed without a crew.
2. The activity "Install inlet MEICA" (ID: A007) has the material "Inlet pumps, valves".
3. The activity "Cast wet well roof" (ID: A009) has the material "Precast roof units".
4. The crew "MEICA" is named on two activities: "Install outlet MEICA" (ID: A008) on the date 2026-05-04 and "Install inlet MEICA" (ID: A007) on the date 2026-05-13.

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
**Make-Ready Note for Site Manager**

There are 5 activities in the window, with 4 of them being critical: 
- Inlet chamber walls (A005)
- Install inlet MEICA (A007)
- Cast wet well roof (A009)
- Electrical and ICA (A010)

**Crew Loading by Week:**

**W1**
- Crew: Concrete
  - Crew-days: 5
  - Capacity: 4
  - Flag: OVER
  
- Crew: MEICA
  - Crew-days: 4
  - Capacity: 4
  - Flag: ok

**W2**
- Crew: Concrete
  - Crew-days: 5
  - Capacity: 4
  - Flag: OVER
  
- Crew: MEICA
  - Crew-days: 2
  - Capacity: 4
  - Flag: ok

**W3**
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

**OVER Crew Weeks:**
- W1: Concrete (5 crew-days) – assumed capacity (4)
- W2: Concrete (5 crew-days) – assumed capacity (4)

**Materials to Check on Site:**
- Formwork, ready-mix: need by 2026-04-23

Activities outside the cut: A011.

This look-ahead does not change the master programme.
```
