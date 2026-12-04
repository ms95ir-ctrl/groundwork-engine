<!-- Source: earlier sketch #65 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #65. Name-scanned: yes (consultant seat, 2026-12-03).

# Daily site report

All names, notes, quantities, photos and parties below are fictional and were written for this sketch. No real client data is used. Legal and standards remarks (Bautagebuch, HOAI, VOB/B, FIDIC) are researched summaries of the public sources linked below, not law and not legal advice. The official VOB/B text and the FIDIC books were not bought and were not opened. Weather is recorded only as a foreman or a labelled source stated it; nothing is invented or copied forward from yesterday.

## Name

Daily site report (Tagesbericht / site diary for one working day)

A process a site manager already recognises: the day's notes, the headcount sheet and any labelled weather reading are turned into one standard daily report, then the site manager signs that day.

## Who runs it and when

Foremen send rough notes during the shift or at knock-off (typed message, WhatsApp, or a confirmed transcript already reduced to text). A site clerk may add a headcount sheet and, if the project keeps one, a labelled weather-station reading.

The Daily Site Reporting agent gathers those inputs after a project cut-off (Assumption: the cut-off is a project setting, for example 18:00 local time, and a late note is held for a revision or for the next day, not silently merged after sign-off). Code normalises, totals and checks. The site manager reviews the draft the same evening or the next morning before work starts, edits only what they can stand over, and signs.

Languages in: German, English and Arabic, often mixed in one day and sometimes in one note. The signed report is issued in the language the project has chosen (the demo below is in English so the arithmetic is easy to check; original wording stays on the source lines).

## Why people ask for it

Site teams already keep a day in this shape. [Procore's Daily Log](https://support.procore.com/products/online/user-guide/project-level/daily-log/tutorials/daily-log-overview) (accessed 2026-11-10) stores a day as typed sections (manpower, equipment, deliveries, quantities, weather, delays, photos) and treats complete as a later human step, not the first save ([Mark a Daily Log as Complete](https://v2.support.procore.com/product-manuals/daily-log-project/tutorials/mark-a-daily-log-as-complete), accessed 2026-11-10). [Fieldwire daily-report forms](https://help.fieldwire.com/hc/en-us/articles/360004892152-Introduction-to-Daily-Report-Forms) (accessed 2026-11-10) require a signature before submit and then lock the form. [PlanRadar](https://help.planradar.com/en/site-reports-overview/) (accessed 2026-11-10) and [Capmo's Bautagebuch](https://support.capmo.com/web-bautagebuch) (accessed 2026-11-10) likewise separate the working day from a submitted or exported report. Mateo should copy the human sign-off and the split between work quantities and deliveries, and should not copy two habits those products still allow: automatic weather written as if someone observed it, and yesterday's crew counts copied forward ([Copy a Daily Log](https://v2.support.procore.com/product-manuals/daily-log-project/tutorials/copy-a-daily-log), accessed 2026-11-10).

On German civil work, the official [HOAI consolidation](https://www.gesetze-im-internet.de/hoai_2013/BJNR227600013.html) (Verordnung vom 10. Juli 2013, zuletzt geändert 22. März 2023, accessed 2026-11-10) names "Dokumentation des Bauablaufs (zum Beispiel Bautagebuch)" as an example of a basic service in Leistungsphase 8 for buildings, and for Ingenieurbauwerke puts compiling and handing over the documentation in the basic service, with keeping the running record in the separately commissioned örtliche Bauüberwachung, without a field list. Public commentaries ([Meisterdok](https://meisterdok.de/bautagebuch-pflicht-vob), [Werkerly](https://werkerly.de/ratgeber/baustellendokumentation-bautagebuch), [TrueScreen](https://truescreen.io/de/artikel/bautagebuch-fuehren/), [Yagemi](https://www.yagemi.de/blog/digitalisierung/digitales-bautagebuch/), all accessed 2026-11-10) treat a diary line as material for a written hindrance notice, not as the notice itself. FIDIC commentaries describe contemporary records in the same spirit, and treat a progress report as not a Notice of Claim ([Fenwick Elliott / SCL on the 2017 books](https://www.fenwickelliott.com/sites/default/files/scl_-_the_new_2017_fidic_red_yellow_and_silver_books_with_scl_logo-1.pdf); [imHORA, Daily and Monthly Records](https://imhora.com/disciplines/contract-administration/main-contract-administration/ma3-4-daily-and-monthly-records/), accessed 2026-11-10). Those clause numbers come from the commentaries. The books were not opened.

Practice lists of usual fields (project and date, weather with a time and a reading, people by firm and hours, plant including idle plant, deliveries with a delivery-note number, work with a place and a quantity, hindrances, instructions, safety) appear in those commentaries, not in the ordinance.

Assumption: the project wants one combined daily report for the site, with a section per contractor, signed once by the site manager. Capmo isolates a Tagesbericht per company; that alternative is an open question, not a decision.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Human sends; agent gathers (tools such as `list_notes` / `get_note`, plus the day's headcount sheet and any labelled weather log) | Rough foreman notes in de/en/ar, a headcount sheet, an optional weather-station line | The day's source pack, each file with sender, sent time, channel and raw text. Notes without a usable date, party or place are sent back as questions, not drafted. |
| Normalise | Code, using the existing Mateo resolvers (`resolve_date`, `resolve_party`, `resolve_zone`, `resolve_activity`, trade and plant lexicon, number reader). The agent only proposes the words to resolve; it does not invent an id. | Raw text and registers (directory, zones, programme, lexicon) | ISO work dates, party / zone / activity ids, trades and plant against the lexicon, figures after folding German month dates, decimal commas, and Arabic-Indic or Eastern Arabic-Indic digits to their numeric value. Ambiguous numbers (for example a dot that could be grouping or decimal) are flagged and omitted, not guessed. |
| Study | Agent | Normalised fields, programme and purchase-order context, yesterday's *signed* report only as context (never as a source of today's counts) | A proposed field list for each note, and a short question list for anything the resolvers could not ground. Several contractors or zones in one note become separate draft sections, not one blurred party. |
| Calculate in code | Code only. The model is forbidden from adding, inferring or rounding a figure. | Grounded fields: headcounts, hours as stated, quantities, delivery amounts, delay hours, operating and idle plant hours | Labour hours as count × hours for each trade row; plant totals as stated operating and idle hours; day totals and per-contractor totals; remaining-quantity checks against the BoQ. Missing hours stay empty. An 8-hour day is used only when the note or the headcount sheet states it. |
| Check | Code (`submit_record` and the follow-on day checks), with the agent only explaining flags | Draft figures versus the notes, the headcount sheet, purchase orders, the programme, and other notes in the window | Flags: `value_not_in_note`; duplicate notes (including a paste with no id); headcount mismatch; delivery without an order; quantity over remaining; weather with no labelled source; delay present but this record is not a formal notice. A resent note is not counted twice. Yesterday's crews are not copied forward. |
| Produce output | Code composes every table and total. The agent writes only plain-language explanations of flags, copying figures from the code result. | Checked draft sections plus flags | One daily site report: date, weather as stated, people and hours by contractor and trade, plant with idle hours, quantities, deliveries, delays, instructions, safety as stated, photo references named in the notes, and the notice flag where a delay appears. Status is draft until a human signs. |
| Display | Code / Studio | The composed draft | The report on screen (and a PDF that prints that screen). The site manager can see each total's source lines, sign, or send a section back. `guardUnfiled` still stops any reply that claims the day was filed when it was not. |

## Human sign-off points

1. **Foremen (optional, before the cut-off).** If a note was a transcript, the sender already confirmed the text. This workflow does not add voice or photo capture; it only accepts text and named photo references.
2. **Site manager (required).** They see the full draft: weather lines with source and time, people and hours against the headcount sheet, plant including idle hours, quantities, deliveries, delays, instructions, safety, photo references, and every flag. They confirm, correct a row (the code re-totals), or reject a section back to the foreman. Signing stores who, when, and the draft id. After sign-off the day is read-only until a named person reopens it.
3. **What they do not sign.** They do not, by signing this report, give a VOB written hindrance notice or a FIDIC Notice of Claim. That is a separate document. The draft says so when a delay is present.

## Synthetic demo

Fictional project: Kronenbach Culvert (demo only). Working day Wednesday 16 June 2027. Two contractors: Bauhof Nord GmbH and Al-Nahr Civil LLC. A fourth message is a resend and must not be added in.

### Input A — foreman notes

```text
id: N-D16-01
sent: 2027-06-16 16:40
channel: WhatsApp
author: Lukas Weber, Polier, Bauhof Nord GmbH
text:
16. Juni 2027, Schacht 4. Wetter laut Baustellenstation, abgelesen 14:00
durch Polier Weber: bewölkt, 28 °C. Bewehrung Sohle, 12,4 m².
8 Eisenflechter je 8 Stunden, 2 Tischler je 8 Stunden.
Autokran 8 Betriebsstunden, 0 Stillstand.
Lieferung DN-4418: 4,2 t Betonstahl von Stahlwerk Ost.
Toolbox um 06:30, keine Verletzungen.
Anweisung Bauleiter: Sohle vor dem Betonieren fotografieren
(Foto PHOTO-1601).
```

```text
id: N-D16-02
sent: 2027-06-16 17:05
channel: typed
author: Samir Haddad, Foreman, Al-Nahr Civil LLC
text:
Drive 4, 16 June 2027. Jacked 10.4 m of 1800 mm pipe.
6 miners 8 hours each, 2 fitters 8 hours each.
MTBM operating 6 hours, idle 2 hours waiting on segment delivery.
Toolbox talk held, no injuries. Photo PHOTO-1602 of the pipe face.
```

```text
id: N-D16-02-DUP
sent: 2027-06-16 17:22
channel: WhatsApp
author: Samir Haddad, Foreman, Al-Nahr Civil LLC
text:
Drive 4, 16 June 2027. Jacked 10.4 m of 1800 mm pipe.
6 miners 8 hours each, 2 fitters 8 hours each.
MTBM operating 6 hours, idle 2 hours waiting on segment delivery.
Toolbox talk held, no injuries. Photo PHOTO-1602 of the pipe face.
```

```text
id: N-D16-03
sent: 2027-06-16 17:31
channel: WhatsApp
author: Yusuf Mansour, Foreman, Al-Nahr Civil LLC
text:
السلام عليكم. ١٦ يونيو ٢٠٢٧، العمود أ1.
١٢ نجار، كل واحد ٨ ساعات.
صبينا ١٤٫٥ م٣ خرسانة.
المضخة اشتغلت ٦ ساعات وتوقفت ٢ ساعة بسبب تأخر الخلاطة.
الجو: مشمس، ٣٤ درجة، قاله مراقب الموقع الساعة ١٣:٠٠.
تم عقد حديث السلامة. لا إصابات.
```

Arabic-Indic digits in N-D16-03, with their numeric value: ١٦ يونيو ٢٠٢٧ = 16 June 2027; ١٢ = 12; ٨ = 8; ١٤٫٥ = 14.5 (Arabic decimal separator); ٦ = 6; ٢ = 2; ٣٤ = 34; ١٣:٠٠ = 13:00.

### Input B — labelled weather log

```text
file: weather-2027-06-16.txt
Source: Kronenbach compound station (labelled logger),
        logged by site clerk A. Keller
Time of reading: 2027-06-16 14:00
Sky: cloudy
Temperature: 28 °C
Note: station reading at the Shaft 4 compound only.
      Not a forecast. Not an observation of every work front.
```

### Input C — headcount sheet

```text
file: headcount-2027-06-16.csv
date,party,trade,headcount,hours_each
2027-06-16,Bauhof Nord GmbH,Steel fixers,8,8
2027-06-16,Bauhof Nord GmbH,Carpenters,2,8
2027-06-16,Al-Nahr Civil LLC,Miners,6,8
2027-06-16,Al-Nahr Civil LLC,Fitters,2,8
2027-06-16,Al-Nahr Civil LLC,Carpenters,12,8
```

Sheet totals, computed from the rows: 8+2+6+2+12 = 30 people; labour hours 8×8 + 2×8 + 6×8 + 2×8 + 12×8 = 64+16+48+16+96 = 240.

### Exact output (draft, before sign-off)

```text
KRONENBACH CULVERT — DAILY SITE REPORT
Work date: 2027-06-16 (Wednesday)
Report id: DSR-2027-06-16
Status: DRAFT — awaiting site manager sign-off
Languages of sources: German, English, Arabic
All figures below were computed from the notes and the headcount
sheet. N-D16-02-DUP was ignored as a duplicate of N-D16-02
(same author, same figures, sent 17 minutes later).

1. Weather (as stated; not combined, not invented)
   a. Shaft 4 compound station, 14:00, source: labelled logger
      logged by A. Keller, also stated in N-D16-01 by Polier Weber.
      Sky: cloudy. Temperature: 28 °C.
   b. Column A1, 13:00, source: site supervisor as stated in
      N-D16-03. Sky: sunny. Temperature: 34 °C.
   Flag: two readings, different places and times (28 °C at 14:00
   at the compound; 34 °C at 13:00 at Column A1). This report does
   not average them and does not invent a site-wide temperature.

2. People and labour hours (match the headcount sheet)
   Bauhof Nord GmbH
     Steel fixers     8 people × 8 h =  64 h   (N-D16-01, Shaft 4, rebar soffit)
     Carpenters       2 people × 8 h =  16 h   (N-D16-01, Shaft 4, rebar soffit)
     Subtotal        10 people         80 h
   Al-Nahr Civil LLC
     Miners           6 people × 8 h =  48 h   (N-D16-02, Drive 4, pipe jacking)
     Fitters          2 people × 8 h =  16 h   (N-D16-02, Drive 4, pipe jacking)
     Carpenters      12 people × 8 h =  96 h   (N-D16-03, Column A1, concrete)
     Subtotal        20 people        160 h
   DAY TOTAL         30 people        240 h
   Check: headcount sheet = 30 people, 240 h. Match.

3. Plant (operating and idle hours as stated)
   Mobile crane    Bauhof Nord     8 h operating   0 h idle   (N-D16-01)
   MTBM            Al-Nahr Civil   6 h operating   2 h idle   (N-D16-02, waiting on segments)
   Concrete pump   Al-Nahr Civil   6 h operating   2 h idle   (N-D16-03, late mixer)
   DAY TOTAL                      20 h operating   4 h idle

4. Work done
   Rebar soffit, Shaft 4          12.4 m²    (N-D16-01, from 12,4)
   Pipe jacking, Drive 4          10.4 m     (N-D16-02)
   Concrete, Column A1            14.5 m³    (N-D16-03, from ١٤٫٥)

5. Deliveries
   DN-4418, Stahlwerk Ost, 4.2 t reinforcing steel, to Bauhof Nord
   (N-D16-01, from 4,2 t). Order check is whatever lookup_delivery
   returns on the project registers; this demo does not invent a PO.

6. Delays (as stated)
   2 h  waiting on segment delivery   Al-Nahr Civil, MTBM, Drive 4
   2 h  late concrete mixer           Al-Nahr Civil, pump, Column A1
   DAY TOTAL  4 h
   Check: recorded delay hours (4) match idle plant hours (4) on
   this day. The two series are totalled separately; they are not
   forced equal.

   Info flag: this daily report is a contemporary site record. It
   is not a written hindrance notice (as public VOB/B commentaries
   describe that notice) and not a Notice of Claim (as public FIDIC
   commentaries describe that notice). This tool did not search the
   project files for such a document. Researched summary, not law.
   Official VOB/B and FIDIC books were not bought or opened.

7. Safety (only as the notes state)
   Toolbox talk: reported held by Bauhof Nord (N-D16-01) and by
   Al-Nahr Civil (N-D16-02, N-D16-03).
   Injuries: 0, stated in all three kept notes.
   No incident was described.

8. Instructions
   Site manager: photograph the soffit before the pour
   (N-D16-01). Photo reference named: PHOTO-1601.

9. Photo references (listed only; images were not read)
   PHOTO-1601  soffit before pour     named in N-D16-01
   PHOTO-1602  pipe face              named in N-D16-02

10. Flags still open for the site manager
    W1  Two weather readings were not combined (see section 1).
    I1  Delay present; this report is not a formal notice (section 6).
    D1  N-D16-02-DUP dropped as a duplicate of N-D16-02.

Sign-off
  Site manager: __________________  Date/time: __________________
  Signing accepts the figures as the day's site record.
  It does not issue a contractual notice.
```

Arithmetic locked by a Decimal script before this sketch was saved: 8×8+2×8=80; 6×8+2×8+12×8=160; 80+160=240 people-hours; 8+2+6+2+12=30 people; plant 8+6+6=20 operating and 0+2+2=4 idle; delays 2+2=4.

## What it does not do

- It does not invent weather, copy yesterday's headcount, or average two labelled readings into one site temperature.
- It does not treat a signed daily report as a VOB hindrance notice, a FIDIC Notice of Claim, or a filed Bautagebuch in the legal sense. It does not count notice periods or say that a right was lost.
- It does not start from voice or photographs. Photo identifiers are references only. EXIF time and GPS are not used as proof of when or where work happened (they can be rewritten; see the voice-and-photo research note).
- It does not name individual workers, take biometric attendance, or pay wages.
- It does not reopen or alter a signed day unless a named person does so.
- It does not, in this first build, pull a live weather feed. If a feed is added later, it is stored beside the note and labelled by source.
- Legal commentary in the flag is a researched summary of public sources, not law.

## Rough build size

**M, about 10 days** for a demoable draft of this workflow, for one person who already knows the Mateo tools. Sizes use the same bands as the skill wishlist (S under 2 days, M 2–5 days, L above 5 days) and are estimates, not a timed trial. Those 10 days are: locale date and number normaliser (about 3), optional labour hours and plant operating / idle hours (about 4), the "not a notice" flag (about 1), and a compose-the-day step that totals several drafts against a headcount sheet and labelled weather (about 2).

This workflow *reuses* `get_note`, `list_notes`, `resolve_date`, `resolve_party`, `resolve_zone`, `resolve_activity`, `check_quantity`, `lookup_delivery`, `programme_context`, `submit_record`, `day_summary`, `guardUnfiled`, and the record-card artifact.

A draft can be shown on the existing record card at that point. A stored human sign-off (who, when, draft id, then freeze the day until a named person reopens it) is extra and **depends on Platform** (a store that outlives one chat) **and Studio** (sign and reopen). A thin MVP of that sign-off is perhaps 3–4 further days; the fuller persist in the skill wishlist was about 7.5 days. Without it, the screen can show a draft, but it is not a signed day.

The duplicate check on a paste with no id (wishlist item 2, about 3 days) is strongly relevant and **depends on a Platform hook** that passes the user text into `submit_record`. The demo above uses a note id on the resend, which today's `similarNote` can already see; the hook is needed for a paste with no id.

A later per-company split (Capmo-style) is not in the 10 days.

## Open questions for the owner

1. One combined report signed by the site manager, or one signed report per contractor (Capmo-style), or both?
2. What cut-off and late-note rule should the first build use?
3. May a named deputy sign, and who is allowed to reopen a signed day?
4. Should the signed output be offered in German, English and Arabic from day one, or is English-on-screen with source-language excerpts enough for the first demo?
5. Is the locale normaliser approved to start first, so the demo's `16. Juni 2027` and Arabic-Indic digits actually parse?
6. Should a headcount sheet be required, or only used as a check when one is supplied?
