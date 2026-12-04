<!-- live-run: {"calls": 2, "cost_usd": 0.000709, "date": "2026-12-05T00:01:25", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "db1da6bcd474", "status": "done", "tag": "run3", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run3): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `db1da6bcd474`, started 2026-12-05T00:01:25 (Europe/Berlin box time)
- cost: USD 0.000709 over 2 model call(s); item B2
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

1. The material "Formwork, ready-mix" has a need-by date before the data date of 2026-05-01.
2. The crew "MEICA" is assigned to two activities in the same week: "Install outlet MEICA" on 2026-05-04 and "Install inlet MEICA" on 2026-05-13.
3. The crew for the activity "Cast wet well roof" is "Concrete," but there is no crew listed for the activity "Electrical and ICA."

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
**Make-Ready Note for Site Manager**

This report covers the activities within the window from 2026-05-01 to 2026-05-22. There are 5 activities in this window, with 4 being critical:

- **Critical Activities**: 
  - A005: Inlet chamber walls
  - A007: Install inlet MEICA
  - A009: Cast wet well roof
  - A010: Electrical and ICA

### Crew Loading

**OVER Crew Weeks:**
- **Concrete**: 
  - Week 1: 5 crew-days (assumed capacity: 4)
  - Week 2: 5 crew-days (assumed capacity: 4)
- **Total Concrete Crew Days**: 13 crew-days

**MEICA**:
- Week 1: 4 crew-days (assumed capacity: 4)
- Week 2: 6 crew-days (assumed capacity: 4)

**Electrical**:
- Week 3: 2 crew-days (assumed capacity: 4)

### Materials
**Check these are on site**: 
- Formwork, ready-mix (need-by: 2026-04-23)
- Outlet valves (need-by: 2026-05-04)
- Inlet pumps, valves (need-by: 2026-05-13)
- Precast roof units (need-by: 2026-05-13)
- ICA panels (need-by: 2026-05-21)

### Activities Outside the Cut
- A011

This look-ahead does not change the master programme.

Sign-off as the Site Manager.
```
