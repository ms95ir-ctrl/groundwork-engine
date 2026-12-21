<!-- Source: earlier sketch #56 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #56. Name-scanned: yes (consultant seat, 2026-12-03).

# Decision trail

Seat: info-search (Project Information Search). This is a workflow sketch only. It is not built, and nothing should be built until the owner approves. All names, identifiers and file extracts below are fictional. No real client data.

## Name

Decision trail — a dated, cited record of what was proposed, agreed, qualified or left open on one topic, so a director can see the trail and confirm it.

## Who runs it and when

The Project Information Search agent runs it when a director, project manager or contract administrator asks what was agreed on a named topic (a temporary-works change, an access arrangement, a material, a sequence, a design query). Typical moments: a progress meeting, a variation discussion, a handover, or a dispute-prevention review. The agent is read-only. It does not issue an instruction or close a decision. The director (or the person they name) reviews the trail and confirms, amends, or marks gaps. A rerun is appropriate when new mail or minutes arrive, or when the as-of date changes.

## Why people ask for it

Construction teams lose a lot of time just finding what was already said. FMI and PlanGrid's 2018 *Construction Disconnected* survey of 599 construction leaders (500 in the United States and 99 in Australia, New Zealand, the United Kingdom and Canada) reported that respondents spent 5.5 hours a week looking for project data, and 14.1 hours a week on that search plus conflict resolution and rework. Autodesk's public write-up of the same study is dated 1 August 2018 and was last updated 24 June 2021: [https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/](https://www.autodesk.com/blogs/construction/survey-plangrid-fmi/). The PDF report is at [https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf](https://pg.plangrid.com/rs/572-JSV-775/images/Construction_Disconnected.pdf). Those figures are self-reported hours from 2018, not a measure of Groundwork.

Directors also ask because decisions are scattered across mail, minutes and registers, and "we agreed it in the meeting" is not the same as a written instruction. The following is a researched summary of public guidance and commentary, not legal advice, and not a substitute for the contract on a live project.

- RIBA Plan of Work 2020 treats information exchanged at the end of a stage as the record of the basis on which later work proceeds. The official overview is at [https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf](https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf). Stage 6 (Handover) is a common moment when earlier decisions have to be reconstructed; the workflow itself is useful from mid-construction, not only at handover.
- ISO 19650 is a paid standard and was not bought. The free UK BIM Framework guidance (Part C, 2nd edition, 2021) describes a common data environment as process plus tools, covering "all information whether it is a construction programme, a record of a meeting, a geometrical model or a contract administration certificate": [https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf](https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf). BSI's public overview is at [https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/](https://www.bsigroup.com/en-GB/products-and-services/standards/iso-19650-building-information-modelling-bim/).
- NEC published forms were not bought. Public ICE commentary on NEC4 notes that the former Risk Register was renamed the Early Warning Register, and that the Project Manager keeps that live record of matters and actions: [https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts](https://www.ice.org.uk/news-views-insights/inside-infrastructure/changes-in-nec4-works-contracts). The CECA NEC4 high-level user guide (Bulletin 52, April 2025) is a public summary of communications and early-warning clause numbers, not the contract itself: [https://www.ceca.co.uk/wp-content/uploads/2025/03/CECA-NEC-Bulletin-Nr-52-NEC4-ECC-High-Level-User-Guide-April-2025.pdf](https://www.ceca.co.uk/wp-content/uploads/2025/03/CECA-NEC-Bulletin-Nr-52-NEC4-ECC-High-Level-User-Guide-April-2025.pdf).
- FIDIC published forms were not bought. Public commentary (for example Lexology's "FIDIC — understanding the need for contemporary records") describes a common practice of keeping contemporaneous records — notices, diaries, correspondence — to substantiate later claims. This workflow is a retrieval and citation aid, not a claim determination, and it does not import printed FIDIC day limits. The file-room tools already take claim clocks from the project's own documents and refuse when an awareness date is missing; this seat should do the same.
- German context: HOAI Leistungsphase 8 is titled, in the public official text, object supervision and documentation. See [https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html](https://www.gesetze-im-internet.de/hoai_2013/anlage_10.html) (researched summary of the public regulation, not fee advice; check the current HOAI edition before relying on a clause number). VOB/B acceptance and documentation duties are also public; § 12 VOB/B (acceptance) is at [https://dejure.org/gesetze/VOB-B/12.html](https://dejure.org/gesetze/VOB-B/12.html). The paid DIN edition of VOB/B was not bought. This is not legal advice.
- The CIOB *Code of Practice for Project Management for the Built Environment* (6th edition, announced 2022) was not bought. CIOB's public announcement is at [https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now](https://www.ciob.org/news/new-edition-of-the-code-of-practice-for-project-management-for-construction-professionals-out-now). No clause-level claim is made from that paid book.

Assumption: on many mid-size projects the binding record of a decision is still a written instruction or an accepted submittal, and minutes alone are not treated as an instruction. The trail must therefore separate "agreed in principle" from "instructed", and must say "not found" when the instruction is missing.

## Steps

Every number, date, age, count and sort order is computed by code from document dates and identifiers. The agent gathers, normalises and drafts wording. A human confirms the trail. Every claim in the output carries a document id and a verbatim quote. Code verifies that the quote is an exact span of the cited document (the improvement described in the file-room tools' research note 02 / PR #13, which today's `checkQuotes` in `server/crew/runner.js` does not yet fully enforce: it can match a span in a joined haystack and it skips most quotes under 25 characters). If the evidence is missing, the row is "not found". The agent does not guess.

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| 1. Get data | Agent, using search tools | The director's topic, optional date range, parties or package, and an explicit as-of date | A candidate set of mail, minutes, instructions, submittals and register rows, each with a document id. Reuse of the file-room tools' `search_documents`, `get_document`, `find_related`, `trace_chain` and `answers_about` where the source is already a file-room document |
| 2. Normalise | Agent proposes; code stores the mapping; human accepts the scope if it is ambiguous | Raw dates, subject lines, aliases ("Pier 2 soffit scaffold" / "P2 access scaffold") | A single topic key, a document list with normalised dates (YYYY-MM-DD), types and parties, plus a visible "what we interpreted" list (excluded items, alias map). No silent drop |
| 3. Study | Agent | Normalised documents | A draft classification of each item: proposal, question, in-principle agreement, qualification, confirmation, instruction, or statement of intent. Contradictions are kept side by side, not resolved |
| 4. Calculate in code | Code | Document dates, types and the as-of date | Chronological order, ages in calendar days, counts by class, duplicate ids removed, and a flag when no instruction (or no minutes, or no mail) exists in the set |
| 5. Check | Code, then agent | Draft trail rows and source texts | Each quote checked against the cited document only. Failed quotes are flagged, not rewritten. Missing classes that the director would expect (for example "written instruction") are explicit "not found" rows, not omitted |
| 6. Produce output | Agent drafts around code-built rows | Verified rows | A dated trail table (see the demo) and a one-paragraph status that uses only computed figures and verified quotes |
| 7. Display | Studio, read-only | The trail artifact | A screen the director can scroll, open each source at the quoted span, and confirm, comment, or send back |

Classes used in the trail (kept short on purpose):

- **Proposal** — a party asks for agreement.
- **Question** — a request for information, not yet a proposal.
- **In-principle agreement, qualified** — minutes or mail record agreement, with a condition still attached.
- **Qualification / request** — a condition, a request for a method statement, or a request for confirmation.
- **Submittal accepted** — a register or transmittal records acceptance (with or without comments).
- **Statement of intent, not an instruction** — someone says they will proceed; the file still has no instruction.
- **Confirmation** or **Instruction** — only when the cited document is that confirmation or instruction.
- **not found** — the class the director would expect is absent from the file.

These labels are a filing aid. They are not a legal characterisation of the document.


## Human sign-off points

1. **Scope check (only if needed).** If the topic hits more than one package or two conflicting aliases, the agent shows the candidate list and asks the director (or their delegate) to confirm the scope before the trail is built. If the question is already precise, this step is skipped.
2. **Director confirmation (required).** The director sees: the topic and as-of date; the trail table in date order; each row's class, age in calendar days, document id, and verified quote; any "not found" row (in the demo, the written instruction); any contradiction (in the demo, a site email that says work will proceed, next to minutes that still require written confirmation); and the counts. They confirm the trail as a fair record, mark a row as out of scope, or add a note that a document is missing from the file. Confirmation does not create an instruction, and it does not change the source files.

## Synthetic demo

Fictional project: Helmsford Riverside Cycle Bridge (RCB). Employer: Helmsford Borough Council. Contractor: Pine & Vale Civil Ltd. Engineer: Kite & Rowan. Director: Mira Lang. As-of date used for every age: **2026-06-15**. Calendar days are end date minus start date. A Python check of these dates is recorded at the end of this section.

Topic asked: "What was agreed about omitting the soffit access scaffold at Pier 2?"

### Input (synthetic, complete)

**RCB-EML-0142**, 2026-03-03, from Tom Reeve (Pine & Vale) to the Engineer:

> We propose to omit the soffit access scaffold at Pier 2 and to use a MEWP from the east berm instead. This avoids a mid-river tie-in. Please confirm whether the Engineer will accept this arrangement.

**RCB-MOM-0009**, Progress Meeting 9, 2026-03-10, item 4.2:

> Agreed in principle to omit the soffit access scaffold at Pier 2, subject to the Engineer's written confirmation and a contractor method statement.

**RCB-EML-0160**, 2026-03-12, from Priya Nair (Kite & Rowan) to the Contractor:

> Please issue the method statement for Pier 2 access without the soffit scaffold. We will review it before any written confirmation is given.

**RCB-REG-SUB-044**, submittal register row, MS-P2-ACC-03 received 2026-03-18, status updated 2026-03-20:

> Method statement MS-P2-ACC-03, Pier 2 access by MEWP, accepted with comments on 2026-03-20.

**RCB-EML-0188**, 2026-03-25, from the contractor's site agent to the package mailbox:

> We will proceed with the MEWP access at Pier 2 from Monday, as agreed at Progress Meeting 9.

No site instruction, engineer's instruction, or variation order in the file mentions Pier 2 soffit scaffold or MS-P2-ACC-03.

### Output (exactly what the director sees)

Topic: omit soffit access scaffold at Pier 2. As of 2026-06-15. Documents searched: mail, progress minutes, submittal register, instruction and variation registers. Written instruction: **not found**.

| Date | Age (calendar days) | Class | Id | Verified quote |
|---|---|---|---|---|
| 2026-03-03 | 104 | Proposal | RCB-EML-0142 | "We propose to omit the soffit access scaffold at Pier 2 and to use a MEWP from the east berm instead." |
| 2026-03-10 | 97 | In-principle agreement, qualified | RCB-MOM-0009 | "Agreed in principle to omit the soffit access scaffold at Pier 2, subject to the Engineer's written confirmation and a contractor method statement." |
| 2026-03-12 | 95 | Qualification / request | RCB-EML-0160 | "Please issue the method statement for Pier 2 access without the soffit scaffold." |
| 2026-03-20 | 87 | Submittal accepted | RCB-REG-SUB-044 | "Method statement MS-P2-ACC-03, Pier 2 access by MEWP, accepted with comments on 2026-03-20." |
| 2026-03-25 | 82 | Statement of intent, not an instruction | RCB-EML-0188 | "We will proceed with the MEWP access at Pier 2 from Monday, as agreed at Progress Meeting 9." |
| — | — | Written instruction | not found | No instruction or variation order in the file cites Pier 2 soffit scaffold or MS-P2-ACC-03. |

Counts (code): 5 documents on the trail, 1 in-principle agreement, 1 accepted method statement, 0 written instructions, 1 statement of intent that sits next to the qualification in the minutes. Days since the in-principle agreement: 97. Days since the method statement was accepted: 87.

Status paragraph the director can confirm: On 2026-03-10 the minutes recorded an in-principle agreement that was expressly subject to written confirmation and a method statement (RCB-MOM-0009). The method statement was later accepted (RCB-REG-SUB-044, 2026-03-20). A written confirmation or instruction is not found. The 2026-03-25 site email (RCB-EML-0188) states an intent to proceed; it is not treated as the missing instruction.

Date check (calendar days to 2026-06-15): 2026-03-03 → 104; 2026-03-10 → 97; 2026-03-12 → 95; 2026-03-20 → 87; 2026-03-25 → 82.

### Existing Groundwork data that could be reused

The file-room tools' fictional Dubai file room already has `answers_about` (RFI paired with a response, dates, days late, and a `response_quote`), `trace_chain`, `find_related`, `activity_file` (documents for one activity in date order, including contradictions), and `get_document`. The planted example "What did the Engineer answer about the PT duct profile at the diaphragm in Span 1?" is a good reuse test for "what was answered", but it is not a decision trail: the current set has no meeting-minutes type and no email mailbox. The 800 formal letters on that project have no subject keys, so they should not be used as a silent stand-in for minutes. A small synthetic mail-and-minutes pack, like the one above, is needed for this demo. Contradictions should be shown the way `activity_file` already shows two disagreeing records and refuses to pick one.

## What it does not do

- It does not decide that a decision is binding, barred, or waived, and it does not issue or draft an instruction for sending.
- It does not import FIDIC, NEC, VOB or HOAI day limits from a printed form. If a clock is shown, it comes from a dated project document, or it is not shown.
- It does not search drawings, models, or scanned PDFs in the first build (text mail, minutes and registers only).
- It does not write back to Aconex, Procore, or any system of record.
- It does not treat minutes as an instruction, and it does not hide a missing instruction.
- It does not use a model to invent a missing quote, date, or id.

## Rough build size

**M, about 8 days.**

Depends on:

- **Platform**, for search across new document types (mail, minutes), deterministic age and count, and quote checking bound to the cited document (`checkQuotes` in `server/crew/runner.js` — the file-room tools' research wishlist item 1, PR #13). This seat should not ship a trail whose quotes can verify against the wrong document.
- **Studio**, for the dated trail, source-span preview, "not found" row, and the director confirm control.
- **File-room tools already on main:** `search_documents`, `get_document`, `find_related`, `trace_chain`, `answers_about`, `activity_file`. Reuse them; do not rebuild a second file room.
- **Change and Claims**, later, if the trail must include variation orders and formal instructions as first-class types. Not required for the synthetic demo above.
- **Daily Site Reporting**, later, if site diaries are admitted as evidence of intent. Not in the first build.
- **Programme**, only if the topic is keyed to an activity id (`activity_file`). Optional.

The first vertical slice is the demo pack in this note, with unit tests for date arithmetic, "not found" when the instruction is absent, and quote verification against the named id.

## Open questions for the owner

1. Is the director always the sign-off, or should a contract administrator be able to confirm a trail for them?
2. Should a confirmed trail be exportable as a PDF or a dated pack that later runs can reopen, or is the on-screen table enough for the first demo?
3. When mail and minutes disagree, is "show both, do not pick" the standing rule (as in the file-room tools today), or should the director be asked to choose a prevailing record?
4. Do we admit site diaries in version 1, or keep the first build to mail, minutes, instructions and registers?
5. Should the as-of date default to today in the user's timezone (Europe/Berlin for this team) or always be set explicitly so a recorded trail does not move?
