<!-- Source: earlier sketch #62 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #62. Name-scanned: yes (consultant seat, 2026-12-03).

# Notice deadline tracking

A process a commercial director already recognises: each event that may need a contract notice is given a clock, the clock is computed in code from an authored rule pack, a draft notice is prepared, and a human decides whether to send it.

The dates this workflow prints are an aid for that human. They are not a legal determination, not a finding that a claim is time-barred, and not a substitute for the project’s own contract or for advice on the governing law.

The lab project used in the demo, Riverside Lab Authority / Willow Brook Culvert (WB-CUL-01), is fictional. No real client data is used. Contract content below is a researched summary of public secondary sources and publisher pages, not law. The paid NEC4, FIDIC and JCT contract texts were not bought. The official VOB/B text was not bought as a paid Beuth/DIN edition.

## Who runs it and when

The change-and-claims agent runs this when a new event is logged (including a `pursue` row from the change register), when a letter or minute records a date of awareness, and when a director asks “what must be notified, and by when?”

Code computes every deadline, slack figure and “past deadline” count that the output displays. The agent gathers the event, attaches the authored rule pack the project has named, and drafts the notice. The director decides whether to send it, to wait, or to take advice. The agent does not send, sign or file a notice.

## Why people ask for it

People ask because some construction contracts treat a late notice as fatal, and because several common obligations have no fixed day count at all.

The summaries below are researched from the cited public pages, checked on 2026-11-11 (Europe/Berlin). They are not the contract texts.

- **FIDIC 2017, Sub-Clause 20.2.** Public commentaries describe a Notice of Claim to be given as soon as practicable and no later than 28 days after the claiming party became aware, or should have become aware, of the event or circumstance. A late notice is described as discharging the other party, subject to the 2017 late-notice response machinery (a 14-day notice from the Engineer, or deemed validity if that notice is not given). The fully detailed claim, including the contractual or legal basis, is described as due within 84 days from the same awareness date, not from the date of the notice. FIDIC’s November 2022 amendments PDF corrects a worked example on that point: both the 28 and the 84 run from awareness, so they overlap. Sources: [FIDIC Red Book 2017 amendments PDF](https://fidic.org/sites/default/files/Conditions%20of%20Contract%20for%20Construction%20%28Second%20Ed.%202017%29%20amendments_0.pdf); [CMS, 5 December 2017](https://cms.law/en/int/legal-updates/new-fidic-second-editions-revamped-claims-and-dispute-resolution-provisions); [Fenwick Elliott on the 2017 claims provisions](https://www.fenwickelliott.com/knowledge-hub/international-quarterlies/issue-25/changes-to-the-claims-provisions-in-the-2017-fidic-red-book/). A published glossary, relied on in Groundwork's earlier file-room tools note, states “day” as a calendar day. That is a commentary glossary, not the General Conditions.
- **NEC4 ECC, clause 61.3.** Public NEC and industry pages describe an eight-week period, running from the Contractor becoming aware that the event has happened, for the Contractor to notify a compensation event that the Project Manager has not already notified. If that notice is not given, the Prices, the Completion Date and Key Dates are described as unchanged — except where the event arises from the Project Manager or Supervisor giving an instruction or notification, issuing a certificate, or changing an earlier decision. This is the compensation-event notice, not an early warning. Early warning sits in clause 15. Public commentary is clear that an early warning does not satisfy 61.3. Sources: [NEC, purposes of notifications](https://www.neccontract.com/news/understanding-the-purposes-of-notifications-in-nec4-contracts); [CECA NEC4 Bulletin 59, November 2025](https://www.ceca.co.uk/wp-content/uploads/2025/11/CECA-NEC-Bulletin-Nr-59-Lack-of-response-time-bars-and-deemed-acceptances-in-NEC-contracts-November-2025.pdf).
- **JCT (SBC / Design and Build, 2016 and 2024).** Public commentary describes a contractor’s notice of delay “forthwith”, or as soon as it is reasonably apparent that progress is being or is likely to be delayed, identifying any Relevant Event, then particulars and an estimate. The unamended forms are not described as giving a fixed number of days for that first notice. JCT 2024 is described as shortening the *decision* period on an extension of time from 12 weeks to 8 weeks, and as adding a 14-day window for requesting further information. Those are clocks that start after the contractor’s notice, not a substitute for one. The paid JCT text was not bought. Sources: [JCT 2024 edition information booklet](https://corporate.jctltd.co.uk/wp-content/uploads/2024/04/JCT-new-edition-info-booklet-2024.pdf); [OnNotice summary of JCT 2024 EOT](https://onnotice.co/insights/jct-extension-of-time-2024).
- **VOB/B (2016) § 6 and § 2.** Public texts of § 6 Abs. 1 require a written Behinderungsanzeige without delay (*unverzüglich*) when the contractor believes the proper carrying-out of the work is hindered. *Unverzüglich* is not a day count. Public commentary on § 2 Abs. 6 describes an announcement of the extra payment *before starting* additional work that the contract does not contain; § 2 Abs. 5 (changed work) is described without that same pre-start announcement. Sources: [Haufe, VOB/B § 6](https://www.haufe.de/id/norm/vobb-2016-6-behinderung-und-unterbrechung-der-ausfuehrung-HI10559881_p6.html); [HOAI.de on the Behinderungsanzeige](https://www.hoai.de/gesetze-recht/vob/behinderungsanzeige/); [bau-vergabe-recht.de on § 2 Abs. 6](https://bau-vergabe-recht.de/zusaetzliche-leistung-muss-auftragnehmer-mehrverguetung-ankuendigen/).

Two further points, taken from the earlier Groundwork notes and reused here:

- The project’s own contract, particular conditions or Besondere Vertragsbedingungen win over an unamended form. A “FIDIC” or “NEC” label in a file is not enough to load a number of days. See the file-room tools' research note 03 on notice and claim deadlines and, for how day counts fail closed, Lena’s note `research-skills/lena/05-deadline-computation-rules.md`.
- How a period is counted (whether the awareness day is included, whether weekends roll, what a “working day” is) must be an authored lab rule. Where a public source does not state the first-day rule — and the NEC pages opened for this sketch do not — the lab pack must state the rule it uses, or the clock is `not calculated`.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| 1. Get data | Agent | Event sources (letters, instructions, minutes, register rows); the project’s named rule pack (or the clause text in the project file); any notice already sent; desk date; timezone; holiday table version if the rule needs one | A file list and the rule-pack id actually loaded. If the project has not named a pack and the clause text is not in the file, the clock is later returned as `not calculated` |
| 2. Normalise | Agent, with code for dates | Raw dates, parties, and clause labels as written | A structured event: awareness date (and whether it is stated or only inferred — inferred dates are not used as a clock start), event description, rule-pack id, unit, timezone |
| 3. Study | Agent | Normalised events and notices already on the file | A list of clocks to run (for example a 28-day notice and an overlapping 84-day particulars clock), and a flag where the obligation has no fixed day count (`unverzüglich`, “forthwith”, “before starting”) |
| 4. Calculate in code | Code | Start event, unit, duration, period type, roll-over rule, holiday table version, desk date, calculator version | For each clock: `deadline_date`, `slack_calendar_days` (positive, zero, or negative), or `not calculated` with the reason. No deadline is guessed. A missing holiday table, an undefined unit such as *Arbeitstag* without a lab definition, or a non-numeric obligation, all fail closed |
| 5. Check | Code, then the agent | The coded dates and a replay of the same count | A check log: replay matches; start date source; rule-pack version; anything left `not calculated`. The agent does not adjust a date |
| 6. Produce output | Agent drafts the notice; code locks the dates | Checked clocks and the source extracts | A clock sheet (table and JSON) and, where the director may still send a notice, a draft notice that quotes the event and the source, and that labels the deadline as a coded aid |
| 7. Display | Studio, on the project room | The clock sheet and the draft notice | A list the director can sort by slack, with `not calculated` rows kept visible, and a send / do-not-send / take-advice decision |

## Human sign-off points

The director (or the person the owner names as the notice signatory) is the only person who decides whether a draft is sent.

They see: the event and its sources; the awareness date and whether that date was stated in the file; the rule-pack id and version, or the project-document id that stated the period; the coded deadline and slack, or the `not calculated` reason; a plain sentence that this is an aid, not a legal determination; the draft notice; and whether a notice is already on the file.

They choose `send`, `do not send`, or `take advice`. Send is a proposal until they confirm. The agent does not transmit the letter.

A past-deadline result is shown as “the coded clock is after the desk date.” It is not shown as “the claim is lost.”

## Synthetic demo

Fictional lab project WB-CUL-01, Willow Brook Culvert. Timezone: Europe/Berlin. Desk date: 2026-03-20. The rule packs below are authored lab packs for the demo. They are not the contracts themselves, and they are not applied just because a source uses a familiar clause name.

Authored first-day rule, used only where a pack names it: the day of the start event is not counted; a period of *n* calendar days or *n* weeks ends on the date that is *n* days or *n* weeks after the start event (the same weekday, for a week period). No weekend or holiday roll-over is applied, because these packs use calendar days or weeks. The first-day rule is labelled because several public NEC pages do not state it; it is a lab choice, not a finding about NEC4.

The arithmetic below was checked with a short Python script before this sketch was saved.

### Input (synthetic, shown in full)

`rule-packs.json`

```json
{
  "FIDIC-2017-20.2-lab-v1": {
    "notice_days": 28,
    "particulars_days": 84,
    "unit": "calendar_day",
    "period_type": "event_exclusive",
    "rollover": "none",
    "source_note": "Lab pack modelled on public summaries of unamended FIDIC 2017 Sub-Clause 20.2. Not the contract text."
  },
  "NEC4-ECC-61.3-lab-v1": {
    "notice_weeks": 8,
    "unit": "calendar_week",
    "period_type": "event_exclusive",
    "rollover": "none",
    "source_note": "Lab pack modelled on public summaries of unamended NEC4 ECC 61.3. Not the contract text. First-day rule is authored in this pack."
  },
  "VOB-B-2016-para6-lab-v1": {
    "obligation": "unverzueglich_written_notice",
    "unit": "no_fixed_day_count",
    "source_note": "Lab pack records the obligation only. Unverzüglich is not converted into a number of days."
  },
  "JCT-SBC-2.27-lab-v1": {
    "obligation": "forthwith_when_delay_reasonably_apparent",
    "unit": "no_fixed_day_count",
    "source_note": "Lab pack records the obligation only. The unamended JCT first notice is not given a day count here."
  }
}
```

`events.csv`

```csv
event_id,description,awareness_date,awareness_stated_in,rule_pack,notice_already_sent
EV-01,Late access to the west bank,2026-03-03,C-061 (2026-03-03),FIDIC-2017-20.2-lab-v1,no
EV-02,Unforeseen ground at pit 3,2026-01-06,SITE-017 (2026-01-06),NEC4-ECC-61.3-lab-v1,no
EV-03,Missing client setting-out for the east wing wall,2026-03-18,C-070 (2026-03-18),VOB-B-2016-para6-lab-v1,no
EV-04,Delayed issue of the parapet drawing,2026-03-10,MOM-018 item 3.1 (2026-03-10),JCT-SBC-2.27-lab-v1,no
```

`C-061.txt` extract (fictional): “On 3 March 2026 we were refused access to the west bank.”

### Exact output

Clock sheet at desk date 2026-03-20 (Europe/Berlin). Calculator version: `notice-clock-lab-0.1`. Every date is an aid for the director, not a legal determination.

| Event | Rule pack | Start (stated) | Clock | Deadline | Slack at desk date | Result |
| --- | --- | --- | --- | --- | --- | --- |
| EV-01 Late west-bank access | FIDIC-2017-20.2-lab-v1 | 2026-03-03 (C-061) | Notice, 28 calendar days | 2026-03-31 | 11 calendar days remaining | Calculated |
| EV-01 Late west-bank access | FIDIC-2017-20.2-lab-v1 | 2026-03-03 (C-061) | Fully detailed claim, 84 calendar days | 2026-05-26 | 67 calendar days remaining | Calculated |
| EV-02 Unforeseen ground at pit 3 | NEC4-ECC-61.3-lab-v1 | 2026-01-06 (SITE-017) | Compensation-event notice, 8 weeks | 2026-03-03 | 17 calendar days after the coded deadline | Calculated — past the coded deadline |
| EV-03 Missing setting-out | VOB-B-2016-para6-lab-v1 | 2026-03-18 (C-070) | Behinderungsanzeige (*unverzüglich*) | not calculated | not calculated | No fixed day count in the rule pack |
| EV-04 Delayed parapet drawing | JCT-SBC-2.27-lab-v1 | 2026-03-10 (MOM-018) | Delay notice (forthwith / when reasonably apparent) | not calculated | not calculated | No fixed day count in the rule pack |

Coded workings (locked in the output):

- EV-01 notice: 2026-03-03 plus 28 calendar days, event day not counted, no roll-over = 2026-03-31. Slack: 2026-03-31 minus 2026-03-20 = 11 days.
- EV-01 particulars: 2026-03-03 plus 84 calendar days, same rule = 2026-05-26. Slack: 2026-05-26 minus 2026-03-20 = 67 days. The 84-day clock is not 28 plus 84.
- EV-02: 2026-01-06 was a Tuesday; eight weeks later is Tuesday 2026-03-03. Desk date 2026-03-20 is 17 days later. The sheet does not say the compensation event is lost.

Draft notice for EV-01 (not sent):

```
Northspan Civil Ltd  —  Willow Brook Culvert (WB-CUL-01)  [fictional]
Draft notice  |  not sent  |  desk date 2026-03-20 (Europe/Berlin)

To: the Engineer, Riverside Lab Authority

Notice of Claim, for the director's decision only.
Event: late access to the west bank, as recorded in our letter C-061
of 3 March 2026, which is the stated awareness date.
Lab clock (FIDIC-2017-20.2-lab-v1, notice-clock-lab-0.1):
the coded notice deadline is 31 March 2026, which is 11 calendar days
after this desk date. This figure is an aid. It is not a legal
determination.

We will issue this notice only if the director decides to send it.
```

Drafts for EV-03 and EV-04 are also prepared, because those obligations are recorded even though no calendar deadline is calculated. EV-02 is presented with the past-deadline result and a recommendation to take advice, not with a “send / it is in time” stamp.

## What it does not do

- It does not send, sign or file a notice.
- It does not decide that a claim is valid, waived, or time-barred.
- It does not load an unamended FIDIC, NEC, JCT or VOB/B period just because someone types those names. The project must name a rule pack or supply the period in its own documents.
- It does not turn *unverzüglich*, “forthwith”, or “before starting” into a number of days.
- It does not invent an awareness date. If the file does not state one, the clock is `not calculated`.
- It does not roll a deadline over a weekend or a holiday unless the loaded pack says so, and it does not guess a holiday. If a pack needs a holiday table that has not been loaded, the result is `not calculated`. This follows the fail-closed approach in Lena’s deadline note.
- It does not treat an early warning as a compensation-event notice, or a set of minutes as a notice, unless the project’s own rule says so.
- It does not use real client data.

## Rough build size

**M — about 10 working days.**

Depends on: **Platform** (a small deterministic date engine with versioned rule packs, a fixed desk date, and fail-closed units — the same shape as the FristEngine idea in the Lena research); **Studio** (clock list, slack, draft-notice view, send decision). Soft depends on: **project-info-search** (finding the letter that states the awareness date, and any notice already sent); the **change register** workflow (events already logged). A first build can run on a CSV of events and a JSON rule pack.

programme-review is not required to compute a notice clock. daily-site-reporting may later supply a stated awareness date from a site record, but the first build does not need it.

## Open questions for the owner

1. Which authored rule pack should be built first — FIDIC-2017-20.2, NEC4-ECC-61.3, or a pack that only records non-numeric VOB/B and JCT obligations?
2. When a public source is silent on the first-day rule, do you accept the lab rule used in this demo (event day not counted), or must every such clock stay `not calculated` until the project’s own text states the rule?
3. Should particular conditions in the project file, when present, always override the lab pack, and should both results be shown when they differ?
4. Who is the signatory on a real project — the director, the commercial manager, or a named project manager — and is “take advice” a formal status?
5. Do you want the 84-day particulars clock, and the NEC reply / quotation clocks, in the first build, or only the first notice clock?
