<!-- Source: earlier sketch #67 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #67. Name-scanned: yes (consultant seat, 2026-12-03).

# Monthly programme update review

## Name

Monthly programme update review

A planner compares this month's programme with last month's (and, when a baseline is on file, with that baseline), has the dates recalculated from the progress, and signs off a short account of the slip.

## Who runs it and when

The contractor's planner (or the client's programme reviewer) runs it once per update cycle, usually monthly, as soon as this month's programme file is ready. The same workflow can be rerun mid-cycle if an exceptional update is issued. The planner signs off the comparison. The project manager sees the signed pack; they do not recalculate the dates.

## Why people ask for it

People ask because an update that is not recalculated from actual progress, or that is not measured against a controlled earlier programme, is not a status report. The US Government Accountability Office's Schedule Assessment Guide (GAO-16-89G, published 22 December 2015) states this as public best practice: an update uses actual progress and keeps the logic, otherwise the forecast is not the status (best practice 9); performance is measured against a controlled baseline (best practice 10). The same guide says a slip on the longest path has to be visible (best practice 6) and that total float is how long a predecessor can slip before the finish moves (best practice 7). Source: <https://www.gao.gov/products/gao-16-89g> and the PDF <https://www.gao.gov/assets/d1689G.pdf> (accessed 2026-11-10).

On projects that use FIDIC 2017, public commentaries (not the paid books, which were not bought) treat clause 8 as requiring a logic-linked programme and a revised programme when the current one no longer reflects actual progress or the contractor's obligations; clause 20 is the claims-notice machinery, not a scheduling method. This is a researched summary of secondary sources collected in the seat's note 3, not legal advice and not a reading of the FIDIC books. Sources include <https://imhora.com/contract-guides/fidic-red-book-2017/clause-8/> and <https://www.stephenahibbert.com/wp-content/uploads/2022/11/Technical-Note-FIDIC-2017-Clause-8-Programming-Delay-Analysis-and-Concurrent-Delay.pdf> (November 2022; accessed 2026-11-10).

VOB/B §6 is about a written hindrance notice and a time extension, not a particular way of analysing the schedule. It is not a reason, by itself, to pick one comparison method. Researched summary only; DIN 1961 / VOB/B was not purchased. Source path: seat note 3, including <https://lxgesetze.de/vob-b-2016/6> (accessed 2026-11-10).

`lib/update` already compares an update with a baseline, reports finish slip in calendar days, changes in the critical set, out-of-sequence progress, and a look-ahead count. The crew tools already answer `monthly_update` and `compare_to_baseline` on the fictional Dubai network. This workflow is that job, specified as a sign-off process rather than a chat answer, and willing to take last month's file as the comparison when a formal baseline is not in the same XER (Oracle's own documentation says baselines do not travel in XER; P6 XML is the documented exchange when a baseline is inside the file. Sources: <https://docs.oracle.com/cd/E80480_01/English/admin/p6_eppm_migration_guide/246421.htm> and <https://help.elecosoft.com/powerproject/english/help/Content/HTML_Topics/Conceptual/Starting_work/Primavera/Xfer_Primavera.htm>, accessed 2026-11-10).

Assumption, marked as such: a monthly cycle is the usual rhythm, but the workflow does not depend on a calendar month. It depends on two dated programmes (and an optional earlier baseline) plus a data date.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Human, then agent | This month's programme and last month's programme, as XER, P6 XML (PMXML) or Microsoft Project XML (MSPDI). Optional: a separate baseline, a progress CSV, the contract key dates, and whether to use retained logic or progress override. MPP and Asta PP are not read: ask for an XML or XER export. | The files, a stated data date, and a short list of what is missing (for example "no baseline in the XER"). |
| Normalise | Code | The raw files | One schedule model per file: activities, the four relationship types, calendars, constraints, actuals, remaining duration, data date, and `nrm.*` notes for anything the reader dropped (hours-versus-days, ignored baselines, first project in the file only). Existing path: `lib/xer` for XER. P6 XML and MSPDI need the Platform reader sketched in research note 4. |
| Study | Agent | The normalised models | A draft map of what changed (activities only in one file, likely key-date milestones, out-of-sequence progress) and a request for any parameter the code cannot choose: retained logic versus progress override when out-of-sequence progress exists, and which milestone is the sectional-completion key date if it is not already marked. The agent does not compute a date. |
| Calculate in code | Code | The two (or three) models and the chosen parameters | A working-day CPM on each file (`lib/cpm`), then the comparison already in `lib/update`: forecast finishes, calendar-day and working-day slip, driving path, activities that joined or left the critical set (total float at or under the threshold, default 0), slip by WBS, and duration-weighted earned schedule from `02-tools/core.js` (`earnedSchedule`: ES, SPI(t), SV(t)), labelled as a time-performance index and not as a second finish forecast. Weight is duration until the file carries cost. |
| Check | Code, then agent | The calculated comparison | Code flags missing IDs, a logic loop, a calendar-reading note, and any activity whose actual dates sit after the data date. The agent drafts a short explanation that may only use figures from the code result (what slipped, whether it sits on the driving path, how the margin to each key date moved). It must not apportion blame or say the contractor is entitled to time. |
| Produce output | Code | The checked result and the agent's draft wording | A pack: finish and key-date table, driving-path table, top slip by WBS and by activity, earned-schedule line, the draft narrative with every number and date bound to a calculated field, and a disclaimer that the dates are Groundwork's working-day recalculation, not a P6 F9 reprint (`cpm.js` is not verified against P6). |
| Display | Code, in Studio | The pack | A two-file comparison the planner can scroll, with the draft narrative beside the tables, and a sign-off box. |

## Human sign-off points

1. Before the calculation, if out-of-sequence progress is found and the parameter was left as "ask": the planner chooses retained logic or progress override. They see the list of out-of-sequence activity IDs.
2. After the pack is built: the planner signs off, sends back, or annotates the narrative. They see the forecast finish this month and last month, slip in calendar days and working days, margin to each key date, the driving path with slip on each activity, the WBS roll-up, SPI(t) clearly labelled as not a finish date, and the draft wording. Signing off accepts the comparison as the update record; it is not an award of time and it is not a contractual determination.
3. Optional, after sign-off: the project manager acknowledges the pack. They see the same finish, margin and short narrative, not the raw relationship table.

## Synthetic demo

Fictional project only: Northgate Pumping Station. No real client data. Calendar: Monday–Friday, no public holidays. Plan start: Monday 2026-03-02. Sectional completion key date: Friday 2026-05-29, applied as a finish-no-later-than late constraint on milestone MS12. Late dates therefore hang from the key date, not from the early finish, so total float on the driving chain of the baseline is the margin to 29 May.

Demo convention, matching `lib/cpm` at a high level: a duration of *D* working days occupies *D* inclusive slots (start = first slot, finish = last slot); a zero-duration milestone occupies one slot and, after an FS predecessor, sits on that predecessor's finish day; an FS lag of 0 lets the successor start on the next working day after the predecessor finishes; remaining work of an in-progress activity starts on the first workday on or after data-date + 1 day, still honouring retained-logic FS predecessors. This demo is not a copy of `cpm.js` and is not verified against P6.

Every number and date below was computed by `node /workspace/programme/demo-scripts/run-all-demos.js`, which loads the throwaway engine in `cpm-demo.js`. Nothing was typed by hand.

### Input (13 activities, two monthly updates)

Logic, crews and materials (rev 02, used as the comparison baseline). Stored at `/workspace/programme/demo-scripts/input/northgate-rev02-activities.csv`.

```
id,name,wbs,dur_wd,predecessors,constraint,constraint_date,crew,material
A001,Site establishment,1.1 Preliminaries,5,,,,General,"Temporary fencing, welfare"
A002,Excavate wet well,1.2 Civils,8,A001FS,,,Earthworks,—
A003,Drive piles,1.2 Civils,10,A002FS,,,Piling,Precast piles (24 no.)
A004,Cast pile caps,1.2 Civils,6,A003FS,,,Concrete,"Ready-mix, cages"
A005,Inlet chamber walls,1.2 Civils,12,A004FS,,,Concrete,"Formwork, ready-mix"
A006,Outlet chamber walls,1.2 Civils,8,A004FS,,,Concrete,"Formwork, ready-mix"
A007,Install inlet MEICA,1.3 MEICA,6,A005FS,,,MEICA,"Inlet pumps, valves"
A008,Install outlet MEICA,1.3 MEICA,4,A006FS,,,MEICA,Outlet valves
A009,Cast wet well roof,1.2 Civils,5,A005FS;A006FS,,,Concrete,Precast roof units
A010,Electrical and ICA,1.3 MEICA,8,A007FS;A008FS;A009FS,,,Electrical,ICA panels
A011,Testing and commissioning,1.3 MEICA,5,A010FS,,,MEICA,—
A013,Landscaping and make-good,1.4 External,6,A001FS,,,General,"Topsoil, fencing"
MS12,Sectional completion,1.5 Completion,0,A011FS;A013FS,FNLT,2026-05-29,—,—
```

Rev 03 progress, data date Friday 2026-04-03 (piling still in progress, 4 working days remaining). Stored at `/workspace/programme/demo-scripts/input/northgate-rev03-progress.csv`.

```
id,status,pct,actual_start,actual_finish,remaining_wd
A001,cp,100,2026-03-02,2026-03-06,0
A002,cp,100,2026-03-09,2026-03-18,0
A003,ip,60,2026-03-19,,4
A013,cp,100,2026-03-09,2026-03-16,0
```

(All other activities remain not started, remaining duration = planned duration.)

Rev 04 progress, data date Friday 2026-05-01 (piling finished on 2026-04-10, later than the rev 03 forecast of 2026-04-09; pile caps took 8 working days against 6 planned; inlet walls in progress with 7 working days remaining; outlet walls finished on the data date). Stored at `/workspace/programme/demo-scripts/input/northgate-rev04-progress.csv`.

```
id,status,pct,actual_start,actual_finish,remaining_wd
A001,cp,100,2026-03-02,2026-03-06,0
A002,cp,100,2026-03-09,2026-03-18,0
A003,cp,100,2026-03-19,2026-04-10,0
A004,cp,100,2026-04-13,2026-04-22,0
A005,ip,41.7,2026-04-23,,7
A006,cp,100,2026-04-23,2026-05-01,0
A013,cp,100,2026-03-09,2026-03-16,0
```

### Output (computed)

Finish movement:

| File | Data date | Forecast finish (MS12) | Slip v baseline (cal d) | Slip v baseline (wd) | Margin to 2026-05-29 (cal d) |
|---|---|---|---:|---:|---:|
| Rev 02 (baseline logic) | 2026-03-02 (plan start) | 2026-05-22 | 0 | 0 | 7 |
| Rev 03 (last month) | 2026-04-03 | 2026-06-01 | 10 | 6 | -3 |
| Rev 04 (this month) | 2026-05-01 | 2026-06-08 | 17 | 11 | -10 |

Rev 04 versus rev 03: the finish moves from 2026-06-01 to 2026-06-08 (**+7 calendar days, +5 working days**). No activities appear in only one file. No activity becomes newly critical, and none that were critical and are still incomplete drop off the critical set.

Activity comparison (rev 04 versus rev 03):

| ID | Name | Status now | Earlier EF | This EF | Slip (cal d) | Slip (wd) | Earlier TF | This TF | Crit then | Crit now |
|---|---|---|---|---|---:|---:|---:|---:|---|---|
| A001 | Site establishment | cp | 2026-03-06 | 2026-03-06 | 0 | 0 | 0 | 0 |  |  |
| A002 | Excavate wet well | cp | 2026-03-18 | 2026-03-18 | 0 | 0 | 0 | 0 |  |  |
| A003 | Drive piles | cp | 2026-04-09 | 2026-04-10 | 1 | 1 | -1 | 0 | Y |  |
| A004 | Cast pile caps | cp | 2026-04-17 | 2026-04-22 | 5 | 3 | -1 | 0 | Y |  |
| A005 | Inlet chamber walls | ip | 2026-05-05 | 2026-05-12 | 7 | 5 | -1 | -6 | Y | Y |
| A006 | Outlet chamber walls | cp | 2026-04-29 | 2026-05-01 | 2 | 2 | 4 | 0 |  |  |
| A007 | Install inlet MEICA | ns | 2026-05-13 | 2026-05-20 | 7 | 5 | -1 | -6 | Y | Y |
| A008 | Install outlet MEICA | ns | 2026-05-05 | 2026-05-07 | 2 | 2 | 5 | 3 |  |  |
| A009 | Cast wet well roof | ns | 2026-05-12 | 2026-05-19 | 7 | 5 | 0 | -5 | Y | Y |
| A010 | Electrical and ICA | ns | 2026-05-25 | 2026-06-01 | 7 | 5 | -1 | -6 | Y | Y |
| A011 | Testing and commissioning | ns | 2026-06-01 | 2026-06-08 | 7 | 5 | -1 | -6 | Y | Y |
| A013 | Landscaping and make-good | cp | 2026-03-16 | 2026-03-16 | 0 | 0 | 0 | 0 |  |  |
| MS12 | Sectional completion | ns | 2026-06-01 | 2026-06-08 | 7 | 5 | -1 | -6 | Y | Y |

Slip by WBS:

| WBS | Slipped | Activities | Largest slip (cal d) | Largest on |
|---|---:|---:|---:|---|
| 1.2 Civils | 5 | 6 | 7 | A005 |
| 1.3 MEICA | 4 | 4 | 7 | A007 |

Driving path in rev 04 (with slip against rev 03): **A005 → A007 → A010 → A011 → MS12**. Each of those early finishes is 7 calendar days later than in rev 03. The largest slip on that path is A005 Inlet chamber walls.

Earned schedule, duration-weighted, using the arithmetic in `02-tools/core.js`. Weight is duration because the demo file has no cost loading. SPI(t) = ES / elapsed working days; SV(t) = ES − elapsed working days. This is a time-performance index, not a CPM finish forecast.

| Data date | Elapsed (wd) | Planned % (PV) | Earned % (EV) | ES (wd) | SPI(t) | SV(t) (wd) |
|---|---:|---:|---:|---:|---:|---:|
| 2026-04-03 | 25 | 37.3 | 30.1 | 19 | 0.76 | -6 |
| 2026-05-01 | 45 | 80.7 | 57.8 | 35.5 | 0.79 | -9.5 |

Duration-weighted percent complete from remaining durations: rev 03 30.1%; rev 04 57.8%.

Draft narrative the planner would see (every figure is from the run above):

> At the data date 2026-05-01 the recalculated forecast for Sectional completion (MS12) is **2026-06-08**. That is **7 calendar days / 5 working days** later than last month's forecast of **2026-06-01**, and **17 calendar days / 11 working days** later than the baseline finish of **2026-05-22**. The margin to the key date 2026-05-29 is **-10 calendar days** (late). The driving path is A005 → A007 → A010 → A011 → MS12. The largest slip on that path versus last month is A005 Inlet chamber walls, **7 calendar days** (early finish moves from 2026-05-05 to 2026-05-12; remaining duration 7 working days). Most of the new slip sits in WBS 1.2 Civils. Duration-weighted SPI(t) at this data date is **0.79** and SV(t) is **-9.5 working days**; those figures measure earned time against the baseline, not the CPM finish. This comparison is not a determination of entitlement.

## What it does not do

- It does not award time, decide concurrent delay, or produce a time-impact analysis. That is a different workflow (the prospective time-impact skill in research note 6 / AACE 52R-06 and the SCL Protocol; the paid AACE recommended practices were not bought).
- It does not reprint Primavera or Microsoft Project dates as if they were this engine's dates. It recalculates on a working-day CPM and says so.
- It does not read MPP or Asta PP, and it cannot take a baseline out of an XER (the format does not carry one).
- It does not level resources or change the programme. A what-if remains a separate, uncommitted scenario.
- It does not quote VOB/B, FIDIC or DIN in the interface, and it does not use a "DIN 69900 term" (DIN 69900:2009-01 was not purchased).
- Academic generators such as PSPLIB are not used as demo projects: they have no calendars, progress or contract dates (research note 5).

## Rough build size

**M, about 8–12 days**, because the comparison already exists in `lib/update` on top of `lib/cpm`. The work is to treat last month's file as a first-class comparison (not only a formal baseline), hook duration-weighted earned schedule from `02-tools/core.js` into the update result and label it, bind the narrative to calculated fields, and add a Studio sign-off screen.

Depends on: **Platform** (shared CPM and, later, P6 XML / MSPDI readers; first demo can run on the existing XER reader plus a progress CSV); **Studio** (display and sign-off). No other seat is required for the first cut. Do not wire this through `server/crew/data/layla-cpm.js` or a second copy of the arithmetic; research note 6 already flags the three CPM engines as a consistency risk.

## Open questions for the owner

1. Is last month's signed-off file the comparison of record, or must every monthly review also show the original baseline side by side (the demo shows both)?
2. Should earned schedule appear on the first release, or wait until a test locks SPI(t) on a short chain and the weighting is always labelled?
3. Default for out-of-sequence progress: ask every time, or remember the project's last choice (retained logic versus progress override)?
4. When P6 XML and MSPDI readers land, should a baseline packed inside one XML file be preferred to a second uploaded file?
