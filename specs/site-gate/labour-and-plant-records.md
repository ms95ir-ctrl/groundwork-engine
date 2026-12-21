<!-- Source: earlier sketch #64 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #64. Name-scanned: yes (consultant seat, 2026-12-03).

# Labour and plant records

All names, trades, hours and parties below are fictional and were written for this sketch. No real client data is used. Legal and standards remarks (HOAI, VOB/B, FIDIC) are researched summaries of the public sources linked below, not law and not legal advice. The official VOB/B text and the FIDIC books were not bought and were not opened. Hours are taken only as a signed daily report or a stated timesheet line recorded them. Missing hours stay empty; an 8-hour day is never assumed.

## Name

Labour and plant records (Stundenstand Personal und Gerät)

A process a site manager already recognises: labour hours and plant hours, including idle time, are totalled by trade and by activity for a day or a week, then the site manager confirms the register.

## Who runs it and when

The Daily Site Reporting agent runs this after the relevant daily reports are signed — daily, if the site wants a running register, or at the end of the week, which is the demo below (Monday 14 June 2027 to Friday 18 June 2027, the same fictional week as the other two sketches). Code totals every hour. The site manager confirms the register, usually with the weekly progress report or on the next working morning. Package foremen may be asked to confirm their own rows when a flag says a daily was silent on hours.

This is a hours register, not a payroll, and not a named-worker timesheet.

Languages: source trades may appear as Eisenflechter, steel fixers, or نجار. The register prints the lexicon's standard trade name and keeps the word as written on the source line. The demo output is in English.

## Why people ask for it

Hours, not only headcount, are what later records and later claims discussions actually use. [Procore's Daily Log field list](https://support.procore.com/faq/which-fields-in-the-daily-log-tool-can-be-configured-as-required-optional-or-hidden) (accessed 2026-11-10) stores manpower as company, trade, workers *and hours*, and splits equipment into hours operating and hours idle. German practice articles on a Bautagebuch likewise want people by firm and their hours, and plant including what stood idle and why ([Yagemi](https://www.yagemi.de/blog/digitalisierung/digitales-bautagebuch/), [TrueScreen](https://truescreen.io/de/artikel/bautagebuch-fuehren/), accessed 2026-11-10). Those field lists are commentary, not an ordinance schedule: the official [HOAI consolidation](https://www.gesetze-im-internet.de/hoai_2013/BJNR227600013.html) (accessed 2026-11-10) does not list diary fields.

Public FIDIC commentaries discuss contemporary records of staff and labour, and practice guides recommend hours that can be read by activity, location and day ([Howard Kennedy, commentary on Clause 6](https://internationalconstructionknowledgehub.com/clause-6-staff-and-labour/), 27 January 2018, accessed 2026-11-10; [imHORA, Clause 6](https://imhora.com/contract-guides/fidic-red-book-2017/clause-6/) and [Daily and Monthly Records](https://imhora.com/disciplines/contract-administration/main-contract-administration/ma3-4-daily-and-monthly-records/), accessed 2026-11-10). Those are commentaries. The FIDIC books were not bought or opened. Mateo today stores a trade and a count, and records idle plant only when a delay line happens to say so. This workflow is the hours register that research note 01 and wishlist item 5 described.

A register of hours by trade is also the shape that keeps the product away from biometric attendance. Mateo's manpower field does not name every worker, and should not. An Italian enforcement case, reported second-hand, fined a company for face recognition used to confirm site attendance ([Niehoff on the Garante decision](https://niehoff-systemberatung.de/blog/70-000-euro-strafe-fuer-biometrische-gesichtserkennung), accessed 2026-11-10; the decision itself was not opened).

Assumption: each labour row on a signed daily already carries an activity (from `resolve_activity`) and stated hours. If a daily has a headcount but no hours, this workflow does not fill 8 hours; it flags the row and leaves the hours empty.

Assumption: idle plant hours are taken from the plant line (operating vs idle as stated). A delay line is a separate series, totalled and compared, not used to invent idle hours the plant line did not state.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Agent gathers; code accepts only signed daily reports (and, if supplied, a foreman hours sheet used as a check, never as a silent override) | Signed dailies for the window, with trade, party, activity, headcount, hours, plant operating and idle | The hours pack. Days without a sign-off are listed and excluded. |
| Normalise | Code, using the trade and plant lexicon (including Arabic-script aliases such as نجار, حداد, عمال once the completeness check accepts them) | Trade and plant words as written, locale digits, party and activity ids | Standard trade and plant names, ISO dates, one hours unit (hours). Unknown trades are kept as written and flagged, not dropped. |
| Study | Agent | Rows with missing hours, unknown trades, one trade booked to two activities in a way the note did not split, or idle hours without a stated reason | A short question list. The agent does not propose a substitute hour figure. |
| Calculate in code | Code only | Normalised rows: people, hours each, operating hours, idle hours | Labour hours = count × hours for each row; subtotals by trade, by activity, by party, by day; plant operating and idle by machine, by activity, by day; week totals. Optional hours-per-unit rates from the week's signed quantities, labelled as a computed rate for this window, not a contract rate. |
| Check | Code | Register versus a re-total of the source rows; register versus the week's daily-report totals (workflow 01 / 02); idle totals versus delay hours; any separate hours sheet | Flags: missing hours; unknown trade or plant; daily total disagrees with this register (must be zero in a clean run); idle hours disagree with delay hours (shown, not "corrected"); hours sheet disagrees with the signed daily — the daily wins until a human reopens that day. |
| Produce output | Code composes the register. The agent writes only flag explanations, copying figures from the code result. | Checked subtotals and flags | A labour and plant register: tables by trade, by activity and by plant item, with idle hours visible, plus the confirmation block. |
| Display | Code / Studio | The register | On-screen tables the site manager can confirm, or send a row back to a signed day to be reopened. A PDF prints the screen. |

## Human sign-off points

1. **Site manager on each daily (already done).** Hours enter this register only from a signed day.
2. **Site manager on the register (required).** They see the week (or day) totals by trade and by activity, plant operating and idle, the checks against the dailies, and any missing-hours or mismatch flags. They confirm the register, or they send a row back. Confirming stores who, when, and the register id. It does not reopen or silently edit a daily; a correction starts by reopening that day.
3. **What they do not confirm by this act.** Payroll, a named person's attendance, a contractual notice, or a standing production rate for a later claim. Hours-per-unit figures, if shown, are labelled as this window's computed rate only.

## Synthetic demo

Same fictional week as the other two sketches: Kronenbach Culvert, 14–18 June 2027. Labour hours on every signed daily in this demo happen to be headcount × 8, because every kept note and the Wednesday headcount sheet stated 8 hours each. That is a property of the demo data, not a rule of the workflow. Plant hours are as stated on those dailies (the crane is not an 8-hour assumption: Monday is 7 operating + 1 idle).

Wednesday matches `01-daily-site-report.md`. Week totals match section 2 of `02-weekly-progress-report.md`.

### Input A — labour rows from the five signed dailies

```text
file: labour-rows-2027-W24.csv
date,party,trade,activity,people,hours_each
2027-06-14,Bauhof Nord GmbH,Steel fixers,Rebar soffit Shaft 4,8,8
2027-06-15,Bauhof Nord GmbH,Steel fixers,Rebar soffit Shaft 4,8,8
2027-06-16,Bauhof Nord GmbH,Steel fixers,Rebar soffit Shaft 4,8,8
2027-06-17,Bauhof Nord GmbH,Steel fixers,Rebar soffit Shaft 4,8,8
2027-06-18,Bauhof Nord GmbH,Steel fixers,Rebar soffit Shaft 4,8,8
2027-06-14,Bauhof Nord GmbH,Carpenters,Rebar soffit Shaft 4,2,8
2027-06-15,Bauhof Nord GmbH,Carpenters,Rebar soffit Shaft 4,2,8
2027-06-16,Bauhof Nord GmbH,Carpenters,Rebar soffit Shaft 4,2,8
2027-06-17,Bauhof Nord GmbH,Carpenters,Rebar soffit Shaft 4,2,8
2027-06-18,Bauhof Nord GmbH,Carpenters,Rebar soffit Shaft 4,2,8
2027-06-14,Al-Nahr Civil LLC,Miners,Pipe jacking Drive 4,6,8
2027-06-15,Al-Nahr Civil LLC,Miners,Pipe jacking Drive 4,6,8
2027-06-16,Al-Nahr Civil LLC,Miners,Pipe jacking Drive 4,6,8
2027-06-17,Al-Nahr Civil LLC,Miners,Pipe jacking Drive 4,6,8
2027-06-18,Al-Nahr Civil LLC,Miners,Pipe jacking Drive 4,6,8
2027-06-14,Al-Nahr Civil LLC,Fitters,Pipe jacking Drive 4,2,8
2027-06-15,Al-Nahr Civil LLC,Fitters,Pipe jacking Drive 4,2,8
2027-06-16,Al-Nahr Civil LLC,Fitters,Pipe jacking Drive 4,2,8
2027-06-17,Al-Nahr Civil LLC,Fitters,Pipe jacking Drive 4,2,8
2027-06-18,Al-Nahr Civil LLC,Fitters,Pipe jacking Drive 4,2,8
2027-06-14,Al-Nahr Civil LLC,Carpenters,Concrete Column A1,10,8
2027-06-15,Al-Nahr Civil LLC,Carpenters,Concrete Column A1,11,8
2027-06-16,Al-Nahr Civil LLC,Carpenters,Concrete Column A1,12,8
2027-06-17,Al-Nahr Civil LLC,Carpenters,Concrete Column A1,12,8
2027-06-18,Al-Nahr Civil LLC,Carpenters,Concrete Column A1,13,8
```

Wednesday Al-Nahr carpenters are the ١٢ نجار in note N-D16-03.

### Input B — plant rows from the same dailies

```text
file: plant-rows-2027-W24.csv
date,party,plant,activity,operating_h,idle_h,idle_reason
2027-06-14,Bauhof Nord GmbH,Mobile crane,Rebar soffit Shaft 4,7,1,waiting on rebar
2027-06-15,Bauhof Nord GmbH,Mobile crane,Rebar soffit Shaft 4,8,0,
2027-06-16,Bauhof Nord GmbH,Mobile crane,Rebar soffit Shaft 4,8,0,
2027-06-17,Bauhof Nord GmbH,Mobile crane,Rebar soffit Shaft 4,8,0,
2027-06-18,Bauhof Nord GmbH,Mobile crane,Rebar soffit Shaft 4,8,0,
2027-06-14,Al-Nahr Civil LLC,MTBM,Pipe jacking Drive 4,8,0,
2027-06-15,Al-Nahr Civil LLC,MTBM,Pipe jacking Drive 4,8,0,
2027-06-16,Al-Nahr Civil LLC,MTBM,Pipe jacking Drive 4,6,2,waiting on segments
2027-06-17,Al-Nahr Civil LLC,MTBM,Pipe jacking Drive 4,5,3,wind
2027-06-18,Al-Nahr Civil LLC,MTBM,Pipe jacking Drive 4,8,0,
2027-06-14,Al-Nahr Civil LLC,Concrete pump,Concrete Column A1,8,0,
2027-06-15,Al-Nahr Civil LLC,Concrete pump,Concrete Column A1,8,0,
2027-06-16,Al-Nahr Civil LLC,Concrete pump,Concrete Column A1,6,2,late mixer
2027-06-17,Al-Nahr Civil LLC,Concrete pump,Concrete Column A1,8,0,
2027-06-18,Al-Nahr Civil LLC,Concrete pump,Concrete Column A1,6,2,late mixer
```

### Input C — week quantities, from the signed dailies (for the optional rate column)

```text
file: week-quantities-2027-W24.csv
activity,actual_qty,unit
Rebar soffit Shaft 4,60.4,m2
Pipe jacking Drive 4,49.2,m
Concrete Column A1,80.0,m3
```

### Exact output (register, before confirmation)

```text
KRONENBACH CULVERT — LABOUR AND PLANT REGISTER
Period: 2027-06-14 to 2027-06-18
Register id: LPR-2027-W24
Status: DRAFT — awaiting site manager confirmation
Sources: labour and plant rows on signed dailies DSR-2027-06-14 … 06-18
All hours were computed as count × hours_each, or taken as
stated operating / idle hours. No 8-hour default was applied
by the tool (the source rows already stated the hours).

1. Labour by trade

   Trade (party)                         People-days   Hours
   Steel fixers (Bauhof Nord)                    40     320
     8 people × 8 h × 5 days = 320
   Carpenters (Bauhof Nord)                      10      80
     2 people × 8 h × 5 days = 80
   Miners (Al-Nahr Civil)                        30     240
     6 people × 8 h × 5 days = 240
   Fitters (Al-Nahr Civil)                       10      80
     2 people × 8 h × 5 days = 80
   Carpenters (Al-Nahr Civil)                    58     464
     (10+11+12+12+13) people-days × 8 h = 58×8 = 464
   WEEK LABOUR                                  148   1,184

2. Labour by activity

   Activity                    Hours    Share of 1,184
   Rebar soffit, Shaft 4         400    steel fixers 320 + carpenters (Bauhof) 80
   Pipe jacking, Drive 4         320    miners 240 + fitters 80
   Concrete, Column A1           464    carpenters (Al-Nahr) 464
   WEEK LABOUR                 1,184    400+320+464 = 1,184

3. Labour by party and by day (hours)

            Mon14  Tue15  Wed16  Thu17  Fri18    Week
   Bauhof      80     80     80     80     80     400
   Al-Nahr    144    152    160    160    168     784
   DAY TOTAL  224    232    240    240    248   1,184

   People     28     29     30     30     31     148 people-days
   Check: each day's hours = that day's people × 8, because
   every source row for that day stated 8 hours each
   (28×8=224, 29×8=232, 30×8=240, 30×8=240, 31×8=248).
   Average headcount 148/5 = 29.6; peak 31 (Friday).
   Check against weekly progress report section 2: 1,184 h,
   peak 31, average 29.6. Match.

4. Plant by item

   Plant (party, activity)     Operating   Idle   Total   Idle reasons
   Mobile crane
     Bauhof, rebar Shaft 4            39      1      40   Mon 14: 1 h waiting on rebar
   MTBM
     Al-Nahr, jacking Drive 4         35      5      40   Wed 16: 2 h segments;
                                                          Thu 17: 3 h wind
   Concrete pump
     Al-Nahr, concrete Col. A1        36      4      40   Wed 16: 2 h late mixer;
                                                          Fri 18: 2 h late mixer
   WEEK PLANT                        110     10     120

   Checks: crane 7+8+8+8+8 = 39 operating, 1 idle
           MTBM  8+8+6+5+8 = 35 operating, 2+3 = 5 idle
           pump  8+8+6+8+6 = 36 operating, 2+2 = 4 idle
           39+35+36 = 110 operating; 1+5+4 = 10 idle; 110+10 = 120

5. Plant by activity

   Activity                  Operating   Idle   Total
   Rebar soffit, Shaft 4            39      1      40
   Pipe jacking, Drive 4            35      5      40
   Concrete, Column A1              36      4      40
   WEEK PLANT                      110     10     120

6. Idle hours versus recorded delay hours

   Delay hours on the signed dailies this week: 1+0+4+3+2 = 10
   Idle plant hours this week: 10
   Check: they match this week. Both series stay visible so a
   later week that disagrees is not hidden.

7. Hours per unit this window (computed, not a contract rate)

   Rebar soffit     400 labour h / 60.4 m²  = 6.62 h/m²
   Pipe jacking     320 labour h / 49.2 m   = 6.50 h/m
   Concrete         464 labour h / 80.0 m³  = 5.80 h/m³
   Rounding: two decimal places, half away from zero.
   These rates describe this week only. They are not a BoQ rate
   and not a production norm for a claim.

8. Flags for the site manager
   C1  Idle hours and delay hours match this week (10 = 10).
   C2  Register labour 1,184 h and plant 110 + 10 h agree with
       the weekly progress totals from the same dailies.
   (No missing-hours flag in this demo: every labour row stated
   hours_each.)

Confirmation
  Site manager: __________________  Date/time: __________________
  Confirming accepts this register as the hours record for the
  period. It does not authorise payroll, name individual workers,
  or issue a contractual notice.
```

Arithmetic locked by the same Decimal script: labour 320+80+240+80+464 = 1,184; party 400+784 = 1,184; plant 39+1, 35+5, 36+4; rates 6.62, 6.50, 5.80.

## What it does not do

- It does not invent hours, copy yesterday's hours, or fill an 8-hour default when a row is silent.
- It does not name workers, store biometric attendance, or instruct payroll. Counts stay at trade level.
- It does not treat confirmed hours as a contractual notice, a delay entitlement, or a standing production rate. The hours-per-unit column is optional and labelled.
- It does not silently edit a signed daily. A correction reopens that day (workflow 01) and this register is run again.
- It does not require a works-council process in the first text-only build; any later voice, photo or named-worker capture would (research note 04) and is out of scope here.
- Legal commentary cited above is a researched summary of public sources, not law.

## Rough build size

**M, about 6 days**, after daily reports can store optional labour hours and plant operating / idle hours (wishlist item 5, about 4 days, this seat; counted with workflow 01, not again here). Estimate, not a timed trial.

It *reuses* the signed daily schema, the trade and plant lexicon (`mateo-lex` / lexicon aliases, including Arabic-script trade words once the completeness filter accepts them), `manpower_trend` as a precedent for period totals, and the record-card display.

It *needs*:

- A deterministic aggregator: group-by trade, activity, party, day; idle versus delay comparison; optional hours-per-unit from signed quantities — most of the 6 days, including tests on the week above and on a fixture where hours are missing.
- **Platform** to store a confirmed register id.
- **Studio** for the confirmation screen (tables read-only; a row is sent back, not edited in place).
- No dependency on Programme for the first build (activity ids already sit on the daily). No vision model, no payroll connector, no paid eval.

Longest-alias / Arabic-script completeness (wishlist item 4, about 2 days) is a useful prerequisite so a note that only says نجار still keeps the carpenter row, but the demo week can be built from already-resolved rows.

## Open questions for the owner

1. Is the first register weekly (as in this demo), daily, or both from day one?
2. Should hours-per-unit appear in the first build, or is it a later optional column some clients will not want on a confirmed record?
3. If a signed daily has headcount but no hours, is the rule always "flag and leave empty", or may a project setting allow a stated standard shift *with that setting shown on the row*?
4. Do package foremen confirm their own subtotals, or does only the site manager confirm?
5. Should a later build accept a contractor's own hours sheet as a second source, and if so, is the signed daily still the one that wins on a mismatch?
