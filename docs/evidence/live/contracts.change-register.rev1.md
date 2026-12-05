<!-- live-run: {"calls": 4, "cost_usd": 0.000858, "date": "2026-12-05T05:45:45", "error": "", "item": "B2", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "c7f8eaf84965", "status": "done", "tag": "rev1", "tool_id": "contracts.change-register", "unsupported": []} -->
# contracts.change-register (rev1): agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `c7f8eaf84965`, started 2026-12-05T05:45:45 (Europe/Berlin box time)
- cost: USD 0.000858 over 4 model call(s); item B2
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

````text
```json
{
  "files": [
    {
      "source_id": "C-044",
      "date": "2026-02-16",
      "type": "letter",
      "file": "C-044"
    },
    {
      "source_id": "ENG-012",
      "date": "2026-02-12",
      "type": "instruction",
      "file": "ENG-012"
    },
    {
      "source_id": "MOM-014",
      "date": "2026-02-13",
      "type": "meeting minutes",
      "file": "MOM-014"
    }
  ],
  "missing": []
}
```
````

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
{
  "desk_date": "2026-03-20",
  "timezone": "Europe/Berlin",
  "example_dates": true,
  "candidates": [
    {
      "change_id": "ENG-012",
      "description": "Please install an additional 40 m of DN1200 concrete pipe at the west outfall. This length is not on the present bill.",
      "sources": [
        {
          "id": "ENG-012",
          "date": "2026-02-12",
          "ref": "Riverside Lab Authority — Willow Brook Culvert (WB-CUL-01)"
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
          "ref": "Progress meeting 14"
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
          "ref": "Northspan Civil Ltd | letter C-044"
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
The total amount is 34,000.00 EUR. There are two rows not calculated: MOM-014 and C-044, due to missing quantity and rate information. The status for MOM-014 is "estimate_incomplete," while C-044 also has an "estimate_incomplete" status. Do you require further details on these estimates?
```
