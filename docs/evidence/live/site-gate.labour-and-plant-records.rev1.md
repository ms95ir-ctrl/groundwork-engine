<!-- live-run: {"calls": 2, "cost_usd": 0.000236, "date": "2026-12-05T05:45:26", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "414ec871b8e0", "status": "done", "tag": "rev1", "tool_id": "site-gate.labour-and-plant-records", "unsupported": []} -->
# site-gate.labour-and-plant-records (rev1): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `414ec871b8e0`, started 2026-12-05T05:45:26 (Europe/Berlin box time)
- cost: USD 0.000236 over 2 model call(s); item B2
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
There are no rows with missing hours.
```

## 2. prompt `labour_flags`

draft-level figure check (not the engine verdict): none

```text
Here is the explanation of each flag from the data:

1. **Idle and delay hours match this week**: The idle hours and delay hours for this week are both 10. Both stay visible.

2. **Register agrees with weekly progress totals**: The total labour hours are 1184 h, and the total plant hours are 110 + 10 h.

Additional figures for this week are as follows:

- Delay hours: 10
- People days: 148
- Plant idle hours: 10
- Plant operating hours: 110
- Weekly total hours: 1184

Rates for specific activities this week are:

- Rebar soffit Shaft 4: 400 hours with a quantity of 60.4 m2.
- Pipe jacking Drive 4: 320 hours with a quantity of 49.2 m.
- Concrete Column A1: 464 hours with a quantity of 80 m3. 

This report does not authorise payroll or issue any notices.
```
