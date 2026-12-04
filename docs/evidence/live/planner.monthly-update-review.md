<!-- live-run: {"calls": 3, "cost_usd": 0.000681, "date": "2026-12-04T23:10:48", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "3d542d6a5123", "status": "done", "tag": "", "tool_id": "planner.monthly-update-review", "unsupported": []} -->
# planner.monthly-update-review: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `3d542d6a5123`, started 2026-12-04T23:10:48 (Europe/Berlin box time)
- cost: USD 0.000681 over 3 model call(s); item B1
- run status: done
- sign-off answers given: signoff=Sign off, pm_ack=Acknowledge
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (narrative): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "files": [
    "rev02 logic",
    "rev03 progress",
    "rev04 progress"
  ],
  "data_dates": {
    "rev03_data_date": "2026-04-03",
    "rev04_data_date": "2026-05-01"
  },
  "missing": [
    "no baseline in the XER",
    "MPP and Asta PP are not read: please provide an XML or XER export"
  ]
}
```
````

## 2. prompt `study`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "changes": {
    "only_in_one_file": [],
    "likely_key_date_milestones": [
      "2026-04-03",
      "2026-05-01",
      "2026-05-29"
    ],
    "out_of_sequence_progress": {
      "rev03": [],
      "rev04": []
    }
  },
  "requests": [
    "retained logic versus progress override when out-of-sequence progress exists",
    "sectional-completion milestone if not marked"
  ]
}
```
````

## 3. prompt `narrative`

draft-level figure check (not the engine verdict): none

```text
The forecast finish for this month is 2026-06-08, while last month's finish was 2026-06-01, reflecting a slip in the calendar of 7 days and in working days of 5. The margin to the key date of 2026-05-29 is -10 days, with the driving path detailing the largest slip on it from Inlet chamber walls, which has a slip of 7 days. Most of the new slip sits within WBS 1.2 Civils. The SPI(t) is 0.79, and the SV(t) is -9.5, labelled as earned time and not a finish forecast. Please note that this comparison is not a determination of entitlement.
```
