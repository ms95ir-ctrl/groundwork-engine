<!-- live-run: {"calls": 5, "cost_usd": 0.000841, "date": "2026-12-04T23:09:37", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "90fc275869dd", "status": "done", "tag": "", "tool_id": "contracts.change-register", "unsupported": ["6"]} -->
# contracts.change-register: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `90fc275869dd`, started 2026-12-04T23:09:37 (Europe/Berlin box time)
- cost: USD 0.000841 over 5 model call(s); item B1
- run status: done
- sign-off answers given: decision=need_more_information
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 6
- Figure check: unverified
- unsupported_figures: [6]
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=false unsupported_figures=["6"] retried=true
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (produce): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "files": [
    {"source_id": "C-044", "date": "2026-03-20", "type": null, "file": null},
    {"source_id": "ENG-012", "date": "2026-03-20", "type": null, "file": null},
    {"source_id": "MOM-014", "date": "2026-03-20", "type": null, "file": null}
  ],
  "missing": []
}
```
````

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): 6

````text
```json
{
  "desk_date": "12 February 2026",
  "timezone": null,
  "example_dates": [
    "16 February 2026",
    "12 February 2026",
    "13 February 2026"
  ],
  "candidates": [
    {
      "change_id": "ENG-012",
      "description": "Please install an additional 40 m of DN1200 concrete pipe at the west outfall.",
      "sources": [
        {
          "id": "ENG-012",
          "date": "12 February 2026",
          "ref": "Instruction ENG-012"
        }
      ],
      "quantity": "40",
      "unit": "m",
      "item_code": "PIPE-1200",
      "clause_label": "as written in the source"
    },
    {
      "change_id": "MOM-014",
      "description": "The Engineer confirmed six trial pits on the west bank, not in the bill, to be taken before the outfall pipe is laid.",
      "sources": [
        {
          "id": "MOM-014",
          "date": "13 February 2026",
          "ref": "Progress meeting 14"
        }
      ],
      "quantity": "6",
      "unit": "nr",
      "item_code": "PIT-TRIAL",
      "clause_label": "as written in the source"
    },
    {
      "change_id": "C-044",
      "description": "We record a potential change: access to the west bank is now limited to four hours a day.",
      "sources": [
        {
          "id": "C-044",
          "date": "16 February 2026",
          "ref": "letter C-044"
        }
      ],
      "quantity": null,
      "unit": null,
      "item_code": null,
      "clause_label": "as written in the source"
    }
  ]
}
```
````

## 3. prompt `normalise`

draft-level figure check (not the engine verdict): 6

````text
```json
{
  "desk_date": "16 February 2026",
  "timezone": null,
  "example_dates": ["12 February 2026", "13 February 2026"],
  "candidates": [
    {
      "change_id": "ENG-012",
      "description": "Please install an additional 40 m of DN1200 concrete pipe at the west outfall.",
      "sources": [
        {
          "id": "ENG-012",
          "date": "12 February 2026",
          "ref": "Riverside Lab Authority"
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
          "date": "13 February 2026",
          "ref": "Progress meeting 14"
        }
      ],
      "quantity": "6",
      "unit": "nr",
      "item_code": "PIT-TRIAL",
      "clause_label": ""
    }
  ]
}
```
````

## 4. prompt `study`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "rows": [
    {
      "change_id": "ENG-012",
      "action": "new",
      "of": null
    },
    {
      "change_id": "MOM-014",
      "action": "new",
      "of": null
    }
  ]
}
```
````

## 5. prompt `narrative`

draft-level figure check (not the engine verdict): none

```text
The total amount is €41,500.00 based on the coded data provided. There are two rows, both of which are marked as "estimate_ready." Would you like to discuss any specific details regarding these estimates? No rows have been marked as not calculated.
```
