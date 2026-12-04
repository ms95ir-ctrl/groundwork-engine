<!-- Source: earlier sketch #69 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #69. Name-scanned: yes (consultant seat, 2026-12-03).

# Three-week look-ahead

## Name

Three-week look-ahead

The site team turns the current master programme into a short look-ahead — here, three weeks from the data date — with crews and materials attached, and the site manager adjusts it before it is used as the working list.

## Who runs it and when

The planner prepares it; the site manager (the last planner on the site) adjusts and signs it, typically every week, from the latest accepted programme update. A monthly update review can feed this workflow, but the look-ahead can also be cut directly from the current master file. The site manager, not the agent, changes dates, drops work that is not ready, or splits a crew.

## Why people ask for it

People ask because a master CPM programme is too coarse to run the next few weeks of work. The Last Planner System® treats look-ahead planning as the step that makes work ready: activities in a short window are listed, constraints are found, and only then is a weekly work plan promised. The Lean Construction Institute's standard-work note says look-ahead windows typically extend from 3 to 12 weeks, with 6 weeks preferred on many projects, and that the look-ahead is updated each week. Source: <https://leanconstruction.org/wp-content/uploads/2023/10/2023_LCI_LeanConstructionPlannerStandard-Work.pdf> (accessed 2026-11-11). An earlier LCI workbook describes the look-ahead as the magnification of the phase schedule over the upcoming weeks, updated weekly, with constraints studied and resources assigned. Source: <https://leanconstruction.org/wp-content/uploads/2022/08/Last-Planner-System-Workbook.pdf> (accessed 2026-11-11). Elecosoft's public note on running look-ahead sessions places the step "around 3–6 weeks before an activity begins". Source: <https://eleco.com/news/last-planner-system-7-tips-for-running-look-ahead-planning-sessions/> (accessed 2026-11-11).

Groundwork already has a three-week default. `lib/update` selects incomplete activities whose early window overlaps the data date plus `lookahead_weeks` (default 3, also offering 2 or 6). The crew agent already answers `look_ahead` on the fictional Dubai network, but that tool returns dates and counts, not a make-ready list of crews and materials for the site manager to adjust.

Assumption, marked as such: this seat's first look-ahead is **three weeks**, because that is already the default in `update.js` and is inside the 3–12-week range LCI describes. Six weeks remains a parameter, not a second workflow. This is not a full Last Planner implementation (no percent-promised-complete log, no weekly work-plan commitments).

FIDIC 2017 clause 8 commentaries (paid books not bought; researched summary only) talk about a contract programme, not a three-week site look-ahead. They are not the source for this workflow.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Human, then agent | The current master programme (XER, P6 XML or MSPDI), its data date, and the look-ahead length if not the default three weeks. Crew and material names come from resource or UDF fields in the file when present; otherwise from a simple project crew/material table the planner keeps. MPP and Asta PP are not read: ask for an XML or XER export. | The file, the window (data date through data date + 3 × 7 calendar days), and a note of whether crews and materials were in the file or in the side table. |
| Normalise | Code | The raw file and the side table | A schedule model with crew and material fields filled or marked missing. Existing path: `lib/xer` plus the resource-name handling already touched in `lib/scenario`. |
| Study | Agent | The model and the window | A draft list of likely make-ready issues (a material whose need-by is before the data date, a crew that appears on two activities the same week) and any missing assignments. The agent does not move a date. |
| Calculate in code | Code | The model, the window, and optional weekly crew capacities | A working-day CPM (`lib/cpm`), the overlap selection already in `update.js` `lookAhead`, working days of each activity that fall in each week, crew-day totals, a need-by date for each material (the activity's early start), and a flag where a stated weekly capacity is exceeded. Capacities that were not in the file are labelled as assumptions. |
| Check | Code, then agent | The calculated look-ahead | Code flags activities with no crew, materials with a need-by already in the past, and capacity overruns. The agent drafts a make-ready note from those flags only. |
| Produce output | Code | The tables and the draft note | A pack: the activity list in early-start order, a crew-loading table by week, a material need-by list, the draft notes, and a copy the site manager can edit without changing the master programme. |
| Display | Code, in Studio | The pack | A three-week board (or table) the site manager can adjust: drop a row, change a crew, mark a constraint removed or still blocking. Adjustments stay on the look-ahead; they are not written back to the master file in this workflow. |

## Human sign-off points

1. Before the calculation, if crews or materials are missing from the file: the planner confirms the side table, or the run proceeds with those fields blank and flagged. They see which activities have no assignment.
2. After the draft look-ahead is built: the site manager adjusts it and signs it as the working list for the next three weeks. They see each activity's early start and finish, remaining duration, total float, whether it is critical, the crew, the material need-by, the weekly crew-day totals, and any capacity flag. Signing it accepts the look-ahead as a site plan, not a change to the contract programme.
3. Optional: the planner sees the signed adjustments the following week, as input to the next cut (and, if they choose, to the monthly update). Writing those adjustments back into the master programme is a different, later step.

## Synthetic demo

Fictional project only: the same Northgate Pumping Station rev 04 used in `01-monthly-update-review.md`, data date Friday 2026-05-01. No real client data. Window: **2026-05-01 to 2026-05-22** (data date + 21 calendar days). Selection rule, the same idea as `lib/update` `lookAhead`: incomplete, non-milestone activities whose early start is on or before the window end and whose early finish is on or after the data date.

Weeks: W1 2026-05-01–2026-05-07, W2 2026-05-08–2026-05-14, W3 2026-05-15–2026-05-22.

Assumption, marked as such: each named crew has a demo capacity of **4 crew-days in any one calendar week**. That figure is not in the programme file; it exists so the loading table can raise a flag the site manager can act on.

Every number and date below was computed by `node /workspace/programme/demo-scripts/run-all-demos.js` from rev 04 of the monthly-update input (activities plus progress CSVs in `/workspace/programme/demo-scripts/input/`). Nothing was typed by hand.

### Input

The master programme is rev 04 of the 13-activity network in `01-monthly-update-review.md` (logic and crews in `northgate-rev02-activities.csv`, progress in `northgate-rev04-progress.csv`). After the monthly-update CPM, the incomplete work at 2026-05-01 is:

- A005 Inlet chamber walls — in progress, 7 working days remaining, early finish 2026-05-12, crew Concrete, material formwork and ready-mix.
- A007 Install inlet MEICA — not started, 6 working days, early start 2026-05-13.
- A008 Install outlet MEICA — not started, 4 working days, early start 2026-05-04.
- A009 Cast wet well roof — not started, 5 working days, early start 2026-05-13.
- A010 Electrical and ICA — not started, 8 working days, early start 2026-05-21.
- A011 Testing and commissioning — not started, early start 2026-06-02, **outside** this three-week window.
- MS12 Sectional completion — milestone, excluded from the look-ahead list.

### Output (computed)

Five activities fall in the window, four of them critical (total float at or under 0 against the 2026-05-29 key date).

| ID | Name | Status | Rem (wd) | Early start | Early finish | TF (wd) | Crit | Crew | Material / plant | Weeks |
|---|---|---|---:|---|---|---:|---|---|---|---|
| A005 | Inlet chamber walls | ip | 7 | 2026-04-23 | 2026-05-12 | -6 | Y | Concrete | Formwork, ready-mix | W1, W2 |
| A008 | Install outlet MEICA | ns | 4 | 2026-05-04 | 2026-05-07 | 3 |  | MEICA | Outlet valves | W1 |
| A007 | Install inlet MEICA | ns | 6 | 2026-05-13 | 2026-05-20 | -6 | Y | MEICA | Inlet pumps, valves | W2, W3 |
| A009 | Cast wet well roof | ns | 5 | 2026-05-13 | 2026-05-19 | -5 | Y | Concrete | Precast roof units | W2, W3 |
| A010 | Electrical and ICA | ns | 8 | 2026-05-21 | 2026-06-01 | -6 | Y | Electrical | ICA panels | W3 |

Constraint check (added with the engine build; computed by code, not part of the original sketch). MS12 carries a stated finish-no-later-than constraint, 2026-05-29. The recomputed early start and finish of MS12 are 2026-06-08, total float -6 working days. The stated date is shown beside the computed dates and is not overwritten:

| ID | Constraint | Stated date | Computed early finish | TF (wd) | Slip (calendar days) | Slip (working days) | Contractual | Severity |
|---|---|---|---|---:|---:|---:|---|---|
| MS12 | FNLT | 2026-05-29 | 2026-06-08 | -6 | 10 | 6 | yes (equals the key date) | High |

ASSUMPTION: a constraint counts as contractual if the input flags it or its date equals the key date; otherwise it is treated as non-contractual and the finding is Medium. Working days are Monday-Friday, no holidays. No finding is raised when the computed finish is on or before the stated date.

Crew loading inside the window (working days of each activity that fall in the three weeks):

| Crew | Activities | Crew-days in window | Breakdown |
|---|---:|---:|---|
| Concrete | 2 | 13 | A005 (8 wd), A009 (5 wd) |
| MEICA | 2 | 10 | A008 (4 wd), A007 (6 wd) |
| Electrical | 1 | 2 | A010 (2 wd) |

Materials that must be on site by the early start (draft make-ready list):

| Activity | Material / plant | Need-by (early start) | Weeks |
|---|---|---|---|
| A005 | Formwork, ready-mix | 2026-04-23 | W1, W2 |
| A008 | Outlet valves | 2026-05-04 | W1 |
| A007 | Inlet pumps, valves | 2026-05-13 | W2, W3 |
| A009 | Precast roof units | 2026-05-13 | W2, W3 |
| A010 | ICA panels | 2026-05-21 | W3 |

Weekly crew-days versus the assumed 4-day capacity:

| Week | Crew | Crew-days | Assumed capacity | Flag |
|---|---|---:|---:|---|
| W1 2026-05-01–2026-05-07 | Concrete | 5 | 4 | OVER |
| W1 2026-05-01–2026-05-07 | MEICA | 4 | 4 | ok |
| W2 2026-05-08–2026-05-14 | Concrete | 5 | 4 | OVER |
| W2 2026-05-08–2026-05-14 | MEICA | 2 | 4 | ok |
| W3 2026-05-15–2026-05-22 | MEICA | 4 | 4 | ok |
| W3 2026-05-15–2026-05-22 | Concrete | 3 | 4 | ok |
| W3 2026-05-15–2026-05-22 | Electrical | 2 | 4 | ok |

Draft notes the site manager would see (every figure is from the run above):

> Five activities are in the three-week window from 2026-05-01 to 2026-05-22; four of them are critical (A005, A007, A009, A010). The Concrete crew is loaded at **5 crew-days** in both W1 and W2 against an assumed capacity of **4** (A005 still running, then A009 from 2026-05-13). Formwork and ready-mix for A005 had a need-by of **2026-04-23**, which is before this data date — the work is already in progress, so this is a check that those materials are actually on site, not a future order. Outlet valves are needed by **2026-05-04**; inlet pumps and precast roof units by **2026-05-13**; ICA panels by **2026-05-21**. A011 Testing and commissioning starts 2026-06-02 and is outside this cut. This look-ahead does not change the master programme.

What the site manager might then do (human step, not computed): defer A009 by a day to ease the Concrete overload, or add a second concrete crew for W2; confirm the inlet pumps will arrive by 2026-05-13. Those edits stay on the signed look-ahead.

## What it does not do

- It does not write adjustments back to the master programme, and it does not re-level the CPM.
- It is not a full Last Planner system: no weekly work-plan commitments, no percent-promised-complete, no constraint log with owners beyond the draft make-ready list.
- It does not invent crews or materials the file and the side table do not contain.
- It does not treat the assumed weekly capacity as a resource limit from P6. Until the user supplies a capacity, an "OVER" flag is an assumption.
- It does not order materials, book plant, or talk to a procurement seat in this first cut.
- It does not use PSPLIB-style synthetic networks as a demo (no crews, no calendars, no materials; research note 5).

## Rough build size

**M, about 8–10 days.** The window selection already exists in `lib/update` (`lookAhead`) on top of `lib/cpm`. The new work is crew-day totals by week, a material need-by list, labelled capacity flags, a Studio board the site manager can edit, and a clean separation between the look-ahead copy and the master programme. Resource names can start from the assignments `xer.js` already reads and from the crew handling in `lib/scenario`. Do not route the dates through `server/crew/data/layla-cpm.js`.

Depends on: **Platform** (shared CPM, XER reader, later XML readers); **Studio** (editable three-week board and sign-off). A commercial or site-controls seat is not required for the first cut if crews and materials come from the file or a planner-kept table.

## Open questions for the owner

1. Is three weeks the product default, or should the first release follow LCI's often-preferred six weeks, with three as an option?
2. Do adjustments the site manager signs stay only on the look-ahead, or is there already a demand to push them back into the master programme in this version?
3. Where do weekly crew capacities come from on a real project: the P6 resource table, a side file, or typist entry each week?
4. Should procurement (need-by dates) be a notification to another seat in a later version, or always a list the site manager carries?
