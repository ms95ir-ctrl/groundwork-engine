<!-- live-run: {"calls": 1, "cost_usd": 0.000294, "date": "2026-12-05T05:56:52", "error": "", "item": "F", "live_ok": false, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "354a27dc35c4", "status": "failed", "tag": "fallback1", "tool_id": "planner.monthly-update-review", "unsupported": []} -->
# planner.monthly-update-review (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `354a27dc35c4`, started 2026-12-05T05:56:52 (Europe/Berlin box time)
- cost: USD 0.000294 over 1 model call(s); item F
- run status: failed
- sign-off answers given: none
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: not recorded (no agent-step verdict in the run)
- unsupported_figures: none

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

````text
Here is the output in JSON format:

```
{
  "files": ["rev02 logic", "rev03 progress", "rev04 progress"],
  "data_dates": {
    "rev03_data_date": "2026-04-03",
    "rev04_data_date": "2026-05-01"
  },
  "missing": ["rev01", "rev02 progress", "rev03 logic", "baseline in the XER", "XML or XER export for Asta PP and MPP files"]
}
```
````
