<!-- live-run: {"calls": 2, "cost_usd": 0.000378, "date": "2026-12-05T05:56:23", "error": "", "item": "F", "live_ok": false, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "ac0a72ab7126", "status": "failed", "tag": "fallback1", "tool_id": "contracts.delay-claim-build-up", "unsupported": []} -->
# contracts.delay-claim-build-up (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `ac0a72ab7126`, started 2026-12-05T05:56:23 (Europe/Berlin box time)
- cost: USD 0.000378 over 2 model call(s); item F
- run status: failed
- sign-off answers given: none
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

```text
{"files":[],"missing":["rates", "records", "event id is present as EV-01 but no other event information", "no amounts or counts given"]}
```

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
Based on the provided data, the output will be the same JSON unchanged in shape, without altering any dates. 

{"case_input": {"calendar": "lab-weekdays-no-holidays-v1", "calendar_notes": ["2026-06-04"], "desk_date": "2026-06-15", "example_dates": true, "letters": ["C-061 (2026-03-03)"], "method": "TIA-single-event-lab-v1", "notice_status": "drafted, not sent (notice-deadline workflow shows a draft only)", "programme_ref": "P-REV-04 (2026-05-01)", "timezone": "Europe/Berlin"}}
```
