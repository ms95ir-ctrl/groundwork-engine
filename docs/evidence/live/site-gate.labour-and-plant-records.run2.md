<!-- live-run: {"calls": 2, "cost_usd": 0.000196, "date": "2026-12-04T23:32:17", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "530258395d3d", "status": "done", "tag": "run2", "tool_id": "site-gate.labour-and-plant-records", "unsupported": []} -->
# site-gate.labour-and-plant-records (run2): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `530258395d3d`, started 2026-12-04T23:32:17 (Europe/Berlin box time)
- cost: USD 0.000196 over 2 model call(s); item B2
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
Here is the explanation of each flag from the data provided:

1. **Idle and delay hours match this week**: The flag indicates that the sum of idle hours and delay hours for this week is in alignment, with both recorded as 10. This is informational and does not require immediate action.

2. **Register agrees with weekly progress totals**: This flag confirms that the reported labour hours total is 1184 and the plant hours total is a combination of 110 for operating and an additional 10 for idle. This confirms consistency with our weekly progress reports.

Please note that the hours-per-unit figures detail labor for activities this week only and do not represent any pre-defined rates or production norms. Confirming these details does not authorize payroll or issue any formal notice.
```
