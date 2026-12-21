<!-- live-run: {"calls": 4, "cost_usd": 0.000446, "date": "2026-12-04T23:09:51", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "11f1e3c8dde9", "status": "done", "tag": "", "tool_id": "contracts.delay-claim-build-up", "unsupported": []} -->
# contracts.delay-claim-build-up: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `11f1e3c8dde9`, started 2026-12-04T23:09:51 (Europe/Berlin box time)
- cost: USD 0.000446 over 4 model call(s); item B1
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

````text
```json
{
  "files": [],
  "missing": ["event id", "rates", "records"]
}
```
````

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
{"case_input": {"calendar": "lab-weekdays-no-holidays-v1", "calendar_notes": ["2026-06-04"], "desk_date": "2026-06-15", "example_dates": true, "letters": ["C-061 (2026-03-03)"], "method": "TIA-single-event-lab-v1", "notice_status": "drafted, not sent (notice-deadline workflow shows a draft only)", "programme_ref": "P-REV-04 (2026-05-01)", "timezone": "Europe/Berlin"}}
```

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "method": "the method the pack authorises",
  "affected_activities": [
    {
      "activity": "record"
    }
  ],
  "questions": []
}
```
````

## 4. prompt `draft_case`

draft-level figure check (not the engine verdict): none

```text
**Project:** Delay Case  
**Event:** Site Delay  
**Method:** TIA-single-event-lab-v1  
**Calendar:** lab-weekdays-no-holidays-v1  
**Calculator:** delay-case-lab-0.1  
**Desk Date:** 2026-06-15  

Coded EOT in working days: 10  
Impacted Completion: 2026-07-17  
Calculated Cost: 15,100.00 EUR  
What is not calculated: Head-office overhead, Disruption  

Concurrency was not assessed and this is not an expert determination or legal finding.
```
