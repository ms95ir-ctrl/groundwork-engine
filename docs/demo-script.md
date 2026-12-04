# 5-minute war-room walkthrough (starred tools)

Code calculates, the agent drafts, a person signs off.

This is a live walkthrough of the six starred (flagship) tools — one per department — on synthetic demo data. Every figure, every sign-off prompt and every option below was copied from a mock run of Platform’s Engine (`Llm(mode="mock")`, no API key, each tool’s own fixtures). They were not typed from the spec. Re-generate the facts with `python scripts/demo_script_extract.py`; `tests/test_demo_script.py` checks that the figures and prompts in this document still match a fresh mock run.

**Labels, on every tool:** demo dates are example dates. Coded dates and amounts are an aid for the named person. They are not a legal determination, not a contractual finding, and not a P6 (or other vendor) reprint.

## What to click

The war-room UI (`ui/src/App.jsx`) reads the query string as follows:

- `tool` must equal a full tool id (for example `contracts.notice-deadline-tracking`) to preselect that tool.
- `run` must be the exact string `1` to start the run once the tool list has loaded. Any other value only preselects.
- The app is served at the site root (`ui/scripts/serve.mjs` falls back to `index.html` for unknown paths), so the deep link is:

`/?tool=<id>&run=1`

Example, after `make demo` (UI origin as printed, often `http://127.0.0.1:4173`):

`http://127.0.0.1:4173/?tool=contracts.notice-deadline-tracking&run=1`

Without a deep link: in the tool picker, open the department, click the tool marked ★, then **Run: &lt;name&gt;**. The six stars in the picker come from `ui/src/departments.js` (the same six as the catalog flags). When a run reaches a human step, the sign-off panel on the right shows the named person, the prompt, what they see, and one button per option.

The six starred tool ids, in picker order:

1. `planner.programme-quality-check`
2. `meeting-room.minutes-action-tracker`
3. `qs-office.monthly-valuation-check`
4. `buyer.quote-levelling`
5. `contracts.notice-deadline-tracking`
6. `site-gate.daily-site-report`

(Catalog `star` / `starred` flags and the UI list agree on these six. Three tool classes also set `starred = True`; the other three — quote levelling, minutes-action-tracker, daily site report — are starred in the catalog and the picker only. The walkthrough still uses all six flagship tools.)

Times are a rough split of five minutes. For each human gate the mock run auto-answered the first option that matches approve / confirm / accept, otherwise the first option, so later figures would appear. In the room, stop and let the named person choose.

---

## 0:00 — Opening (15 s)

Say the framing line. Show the picker: six departments, three tools each, a star on the flagship. “Everything you will see is synthetic.”

---

## 0:15 — Planner: programme quality check (50 s)

Deep link: `/?tool=planner.programme-quality-check&run=1`

Signs off: **Planner**.

| Step | Who | What it shows |
|---|---|---|
| Get data | agent | Gathers the programme snapshot (demo fixtures). |
| Normalise | code | Builds the working-day model. |
| Study | agent | Drafts what will be checked. Does not compute a date. |
| Thresholds | human | The default threshold set, and the source note. |
| Calculate | code | The DCMA-style checks and the finish. |
| Check | agent | Words the result using only coded figures. |
| Output / Display | code | Locks the pack for the reviewer. |
| Sign-off | human | Headline, failed checks, recommendation. |
| Record | code | Stores the decision. The agent sends nothing. |

**Sign-off 1 — `thresholds`.** Prompt: `Reviewer: confirm the threshold set before the calculation?` Options: `Confirm thresholds`, `Send back`. The panel shows the default thresholds (among them `thr_logic` 5, `thr_leads` 0, `thr_float` 44, `cpt_days` 10), the note that the paid DCMA manual was not bought, and: “The scheduling code is our own working-day calculation and is not verified against P6. Its dates are not a P6 report.” The mock run chose **Confirm thresholds**.

**Sign-off 2 — `signoff`.** Prompt: `Reviewer: what is returned to the planner? You decide; the agent sends nothing.` Options: `Return`, `Accept with comments`, `Accept`. Headline on screen: **9 of 10 checks failed. Recommend: return.** Dates in the pack include 2026-03-02, 2026-05-29, 2026-07-13 and 2026-07-29 (example dates). The mock run’s approve-shaped option here is **Accept with comments**; in the room you would usually choose **Return**.

---

## 1:05 — Meeting room: minutes and action tracker (45 s)

Deep link: `/?tool=meeting-room.minutes-action-tracker&run=1`

Signs off: **Chair**.

| Step | Who | What it shows |
|---|---|---|
| Read minutes | agent | Reads the meeting and the later documents. |
| Match replies | agent | Pairs later documents with actions. |
| Check cited text | code | Checks that a cited phrase is actually in the document. |
| Count overdue | code | Counts open and overdue actions as of the desk date. |
| Chair 12.1 | human | Proposed closure of action 12.1. |
| Chair 12.2 | human | Proposed closure of action 12.2. |
| Recalc after chair | code | Recounts after the chair’s answers. |
| Draft agenda | agent | Drafts the open-actions agenda section. |
| Chair agenda | human | The count line and the remaining open rows. |

**Sign-off 1 — `chair_12_1`.** Prompt: `Action 12.1: does the later document complete the action? Confirm closure, or reject the match (stays open).` Options: `Confirm closure`, `Reject match (stays open)`. On screen: minutes RCB-MOM-0012, due 2026-05-11, evidence RCB-EML-0240 dated 2026-05-10, “1 day early”. As-of date 2026-06-15. Mock run: **Confirm closure**.

**Sign-off 2 — `chair_12_2`.** Prompt: `Action 12.2: does the later document complete the action? Confirm closure, or reject the match (stays open).` Options: `Confirm closure`, `Reject match (stays open)`. Due 2026-05-18, evidence RCB-LET-0031 dated 2026-05-20, “2 days late”. Mock run: **Confirm closure**.

**Sign-off 3 — `chair_agenda`.** Prompt: `Confirm the open-actions agenda section? Either choice ends the run.` Options: `Confirm agenda`, `Edit later`. Count line (code): **4 actions extracted; 2 closed (1 late); 2 open and overdue (21, 14 days).** Open rows: 12.3 due 2026-05-25 (21 days overdue) and 12.4 due 2026-06-01 (14 days overdue). Tracked as of 2026-06-15; meeting date 2026-05-04. Mock run: **Confirm agenda**.

---

## 1:50 — QS office: monthly valuation check (40 s)

Deep link: `/?tool=qs-office.monthly-valuation-check&run=1`

Signs off: **Quantity surveyor**.

| Step | Who | What it shows |
|---|---|---|
| Get data | agent | Gathers the valuation, the bill and last month’s certificate. |
| Normalise | code | Lines in a common structure. |
| Study | agent | Flags lines that will need a look. |
| Calculate | code | Recommended and claimed amounts, heads and differences. |
| Check | code | Arithmetic replay. |
| Summary | agent | Draft wording bound to the coded figures. |
| Produce output | code | Locks the pack. |
| Sign-off | human | Recommended amount due and disagreed lines. |
| Record | code | Stores the recommendation. The Engineer still certifies. |

**Sign-off — `signoff`.** Prompt: `Quantity surveyor: review the recommended amount due and the line differences. You recommend; the Engineer certifies.` Options: `Accept`, `Amend quantity`, `Reject line`, `Send back`.

Key figures on the panel: recommended amount due **€55,265.30**; claimed **€59,892.75**; difference **€4,627.45**. Recommended heads: measured works €191,370.00, variations €2,554.00, materials on site €7,425.00, gross €201,349.00, retention €10,067.45, net €191,281.55. Previous certified net €136,016.25. Disagreed lines include 1.1.10 (€740.00), 1.3.15 (€1,480.00), VO-05 (€176.00), MOS-1 (€2,475.00). Mock run: **Accept**.

---

## 2:30 — Buyer: quote levelling (40 s)

Deep link: `/?tool=buyer.quote-levelling&run=1`

Signs off: **Buyer**.

| Step | Who | What it shows |
|---|---|---|
| Get data | agent | Collects the quotes and the levelling rules. |
| Normalise | agent | Puts each quote on the same items. |
| Study | agent | Notes silences and exclusions. |
| Calculate | code | Plugs and adjusted totals. |
| Check | agent | Words the plugs from the coded amounts only. |
| Output / Display | code | The levelling sheet. |
| Sign-off | human | Original totals, plugs, adjusted totals. |
| Record | code | Stores the decision. Nothing is awarded by the agent. |

**Sign-off — `signoff`.** Prompt: `Buyer: sign the levelling sheet before anyone is taken forward to award or negotiation?` Options: `approve`, `clarify`, `reject`.

Levelling table (amounts as shown):

| Quoter | Original | PW-01 plug | PW-03 plug | PW-04 plug | PW-05 plug | Adjusted |
|---|---:|---:|---:|---:|---:|---:|
| NordFit | 60,500.00 | 4,800.00 | 7,800.00 | 2,100.00 | 0.00 | 75,200.00 |
| WallCraft | 70,700.00 | 0.00 | 0.00 | 0.00 | 3,200.00 | 73,900.00 |
| PutzPartner | 80,400.00 | 0.00 | 0.00 | 0.00 | 0.00 | 80,400.00 |

The 1,300.00 gap between the two lowest adjusted totals (75,200.00 and 73,900.00), and PutzPartner’s 80,400.00 and 10,200.00 spread against WallCraft, are on the same sheet. Plug reasons include “NordFit PW-01: quantity shortfall 100 m2 x quoted rate 48.00 = 4,800.00”. Mock run: **approve**.

---

## 3:10 — Contracts: notice deadline tracking (55 s)

Deep link: `/?tool=contracts.notice-deadline-tracking&run=1`

Signs off: **Director** (or the notice signatory the owner names).

| Step | Who | What it shows |
|---|---|---|
| Get data | agent | Events, sources and the authored rule packs. |
| Normalise | agent | One row per event, with the awareness date as stated. |
| Study | agent | The clocks to run, and flags where there is no fixed day count. |
| Confirm awareness | human | Each awareness date and its source. No deadline is calculated until this is confirmed. |
| Calculate | code | Deadline and slack, or `not calculated` with the reason. |
| Check | code | Replay of the same count. |
| Produce | agent | Clock sheet and draft notices; every date is a coded figure. |
| Decision | human | The sheet, the drafts, and the send / do-not-send / take-advice choice. |

**Sign-off 1 — `confirm_awareness`.** Prompt: `Confirm each awareness date below? No deadline is calculated until you confirm.` Options: `confirm`, `correct`, `reject`. Events on screen (example dates): EV-01 late access to the west bank, awareness 2026-03-03 (C-061); EV-02 unforeseen ground at pit 3, 2026-01-06 (SITE-017); EV-03 missing setting-out, 2026-03-18 (C-070); EV-04 delayed parapet drawing, 2026-03-10 (MOM-018). Mock run: **confirm**.

**Sign-off 2 — `decision`.** Prompt: `Director: send, do not send, or take advice? Send is a proposal until you confirm; nothing is transmitted by the agent.` Options: `send`, `do_not_send`, `take_advice`.

The clock sheet header (copied from the panel): “Clock sheet at desk date 2026-03-20 (Europe/Berlin).” “Every date is an aid for the director, not a legal determination.” “Example dates: all dates in this output are synthetic example dates from the fictional demo project (March 2026 demo), not real events.”

| Event | Clock | Deadline | Slack at desk date | Result |
|---|---|---|---|---|
| EV-01 Late west-bank access | Notice, 28 calendar days | 2026-03-31 | 11 calendar days remaining | Calculated |
| EV-01 Late west-bank access | Fully detailed claim, 84 calendar days | 2026-05-26 | 67 calendar days remaining | Calculated |
| EV-02 Unforeseen ground at pit 3 | Compensation-event notice, 8 weeks | 2026-03-03 | 17 calendar days after the coded deadline | Calculated — past the coded deadline |
| EV-03 Missing setting-out | Behinderungsanzeige (*unverzüglich*) | not calculated | not calculated | No fixed day count in the rule pack |
| EV-04 Delayed parapet drawing | Delay notice (forthwith / when reasonably apparent) | not calculated | not calculated | No fixed day count in the rule pack |

A past-deadline result means “the coded clock is after the desk date”. It does not mean the claim is lost. The EV-01 draft notice (not sent) records the stated awareness date as 3 March 2026 and quotes the coded notice deadline **31 March 2026**, which is **11 calendar days after this desk date**, and labels it an aid, not a legal determination. The EV-03 and EV-04 drafts use the stated awareness dates 18 March 2026 and 10 March 2026; those clocks stay not calculated. Mock run: **send** (first option; in the room the director may take advice on EV-02).

---

## 4:05 — Site gate: daily site report (45 s)

Deep link: `/?tool=site-gate.daily-site-report&run=1`

Signs off: **Site manager**.

| Step | Who | What it shows |
|---|---|---|
| Gather | code | Collects the day’s notes and the headcount sheet. |
| Normalise | code | One set of rows, duplicates dropped. |
| Study | agent | Flags two weather readings that must not be averaged. |
| Calculate | code | People, hours, plant and work done. |
| Check | code | Headcount sheet vs the day total. |
| Draft | agent | The Tagesbericht, figures locked to the code result. |
| Sign-off | human | The draft report. |
| Finalise | code | Marks the report signed if the site manager signs. |

**Sign-off — `signoff`.** Prompt: `Site manager: sign this daily site report, correct a row, or send a section back?` Options: `sign`, `correct row`, `send back`.

Draft header: “KRONENBACH CULVERT — DAILY SITE REPORT”, work date **2027-06-16** (Wednesday), report id DSR-2027-06-16, status DRAFT. Weather as stated, not combined: **28 °C** at the Shaft 4 compound station at 14:00; **34 °C** at Column A1 at 13:00. The report does not invent a site-wide temperature. People and labour hours: **DAY TOTAL         30 people        240 h**, matching the headcount sheet. N-D16-02-DUP was ignored as a duplicate of N-D16-02. Mock run: **sign**.

---

## 4:50 — Close (10 s)

Return to the framing line. Remind the room that every figure was calculated in code, the agent only drafted, and a named person still has to sign. Demo dates are example dates. Nothing on these screens is a legal determination.

How the facts were taken: `scripts/demo_script_extract.py` starts each starred tool with empty input, runs it through `Engine` in mock mode, and at each gate chooses the approve / confirm / accept option if one exists, otherwise the first option. This document was written from that output.
