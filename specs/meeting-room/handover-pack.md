<!-- Source: earlier sketch #57 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #57. Name-scanned: yes (consultant seat, 2026-12-03).

# Handover pack

Seat: info-search (Project Information Search). This is a workflow sketch only. It is not built, and nothing should be built until the owner approves. All names, identifiers and file extracts below are fictional. No real client data.

## Name

Handover pack — everything still open on one work package, gathered for a staff change or a package handover, and checked by the outgoing manager.

## Who runs it and when

The Project Information Search agent runs it when a package manager, resident engineer or section lead is leaving, going on leave, or handing a work package to someone else, and when a director asks "what is still open on this package?" The pack is built at an explicit handover (as-of) date. The outgoing manager checks it before the incoming manager relies on it. The agent is read-only: it does not close RFIs, NCRs or early warnings, and it does not transfer responsibility in the system of record.

## Why people ask for it

When people change, open work is what gets lost: unanswered RFIs, overdue reviews, live early warnings, unagreed variations, and defects still short of a close-out. The cost of searching for that information is documented. FMI and PlanGrid's 2018 *Construction Disconnected* survey of 599 construction leaders reported 5.5 hours a week spent looking for project data, and 14.1 hours a week on that search plus conflict resolution and rework: [https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/](https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/), PDF at [https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf](https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf). Those are 2018 self-reported hours, not a Groundwork measurement.

The following is a researched summary of public guidance, not legal advice, and not a reading of any paid standard that was not bought.

- RIBA Plan of Work 2020 Stage 6 is Handover. The official overview describes handover of the building, aftercare, and close-out of the building contract, and it warns that knowledge is lost if a project-performance review waits until people have moved on: [https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf](https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf). The Stage 6 checklist (RIBA Publishing 2020) includes a structured transfer of information to users and the management team: [https://www.riba.org/media/omnb2bxx/6-handover-checklist-pdf.pdf](https://www.riba.org/media/omnb2bxx/6-handover-checklist-pdf.pdf). This workflow is the same idea applied to a mid-project staff or package change, not only to practical completion.
- ISO 19650 (paid; not bought) is about managing information so later parties can find it. The free UK BIM Framework guidance treats meeting records, programmes and certificates as information to be managed in a common data environment: [https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf](https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf). BSI overview: [https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/](https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/).
- NEC published forms were not bought. Public ICE commentary on NEC4 describes the Early Warning Register as a live record, revised after early-warning meetings, distinct from a general project risk register: [https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts](https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts). An open early-warning row therefore belongs in a package handover pack when the project keeps that register.
- FIDIC published forms were not bought. Public commentary on contemporary records supports keeping correspondence and registers in a state that a successor can read. This pack does not determine a claim and does not copy printed FIDIC periods.
- German context (researched summary, not advice): HOAI Leistungsphase 8 is publicly titled object supervision and documentation, [https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html](https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html). VOB/B acceptance duties, including reservations at formal acceptance, are public at [https://dejure.org/gesetze/VOB-B/12.html](https://dejure.org/gesetze/VOB-B/12.html). The paid DIN edition was not bought. A staff-change pack is not a VOB acceptance, but the same habit applies: known open defects and missing documents are listed, not left implicit.
- The CIOB Code of Practice (6th edition) was not bought. Public announcement: [https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now](https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now).

Assumption: "everything open" means items whose register status is open, unanswered, pending, or not found, at the as-of date, for one named package. It does not mean a full as-built or O&M deliverable set for the completed asset (that is a Stage 6 information exchange, and a different pack).

## Steps

Code computes every age, overdue day count, total, and sort. The agent gathers and drafts. The outgoing manager approves the pack. Every open-item claim has a document id and a verified quote, or an explicit "not found". Quotes are checked by code against the cited document only (see the file-room tools' note 02 / PR #13; today's `checkQuotes` is not yet bound to one document and skips most short spans).

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| 1. Get data | Agent, using existing lookup tools | Package id, handover as-of date, outgoing and incoming names | Raw rows from RFI, NCR, submittal, variation, early-warning / risk, and instruction registers, plus any "expected but missing" deliverable list the project already keeps. Reuse the file-room tools' `make_table`, `scan_data` (`late_responses`, `open_ncr`), `get_metric`, `get_document`, `claim_clock`, and `activity_file` when the package is already in the Dubai file room |
| 2. Normalise | Agent proposes; code stores; outgoing manager confirms if a register is missing or a package alias is unclear | Mixed statuses ("Open", "live", "for review"), text dates, party nicknames | One status model (open, pending review, answered, closed), YYYY-MM-DD dates, a package membership list, and a visible note of registers that were not in the file |
| 3. Study | Agent | Normalised rows | A draft pack grouped by register: what is open, what is overdue at the as-of date, what was recently closed (so the incoming manager does not reopen it), and what was expected but is not found |
| 4. Calculate in code | Code | Due dates, issued dates, close dates, as-of date | Age and overdue days (calendar days: as-of minus due, only when as-of is after due), counts per register, sort (overdue first, then due date, then id), and deduplicated ids |
| 5. Check | Code, then agent | Draft pack and source texts | Quotes verified against the cited document. A row without a source becomes "not found", not a guess. Closed items stay closed only if the register date supports it |
| 6. Produce output | Agent drafts around the code-built tables | Verified rows and counts | A cover sheet (package, people, as-of date, counts) plus one table per register, including a "not found" section |
| 7. Display | Studio, read-only | The pack artifact | A screen and a printable pack the outgoing manager can tick, comment, and confirm. The incoming manager can then open the same pack |

## Human sign-off points

1. **Register coverage (if a usual register is absent).** If, for example, the file has RFIs and NCRs but no early-warning register, the agent says so and asks the outgoing manager whether to continue with "not found" for that register or to exclude it. No silent omit.
2. **Outgoing manager check (required).** Tom Reeve (in the demo) sees the cover counts, every open row with id, due date, overdue days, owner, and a verified quote, the closed-recently list, and every "not found". He confirms the pack, marks an item as already handed to someone else, or notes a missing document. Confirmation does not close any item.
3. **Incoming acknowledgement (optional, later).** Ana Soler can acknowledge she has seen the confirmed pack. That is a receipt, not a technical check. Version 1 can stop after the outgoing check.

## Synthetic demo

Fictional project: Helmsford Riverside Cycle Bridge (RCB). Package: **TW-P2** (Temporary Works, Pier 2). Outgoing manager: Tom Reeve. Incoming manager: Ana Soler. Handover as-of date: **2026-06-15**. Calendar days: as-of minus the relevant date.

### Input (synthetic, complete)

RFI register (CSV snippet):

```csv
id,title,status,issued,response_required_by,answered_on,package
RCB-RFI-0061,MEWP exclusion zone at the east berm,open,2026-05-18,2026-06-01,,TW-P2
RCB-RFI-0044,Cofferdam pump discharge point,closed,2026-04-02,2026-04-16,2026-04-15,TW-P2
```

RCB-RFI-0061 body extract:

> Please confirm the exclusion zone for the MEWP operating from the east berm at Pier 2. Response required by 2026-06-01.

NCR register:

```csv
id,title,status,raised_on,target_close,closed_on,package
RCB-NCR-0014,Missing edge protection on the east berm,open,2026-04-28,2026-05-20,,TW-P2
```

RCB-NCR-0014 body extract:

> Edge protection on the east berm access is incomplete. Target close 2026-05-20.

Submittal register:

```csv
id,title,status,issued,review_due,closed_on,package
RCB-SUB-0077,Revised MEWP lift plan,pending review,2026-05-22,2026-06-05,,TW-P2
```

RCB-SUB-0077 transmittal extract:

> Revised MEWP lift plan for Pier 2 submitted for review, due 2026-06-05.

Variation proposal register:

```csv
id,title,status,submitted,decision_on,package
RCB-VOP-0008,Omit soffit scaffold at Pier 2,pending,2026-05-04,,TW-P2
```

RCB-VOP-0008 extract:

> Proposal to omit the soffit access scaffold at Pier 2 and to proceed by MEWP, submitted 2026-05-04, awaiting instruction.

Early warning register:

```csv
id,title,status,notified,closed_on,package
RCB-EW-0003,River level may cut east berm access,open,2026-04-15,,TW-P2
```

RCB-EW-0003 extract:

> Early warning: a rise in river level may cut the east berm access used by the MEWP.

Expected deliverable list (from the package start-up note RCB-A-012-01): "As-built sketch of the east berm platform to be issued before handover of the temporary works." No document in the file is that as-built sketch.

### Output (exactly what the outgoing manager sees)

**Cover.** Package TW-P2, Helmsford Riverside Cycle Bridge. Outgoing: Tom Reeve. Incoming: Ana Soler. As of 2026-06-15.

Counts (code): **5 open items**, of which **3 overdue**; **1 pending decision** with no due date (aged 42 days); **1 expected document not found**; **1 recently closed RFI** (answered on time). Overdue is counted only where a due or target date exists and is before 2026-06-15.

**Open and overdue (sorted by overdue days, then id)**

| Id | Register | Due or target | Overdue (calendar days) | Age (calendar days) | Owner on file | Verified quote |
|---|---|---|---|---|---|---|
| RCB-NCR-0014 | NCR | 2026-05-20 | 26 | 48 (from 2026-04-28) | Contractor, TW-P2 | "Edge protection on the east berm access is incomplete. Target close 2026-05-20." |
| RCB-RFI-0061 | RFI | 2026-06-01 | 14 | 28 (from 2026-05-18) | Engineer | "Please confirm the exclusion zone for the MEWP operating from the east berm at Pier 2. Response required by 2026-06-01." |
| RCB-SUB-0077 | Submittal | 2026-06-05 | 10 | 24 (from 2026-05-22) | Engineer review | "Revised MEWP lift plan for Pier 2 submitted for review, due 2026-06-05." |

**Open, no due date**

| Id | Register | Submitted or notified | Age (calendar days) | Verified quote |
|---|---|---|---|---|
| RCB-VOP-0008 | Variation proposal | 2026-05-04 | 42 | "Proposal to omit the soffit access scaffold at Pier 2 and to proceed by MEWP, submitted 2026-05-04, awaiting instruction." |
| RCB-EW-0003 | Early warning | 2026-04-15 | 61 | "Early warning: a rise in river level may cut the east berm access used by the MEWP." |

**Not found**

| Expected item | Source of the expectation | Result |
|---|---|---|
| As-built sketch of the east berm platform | RCB-A-012-01, package start-up note | not found in the file as of 2026-06-15 |

**Recently closed (so it is not reopened by mistake)**

| Id | Register | Due | Answered | Days late | Verified quote from the register row |
|---|---|---|---|---|---|
| RCB-RFI-0044 | RFI | 2026-04-16 | 2026-04-15 | 0 (1 calendar day early) | Closed row: "Cofferdam pump discharge point" answered 2026-04-15, required by 2026-04-16. |

Date check: 2026-06-15 minus 2026-05-20 = 26; minus 2026-06-01 = 14; minus 2026-06-05 = 10; minus 2026-05-04 = 42; minus 2026-04-15 = 61; minus 2026-04-28 = 48; 2026-04-16 minus 2026-04-15 = 1 day early.

### Existing Groundwork data that could be reused

The file-room tools already filter documents by package, compute late RFI answers and open NCRs (`scan_data`, `get_metric`, including the known caveat that `rfi.late_percent` currently puts unanswered RFIs in the denominator — the file-room tools' note 04 / PR #12), and can list open NCRs for a package (the German example chip on main asks which NCRs against SC-MEP are still open and how far past the target). `claim_clock` can be included for a package when the question is claims, and it already refuses when an awareness date is missing. `activity_file` can attach programme activity dates for the package. The Dubai file room has no staff-change cover sheet and no "expected deliverable not found" list, so those two pieces are new. Do not reuse the 800 subject-less formal letters as a stand-in for a missing as-built.

## What it does not do

- It does not close, reassign, or approve any item, and it does not send the pack by mail.
- It does not replace a contractual completion handover, an O&M manual, or a Soft Landings aftercare process.
- It does not invent owners or due dates that the register does not carry. If the owner or due date is blank, the pack says so.
- It does not level outstanding variations or determine claims (Change and Claims, and the file-room tools' `claim_clock`, stay in their lanes).
- It does not include permits, programme critical-path risk, or daily site records unless those seats later supply a read-only list for the same package.
- It does not use a model to fill gaps.

## Rough build size

**M, about 7 days.**

Depends on:

- **Platform**, for date arithmetic, overdue rules, counts, and quote checking bound to the cited document.
- **Studio**, for the cover sheet, grouped tables, "not found" block, and the outgoing-manager confirm control.
- **File-room tools on main:** `make_table`, `scan_data`, `get_metric`, `get_document`, package filters, `claim_clock`, `activity_file`. Fixing `rfi.late_percent` (the file-room tools' wishlist item 3) is useful before any pack percentage is shown; the demo above uses counts and overdue days, not that percentage.
- **Programme**, optional, if the pack includes slipping activities for the package.
- **Change and Claims**, optional, for a richer variation and instruction section than a single VOP row.
- **Daily Site Reporting** (Mateo) and **permits** (Lena), later, as extra open-item feeds. Not in version 1.

First slice: the synthetic TW-P2 pack in this note, with tests for overdue days, the "not found" as-built, and the recently closed RFI that must not appear as open.

## Open questions for the owner

1. Is the outgoing manager the only required sign-off, or must the incoming manager also acknowledge in version 1?
2. How far back should "recently closed" go — a fixed 30 calendar days, or a date the outgoing manager sets?
3. Should claims on the package be a default section (reusing `claim_clock`) or only included when the outgoing manager asks?
4. If a live project has no expected-deliverable list, do we omit that section or always show "expected list: not found"?
5. Is a package the right grain, or do we also need a pack by zone, by activity, or by person?
