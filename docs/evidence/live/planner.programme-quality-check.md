<!-- live-run: {"calls": 3, "cost_usd": 0.000585, "date": "2026-12-04T23:10:55", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "cdb22d45cc81", "status": "done", "tag": "", "tool_id": "planner.programme-quality-check", "unsupported": []} -->
# planner.programme-quality-check: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `cdb22d45cc81`, started 2026-12-04T23:10:55 (Europe/Berlin box time)
- cost: USD 0.000585 over 3 model call(s); item B1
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
I was given the programme file named "northgate-submitted-quality.csv" which contains 15 activities and 17 relationships. The contract completion date supplied is 2026-05-29, and the default threshold set is in force.
```

## 2. prompt `programme-quality-check.study`

draft-level figure check (not the engine verdict): none

```text
- Watch for several calendars that indicate working days from Monday to Friday with no holidays.
- Review constraints that look contractual, specifically A010 MSO dated 2026-07-13 and MS12 FNLT dated 2026-05-29.
- Note the absence of a resource table in the CSV file provided.
- Be aware of constructs that have been ignored, including P6 XML, MSPDI, MPP, and Asta files; an XER or CSV export is needed.
```

## 3. prompt `programme-quality-check.check`

draft-level figure check (not the engine verdict): none

```text
1. Missing logic: 2 of 15 incomplete activities (13.3%) miss a predecessor (1) or a successor (2); limit 5%. Activity IDs: A014, A015.
2. Open ends (not the project finish): 2 activities have no successor although they are not the project finish: A014, A015.
3. Leads (negative lags): 1 relationship has a lead (negative lag); limit 0. Activity IDs: A005→A007.
4. Lags: 1 of 17 relationships (5.9%) have a lag, 0 of them longer than 44 working days; limit 5%. Activity IDs: A004→A006.
5. Hard constraints (non-contractual share): 2 hard constraints (1 looks contractual: MS12; 1 does not: A010 MS 2026-07-13). Non-contractual hard constraints are 6.7% of incomplete activities; limit 5%.
6. High total float: 3 of 15 incomplete activities (20%) have total float above 44 working days; limit 5%. Activity IDs: A013 TF=54; A014 TF=104; A015 TF=88.
7. Negative total float: 11 incomplete activities have negative total float. Activity IDs: A001 TF=-42; A002 TF=-42; A003 TF=-42; A004 TF=-42; A005 TF=-42; A006 TF=-20; A008 TF=-19; A009 TF=-42; A010 TF=-43; A011 TF=-43; MS12 TF=-43.
8. High duration: 1 activity (6.7%) has a duration above 44 working days; limit 5%. Activity ID: A005 60 wd.
9. Critical path test: Adding 10 working days to A001 moved the project finish from 2026-07-29 to 2026-07-29 (0 working days; the path does not carry the delay through). The Must-Start-On on A010 pins the remaining dates, so a delay upstream of that constraint does not move the finish — which is the point of the test. Activity ID: A001.

Scheduling code is our own and not verified against P6.
```
