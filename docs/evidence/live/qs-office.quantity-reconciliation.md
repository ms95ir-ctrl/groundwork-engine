<!-- live-run: {"calls": 3, "cost_usd": 0.000144, "date": "2026-12-04T23:11:26", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "6d0f933d8801", "status": "done", "tag": "", "tool_id": "qs-office.quantity-reconciliation", "unsupported": []} -->
# qs-office.quantity-reconciliation: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `6d0f933d8801`, started 2026-12-04T23:11:26 (Europe/Berlin box time)
- cost: USD 0.000144 over 3 model call(s); item B1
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
The project SYN-Willow Reach Outfall (synthetic) received materials for review. A total of nine item rows were documented as part of this delivery.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
**Issue List:**

1. 4.1.10: No design quantity (not zero)
2. 4.2.05: No bill quantity (design row with no bill item)
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
All 9 rows print the method as none, indicating that each row is evaluated with the surveyor's discretion. The surveyor will determine which differences matter in the context of the items needing a decision, specifically items 1.1.10, 3.1.10, 3.2.05, 4.1.10, and 4.2.05.
```
