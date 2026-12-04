<!-- live-run: {"calls": 3, "cost_usd": 0.000249, "date": "2026-12-04T23:32:09", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "9c50d4c44572", "status": "done", "tag": "run2", "tool_id": "qs-office.budget-against-forecast", "unsupported": []} -->
# qs-office.budget-against-forecast (run2): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `9c50d4c44572`, started 2026-12-04T23:32:09 (Europe/Berlin box time)
- cost: USD 0.000249 over 3 model call(s); item B2
- run status: done
- sign-off answers given: signoff=Accept commitment forecast
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get-data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (summary): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `get_data`

draft-level figure check (not the engine verdict): none

```text
The project SYN-Willow Reach Outfall (synthetic) has received data with a cutoff date of 2026-10-31, consisting of 5 package rows and 2 risk rows. No additional amounts are provided in the information received.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
**Issue List:**

1. P-CON: commitment above budget
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
Based on the analysis, the draft recommendation stands at the commitment-based EAC of 480,400.00. For comparison, the CPI-style EAC is 376,833.36. The review also highlights flagged packages with divergence, including P-EXC at 26.53%, P-CON at 38.57%, P-RFT at 17.97%, and P-PRM at 33.33%. The risk total is recorded at 18,500.00, leading to an EAC with both risks calculated at 498,900.00.
```
