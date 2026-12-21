<!-- live-run: {"calls": 3, "cost_usd": 0.00117, "date": "2026-12-04T23:11:04", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "1b253c17a241", "status": "done", "tag": "", "tool_id": "planner.three-week-look-ahead", "unsupported": ["2026", "22"]} -->
# planner.three-week-look-ahead: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `1b253c17a241`, started 2026-12-04T23:11:04 (Europe/Berlin box time)
- cost: USD 0.001170 over 3 model call(s); item B1
- run status: done
- sign-off answers given: confirm_assignments=Confirm assignments, site_manager_signs=Sign look-ahead as working list
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 2026, 22
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft_note): verified=true unsupported_figures=[] retried=true

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `study`

draft-level figure check (not the engine verdict): none

```text
Based on the provided data, here are the likely make-ready issues:

1. The material "Outlet valves" is needed by the crew "MEICA" before the data date of 2026-05-01, as the early start for this activity is on 2026-05-04.
2. The crew "MEICA" is assigned to two activities, "Install outlet MEICA" and "Install inlet MEICA," within the same week, both starting on different dates (2026-05-04 and 2026-05-13).
3. There is a missing crew or material for the activity "Cast wet well roof," which requires "Precast roof units," but there is no mention of when or how the crew "Concrete" will be addressing this material ahead of its early start on 2026-05-13.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): 2026, 22

```text
**Make-Ready Note for Site Manager**

This report outlines the current status of activities within the window from May 1, 2026, to May 22, 2026.

**Activities Overview:**
There are 5 activities within the window:
1. **Inlet chamber walls** (Critical)
2. **Install outlet MEICA** (Not Critical)
3. **Install inlet MEICA** (Critical)
4. **Cast wet well roof** (Critical)
5. **Electrical and ICA** (Critical)

Total critical activities: 4

**Over Crew Loading:**
- **Concrete Crew:** 
  - Week 1: 5 crew-days (OVER)
  - Week 2: 5 crew-days (OVER)
  - Total crew-days in the window: 13
- **MEICA Crew:**
  - Week 1: 4 crew-days (ok)
  - Week 2: 2 crew-days (ok)
  - Total crew-days in the window: 10
- **Electrical Crew:**
  - Week 3: 2 crew-days (ok)
  - Total crew-days in the window: 2

Assumed capacity for crew is 4 crew-days per week.

**Materials:**
Please check these are on site, need-by dates are:
- Formwork, ready-mix: Need by 2026-04-23 (Past)
- Outlet valves: Need by 2026-05-04
- Inlet pumps, valves: Need by 2026-05-13
- Precast roof units: Need by 2026-05-13
- ICA panels: Need by 2026-05-21

**Activities Outside the Cut:**
- Activity ID: A011

This look-ahead does not change the master programme.
```

## 3. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
**Make-Ready Note for Site Manager**

**Activities Overview:**
There are 5 activities within the window from 2026-05-01 to 2026-05-22. The critical activities are:
- A005: Inlet chamber walls
- A007: Install inlet MEICA
- A009: Cast wet well roof
- A010: Electrical and ICA

**Crew Loading:**
The following crew loading is identified as OVER capacity:
- **Concrete:** 
  - Week 1: 5 crew-days (Assumed capacity 4)
  - Week 2: 5 crew-days (Assumed capacity 4)
  
**Materials:**
Check these materials are on site as their need-by dates are before today:
- Formwork, ready-mix (Need by: 2026-04-23)
- Outlet valves (Need by: 2026-05-04)

Additionally, ensure the timely arrival of materials required in the subsequent weeks:
- Inlet pumps, valves (Need by: 2026-05-13)
- Precast roof units (Need by: 2026-05-13)
- ICA panels (Need by: 2026-05-21)

**Activities Outside the Cut:**
- A011

This look-ahead does not change the master programme.
```
