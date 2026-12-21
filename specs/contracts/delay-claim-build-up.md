<!-- Source: earlier sketch #63 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #63. Name-scanned: yes (consultant seat, 2026-12-03).

# Delay claim build-up

A process a claims lead already recognises: for one delay event, the file is gathered (programme, site records, letters), time and cost are computed in code from those inputs, and a human reviews the case before anyone sends it.

This is a single-event build-up that a mid-size team can run in days, not a full multi-window forensic analysis. The method used in the demo is a simplified prospective time-impact on a small programme, in the spirit of the contemporaneous time-impact guidance in the Society of Construction Law *Delay and Disruption Protocol*, 2nd edition (February 2017). That Protocol is guidance, not a contract, and it gives way to the project’s own contract and governing law. AACE International Recommended Practice 29R-03 (*Forensic Schedule Analysis*) is relevant to a later, denser forensic method set; it is a paid practice and was not bought, so it is not applied here.

The lab project used in the demo, Riverside Lab Authority / Willow Brook Culvert (WB-CUL-01), is fictional. No real client data is used. Legal and method content is a researched summary of the cited public sources, not law and not an expert determination.

## Who runs it and when

The change-and-claims agent runs this when the claims lead (or the commercial manager) picks one delay event that is already on the change register, usually after a notice decision, and asks for a case to review.

Code computes every affected date, every extension-of-time length, and every money total that the output displays. The agent gathers the programme snapshot, the records and the letters, and drafts the case narrative. The claims lead reviews the case and decides whether it is ready to issue, needs more records, or should be left. The agent does not submit a claim.

## Why people ask for it

People ask because a delay argument that is only a letter, with no programme arithmetic and no cost build-up, is hard to review, and because the method should be visible.

- The SCL Protocol 2nd edition (February 2017) is published free by the Society of Construction Law. It is not a contract document, does not take precedence over the express terms or the governing law, and is general guidance rather than a statement of the law. It discusses contemporaneous assessment of extensions of time, the use of a time-impact analysis on an accepted programme for a current event, the need for records, and the separate treatment of delay (time) and disruption (productivity). It also discusses concurrent delay and prolongation cost as issues that depend on the contract and the facts. This sketch uses only that public guidance, summarised, as the reason for a small, method-labelled time-impact and a cost sheet that only adds lines the file actually supports. Sources: [SCL Protocol page](https://www.scl.org.uk/resources/delay-disruption-protocol); [SCL Protocol 2nd edition PDF](https://www.scl.org.uk/sites/default/files/documents/SCL_Delay_Protocol_2nd_Edition_Final.pdf).
- AACE 29R-03 is the usual cited recommended practice for classifying forensic schedule methods. It was not bought (AACE recommended practices are sold to non-members; members receive them as a benefit). This workflow therefore does not claim a 29R-03 method implementation protocol, and does not use 29R-03 labels. Source: [AACE 29R-03 catalogue entry](https://www.pathlms.com/aace/courses/2928/documents/3813); [contents page](https://web.aacei.org/docs/default-source/toc/toc_29r-03.pdf).
- Contract entitlement (FIDIC Sub-Clause 8.5 / 20.2, NEC compensation events, JCT Relevant Events, VOB/B § 6) is out of scope of the arithmetic. The case may *cite* a clause label as written in the project file. Whether the event is a Relevant Event, a compensation event or a hindrance is a human decision. Paid contract texts were not bought.

Assumption, marked as such: a first useful case is one event, one accepted programme, one method, and a cost sheet built from stated rates and recorded standing resources. Concurrent delay, disruption, and a collapsed as-built or windows analysis are later work.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| 1. Get data | Agent | The chosen event; the accepted programme snapshot (or a small activity table); site records and letters linked to the event; cost rates and any recorded standing-resource days; the authored calendar and method pack; desk date | A bundle with a completeness list. Each item is `present`, `missing`, `not applicable`, `not assessed`, or `invalid format`. Missing items are not filled in |
| 2. Normalise | Agent, with code for dates, calendars, quantities and money | The bundle and the lab working-week / holiday table named by the pack | A structured event (start, finish, unit), a normalised activity table (ids, durations, links, planned starts and finishes), and cost lines with units as written |
| 3. Study | Agent | The normalised bundle | A method choice already authorised by the pack (in the first build: single-event time-impact); the activities claimed to be affected, each tied to a record; a list of questions where a record is thin. The agent does not pick a more generous method to improve the result |
| 4. Calculate in code | Code | The activity table, calendar, event window, and cost rates | Planned completion; impacted starts and finishes; extension of time in the authored unit (and the calendar-day span, labelled as a span, not as a second EOT); prolongation = EOT × stated preliminary rate, plus any standing-resource lines that have both a quantity and a rate. Anything else is `not calculated` |
| 5. Check | Code, then the agent | Coded dates and amounts, and a replay on the same calendar | A check log: working-day counts replay; no activity finish precedes its start; totals equal the sum of calculated lines; method and calendar versions stated. The agent may flag a weak record, not change a number |
| 6. Produce output | Agent drafts the narrative; code locks the figures | The checked results and the source list | A short case pack: completeness list, time-impact result, cost sheet, and a draft claims letter. Every date and amount in the letter is the coded value |
| 7. Display | Studio, on the project room | The case pack | A review screen for the claims lead: programme before and after, cost lines, gaps, and a ready / not-ready decision |

## Human sign-off points

The claims lead reviews the case.

They see: the event and its sources; the completeness list; the method and calendar versions; the planned and impacted completions; the coded EOT; the cost sheet, with `not calculated` lines left visible; the check log; and the draft letter.

They choose `ready to issue`, `needs more records`, or `do not issue`. Ready to issue is still not a transmission. Sending remains a director decision, and may sit with the notice-deadline workflow if a further notice or particulars letter is required.

The claims lead may reject the method pack, the calendar, or an affected-activity link. They may not type over a coded date or amount. A rejected input is rerun.

## Synthetic demo

Fictional lab project WB-CUL-01, Willow Brook Culvert. Timezone: Europe/Berlin. Desk date: 2026-06-15, after the late-access event has started, so the impact is calculated prospectively on the accepted programme.

Authored calendar `lab-weekdays-no-holidays-v1`: Monday to Friday are working days; Saturday and Sunday are not; **no public holidays are loaded**. 4 June 2026 is therefore treated as a working day in this lab calendar. That is a lab choice, not a statement about any German Land (Corpus Christi 2026 falls on 4 June and is a holiday in some Länder; this pack does not load that table). If a later pack requires a Land holiday table and the table is not loaded, the impact is `not calculated`.

Method pack `TIA-single-event-lab-v1`: insert the event as a period that withholds the start of the named activity; recalculate successors on the same calendar; EOT is the number of working days from the first working day after planned completion through the new completion. No concurrency rule is applied in this pack; the output states that concurrency was not assessed.

The arithmetic below was checked with a short Python script before this sketch was saved.

### Input (synthetic, shown in full)

`programme.csv` — accepted programme snapshot P-REV-04, dated 2026-05-01

```csv
activity_id,name,duration_wd,planned_start,planned_finish,predecessor
A,Site establishment,10,2026-05-04,2026-05-15,
B,West bank excavation,10,2026-05-18,2026-05-29,A
C,Culvert install (west),15,2026-06-01,2026-06-19,B
D,East bank works,15,2026-05-18,2026-06-05,A
E,Reinstatement,10,2026-06-22,2026-07-03,"C,D"
```

`event.json`

```json
{
  "event_id": "EV-01",
  "name": "Late access to the west bank",
  "withholds_activity": "C",
  "window_start": "2026-06-01",
  "window_finish": "2026-06-12",
  "unit": "working_day",
  "stated_in": ["C-061 (2026-03-03)", "SITE-044 (2026-06-01)"]
}
```

`cost-rates.csv`

```csv
item,unit,rate_eur,source
Site preliminaries (time-related),working_day,1150.00,prelims-sheet-P3
80t crane standing,working_day,1800.00,plant-hire-005
Head-office overhead,working_day,,not in file
```

`SITE-044.csv` — extract of the site record

```csv
date,resource,status
2026-06-03,80t crane,standing — no access to lift at the west outfall
2026-06-04,80t crane,standing — no access to lift at the west outfall
```

`letters`: C-061 (awareness of late access, 2026-03-03) is present. A formal notice is recorded as “drafted, not sent” on the notice-deadline workflow. That fact is shown; it is not cured by this pack.

### Exact output

Completeness list:

| Item | Status |
| --- | --- |
| Accepted programme P-REV-04 | present |
| Event window in a source | present (C-061, SITE-044) |
| Lab calendar | present (`lab-weekdays-no-holidays-v1`) |
| Method pack | present (`TIA-single-event-lab-v1`) |
| Time-related preliminaries rate | present |
| Standing-plant record and rate | present (2 working days, 80t crane) |
| Head-office overhead rate | missing — cost line not calculated |
| Disruption / productivity records | missing — disruption not calculated |
| Notice actually sent | not assessed as a legal step; the notice workflow shows a draft only |
| Concurrent delay | not assessed (pack does not apply a concurrency rule) |

Time-impact result (calendar `lab-weekdays-no-holidays-v1`):

| Item | Planned | Impacted |
| --- | --- | --- |
| C Culvert install (west) | 2026-06-01 to 2026-06-19 (15 wd) | 2026-06-15 to 2026-07-03 (15 wd) |
| E Reinstatement | 2026-06-22 to 2026-07-03 (10 wd) | 2026-07-06 to 2026-07-17 (10 wd) |
| A, B, D | unchanged | unchanged |
| Completion | 2026-07-03 | 2026-07-17 |

Coded workings (locked in the output):

- Event window 2026-06-01 to 2026-06-12 on this calendar is 10 working days (1–5 and 8–12 June 2026). 4 June is a Thursday and is a working day in this lab calendar.
- Activity C cannot start until 2026-06-15. Fifteen working days from 15 June end on 2026-07-03 (15–19 June, 22–26 June, 29–30 June, 1–3 July).
- Activity E starts on the next working day, 2026-07-06, and ten working days end on 2026-07-17 (6–10 and 13–17 July).
- Planned completion 2026-07-03, new completion 2026-07-17. Calendar span: 14 calendar days. EOT in the authored unit: 10 working days (6–10 and 13–17 July). The 14-day span is not reported as the EOT.

Cost sheet:

| Line | Qty | Rate (EUR) | Amount (EUR) | Basis |
| --- | --- | ---: | ---: | --- |
| Time-related site preliminaries | 10 wd | 1,150.00 /wd | 11,500.00 | EOT × prelims-sheet-P3 |
| 80t crane standing | 2 wd | 1,800.00 /wd | 3,600.00 | SITE-044, 3 and 4 June × plant-hire-005 |
| Head-office overhead | — | not in file | not calculated | missing rate |
| Disruption | — | no records | not calculated | missing records |
| **Calculated case total** |  |  | **15,100.00** | Sum of calculated lines only |

11,500.00 + 3,600.00 = 15,100.00 EUR.

Draft case header (not issued):

```
Willow Brook Culvert (WB-CUL-01)  [fictional]
Delay case EV-01  —  late access to the west bank
Method: TIA-single-event-lab-v1  |  Calendar: lab-weekdays-no-holidays-v1
Calculator: delay-case-lab-0.1  |  Desk date: 2026-06-15 (Europe/Berlin)

Coded result, for the claims lead's review, not for issue:
extension of time 10 working days; impacted completion 17 July 2026;
calculated cost 15,100.00 EUR. Head-office overhead and disruption
are not calculated. Concurrency was not assessed. This is not an
expert determination and not a legal finding of entitlement.
```

## What it does not do

- It does not decide entitlement, concurrency, or liability, and it does not issue the case.
- It does not run a windows analysis, a collapsed as-built, or any method labelled under AACE 29R-03, which was not bought.
- It does not assess disruption, acceleration, or head-office overhead unless the pack and the records both support a coded line.
- It does not invent missing programme logic, a missing holiday, or a missing rate. Those results are `not calculated`.
- It does not replace the notice-deadline workflow, and it does not treat a draft notice as a notice that was sent.
- It does not time-impact more than one event in the first build, and it does not rebase or update the live programme.
- It does not use real client data, and it does not sign a claim.

## Rough build size

**L — about 18 working days.**

Depends on: **Platform** (calendar and date engine, cost totals, replayable desk date); **Studio** (before / after programme view, cost sheet, review decision); **programme-review** (accepted programme snapshot, activity logic, later a real XER or equivalent — a first build can use a CSV activity table of the kind shown here); **daily-site-reporting** (standing-resource and hindrance records); **project-info-search** (letters linked to the event); **quantities-cost** (if preliminaries or rates come from a bill rather than a small rate file). Soft depends on the **change register** (the event already logged) and **notice deadline tracking** (whether a notice was drafted or sent).

A first slice, CSV programme plus one event and a cost sheet, could be shown sooner (about 8 days) and then joined to programme-review.

## Open questions for the owner

1. Is a CSV activity table acceptable for the first demo, or must the first build already consume a programme file from programme-review?
2. Should the first method pack stay as this single-event time-impact, or do you want a second, clearly weaker method (for example as-planned versus as-built on the same tiny programme) so a reviewer can see two coded results side by side?
3. How should concurrency be treated when it is in scope: `not assessed` until a pack exists, or a simple coded rule the claims lead has to accept?
4. Which calendar should the first non-lab demo use — a named German Land table, a UAE week, or a project-supplied calendar only — and must the engine refuse to run when a needed holiday table is absent (recommended)?
5. Is the claims lead the right sign-off, or must the director also approve a case that is marked `ready to issue`?
