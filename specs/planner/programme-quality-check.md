<!-- Source: earlier sketch #68 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #68. Name-scanned: yes (consultant seat, 2026-12-03).

# Programme quality check

## Name

Programme quality check

A reviewer inspects a submitted programme for missing logic, open ends, odd constraints, unrealistic durations and the other usual structure tests, then decides what to return to the planner.

## Who runs it and when

The client's (or contractor's) programme reviewer runs it when a programme is first submitted for acceptance, and again on any later issue that claims to be a revised programme. It can also be run by the planner, as a self-check, before issue. The reviewer, not the agent, decides what is returned, waived or accepted with comments.

## Why people ask for it

People ask because a programme with missing logic, leads, hard constraints or very long activities cannot be trusted as a forecast. The usual industry shorthand for this inspection is a "DCMA 14-point" check. Groundwork already calls its implementation "DCMA-14-style" on purpose: the thresholds in `lib/checks` match the set republished by tool vendors, not a manual this research opened. The original DCMA assessment manual was not opened. Treat the fourteen names and the 5 / 0 / 44 figures as industry practice confirmed by secondary publishers, and keep them as parameters, not contract rules.

Secondary sources (all accessed 2026-11-10):

- Deltek Acumen help, which lists the fourteen metrics and the usual gates (missing logic at most 5% of incomplete tasks, leads 0, lags at most 5% of links, finish-to-start at least 90%, hard constraints at most 5%, high float above 44 working days at most 5%, high duration above 44 working days at most 5%, no invalid dates, a critical-path test, and others): <https://learning.deltek.com/bundle/Acumen_Help_System/page/DCMA_14_Point_Assessment_Metric_Descriptions.html>
- A NASA Cost Symposium slide deck (authors omitted, 2022; PDF dated in the NASA library path as 2023) repeating the same gates: <https://www.nasa.gov/wp-content/uploads/2023/06/07-schedule-assessment-for-dummies-jd-r2.pdf>
- Bentley's schedule API, documenting the same default thresholds for the logic, lead and lag metrics: <https://developer.bentley.com/apis/schedules/operations/post-scheduleid-quality-dcma-analyze/>

A commercial reference card (RAMJAC) says the critical-path test inserts a 600-day slip (<https://www.ramjacconsulting.com/RAMJAC_DCMA_14Point_Reference_Card.pdf>, accessed 2026-11-10). The default is 200 working days, and the number is a parameter. This research did not find the 600-day figure in a DCMA publication. Do not change the default to 600 to match a card.

The SCL Delay and Disruption Protocol, 2nd edition, February 2017, is a public guide, not a contract form. `02-tools/check.js` already cites paragraph 1.46 as the source of a 28-day suggestion for long activities and lags. That is a researched pointer into a public protocol, not a rule of law. Source: <https://www.scl.org.uk/sites/default/files/documents/SCL_Delay_Protocol_2nd_Edition_Final.pdf> (accessed 2026-11-10).

The Chartered Institute of Building has also published a Planning Protocol 2021 (CIOB PP21) as quality criteria and thresholds for a construction programme. The protocol itself was not purchased for this sketch, so it is named only as a known alternative set of gates, not quoted. Sources: <https://www.ciob.org/news/ciob-launches-ciob-planning-protocol-2021> and <https://www.ciobacademy.org/publication/ciob-planning-protocol-2021-ciob-pp21/> (accessed 2026-11-11).

Commercial tools already sell a similar inspection (nPlan's Schedule Integrity Checker, Primavera Cloud quality checks; see research note 1). Groundwork's opening is a check whose every number can be inspected line by line, on a file that need not leave the machine.

Assumption, marked as such: the reviewer wants a structured comment list they can edit, not an automatic reject.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Human, then agent | The submitted programme as XER, P6 XML or MSPDI. Optional: a contract completion date, and any threshold overrides the reviewer wants to use instead of the defaults. MPP and Asta PP are not read: ask for an XML or XER export. | The file, the stated contract date if any, and a note of the threshold set in force (default, or named project set). |
| Normalise | Code | The raw file | A schedule model plus `nrm.*` notes (calendars, hours-per-day, first project only, ignored constructs). Existing path: `lib/xer`. |
| Study | Agent | The model and any reviewer notes | A short list of unusual things to watch (several calendars, constraints that look contractual, a missing resource table) and, if the contract date is absent, a request for it. The agent does not score the file. |
| Calculate in code | Code | The model and the threshold parameters | A working-day CPM (`lib/cpm`), then the metric-by-metric check already in `lib/checks`: missing logic, open ends, leads, lags, relationship-type mix, hard constraints (contract-looking ones can be excluded), high and negative float, high duration, invalid dates, resources when present, missed tasks and BEI when a target exists, a critical-path test, and a critical-path length index when a planned finish is in the file. |
| Check | Code, then agent | The metrics | Code marks pass / fail / not applicable against the stated limits. The agent drafts a comment list from the failed checks only, citing activity IDs and the metric text. It may not waive a fail, and it may not call the thresholds contract requirements. |
| Produce output | Code | The metrics, the longest path, and the draft comments | A pack: one row per check, activity lists for each fail, the recomputed finish and driving path, the draft return comments, the threshold set and access date of the convention, and the P6-equivalence disclaimer. |
| Display | Code, in Studio | The pack | A review screen: metrics first, evidence lists second, draft comments third, and a decision box (return / accept with comments / accept). |

## Human sign-off points

1. Before the calculation, if the reviewer wants non-default gates (for example SCL's 28-day lag suggestion instead of the 44-day long-lag parameter): they confirm the threshold set. They see the default table and any project override.
2. After the pack is built: the reviewer decides what to return. They see every failed check, the activity IDs, the recomputed finish, why the critical-path test passed or failed, and the draft comment list, which they can edit, drop or add to. The agent does not send the comments to the planner.
3. Optional: the planner receives the signed comment list and re-submits. That later file is a new run of the same workflow, not an automatic re-score of the old one.

## Synthetic demo

Fictional project only: Northgate Pumping Station, contractor's first programme for acceptance. No real client data. Same Monday–Friday calendar and plan start (2026-03-02) as the monthly-update demo. Key date 2026-05-29 as a finish-no-later-than on MS12. The same CPM convention as in `01-monthly-update-review.md` applies. Defects were planted on purpose (a 60-day activity, a negative lag, a 30-working-day lag, an isolated activity, an open-ended design activity, and a Must-Start-On on A010).

Thresholds used: the DCMA-14-style defaults already in `lib/checks` (missing logic 5%, leads 0, lags 5% of relationships, finish-to-start at least 90%, hard constraints 5% of incomplete activities after excluding those that look contractual, high float and high duration 44 working days with a 5% population limit). The critical-path test in this short demo delays the first driving activity by **10** working days; `checks.js` defaults to 200 working days on a real file. The original DCMA manual was not opened.

Every number and date below was computed by `node /workspace/programme/demo-scripts/run-all-demos.js`. Nothing was typed by hand.

### Input (15 activities)

Stored at `/workspace/programme/demo-scripts/input/northgate-submitted-quality.csv`.

```
id,name,dur_wd,predecessors,constraint,constraint_date
A001,Site establishment,5,,,
A002,Excavate wet well,8,A001FS,,
A003,Drive piles,10,A002FS,,
A004,Cast pile caps,6,A003FS,,
A005,Inlet chamber walls,60,A004FS,,
A006,Outlet chamber walls,8,A004FS+30,,
A007,Install inlet MEICA,6,A005SS-2,,
A008,Install outlet MEICA,4,A006FS,,
A009,Cast wet well roof,5,A005FS;A006FS,,
A010,Electrical and ICA,8,A007FS;A008FS;A009FS,MSO,2026-07-13
A011,Testing and commissioning,5,A010FS,,
A013,Landscaping and make-good,6,A001FS,,
A014,Perimeter land drainage,4,,,
A015,ICA supplier design,15,A001FS,,
MS12,Sectional completion,0,A011FS;A013FS,FNLT,2026-05-29
```

The same network can arrive as XER, P6 XML or MSPDI; the demo uses CSV so the planted defects are readable. An XER excerpt for the planted Must-Start-On would look like this (illustrative field names only, not a full export):

```
%T	TASK
%F	task_code	task_name	cstr_type	cstr_date
%R	A010	Electrical and ICA	CS_MSO	2026-07-13
```

Constraint codes in a real XER need the mapping already used in `xer.js`. `02-tools/check.js` still records that some hard-constraint codes were first read from memory; the production workflow should keep using the verified map in `xer.js`.

Assumption, marked as such: the earliest activity with no predecessor (A001) is the natural open start, and the latest with no successor (MS12) is the natural open finish. Both are excluded from the missing-logic and open-end counts, matching `lib/checks`.

### Output (computed)

Recomputed early finish: **2026-07-29**. Margin to the key date 2026-05-29: **-61 calendar days**. Longest path: **A001 → A002 → A003 → A004 → A005 → A009 → A010 → A011 → MS12**. Checks failed: **9 / 10**.

| Check | Title | Result | Unit | Limit | Status |
|---|---|---:|---|---:|---|
| logic_missing | Missing logic | 13.3 | % | 5 | fail |
| open_ends | Open ends (not the project finish) | 2 |  | 0 | fail |
| leads | Leads (negative lags) | 1 |  | 0 | fail |
| lags | Lags | 5.9 | % | 5 | fail |
| rel_types | Finish-to-start share | 94.1 | % | 90 | pass |
| hard_constraints | Hard constraints (non-contractual share) | 6.7 | % | 5 | fail |
| high_float | High total float | 20 | % | 5 | fail |
| negative_float | Negative total float | 11 |  | 0 | fail |
| high_duration | High duration | 6.7 | % | 5 | fail |
| critical_path_test | Critical path test | 0 | wd | 10 | fail |

Finding texts from the run:

- **[FAIL] logic_missing:** 2 of 15 incomplete activities (13.3%) miss a predecessor (1) or a successor (2); limit 5%. Natural open start A001 and natural open finish MS12 are excluded.
- **[FAIL] open_ends:** 2 activities have no successor although they are not the project finish: A014, A015.
- **[FAIL] leads:** 1 relationship has a lead (negative lag); limit 0. A005 SS-2 A007.
- **[FAIL] lags:** 1 of 17 relationships (5.9%) have a lag, 0 of them longer than 44 working days; limit 5%. A004 FS+30 A006.
- **[PASS] rel_types:** 94.1% of relationships are finish-to-start (non-FS: 1 of 17); at least 90% expected. Non-FS: A005 SS A007.
- **[FAIL] hard_constraints:** 2 hard constraints (1 looks contractual: MS12; 1 does not: A010 MS 2026-07-13). Non-contractual hard constraints are 6.7% of incomplete activities; limit 5%.
- **[FAIL] high_float:** 3 of 15 incomplete activities (20%) have total float above 44 working days; limit 5%. A013 TF=54; A014 TF=104; A015 TF=88.
- **[FAIL] negative_float:** 11 incomplete activities have negative total float: A001 TF=-42; A002 TF=-42; A003 TF=-42; A004 TF=-42; A005 TF=-42; A006 TF=-20; A008 TF=-19; A009 TF=-42; A010 TF=-43; A011 TF=-43; MS12 TF=-43.
- **[FAIL] high_duration:** 1 activity (6.7%) has a duration above 44 working days; limit 5%. A005 60 wd.
- **[FAIL] critical_path_test:** Adding 10 working days to A001 moved the project finish from 2026-07-29 to 2026-07-29 (0 working days; the path does not carry the delay through). The Must-Start-On on A010 pins the remaining dates, so a delay upstream of that constraint does not move the finish — which is the point of the test.

Draft comment list for the reviewer (the reviewer decides what to return):

| # | Check | IDs to inspect | Topic |
|---:|---|---|---|
| 1 | logic_missing | A014, A015 | Missing logic |
| 2 | open_ends | A014, A015 | Open ends (not the project finish) |
| 3 | leads | A005→A007 | Leads (negative lags) |
| 4 | lags | A004→A006 | Lags |
| 5 | hard_constraints | A010, MS12 | Hard constraints (non-contractual share) |
| 6 | high_float | A013, A014, A015 | High total float |
| 7 | negative_float | A001, A002, A003, A004, A005, A006, A008, A009, A010, A011, MS12 | Negative total float |
| 8 | high_duration | A005 | High duration |
| 9 | critical_path_test | A001 | Critical path test |

Caveat on this small file: with 15 incomplete activities, a single long-float activity is already 6.7% of the population, so the 5% gates are harsher than they are on a programme of hundreds of activities. A013's 54 working days of float would also appear on a "clean" version of this toy network. The production check is aimed at real submissions; the demo is sized so a person can read every row.

## What it does not do

- It does not accept or reject the programme. That is the reviewer's decision.
- It does not treat DCMA, SCL or CIOB thresholds as contract requirements, and it does not quote those documents in the interface.
- It does not claim equivalence with a P6 quality report or with Acumen. The dates are Groundwork's working-day recalculation.
- It does not repair the logic, split long activities, or rewrite constraints.
- It is not a time-impact, a delay analysis, or an earned-schedule review.
- It does not import Python `xerparser` (GPL-3.0) into the server (research note 4).

## Rough build size

**S, about 5–8 days**, because the metrics already exist in `lib/checks` on top of `lib/cpm`. The work is to present them as a reviewer workflow: a named threshold set, a draft comment list bound to failed checks, a Studio decision screen, and a clear "not a contract rule" sentence that already appears in the teach-me copy. `02-tools/check.js` is the older stand-alone demo of the same idea; it should not remain a second scoring engine. Point it at `checks.js` or mark it as the older page (research note 6, "one calculator").

Depends on: **Platform** (shared CPM and file readers); **Studio** (review and decision UI). First demo can run on XER only.

## Open questions for the owner

1. Default threshold set: keep the DCMA-14-style defaults, offer SCL 28-day long-activity and lag gates as a named alternative, or wait until CIOB PP21 is purchased and read?
2. Should a fail on the critical-path test, or negative float against a contract date, be visually stronger than a fail on a 5% population metric?
3. May the reviewer save a project-specific threshold set, and must that set travel with the signed comment list?
4. Is "accept with comments" a formal status in Studio, or only "return" and "accept"?
