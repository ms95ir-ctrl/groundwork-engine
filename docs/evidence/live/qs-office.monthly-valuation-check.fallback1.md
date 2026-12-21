<!-- live-run: {"calls": 3, "cost_usd": 0.000912, "date": "2026-12-05T05:57:06", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "a9ab3c2208cd", "status": "done", "tag": "fallback1", "tool_id": "qs-office.monthly-valuation-check", "unsupported": []} -->
# qs-office.monthly-valuation-check (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `a9ab3c2208cd`, started 2026-12-05T05:57:06 (Europe/Berlin box time)
- cost: USD 0.000912 over 3 model call(s); item F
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
The quantity surveyor received files with application number 4, project SYN-Willow Reach Outfall (synthetic), valuation date 2026-10-31, and previous certificate number 3. Every file carries a project identifier, namely SYN-Willow Reach Outfall (synthetic), which is associated with the aforementioned application number 4.
```

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

```text
To: [Project Manager]

From: [Quantity Surveyor]

Subject: Issue List for Current Review

The following issues were identified during the review:

1. Quantity differences:
   - 1.1.10: claimed 1020 against measured 980
   - 1.3.15: claimed 39.200 against measured 38.400
   - VO-05: claimed 40 against measured 32
   - MOS-1: claimed 6.000 against measured 4.500

No information is provided regarding missing ids, variations not on the instructed register, or materials lines without an inspection quantity, and unit mismatches.

It is assumed that title or security for materials on site is satisfied and was not checked as part of this review.

The QS recommends that these matters are addressed.

[Signature]
```

## 3. prompt `summary`

draft-level figure check (not the engine verdict): none

```text
The recommended amount due is 55,265.30, with a claimed amount due of 59,892.75, resulting in a difference of 4,627.45. The calculation is based on recommended amounts of 201,349.00 for gross, 7,425.00 for materials, 2,554.00 for variations, and 191,370.00 for works, with a retention of 10,067.45. Previous certified net is 136,016.25. Disagreements are noted in lines 1.1.10, 1.3.15, VO-05, and MOS-1, with specific details provided for each. This is a draft for the QS and the Engineer certifies.
```
