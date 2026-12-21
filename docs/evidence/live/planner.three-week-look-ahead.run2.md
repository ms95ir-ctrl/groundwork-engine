<!-- live-run: {"calls": 2, "cost_usd": 0.000614, "date": "2026-12-04T23:32:00", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "38b960ee7ae0", "status": "done", "tag": "run2", "tool_id": "planner.three-week-look-ahead", "unsupported": []} -->
# planner.three-week-look-ahead (run2): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `38b960ee7ae0`, started 2026-12-04T23:32:00 (Europe/Berlin box time)
- cost: USD 0.000614 over 2 model call(s); item B2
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
The following make-ready issues have been identified:

1. The material "Formwork, ready-mix" has a need-by date before the data date of "2026-05-01".
2. The crew "MEICA" is scheduled on two activities during the same week: "Install outlet MEICA" on "2026-05-04" and "Install inlet MEICA" on "2026-05-13".
3. No crew is specified for the activity "Inlet chamber walls" with early start "2026-04-23".
4. No material is specified for the activity "Cast wet well roof" with early start "2026-05-13".

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```

## 2. prompt `draft_note`

draft-level figure check (not the engine verdict): none

```text
To: Site Manager

Subject: Make-Ready Note

There are 5 activities in the window, with the following activities being critical: Inlet chamber walls (A005), Install inlet MEICA (A007), Cast wet well roof (A009), and Electrical and ICA (A010).

We have identified the following OVER crew weeks:
- For Concrete: 5 crew-days in W1 (capacity 4 assumed), and 5 crew-days in W2 (capacity 4 assumed).
  
Materials with a need-by date before the data date that need checking to ensure they are on site:
- Formwork, ready-mix, need-by 2026-04-23

No activities are present outside the cut, except for A011.

This look-ahead does not change the master programme.

Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
```
