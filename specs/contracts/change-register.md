<!-- Source: earlier sketch #61 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #61. Name-scanned: yes (consultant seat, 2026-12-03).

# Change register

A process a commercial manager already recognises: every potential change is logged from the incoming file, a first cost and time estimate is worked out where the numbers exist, and a human decides what to pursue. This sketch is general. It is not tied to one letter template, one form of minutes, or one standard-form clause.

The lab project used in the demo, Riverside Lab Authority / Willow Brook Culvert (WB-CUL-01), is fictional. No real client data is used. Legal, fee and contract content below is a researched summary of public sources, not law and not a determination on any real contract. The paid NEC4, FIDIC and JCT contract texts were not bought.

## Who runs it and when

The change-and-claims agent runs this whenever new correspondence, an instruction, or a set of meeting minutes arrives, and again when a commercial manager asks for the current register. It also reruns when a rate, a quantity or a status is updated.

Code computes every amount and every duration that the output displays. The agent gathers, normalises and drafts. The commercial manager decides what to pursue, what to leave, and what needs a better estimate. Nobody else signs or submits a change from this workflow.

## Why people ask for it

People ask because changes that stay in inboxes are the ones that later have no estimate, no notice and no paper trail.

- On a VOB/B job, public commentary on § 2 Abs. 6 (2016) treats an announcement of the extra payment, made before the extra work starts, as the usual condition for that claim, with exceptions the contractor has to prove. § 2 Abs. 5 (changed work already in the contract) is described differently: the extra payment is evidenced and claimed, without that same “before starting” announcement. These are researched summaries, not law. The official VOB/B text was not bought as a paid Beuth/DIN edition. Sources: [bau-vergabe-recht.de on § 2 Abs. 6](https://bau-vergabe-recht.de/zusaetzliche-leistung-muss-auftragnehmer-mehrverguetung-ankuendigen/); BGH 23.05.1996 – VII ZR 245/94 as cited there.
- On an NEC4 job, a compensation event still has to be notified and then quoted. An early warning under clause 15 is not the same act as a clause 61.3 notice (see the notice-deadline sketch). The register is where a potential event is caught early enough for both. Source: [NEC, purposes of notifications](https://www.neccontract.com/news/understanding-the-purposes-of-notifications-in-nec4-contracts). The NEC4 Engineering and Construction Contract was not bought.
- On a FIDIC 2017 or JCT job the same practical need appears: an instruction, a late drawing or a minute that changes the works should be on one list, with a first figure, before anyone talks about a formal notice or a claim. Assumption, marked as such: mid-size contractors and Projektsteuerer want a single register they can filter by status, not three spreadsheets.

Assumption, marked as such: a useful first estimate is quantity × a project rate, plus a duration from a stated productivity, and is enough for a pursue / do-not-pursue decision. A full quotation, a programme time-impact and a formal notice are later workflows, not this one.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| 1. Get data | Agent | New letters, instructions and minutes; the current register; the project rate or bill table; any productivity table the project has authored; the desk date and timezone | A file list with source id, date, type and a raw extract. Sources the agent could not open are listed as missing, not guessed |
| 2. Normalise | Agent, with code for dates, quantities, units and money | The raw extracts and the project unit list | Structured candidates: source id, date (ISO, named timezone), party, a short description, quantities and units as written, any clause label as written in the source. Ambiguous units stay labelled, not converted by guess |
| 3. Study | Agent | Normalised candidates and the current register | Draft register rows: new, duplicate of an existing row, or an update to an existing row. Each row is linked to its sources. The agent does not invent a change that no source supports |
| 4. Calculate in code | Code | For each row: quantity, rate, currency, productivity (quantity per working day) if all are present | For each row: `amount = quantity × rate`, `duration_wd = quantity ÷ productivity`, rounded only by an authored rounding rule. If any input is missing, the result is `not calculated` with the reason. Totals sum only calculated rows. The model does not add, multiply or convert |
| 5. Check | Code, then the agent | The coded results, the inputs, and a replay of the same arithmetic | A check log: arithmetic replay matches; unit mismatches; duplicate sources; rows still `not calculated`. The agent may add a question, not a substitute number |
| 6. Produce output | Agent drafts the narrative; code locks the figures | Checked rows and the check log | A register extract (table and JSON) and, for each `estimate_ready` row, a one-page estimate sheet. Every amount and duration in the output is the coded value |
| 7. Display | Studio, on the project room | The register extract and estimate sheets | A filterable register for the commercial manager, with status, sources, coded figures, and gaps in plain view |

Suggested status values, kept short and visible: `potential`, `logged`, `estimate_incomplete`, `estimate_ready`, `pending_decision`, `pursue`, `do_not_pursue`, `superseded`.

## Human sign-off points

The commercial manager is the decision-maker on this workflow.

They see, for each row: the description, the linked letters, instructions or minutes, the coded amount and duration or the `not calculated` reason, the check log, and a recommended status from the agent.

They then choose `pursue`, `do_not_pursue`, or `need more information` (which usually means a missing rate, a missing quantity, or a source to be confirmed). A `pursue` decision does not send a notice, does not start a delay claim, and does not amend the contract. Those are later human decisions on the other two workflows.

A project director may look at the register totals, but they do not have to approve each row unless the owner later says so.

## Synthetic demo

Fictional lab project WB-CUL-01, Willow Brook Culvert. Fictional employer: Riverside Lab Authority. Fictional contractor: Northspan Civil Ltd. Currency: EUR. Timezone: Europe/Berlin. Desk date: 2026-03-20. Lab working week for durations: Monday to Friday. No public-holiday table is loaded, and none is needed for these duration counts, which are lengths rather than calendar end dates.

The arithmetic below was checked with a short Python script before this sketch was saved.

### Input (synthetic, shown in full)

`rates.csv`

```csv
item_code,description,unit,rate_eur
PIPE-1200,DN1200 concrete pipe,m,850.00
PIT-TRIAL,Trial pit,nr,1250.00
```

`productivity.csv`

```csv
item_code,unit,units_per_working_day
PIPE-1200,m,8
PIT-TRIAL,nr,2
```

`ENG-012.txt` — engineer’s instruction, dated 2026-02-12

```
Riverside Lab Authority  —  Willow Brook Culvert (WB-CUL-01)  [fictional]
Instruction ENG-012  |  12 February 2026
To: Northspan Civil Ltd

Please install an additional 40 m of DN1200 concrete pipe at the west outfall.
This length is not on the present bill.
```

`MOM-014.txt` — progress-meeting minutes, dated 2026-02-13

```
Progress meeting 14  |  13 February 2026  |  WB-CUL-01  [fictional]
Item 4.2  West bank trial pits
The Engineer confirmed six trial pits on the west bank, not in the bill,
to be taken before the outfall pipe is laid.
```

`C-044.txt` — contractor letter, dated 2026-02-16

```
Northspan Civil Ltd  |  letter C-044  |  16 February 2026
WB-CUL-01  [fictional]

We record a potential change: access to the west bank is now limited to
four hours a day. We cannot yet price the effect.
```

### Exact output

Register extract at desk date 2026-03-20 (Europe/Berlin):

| Change id | Description | Sources | Qty | Rate (EUR) | Amount (EUR) | Duration (wd) | Status |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| CR-001 | Additional DN1200 pipe at the west outfall | ENG-012 (2026-02-12) | 40 m | 850.00 /m | 34,000.00 | 5.00 | estimate_ready |
| CR-002 | Six trial pits on the west bank | MOM-014 item 4.2 (2026-02-13) | 6 nr | 1,250.00 /nr | 7,500.00 | 3.00 | estimate_ready |
| CR-003 | Restricted access hours on the west bank | C-044 (2026-02-16) | not in source | no rate | not calculated — no quantity and no rate | not calculated — no productivity input | estimate_incomplete |

Coded workings (locked in the output):

- CR-001 amount: 40 × 850.00 = 34,000.00 EUR. Duration: 40 ÷ 8 = 5.00 working days.
- CR-002 amount: 6 × 1,250.00 = 7,500.00 EUR. Duration: 6 ÷ 2 = 3.00 working days.
- Calculated register total (only CR-001 and CR-002): 34,000.00 + 7,500.00 = 41,500.00 EUR.
- CR-003 is excluded from the total.

The agent’s draft note on the extract, for the commercial manager: “CR-001 and CR-002 have coded first estimates and are ready for a pursue / do-not-pursue decision. CR-003 is logged from C-044 but has no quantity or rate, so cost and time are not calculated. A pursue decision would still need an estimate before any quotation is drafted.”

The commercial manager has not yet decided. The output does not mark any row as agreed, notified or claimed.

## What it does not do

- It does not decide entitlement, agree a change, or amend the contract.
- It does not send, or time-bar, a notice. That is the notice-deadline workflow, and a director decides whether to send.
- It does not time-impact the programme or build a delay-cost case. That is the delay-claim workflow.
- It does not invent a quantity, a rate or a duration when the table does not have one.
- It does not treat a minute or a letter as an instruction unless the source itself says so.
- It does not apply a standard-form rule as if it were the project’s contract. Clause labels are copied as written in the source. The project’s own text wins.
- It does not use real client data, and it does not sign anything.

## Rough build size

**M — about 10 working days.**

Depends on: **Platform** (store, tools, deterministic calculator, replayable desk date); **Studio** (register view and the decision screen). Soft depends on: **project-info-search** (finding letters, instructions and minutes in the file); **quantities-cost** (if bill rates are later taken from a measured bill rather than a small rate table); **daily-site-reporting** (if a site note is a source). A first build can run on files dropped into a folder and a CSV rate table, without those seats.

This workflow is useful on its own. The notice-deadline and delay-claim sketches can read its `pursue` rows later.

## Open questions for the owner

1. Should the first build use a folder of files plus a CSV rate table, or wait for project-info-search to be able to pull letters from the existing correspondence store?
2. Is EUR the default display currency, or must every project name its own, with no silent conversion?
3. Do you want a first labour-and-plant build-up in this register, or is quantity × rate enough until a row is marked `pursue`?
4. Who, besides the commercial manager, may change a status — and should a `do_not_pursue` row stay visible on the register?
5. Which contract family should the register’s clause-hint field be tested against first (VOB/B, NEC4, FIDIC 2017, or JCT), still as a label copied from the source, not as a legal mapping?
