<!-- live-run: {"calls": 4, "cost_usd": 0.000788, "date": "2026-12-04T23:31:33", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "5de68a12d8c4", "status": "done", "tag": "run2", "tool_id": "contracts.change-register", "unsupported": []} -->
# contracts.change-register (run2): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `5de68a12d8c4`, started 2026-12-04T23:31:33 (Europe/Berlin box time)
- cost: USD 0.000788 over 4 model call(s); item B2
- run status: done
- sign-off answers given: decision=need_more_information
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
{
  "files": [
    {
      "source_id": "C-044",
      "date": "not given",
      "type": "not given",
      "file": "not given"
    },
    {
      "source_id": "ENG-012",
      "date": "not given",
      "type": "not given",
      "file": "not given"
    },
    {
      "source_id": "MOM-014",
      "date": "not given",
      "type": "not given",
      "file": "not given"
    }
  ],
  "missing": []
}
```

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "desk_date": "not given",
  "timezone": "not given",
  "example_dates": "not given",
  "candidates": [
    {
      "change_id": "ENG-012",
      "description": "Please install an additional 40 m of DN1200 concrete pipe at the west outfall. This length is not on the present bill.",
      "sources": [
        {
          "id": "ENG-012",
          "date": "2026-02-12",
          "ref": "Riverside Lab Authority  —  Willow Brook Culvert (WB-CUL-01)  [fictional]"
        }
      ],
      "quantity": "40",
      "unit": "m",
      "item_code": "PIPE-1200",
      "clause_label": ""
    },
    {
      "change_id": "MOM-014",
      "description": "The Engineer confirmed six trial pits on the west bank, not in the bill, to be taken before the outfall pipe is laid.",
      "sources": [
        {
          "id": "MOM-014",
          "date": "2026-02-13",
          "ref": "Progress meeting 14  |  WB-CUL-01  [fictional]"
        }
      ],
      "quantity": "six",
      "unit": "nr",
      "item_code": "PIT-TRIAL",
      "clause_label": ""
    },
    {
      "change_id": "C-044",
      "description": "We record a potential change: access to the west bank is now limited to four hours a day. We cannot yet price the effect.",
      "sources": [
        {
          "id": "C-044",
          "date": "2026-02-16",
          "ref": "Northspan Civil Ltd  |  letter C-044"
        }
      ],
      "quantity": "null",
      "unit": "null",
      "item_code": "null",
      "clause_label": ""
    }
  ]
}
```
````

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

````text
```json
{"rows":[{"change_id":"ENG-012","action":"new","of":null},{"change_id":"MOM-014","action":"new","of":null},{"change_id":"C-044","action":"new","of":null}]}
```
````

## 4. prompt `narrative`

draft-level figure check (not the engine verdict): none

```text
The total amount is 34,000.00 EUR. The row for change_id MOM-014 is not calculated due to missing quantity, and C-044 is not calculated due to missing quantity and rate. Please advise on how to proceed further with these items.
```
