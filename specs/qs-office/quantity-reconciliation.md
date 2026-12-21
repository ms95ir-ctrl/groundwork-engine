<!-- Source: earlier sketch #70 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #70. Name-scanned: yes (consultant seat, 2026-12-03).

# Quantity reconciliation

Seat: quantities-cost. Intended path on the repo: `workflows/quantities-cost/03-quantity-reconciliation.md`. This is a sketch only; nothing here is built. Legal, fee and standards content is a researched summary with sources, not law. NRM2, NEC4 and JCT texts were not bought for this sketch. Paid VOB/C ATV texts were not bought.

## Name

Quantity reconciliation

Agents compare design, bill and installed quantities for the same item. The surveyor decides which differences matter.

## Who runs it and when

A quantity surveyor runs this when a bill is first agreed, when a design revision lands, and at valuation dates when installed quantities are updated. Agents gather the design schedule, the bill and the installed record, and match them by bill id. Code converts nothing it cannot convert, applies the project's published tolerance bands, and prints a method line on every row (the method name, or `none`). The surveyor accepts the rows that are within band, and decides what to do with the rest. The output is a draft compare record, not a revised bill and not a certificate.

## Why people ask for it

A difference of quantities means nothing until all three figures are the same item in the same unit, and until a shortfall is known to be remaining work rather than a finished miss. People ask for one record that shows design against bill, installed against design, and installed against bill, with a stated tolerance and a stated measurement method, so the surveyor can spend time on the rows that are actually out.

This paragraph is a researched summary, not a standard and not a legal conclusion.

- This seat already reconciles a plan quantity to a bill. The methods for that comparison — match first, then compare; convert units only with a written factor; treat “no plan content” as not zero; keep a relative band and an exact count; do not use VOB/B § 2 (3)'s 10% executed-quantity rule as a measurement tolerance; put the formula, the band and the verdict in one record a person can file — are set out in research note 04, reconciling quantities to a bill (internal research note; link removed). This sketch reuses those ideas and adds a third quantity, installed, with a status so that work still in progress is not judged as a miss.
- The same note, and the ranked wishlist 06 (internal research note; link removed), ask for two product rules this workflow should ship with: **say when no measurement rule was applied** (wishlist skill 1: every result carries a method name, or `none`; the quantity does not change), and **tolerances as project data, with cause codes** (wishlist skill 2: a relative band per unit, optional absolute band, counts exact; the result prints the band; exceptions carry a cause). Defaults stay 0.5% for m, m² and m³, 1.5% for t, and exact for counts, so a 3.1% design-to-bill gap stays outside the band (the 3.1% figure is the planted-error idea from those notes, reused here on a synthetic headwall). A later `rule_not_applied` cause waits on a measurement adjuster, which is not part of this sketch.
- VOB/B § 2 (3), as printed at [dejure.org](https://dejure.org/gesetze/VOB-B/2.html) and [hoai.de](https://www.hoai.de/gesetze-recht/vob/volltext/vob-b/2/) and already cited in note 04, leaves the unit rate alone when the executed quantity is within 10% of the contracted quantity, and opens a price conversation outside that. That is a payment rule, not a statement that the drawing and the bill may disagree by 10% at tender. This workflow may show a 10% price-band flag on a completed item, labelled as such. It must not use that flag as a measurement verdict. Texts read 11 November 2026, Europe/Berlin.
- A published ISO or RICS numeric tolerance for “design versus bill” or “installed versus bill” was not found in the pages read for note 04. House figures of 1% or 5% on practice sites are other people's rules, not this project's. NRM2 was not bought again for this sketch; note 04 already recorded that the public NRM2 PDF, in the sections then read, set no such numeric tolerance.

**Project rules used in the demo (assumptions, and the defaults from notes 04 and 06):**

- Difference is always first minus second, and the column says so: `design − bill`, `installed − design`, `installed − bill`. A positive design-minus-bill figure means the design is higher than the bill.
- Percent is that difference over the second quantity, times 100. If the second quantity is missing or zero, the percent is refused, not invented.
- Verdicts on a pair use the project's band: relative 0.5% for m, m² and m³; relative 1.5% for t; exact equality for counts (`nr`). An optional absolute band is not used in the demo. Comparison is unrounded; printed percents are rounded half-up to two decimal places.
- Status matters. For `in_progress` or `not_started` items, installed-versus-design and installed-versus-bill are remaining work, not a tolerance test. Only `complete` items are tested on those two pairs.
- Every row prints `method: none` or a named method. The demo has no measurement rule loaded, so every row is `none`. That is not the same as “complies with VOB”.
- Cause codes on exceptions: `no_design_content`, `extra_element`, `count`, `unexplained`, and `in_progress` / `not_started` for remaining work. `rule_not_applied` is reserved and is not used here. `unit_mismatch` and `stale_revision` are in the vocabulary but are not triggered by this demo.
- A completed item may also carry a **price-band flag** when `|installed − bill| / |bill| > 10%`. The flag is labelled “VOB/B § 2 (3) style price conversation, not a measurement verdict”.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Agent | Design or plan schedule (quantities this seat already holds, or a table supplied for the demo); the bill of quantities; installed quantities (from Daily Site Reporting, and from Programme Review and Update where progress is held there); the project's tolerance object and method field; drawing or schedule revision identifiers if present | A dated bundle with a project id and a revision for each source |
| Normalise | Agent, with code for identifiers and units | The bundle | One row per bill id, plus unmatched design rows: unit, design quantity, bill quantity, installed quantity, status (`not_started`, `in_progress`, `complete`), method (`none` unless the project names one). Units are compared, not guessed. Ambiguous description matches are listed and not used |
| Study | Agent | The normalised rows | A short issue list: missing design, missing bill, unit disagreement, a complete item with no installed quantity, a stale revision if that flag is already in the data. No tolerance verdict is made here |
| Calculate in code | Code | The normalised rows and the published bands | For each pair that can be compared: difference, percent, band used, verdict, cause, and the 10% price-band flag on completed items only. Remaining work on in-progress and not-started items. A row-level “needs surveyor decision” mark when any measurement verdict is outside band, or the row has no design, or the row has no bill |
| Check | Code, then agent | The code result | Identities that must hold (sums of element rows if several design lines map to one bill item; no percent where the divisor is missing or zero). Code does not decide which difference “matters” |
| Produce output | Code | The checked result | A draft compare record a person can file: the fields in note 04 and wishlist skill 3 (id, unit, three quantities, differences, percents, tolerance object, verdicts, cause, method or `none`, formula text, “computed by code”). Still a draft. A write remains a Proposal the surveyor accepts |
| Display | Studio, on Platform's artifact | The draft record | A screen that leads with the rows that need a decision, prints `method: none` even on clean rows, and keeps the short sentence the model must copy separate from the wide record |

## Human sign-off points

The quantity surveyor is the sign-off. They see every row, with the three quantities, the method line, the band that was used, and a short list of rows marked “needs decision”. For those rows they decide: accept as remaining work, accept as a known bill or design issue, raise a variation, request a remeasure, or leave the cause as unexplained. Clean rows that are within band can be accepted as a group. Until the surveyor approves, the compare is a draft and not a change to the bill.

## Synthetic demo

Fictional project only. All names and figures below are made up. Same project as sketches 01 and 02: **SYN-Willow Reach Outfall**. Installed quantities for items 1.1.10, 1.2.20, 1.3.15 and 2.1.05 match the measured quantities in the valuation demo. Every row has `method: none`.

Figures were computed by `/workspace/qc-workflows/_demo/compute.py` with Python `Decimal`. Percents are printed to two decimal places, rounded half-up; verdicts use the unrounded ratio. Nothing was typed by hand.

### Input

**Design, bill and installed (CSV)**

```csv
item,description,unit,design_qty,bill_qty,installed_qty,status,method
1.1.10,Excavation in soft material,m3,1010.00,1200.00,980.00,complete,none
1.2.20,In-situ concrete C30/37 in walls,m3,318.50,320.00,280.00,in_progress,none
1.3.15,Reinforcement bars,t,41.800,42.000,38.400,in_progress,none
2.1.05,Precast culvert units,nr,12,12,8,in_progress,none
3.1.10,Outlet headwall concrete,m3,20.62,20.00,20.62,complete,none
3.2.05,Handrailing posts,nr,16,16,15,complete,none
4.1.10,Coping stones,m,,8.50,,not_started,none
4.2.05,Rip-rap at outlet,m3,12.00,,0,not_started,none
5.1.10,Access chamber covers,nr,4,4,4,complete,none
```

An empty cell is a missing quantity, not zero. Item 4.1.10 has no design content; item 4.2.05 has no bill item.

### Output (computed)

**Compare record (selected columns)**

Sign of a difference: first minus second. Band: 0.5% relative (m, m³), 1.5% relative (t), exact (nr). Price-band flag: only on completed items, `|installed − bill| / |bill| > 10%`.

| Item | Method | Design vs bill | Installed vs design | Installed vs bill | Needs decision |
|---|---|---|---|---|---|
| 1.1.10 m³, complete | none | diff 1,010.00 − 1,200.00 = −190.00; pct (−190.00 / 1,200.00) × 100 = −15.83%; **outside_tolerance**; cause `unexplained`; also over the 10% price band | 980.00 − 1,010.00 = −30.00; pct = −2.97%; **outside_tolerance**; cause `unexplained` | 980.00 − 1,200.00 = −220.00; pct = −18.33%; **outside_tolerance**; price-band flag yes | **yes** |
| 1.2.20 m³, in progress | none | 318.50 − 320.00 = −1.50; pct = −0.47%; **within_tolerance** (unrounded 0.46875% is under 0.5%) | remaining = 318.50 − 280.00 = 38.50; verdict `in_progress`, not a tolerance test | remaining = 320.00 − 280.00 = 40.00; verdict `in_progress` | no |
| 1.3.15 t, in progress | none | 41.800 − 42.000 = −0.200; pct = −0.48%; **within_tolerance** (under 1.5%) | remaining 41.800 − 38.400 = 3.400; `in_progress` | remaining 42.000 − 38.400 = 3.600; `in_progress` | no |
| 2.1.05 nr, in progress | none | 12 − 12 = 0; exact; **within_tolerance** | remaining 12 − 8 = 4; `in_progress` | remaining 12 − 8 = 4; `in_progress` | no |
| 3.1.10 m³, complete | none | 20.62 − 20.00 = 0.62; pct = 3.10%; **outside_tolerance**; cause `unexplained`; 3.10% is inside the 10% price band | 20.62 − 20.62 = 0.00; **within_tolerance** | 20.62 − 20.00 = 0.62; pct = 3.10%; **outside_tolerance**; no price-band flag | **yes** |
| 3.2.05 nr, complete | none | 16 − 16 = 0; exact; **within_tolerance** | 15 − 16 = −1; **outside_tolerance**; cause `count` | 15 − 16 = −1; **outside_tolerance**; cause `count` | **yes** |
| 4.1.10 m, not started | none | `no_design_content` (not zero); percent refused | no design and no installed quantity; no percent | `not_started`; no installed quantity; not a tolerance test | **yes** (missing design) |
| 4.2.05 m³, not started | none | `extra_element` / no bill item; percent refused | remaining 12.00 − 0 = 12.00; verdict `not_started`, not a tolerance test | no bill item; percent refused | **yes** (design with no bill) |
| 5.1.10 nr, complete | none | 4 − 4 = 0; exact; **within_tolerance** | 4 − 4 = 0; **within_tolerance** | 4 − 4 = 0; **within_tolerance** | no (method `none` is still printed) |


Nine rows in the demo; five need a surveyor decision (1.1.10, 3.1.10, 3.2.05, 4.1.10, 4.2.05) and four do not. Every row prints `method: none`.

The 3.10% headwall is the worked example of “a finished item outside the 0.5% band but inside the 10% price band”: the measurement verdict is outside tolerance; the price-band flag is off; the surveyor decides whether the bill or the design should move. Excavation is complete and short of both the design and the (larger) bill, and also trips the 10% price flag; the two bands are shown side by side and are not collapsed into one word.

## What it does not do

- It does not read PDF, DWG or IFC, and it does not claim a drawing-file reader. Design quantities come from a schedule this seat already uses, or from a file supplied for the demo. See research note 03 (internal research note; link removed): libraries were surveyed; they are not a current skill.
- It does not apply a VOB/C, NRM2 or CESMM measurement rule, and it does not say that a quantity complies with those texts. It prints `method: none` until a project names a method and a later, separate skill implements it. Paid VOB/C ATV texts and the CESMM book were not bought.
- It does not change a bill rate under VOB/B § 2 (3), and it does not treat the 10% price band as a measurement tolerance.
- It does not certify, remeasure on site, or write to the bill. A filed compare is a Proposal the surveyor accepts.
- It does not reconcile money. A rate times a quantity is a valuation (sketch 01) or a forecast (sketch 02), or a person's work.
- It does not invent a match from a similar description, a thickness from a sentence, or a percent when the bill or design quantity is missing or zero.
- It does not treat clean agreement on a fitted demo set as evidence about real drawings. The within-tolerance rows above are small synthetic cases, not a proof of method.

## Rough build size

**M, 6–10 days.** The two-way reconcile already exists in this seat's quantity code. The added work is the third quantity (installed), the status rule that keeps remaining work out of the tolerance test, tolerances and cause codes as project data, the method line (`none` by default), the labelled 10% price-band flag, and a compare record a person can file. That range matches wishlist skills 1–3 in note 06 (internal research note; link removed) (2–3 days, 4–8 days and 6–10 days), taken as one workflow rather than three isolated skills.

Depends on: **Platform** (artifact schema, project-level tolerance object, Proposal / AuditEvent for an accepted compare); **Studio** (a display that leads with exceptions and always shows the method line); **Daily Site Reporting** (installed quantities); **Programme Review and Update** (optional progress or completion status, so the workflow does not have to guess `in_progress`). **Change and Claims Management** is needed only when the bill itself has been changed by an instructed variation; the compare then uses the current bill, not a parallel unofficial quantity.

## Open questions for the owner

1. Do the default bands stay 0.5% / 1.5% / exact, as in the current quantity code and notes 04 and 06, and remain owner-settable per project?
2. Is the rule used here — installed shortfalls on `in_progress` or `not_started` items are remaining work, not “outside tolerance” — the rule you want?
3. Should the 10% price-band flag be on, labelled as VOB/B § 2 (3) style, or omitted until a German contract is in the demo set?
4. A measurement adjuster for one trade (DIN 18331, behind a flag) remains a later, larger skill and is not part of this sketch. Should this workflow wait for a purchased VOB/C text, or ship first with `method: none` only?
