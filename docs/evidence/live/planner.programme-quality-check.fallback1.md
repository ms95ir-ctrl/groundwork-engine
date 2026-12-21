<!-- live-run: {"calls": 3, "cost_usd": 0.000981, "date": "2026-12-05T05:56:54", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "a6a425909f8e", "status": "done", "tag": "fallback1", "tool_id": "planner.programme-quality-check", "unsupported": []} -->
# planner.programme-quality-check (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `a6a425909f8e`, started 2026-12-05T05:56:54 (Europe/Berlin box time)
- cost: USD 0.000981 over 3 model call(s); item F
- run status: done
- sign-off answers given: thresholds=Confirm thresholds, signoff=Return
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get-data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (check): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `programme-quality-check.get-data`

draft-level figure check (not the engine verdict): none

```text
The programme file provided is "northgate-submitted-quality.csv (synthetic demo, Northgate Pumping Station)" with 15 activities and 17 relationships. A contract completion date of "2026-05-29" was supplied. The threshold set in force is the "default" set. 

The scheduling code is our own and is not verified against P6.
```

## 2. prompt `programme-quality-check.study`

draft-level figure check (not the engine verdict): none

```text
The reviewer should watch for several calendars, which is not present as the notes state "Monday to Friday, no holidays (one calendar)".
The reviewer should watch for constraints that look contractual, such as "A010 MSO 2026-07-13" and "MS12 FNLT 2026-05-29".
The reviewer should watch for a missing resource table, as it is "not present in a CSV file".
The reviewer should watch for ignored constructs, including "P6 XML, MSPDI, MPP and Asta files" which "are not read: ask for an XER or CSV export".
The scheduling code is our own and is not verified against P6.
```

## 3. prompt `programme-quality-check.check`

draft-level figure check (not the engine verdict): none

```text
Here is the list of failed checks:

1. Missing logic: Activities A014 and A015 have 13.3% missing logic, exceeding the limit of 5%.
2. Open ends (not the project finish): Activities A014 and A015 have no successor, exceeding the limit of 0.
3. Leads (negative lags): Relationship A005→A007 has a lead, exceeding the limit of 0.
4. Lags: 5.9% of relationships have a lag, exceeding the limit of 5% for A004→A006.
5. Hard constraints (non-contractual share): Non-contractual hard constraints are 6.7% of incomplete activities, exceeding the limit of 5% for A010 and MS12.
6. High total float: 20% of activities have total float above 44 working days, exceeding the limit of 5% for A013, A014, and A015.
7. Negative total float: 11 activities have negative total float, exceeding the limit of 0 for A001, A002, A003, A004, A005, A006, A008, A009, A010, A011, and MS12.
8. High duration: 6.7% of activities have a duration above 44 working days, exceeding the limit of 5% for A005.
9. Critical path test: The critical path test failed with a value of 0, which is below the limit of 10 for A001.

Scheduling code is our own and not verified against P6.
```
