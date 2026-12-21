<!-- live-run: {"calls": 3, "cost_usd": 0.00172, "date": "2026-12-05T06:15:52", "error": "", "item": "F", "live_ok": false, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "2f3472698622", "status": "failed", "tag": "fallback2", "tool_id": "contracts.change-register", "unsupported": []} -->
# contracts.change-register (fallback2): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `2f3472698622`, started 2026-12-05T06:15:52 (Europe/Berlin box time)
- cost: USD 0.001720 over 3 model call(s); item F
- run status: failed
- sign-off answers given: none
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

````text
Here is the output JSON:

```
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
      "type": "minutes",
      "file": "MOM-014"
    }
  ],
  "missing": []
}
```
````

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

````text
```
{
  "desk_date": "2026-03-20",
  "timezone": "Europe/Berlin",
  "example_dates": true,
  "candidates": [
    {
      "change_id": "not given",
      "description": "access to the west bank is now limited to four hours a day",
      "sources": [
        {
          "id": "C-044",
          "date": "16 February 2026",
          "ref": "letter C-044"
        }
      ],
      "quantity": "four hours a day",
      "unit": "not given",
      "item_code": "not given",
      "clause_label": "not given"
    },
    {
      "change_id": "not given",
      "description": "install an additional 40 m of DN1200 concrete pipe at the west outfall",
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
      "clause_label": "not given"
    },
    {
      "change_id": "not given",
      "description": "six trial pits on the west bank",
      "sources": [
        {
          "id": "MOM-014",
          "date": "13 February 2026",
          "ref": "Progress meeting 14"
        }
      ],
      "quantity": "six",
      "unit": "not given",
      "item_code": "PIT-TRIAL",
      "clause_label": "not given"
    }
  ]
}
```
````

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

```text
{"rows":[{"change_id":"not given","action":"not given","of":"not given"}]}
```
