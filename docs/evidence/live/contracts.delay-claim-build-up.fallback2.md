<!-- live-run: {"calls": 4, "cost_usd": 0.001853, "date": "2026-12-05T06:16:00", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "fa1e7e1d024d", "status": "done", "tag": "fallback2", "tool_id": "contracts.delay-claim-build-up", "unsupported": []} -->
# contracts.delay-claim-build-up (fallback2): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `fa1e7e1d024d`, started 2026-12-05T06:16:00 (Europe/Berlin box time)
- cost: USD 0.001853 over 4 model call(s); item F
- run status: done
- sign-off answers given: review=needs_more_records
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (produce): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

```text
{"files":[],"missing":["rates", "records", "event id is given as EV-01 but no other event details", "desk date is 2026-06-15"]}
```

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
Based on the provided data, I will output the same JSON unchanged in shape, without changing any dates. 

{"case_input": {"calendar": "lab-weekdays-no-holidays-v1", "calendar_notes": ["2026-06-04"], "desk_date": "2026-06-15", "example_dates": true, "letters": ["C-061 (2026-03-03)"], "method": "TIA-single-event-lab-v1", "notice_status": "drafted, not sent (notice-deadline workflow shows a draft only)", "programme_ref": "P-REV-04 (2026-05-01)", "timezone": "Europe/Berlin"}}
```

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

```text
{"method":"the method the pack authorises","affected_activities":[{"activity":"C","record":"EV-01"}],"questions":[]}
```

## 4. prompt `draft_case`

draft-level figure check (not the engine verdict): none

```text
Project, event, method, calendar, calculator, desk date: 
Late access to the west bank, TIA-single-event-lab-v1, lab-weekdays-no-holidays-v1, delay-case-lab-0.1, 2026-06-15

Coded EOT: 10 working days
Impacted completion: 2026-07-17
Calculated cost: 15,100.00 EUR
What is not calculated: Head-office overhead, Disruption
Concurrency was not assessed and this is not an expert determination or legal finding of entitlement.
```
