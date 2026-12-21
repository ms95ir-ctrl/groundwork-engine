<!-- live-run: {"calls": 4, "cost_usd": 0.000213, "date": "2026-12-04T23:11:15", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "d4fc1a18da0a", "status": "done", "tag": "", "tool_id": "qs-office.budget-against-forecast", "unsupported": ["2026", "31"]} -->
# qs-office.budget-against-forecast: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `d4fc1a18da0a`, started 2026-12-04T23:11:15 (Europe/Berlin box time)
- cost: USD 0.000213 over 4 model call(s); item B1
- run status: done
- sign-off answers given: signoff=Accept commitment forecast
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 2026, 31
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get-data): verified=true unsupported_figures=[] retried=true
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (summary): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `get_data`

draft-level figure check (not the engine verdict): 2026, 31

```text
The project SYN-Willow Reach Outfall (synthetic) received 5 package rows and 2 risk rows. This information is based on the cutoff date of October 31, 2026.
```

## 2. prompt `get_data`

draft-level figure check (not the engine verdict): none

```text
The project SYN-Willow Reach Outfall (synthetic) received 5 package rows and 2 risk rows. All data was compiled before the cutoff date of 2026-10-31.
```

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

```text
**Issue List:**

1. P-CON: commitment above budget
```

## 4. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
The draft recommendation is based on the commitment-based estimate at €480,400.00, while the CPI-style estimate for comparison stands at €376,833.36. Additionally, the EAC including both risks amounts to €498,900.00. There are also flagged packages with divergence, specifically P-EXC at 26.53%, P-CON at 38.57%, P-RFT at 17.97%, and P-PRM at 33.33%. The total risk identified is €18,500.00.
```
