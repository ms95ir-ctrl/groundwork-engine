<!-- Source: earlier sketch #66 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #66. Name-scanned: yes (consultant seat, 2026-12-03).

# Weekly progress report

All names, notes, quantities, photos and parties below are fictional and were written for this sketch. No real client data is used. Legal and standards remarks (Bautagebuch, HOAI, VOB/B, FIDIC) are researched summaries of the public sources linked below, not law and not legal advice. The official VOB/B text and the FIDIC books were not bought and were not opened. Every total and variance is computed from the signed daily reports and the week plan; the agent does not invent a percentage or a remaining quantity.

## Name

Weekly progress report (Wochenbericht)

A process a project manager already recognises: a week of signed daily site reports is rolled into progress against the week's plan, a list of photo references, and a short issues summary, then the project manager edits and issues the report.

## Who runs it and when

The Daily Site Reporting agent starts after the last working day of the reporting week has a *signed* daily report (Assumption: the demo week is Monday to Friday, 14–18 June 2027, and a Saturday mid-shift would be included only if a signed daily report exists for it). Code totals the week and compares it with the week plan. The agent drafts the issues summary from the delay and instruction lines already on those dailies. The project manager edits the narrative, accepts or rejects the computed tables, and issues the weekly report, usually on Friday evening or on the next working morning.

This workflow reads daily reports. It does not re-parse raw foreman notes, and it does not sign the week in place of the site manager's daily sign-offs.

Languages: source dailies may be filed from German, English and Arabic notes. The weekly draft is issued in the language the project manager chooses (the demo below is in English). Photo captions stay in the language they were named in.

## Why people ask for it

A week roll-up is how a project manager briefs the client and the site team without re-reading five diaries. Commercial site-diary tools already treat the day as the atom and expect later reporting from it: [Procore's Daily Log](https://support.procore.com/products/online/user-guide/project-level/daily-log/tutorials/daily-log-overview) (accessed 2026-11-10) and [PlanRadar site reports](https://help.planradar.com/en/site-reports-overview/) (accessed 2026-11-10) store workforce, quantities, delays and photos in a form that can be filtered or charted; [Capmo](https://support.capmo.com/web-bautagebuch) (accessed 2026-11-10) exports a day from a running diary. The weekly report is a different artifact: it is progress against a plan, not a second diary.

Public FIDIC commentaries describe a (usually monthly) progress report as a contemporary record of progress, and not as a Notice of Claim ([Fenwick Elliott / SCL on the 2017 Red, Yellow and Silver Books](https://www.fenwickelliott.com/sites/default/files/scl_-_the_new_2017_fidic_red_yellow_and_silver_books_with_scl_logo-1.pdf), accessed 2026-11-10; [imHORA, Daily and Monthly Records](https://imhora.com/disciplines/contract-administration/main-contract-administration/ma3-4-daily-and-monthly-records/), accessed 2026-11-10). The same distinction appears in German commentaries on a diary versus a written hindrance notice ([Meisterdok](https://meisterdok.de/bautagebuch-pflicht-vob), [Werkerly](https://werkerly.de/ratgeber/baustellendokumentation-bautagebuch), accessed 2026-11-10). A weekly report that lists wind idle time or a late mixer is still not that notice. Clause numbers in those FIDIC commentaries were not checked against the books; the books were not bought or opened.

Photos belong in the week as a list of references, not as evidence the system has "seen". A 2024 dictation study is about voice, not photos, but the photo research for this seat is clear on a related point: EXIF time and GPS can be rewritten, so a filename is a reference, not proof of when or where the shutter fired.

Assumption: the week plan is an agreed look-ahead for those five days (quantities by activity), supplied as a file in this demo and, in a later build, readable from the programme look-ahead (Programme) when that hook exists. This sketch does not invent a live XER import.

Assumption: progress is measured as week actual versus week planned, not as a percentage complete of the whole job, unless the owner later asks for a job-to-date column fed from earlier signed weeks.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Agent gathers; code only accepts *signed* daily reports plus the week plan and the week's photo-reference list | Signed dailies for each day in the window, week-plan quantities, photo identifiers already named on those dailies (and any extra register the site keeps) | A week pack. Missing or unsigned days are listed, not filled from memory or from yesterday. |
| Normalise | Code | Daily report fields that may still carry locale numerals if a daily was signed before the locale normaliser existed | One unit system, ISO dates, activity and party ids aligned to the week plan. A unit mismatch (m versus m²) is flagged and that line is not added into the plan comparison. |
| Study | Agent | The week's delay lines, instructions, open flags, and which plan items have no daily quantity | A proposed issues outline and a list of questions (unsigned day, activity on a daily that is not on the plan, plan item with no work). The agent does not propose a substitute quantity. |
| Calculate in code | Code only | Daily quantities, labour hours, plant operating and idle hours, delay hours, week-plan quantities | Week sums, variance (actual − plan), percent of plan, labour and idle totals, average and peak headcount, count of photo references. Percentages are computed, not written by the model. |
| Check | Code | The sums versus a re-total of the source rows; idle hours versus delay hours (compared, not forced equal); every photo id against the list named on the dailies | Flags: unsigned or missing day; plan line with no actual; actual with no plan line; unit mismatch; arithmetic mismatch if a daily is edited after a stale cache; idle hours that disagree with delay hours, for the project manager to read, not for the code to "correct". |
| Produce output | Code composes tables and variances. The agent drafts only the issues narrative, and every hour or quantity in that prose must be a figure from the code result. | Checked totals, flags, photo list, issues outline | A weekly progress report draft: progress against plan, labour and plant week totals, issues summary, photo references, and a flag that the report is not a contractual notice. |
| Display | Code / Studio | The draft | On-screen report the project manager can edit in the narrative, accept the tables, export, or send back. A PDF prints the screen. |

## Human sign-off points

1. **Site manager, already done.** Each source day must already be signed (workflow 01). An unsigned day does not enter the totals.
2. **Project manager (required).** They see: the week plan versus actual table with variances, labour and plant totals, the issues draft, the photo-reference list, and flags (missing day, unmatched activity, idle vs delay). They edit the wording, not the raw daily figures. If they believe a daily is wrong, they send that day back to be reopened; this workflow does not silently rewrite a signed day. Issuing the weekly report stores who, when, and the report id.
3. **What they do not issue by this act.** A contractual notice, an extension of time, or a valuation. The report says so when delays or a change of sequence appear.

## Synthetic demo

Same fictional project as the daily-report sketch: Kronenbach Culvert, week Monday 14 June 2027 to Friday 18 June 2027. Wednesday is the day shown in `01-daily-site-report.md`. The other four days are signed dailies with the same contractors and activities, written here in compact tables (the build would read the signed files, not these summaries).

### Input A — week plan

```text
file: week-plan-2027-W24.csv
period_start,period_end,activity,zone,planned_qty,unit
2027-06-14,2027-06-18,Rebar soffit,Shaft 4,60.0,m2
2027-06-14,2027-06-18,Pipe jacking,Drive 4,50.0,m
2027-06-14,2027-06-18,Concrete,Column A1,80.0,m3
```

### Input B — signed daily reports (quantities, people, hours, delays)

```text
file: signed-dailies-2027-W24.csv
date,signed,rebar_m2,jacking_m,concrete_m3,people,labour_h,plant_op_h,plant_idle_h,delay_h,delay_notes
2027-06-14,yes,11.0,9.6,15.0,28,224,23,1,1,"mobile crane idle 1 h waiting on rebar (Bauhof Nord)"
2027-06-15,yes,12.2,10.0,16.0,29,232,24,0,0,""
2027-06-16,yes,12.4,10.4,14.5,30,240,20,4,4,"MTBM idle 2 h waiting on segments; pump idle 2 h late mixer (Al-Nahr)"
2027-06-17,yes,13.0,8.2,18.0,30,240,21,3,3,"MTBM idle 3 h in wind (Al-Nahr)"
2027-06-18,yes,11.8,11.0,16.5,31,248,22,2,2,"pump idle 2 h late mixer (Al-Nahr)"
```

Wednesday's row is the output of the daily-report demo (12.4 + 10.4 + 14.5, 30 people, 240 labour hours, 20 operating / 4 idle, 4 delay hours).

### Input C — photo references named on those dailies

```text
file: photo-refs-2027-W24.csv
date,photo_id,named_in,caption_as_filed
2027-06-14,PHOTO-1401,DSR-2027-06-14,starter bars at soffit
2027-06-14,PHOTO-1402,DSR-2027-06-14,jacking pit
2027-06-15,PHOTO-1501,DSR-2027-06-15,pipe face
2027-06-16,PHOTO-1601,DSR-2027-06-16,soffit before pour
2027-06-16,PHOTO-1602,DSR-2027-06-16,pipe face
2027-06-17,PHOTO-1701,DSR-2027-06-17,Drive 4 after wind stop
2027-06-18,PHOTO-1801,DSR-2027-06-18,Column A1 after pour
2027-06-18,PHOTO-1802,DSR-2027-06-18,pipe face end of week
```

Images themselves are not inputs. EXIF is not read.

### Exact output (draft, before the project manager edits)

```text
KRONENBACH CULVERT — WEEKLY PROGRESS REPORT
Period: 2027-06-14 to 2027-06-18 (Monday–Friday)
Report id: WPR-2027-W24
Status: DRAFT — awaiting project manager edit and issue
Sources: five signed daily reports (DSR-2027-06-14 … 06-18)
         and week-plan-2027-W24.csv
All totals and variances were computed from those files.

1. Progress against the week plan

   Activity            Plan     Actual    Variance   Of plan
   Rebar soffit, S4    60.0 m²  60.4 m²   +0.4 m²    100.7 %
   Pipe jacking, D4    50.0 m   49.2 m    −0.8 m      98.4 %
   Concrete, Col. A1   80.0 m³  80.0 m³    0.0 m³    100.0 %

   Actuals by day (m² / m / m³)
   Mon 14   11.0   9.6   15.0
   Tue 15   12.2  10.0   16.0
   Wed 16   12.4  10.4   14.5
   Thu 17   13.0   8.2   18.0
   Fri 18   11.8  11.0   16.5
   Week     60.4  49.2   80.0

   Checks: 11.0+12.2+12.4+13.0+11.8 = 60.4
           9.6+10.0+10.4+8.2+11.0 = 49.2
           15.0+16.0+14.5+18.0+16.5 = 80.0
           60.4/60.0 = 100.7 %; 49.2/50.0 = 98.4 %; 80.0/80.0 = 100.0 %
           (percentages rounded to one decimal, half away from zero)

2. Labour and plant this week (from the signed dailies)

   Labour hours     224+232+240+240+248 = 1,184 h
   People by day    28, 29, 30, 30, 31
   Average headcount 148/5 = 29.6
   Peak headcount    31 (Friday 18 June)
   Average labour    1,184/5 = 236.8 h/day
   Plant operating   23+24+20+21+22 = 110 h
   Plant idle        1+0+4+3+2 = 10 h
   Delay hours       1+0+4+3+2 = 10 h
   Check: this week, idle plant hours equal recorded delay hours
   (10 = 10). The two series are totalled separately.

3. Issues (draft wording for the project manager to edit)

   Five working days were signed; none are missing.
   Pipe jacking finished the week 0.8 m short of the 50 m plan
   (49.2 m, 98.4 %). Thursday 17 June was the short day (8.2 m),
   with 3 h MTBM idle in wind. Rebar soffit was 0.4 m² over the
   60.0 m² plan (60.4 m²). Concrete met the 80.0 m³ plan exactly.

   Recorded delays, 10 h in all:
   - Mon 14: 1 h mobile crane waiting on rebar (Bauhof Nord).
   - Wed 16: 2 h MTBM waiting on segments; 2 h pump, late mixer
     (Al-Nahr Civil).
   - Thu 17: 3 h MTBM idle in wind (Al-Nahr Civil).
   - Fri 18: 2 h pump, late mixer (Al-Nahr Civil).
   Late mixers appear on two days (4 h combined). Wind idle is
   one day (3 h).

   Info flag: this weekly report is a progress summary from signed
   daily records. It is not a written hindrance notice (as public
   VOB/B commentaries describe that notice) and not a Notice of
   Claim (as public FIDIC commentaries describe that notice).
   This tool did not search the project files for such a document.
   Researched summary, not law. Official VOB/B and FIDIC books
   were not bought or opened.

4. Photo references this week (7 items; listed only, not analysed)

   2027-06-14  PHOTO-1401  starter bars at soffit
   2027-06-14  PHOTO-1402  jacking pit
   2027-06-15  PHOTO-1501  pipe face
   2027-06-16  PHOTO-1601  soffit before pour
   2027-06-16  PHOTO-1602  pipe face
   2027-06-17  PHOTO-1701  Drive 4 after wind stop
   2027-06-18  PHOTO-1801  Column A1 after pour
   2027-06-18  PHOTO-1802  pipe face end of week

5. Flags for the project manager
   I1  Delays present; this report is not a formal notice (section 3).
   C1  Idle hours and delay hours happen to match this week; both
       are shown so a future week that disagrees stays visible.

Issue
  Project manager: __________________  Date/time: __________________
  Issuing accepts the computed tables and the edited narrative
  as the week's progress report. It does not issue a contractual
  notice and it does not alter the signed daily reports.
```

Arithmetic locked by the same Decimal script as the daily sketch: quantity sums 60.4 / 49.2 / 80.0; labour 1,184; plant 110 operating + 10 idle; delays 10; average headcount 29.6; peak 31; rates of plan 100.7 %, 98.4 %, 100.0 %.

## What it does not do

- It does not create or alter a daily report, and it does not fill a missing day from a forecast or from the previous week.
- It does not judge entitlement, concurrency, or an extension of time. It lists recorded delays and compares idle hours with delay hours.
- It does not treat the weekly report as a contractual notice.
- It does not open or describe photographs, run vision models, or treat EXIF as proof of time or place.
- It does not compute job-to-date percent complete unless earlier signed weeks are in the store and the owner asks for that column.
- It does not invent weather for the week. If a weather summary is added later, it is a list of the labelled daily readings, not a new average passed off as an observation.
- Legal commentary in the flag is a researched summary of public sources, not law.

## Rough build size

**M, about 8 days**, after workflow 01 can produce signed daily reports (or after a fixture of signed daily JSON exists for the demo). Estimate, not a timed trial.

It *reuses* the daily-report schema, `day_summary`, `manpower_trend`, `delays_log`, `programme_context` (for activity dates, not for inventing quantities), and the record-card / report display.

It *needs*:

- A week aggregator in this seat (sums, variances, percent of plan, photo-reference harvest, idle-versus-delay check) — the bulk of the 8 days, including tests on the synthetic week above.
- The "not a notice" flag, already proposed for the daily report, reused here.
- **Studio** for the project manager's edit-and-issue screen (narrative editable, tables read-only unless a day is reopened).
- **Platform** to store issued weekly reports beside the signed dailies.
- **Programme** only if the week plan is to be read from a look-ahead rather than from a simple plan file. The first demo does not depend on that hook.
- No paid model eval. No vision model.

Labour-and-plant week totals in section 2 of the demo are a summary. The full by-trade and by-activity register is workflow 03, which this report can later link to rather than duplicate.

## Open questions for the owner

1. Is the first week plan a simple file the project manager supplies, or must it come from the programme look-ahead (a dependency on the Programme seat)?
2. Should the first build include a job-to-date column, or strictly this week versus this week's plan?
3. Who issues the weekly report if the project manager is away — a named deputy only?
4. Do photos need to be attached as files in the export, or is the reference list enough for the first demo?
5. Saturday or night-shift days: include any signed day in the window, or keep a fixed Monday–Friday week?
