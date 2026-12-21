<!-- live-run: {"calls": 3, "cost_usd": 0.000741, "date": "2026-12-05T05:57:03", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "1c042fea8fac", "status": "done", "tag": "fallback1", "tool_id": "qs-office.budget-against-forecast", "unsupported": []} -->
# qs-office.budget-against-forecast (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `1c042fea8fac`, started 2026-12-05T05:57:03 (Europe/Berlin box time)
- cost: USD 0.000741 over 3 model call(s); item F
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
We have received the project SYN-Willow Reach Outfall (synthetic) with 5 package rows and 2 risk rows. The data was received with a cutoff date of 2026-10-31.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
To: Commercial Manager

Issue List:

1. P-CON: commitment above budget 

Please review and decide on the necessary actions.
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
I recommend a commitment-based EAC of 480,400.00. For comparison, the CPI-style EAC is 376,833.36. The budget is 465,400.00 and the VAC is -€15,000.00. Additionally, there are flagged packages with divergence, specifically P-EXC 26.53%, P-CON 38.57%, P-RFT 17.97%, and P-PRM 33.33%, and the total risk is 18,500.00, with an EAC including both risks of 498,900.00.
```
