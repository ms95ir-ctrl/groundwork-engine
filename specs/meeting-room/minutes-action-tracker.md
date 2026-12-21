<!-- Source: earlier sketch #55 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #55. Name-scanned: yes (consultant seat, 2026-12-03).

# Meeting-minutes action tracker

Seat: info-search (Project Information Search). This is a workflow sketch only. It is not built, and nothing should be built until the owner approves. All names, identifiers and file extracts below are fictional. No real client data.

## Name

Meeting-minutes action tracker — actions taken from the minutes, matched to later correspondence, with open and overdue items flagged, and closure confirmed by the chair.

## Who runs it and when

The Project Information Search agent runs it after a progress, early-warning, design, or package meeting, when the chair or the contract administrator wants to know which recorded actions are still open. It can also be rerun before the next meeting, so the agenda starts from a checked list rather than from memory. The agent extracts actions, matches later mail or register entries, and computes due and overdue dates. It does not mark an action closed. The chair confirms closure, or leaves the item open.

## Why people ask for it

Actions agreed in a room are easy to lose in the following week's mail. People then spend time reconstructing who was meant to do what. FMI and PlanGrid's 2018 *Construction Disconnected* survey of 599 construction leaders reported 5.5 hours a week looking for project data and 14.1 hours a week on that search plus conflict resolution and rework: [https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/](https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/), PDF at [https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf](https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf). Those are 2018 self-reported hours, not a Groundwork measurement.

The following is a researched summary of public guidance, not legal advice, and not a reading of paid contract forms that were not bought.

- ISO 19650 (paid; not bought). The free UK BIM Framework guidance (Part C, 2nd edition, 2021) explicitly includes "a record of a meeting" among the information a common data environment should manage: [https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf](https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf). BSI overview: [https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/](https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/).
- RIBA Plan of Work 2020 stresses that information exchanged at the end of a stage should record the basis for later work: [https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf](https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf). Minutes are one of those records. This tracker does not itself perform a Stage 6 handover.
- NEC published forms were not bought. Public ICE commentary on NEC4 describes early-warning meetings and a live Early Warning Register of matters and actions, updated by the Project Manager: [https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts](https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts). Public CECA Bulletin 52 (April 2025) summarises the early-warning clause numbers: [https://www.ceca.co.uk/wp-content/uploads/2025/03/CECA-NEC-Bulletin-Nr-52-NEC4-ECC-High-Level-User-Guide-April-2025.pdf](https://www.ceca.co.uk/wp-content/uploads/2025/03/CECA-NEC-Bulletin-Nr-52-NEC4-ECC-High-Level-User-Guide-April-2025.pdf). The same "record the action, then check it later" habit applies to ordinary progress-meeting actions.
- FIDIC published forms were not bought. Public commentary on contemporary records supports keeping minutes and later letters in a retrievable trail. This tracker does not start a claim clock and does not copy printed FIDIC periods.
- German context (researched summary, not advice): HOAI Leistungsphase 8 includes documentation of the works, [https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html](https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html). Meeting actions on a German project should still be closed against a written record, not against memory. The paid DIN edition of VOB/B was not bought.
- The CIOB Code of Practice was not bought. Public announcement only: [https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now](https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now).

Assumption: an action is closed only when the chair confirms it, even if a later letter looks like a complete response. A match proposed by the agent is a candidate, not a closure. If no later document is found, the status is "open — evidence not found", never a guessed "done".

## Steps

Code computes due status, early or late days, overdue days at the as-of date, counts, and sort. The agent extracts and proposes matches. The chair confirms. Every extracted action and every proposed match carries a document id and a quote verified by code against that document (the file-room tools' note 02 / PR #13; bind quotes to the cited document, do not use the current joined-haystack `checkQuotes` behaviour as the long-term rule).

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| 1. Get data | Agent | Minutes of one meeting (or a short series), plus later mail, letters and register rows up to the as-of date | Minutes text with a document id, and a correspondence set. If a file-room tool already holds letters or RFIs, reuse `search_documents`, `get_document`, and the pairing idea in `answers_about` |
| 2. Normalise | Agent proposes; code stores; chair accepts the action list if numbering is messy | Action wordings, names, and dates in mixed formats ("by next Friday", "w/c 11 May") | A numbered action list with a single owner, a YYYY-MM-DD due date where one can be parsed, and a visible list of actions whose due date could not be parsed (those stay "due date not found", and no overdue figure is invented) |
| 3. Study | Agent | Actions plus later documents | For each action, zero or more candidate later documents, with a quote that appears to complete, refuse, or only acknowledge the action. No auto-close |
| 4. Calculate in code | Code | Due dates, evidence dates, as-of date | For each action: days early or late against the due date if evidence exists; overdue days if still open at the as-of date; counts of open, open-and-overdue, candidate-closed, and evidence-not-found; sort (overdue first) |
| 5. Check | Code, then agent | Draft rows and source texts | Action quotes verified against the minutes. Evidence quotes verified against the later document. A proposed match with a failed quote is dropped or flagged, not silently kept. No evidence means "not found" |
| 6. Produce output | Agent drafts around code-built rows | Verified actions and candidates | An action table with status, dates, days, ids and quotes, plus a short count line for the chair |
| 7. Display | Studio, read-only | The tracker artifact | A screen on which the chair can open both quotes, confirm closure, reject a match, or leave the item open |

## Human sign-off points

1. **Action list check (if extraction is uncertain).** If an item in the minutes might or might not be an action (a discussion with no owner, or a due date written as "asap"), the chair sees the candidate list and confirms which rows are actions and which due dates stand. If the minutes already have a clean action list, this step is skipped.
2. **Chair confirmation of closure (required).** Priya Nair (in the demo) sees, for each action: the minutes quote, the owner, the due date, any candidate evidence with its date and verified quote, and the computed days early, late, or overdue. She confirms closure, rejects the match (item stays open), or records that evidence is still not found. The agent never closes on its own.

## Synthetic demo

Fictional project: Helmsford Riverside Cycle Bridge (RCB). Meeting: Progress Meeting 12, **RCB-MOM-0012**, held **2026-05-04**, chaired by Priya Nair (Kite & Rowan). As-of date for the rerun: **2026-06-15**.

### Input (synthetic, complete)

Minutes extract, RCB-MOM-0012, section 7 Actions:

> Action 12.1 — Contractor to issue the revised MEWP method statement for Pier 2 by 2026-05-11.
> Action 12.2 — Engineer to confirm the pile-cap bolt layout at Pier 2 by 2026-05-18.
> Action 12.3 — Employer to issue the east berm access dates for June by 2026-05-25.
> Action 12.4 — Contractor to close out NCR-0014 (edge protection on the east berm) by 2026-06-01.

> Item 6.4 (discussion only, not listed under Actions): The Contractor noted that river levels would be watched daily.

The tracker does not create an action from item 6.4: it has no owner and no due date, and it is not in the Actions section. If a later run were asked to treat "watch daily" as an action, the due date would be **not found** and no overdue figure would be computed.

Later correspondence and registers:

**RCB-EML-0240**, 2026-05-10, Tom Reeve to the Engineer:

> Please find attached the revised MEWP method statement for Pier 2, issued today in response to Action 12.1 of Progress Meeting 12.

**RCB-LET-0031**, 2026-05-20, Priya Nair to the Contractor:

> We confirm the pile-cap bolt layout at Pier 2 is as shown on drawing RCB-STR-221 Rev C, in response to Action 12.2.

No letter, email, or instruction in the file after 2026-05-04 issues east berm access dates for June.

**RCB-NCR-0014** register row still open as of 2026-06-15, target close 2026-05-20, no `closed_on` date. Register extract:

> RCB-NCR-0014 Edge protection on the east berm, status open, target close 2026-05-20.

### Output (exactly what the chair sees)

Meeting RCB-MOM-0012 (2026-05-04). Tracked as of 2026-06-15. Counts (code): 4 actions extracted; 2 with candidate evidence (1 early, 1 late); 2 open with evidence not found, both overdue; 0 closed (the chair has not confirmed yet).

| Action | Minutes quote (RCB-MOM-0012) | Owner | Due | Candidate evidence | Evidence quote | Days vs due | Status at 2026-06-15 | Overdue (calendar days) |
|---|---|---|---|---|---|---|---|---|
| 12.1 | "Contractor to issue the revised MEWP method statement for Pier 2 by 2026-05-11." | Contractor | 2026-05-11 | RCB-EML-0240, 2026-05-10 | "Please find attached the revised MEWP method statement for Pier 2, issued today in response to Action 12.1 of Progress Meeting 12." | 1 day early | Candidate — awaiting chair | — |
| 12.2 | "Engineer to confirm the pile-cap bolt layout at Pier 2 by 2026-05-18." | Engineer | 2026-05-18 | RCB-LET-0031, 2026-05-20 | "We confirm the pile-cap bolt layout at Pier 2 is as shown on drawing RCB-STR-221 Rev C, in response to Action 12.2." | 2 days late | Candidate — awaiting chair | — |
| 12.3 | "Employer to issue the east berm access dates for June by 2026-05-25." | Employer | 2026-05-25 | not found | No later mail, letter or instruction in the file issues those dates. | — | Open — evidence not found | 21 |
| 12.4 | "Contractor to close out NCR-0014 (edge protection on the east berm) by 2026-06-01." | Contractor | 2026-06-01 | not found as closed | RCB-NCR-0014 remains open ("status open, target close 2026-05-20"). An open register row is not evidence of close-out. | — | Open — evidence not found | 14 |

If the chair confirms 12.1 and 12.2, the confirmed list becomes: 2 closed (of which 1 closed late), 2 still open and overdue. Until that click, both 12.1 and 12.2 stay candidates.

If the chair rejects 12.2, for example because the drawing revision still needs a site mark-up, the row stays open. Overdue days are then computed from the original due date: 2026-06-15 minus 2026-05-18 = 28 calendar days. The late letter remains listed as evidence, but it is not treated as closure.

Date check: 2026-05-11 minus 2026-05-10 = 1 day early; 2026-05-20 minus 2026-05-18 = 2 days late; 2026-06-15 minus 2026-05-25 = 21 overdue; 2026-06-15 minus 2026-06-01 = 14 overdue.

### Existing Groundwork data that could be reused

The file-room tools' `answers_about` already pairs an RFI with its response, returns due and answered dates, days late, and a `response_quote` meant to be copied verbatim. That pairing and quote pattern should be reused for "action → later letter". `get_document` and `find_related` can open the candidate. Quote checking should follow the tighter rule in research note 02 (bind the quote to the cited id; require short dates and ids to be checked). The Dubai file room, as of the file-room tools research notes, has no meeting-minutes document type and no action register, so a small synthetic minutes pack like RCB-MOM-0012 is required. Do not lean on the 800 subject-less formal letters: they cannot carry an action response. NCR open/closed dates from the NCR register (and the caveat that some close-out state is labelled synthetic) can back actions such as 12.4.

## What it does not do

- It does not close an action, send a chaser, or write a new item into the minutes.
- It does not treat "asap", "unverzüglich", or "before the next meeting" as a number of days. If no calendar date can be parsed, it says "due date not found" and it does not compute overdue days. (The same rule the file-room tools' research note 03 set for German notice wording.)
- It does not start a contractual claim clock from a meeting action.
- It does not transcribe audio or video of the meeting in version 1 (text minutes only).
- It does not merge two meetings' actions until the chair has accepted both action lists.
- It does not use a model to invent a match.

## Rough build size

**S, about 5 days.**

Depends on:

- **Platform**, for calendar-day arithmetic, sorting, counts, and quote checking bound to the cited document (`checkQuotes`, the file-room tools' wishlist item 1).
- **Studio**, for the action table, side-by-side quotes, and the chair's confirm or reject control.
- **File-room tools:** the `answers_about` pairing-and-quote pattern, `get_document`, `find_related`, and NCR register dates. Minutes ingest is new.
- **Daily Site Reporting**, later, only if a site note is allowed as evidence. Not in version 1.
- **Change and Claims**, not required for the first demo.

This is the smallest of the three sketches: one minutes extract, a handful of later letters, exact dates, and a forced "not found". It is a good first build and a good first demo.

## Open questions for the owner

1. May the chair delegate confirmation, or must the named chair always be the one who closes an action?
2. If evidence arrives late, do we show both "closed late" (against the due date) and the chair's confirmation date, and keep both when they differ — the same stance the file-room tools take when a stored slip disagrees with a date-derived slip?
3. Are verbal completions recorded only in the next minutes acceptable evidence, or must evidence be a letter, mail, or register change?
4. Should version 1 track a single meeting, or a rolling log across a series, with ids that survive a rerun?
5. Do we need German and Arabic minutes in the first demo, or is an English pack enough to prove the loop?
