<!-- live-run: {"calls": 3, "cost_usd": 0.000328, "date": "2026-12-04T23:11:20", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "0fb28a69b1f2", "status": "done", "tag": "", "tool_id": "qs-office.monthly-valuation-check", "unsupported": []} -->
# qs-office.monthly-valuation-check: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `0fb28a69b1f2`, started 2026-12-04T23:11:20 (Europe/Berlin box time)
- cost: USD 0.000328 over 3 model call(s); item B1
- run status: done
- sign-off answers given: signoff=Accept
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
We received the file with application number 4 related to the project "SYN-Willow Reach Outfall (synthetic)." Each file includes a project ID, ensuring proper identification and tracking of the associated materials and reports.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
**Issue List for QS Review**

1. Quantity differences identified:
   - Item 1.1.10: Claimed 1020 against measured 980
   - Item 1.3.15: Claimed 39.200 against measured 38.400
   - VO-05: Claimed 40 against measured 32
   - MOS-1: Claimed 6.000 against measured 4.500

2. Additional Problems:
   - Missing IDs
   - Variations not on the instructed register
   - Material lines without an inspection quantity
   - Unit mismatches

Please note that the title or security for materials on site is assumed satisfied and was not checked.
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
The recommended amount due is 55,265.30, while the claimed amount due is 59,892.75, resulting in a difference of 4,627.45. The retention recommended is 10,067.45, and the previous certified net was 136,016.25. The lines with discrepancies include: 1.1.10 (1020 - 980) × 18.50 gap 740.00; 1.3.15 (39.200 - 38.400) × 1,850.00 gap 1,480.00; VO-05 (40 - 32) × 22.00 gap 176.00; MOS-1 (6.000 - 4.500) × 1,650.00 gap 2,475.00. This is a draft for the QS and the Engineer certifies.
```
