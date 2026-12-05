<!-- live-run: {"calls": 3, "cost_usd": 0.000443, "date": "2026-12-05T05:57:09", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "8e83b7f8d82d", "status": "done", "tag": "fallback1", "tool_id": "qs-office.quantity-reconciliation", "unsupported": []} -->
# qs-office.quantity-reconciliation (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `8e83b7f8d82d`, started 2026-12-05T05:57:09 (Europe/Berlin box time)
- cost: USD 0.000443 over 3 model call(s); item F
- run status: done
- sign-off answers given: signoff=Accept within-band rows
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
We have received the project details for SYN-Willow Reach Outfall (synthetic). The project includes 9 item rows.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
Issue List:

1. **4.1.10**: No design quantity provided.
2. **4.2.05**: No bill quantity available for this design row as it lacks a corresponding bill item.
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
Every row prints method none. The quantity surveyor is reviewing 9 rows, of which 5 need a decision, specifically items 1.1.10, 3.1.10, 3.2.05, 4.1.10, and 4.2.05. Meanwhile, 4 items are within the band or in progress. The surveyor will determine which differences are significant and require attention, exercising their professional judgment to decide which variations are material.
```
