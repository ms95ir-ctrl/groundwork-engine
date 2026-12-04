<!-- Source: earlier sketch #59 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #59. Name-scanned: yes (consultant seat, 2026-12-03).

# Procurement schedule

Legal, fee and standards statements in this sketch are researched summaries with sources, not law. Dates and lead times are synthetic. No real client data. Checked 11 November 2026 (Europe/Berlin). Spend: USD 0.

## Name

Procurement schedule (order-by dates worked back from the programme)

## Who runs it and when

A procurement lead, with the planner, builds the schedule once the construction programme has a first usable set of need-by dates, and they refresh it whenever the programme or a confirmed lead time changes. They look ahead at least weekly at packages whose order-by date is approaching or already overdue. Agents collect activities and lead times and draft the register. Code computes every date. The procurement lead confirms the dates before anyone treats them as buying deadlines.

## Why people ask for it

A programme says when work starts on site. It does not say when the order must be placed. For specified or fabricated items the buying deadline is weeks or months earlier, because design release, submittal and approval, fabrication, delivery and a buffer all sit in front of the need-by date. Late buying shows up as standing labour, expedited freight, or a delay that is hard to recover from a supplier.

Practice sources (public method notes, not a paid standard):

- [Procurement schedules: why late material orders wreck good programmes (Construction AI, author omitted, 13 April 2026)](https://www.constructionai.io/blog/procurement-schedule-construction-lead-times) — work back from the required-on-site date through lead time, approval/submittal time and a buffer to an order-by date; confirm lead times with suppliers; keep submittal time as its own leg, because specified items cannot always be bought before they are approved.
- [Long lead schedule (My Construction Programmes)](https://myconstructionprogrammes.com/long-lead-schedule/) — a long-lead register that calculates an order-by date from a delivery date and a lead-in period, and warns that approval of workshop drawings is an extra period that must not be forgotten.
- [Construction procurement schedule template (Skyland Building)](https://www.skylandbuilding.com/construction-procurement-schedule/) — start from installation demand, treat supplier lead times as conditional (trigger, calendar basis, exclusions, confirmation date), and keep baseline and forecast dates apart.

The [CIOB Code of Practice for Programme Management](https://www.ciob.org/news/ciob-launches-first-best-practice-guide-for-programme-management-in-the-built-environment) and the CIOB *Guide to Good Practice in the Management of Time in Major Projects* are relevant professional references. Those books were not bought or opened for this sketch. No RICS guidance note was opened.

Assumption: the demo counts calendar days, not working days, and it uses no holiday calendar. A later mode can skip weekends and a named holiday list. Assumption: the serial chain used in code is design release, then order, then submittal/approval, then fabrication, then delivery, then float before the need-by date (fabrication does not start until approval is back). Some specified catalogue items are instead approved before the order is placed; that alternative sequence is an open question, not used in the demo.

Assumption: a package is flagged long-lead when the sum of the five legs is 84 calendar days or more. That threshold is a working rule for the demo, not a published standard.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Agent | The current programme (activity name, need-by date) and lead-time notes from suppliers, the specification, or the buyer (design, submittal/approval, fabrication, delivery, float), plus whether each lead time is confirmed | A raw package list with sources and a confirmation flag on each duration |
| Normalise | Agent | Raw list | One row per procurement package: activity link, need-by date, five integer lead times, calendar-day basis, and confirmed or assumed on each duration |
| Study | Agent | Normalised register | Notes on unconfirmed leads, missing design release, packages on or near the critical path, and items that look long-lead before the dates are computed |
| Calculate in code | Code | Normalised rows, the as-of date, and the backward-pass rule below | For every package: latest on-site date, latest dispatch, latest fabrication start, order-by date, design-release-by date, chain length, long-lead flag, and overdue flags. The model does not invent a date |
| Check | Agent | Code output and the source programme | A check that every date was computed (no silent blanks), that unconfirmed leads are still labelled assumed, and that a programme change has been re-run rather than edited by hand |
| Produce output | Code | The checked register | A procurement schedule and a look-ahead: packages ordered by design-release-by and order-by, with overdue items first |
| Display | Code | The schedule | A register the procurement lead can confirm, with the backward-pass rule printed on the sheet |

Backward-pass rule (visible, computed in code, calendar days):

1. `latest_on_site = need_by - float_days`
2. `latest_dispatch = latest_on_site - delivery_days`
3. `latest_fab_start = latest_dispatch - fabrication_days`
4. `order_by = latest_fab_start - submittal_days`
5. `design_release_by = order_by - design_days`

Identity check: `design_release_by + design + submittal + fabrication + delivery + float` equals `need_by`. A package is overdue if `order_by` or `design_release_by` is before the as-of date. Lead times marked assumed are computed the same way, but the row stays provisional until the procurement lead confirms.

## Human sign-off points

The procurement lead confirms the schedule (or a weekly slice of it) before order-by dates are used as buying deadlines. They see each need-by date and its programme activity, each lead time and whether it is confirmed, every computed date, and the overdue and long-lead flags. They may replace an assumed lead time with a supplier confirmation, add float, or agree a recovery action on an overdue package (a faster route, a substitute, or a programme change, which is then re-computed). The planner should see packages that are already late against the current programme. Confirming the schedule is not the same as placing the order.

## Synthetic demo

All packages, activities and durations are synthetic. As-of date: 11 November 2026 (Europe/Berlin). Durations are calendar days.

Programme extracts and lead times:

```csv
package_id,name,activity,need_by,design_days,submittal_days,fabrication_days,delivery_days,float_days,leads_confirmed
PKG-EL-01,LV switchboard,Install LV switchboard,2027-03-15,10,15,42,7,5,yes
PKG-FC-01,Facade panels,Start facade install,2027-02-02,21,21,70,14,7,yes
PKG-DR-01,Timber door sets,First-fix door hanging (level 1),2027-02-01,0,7,14,5,3,no
```

Exact output, computed on the box (Python, `datetime.date` plus integer day offsets). Long-lead threshold: chain of 84 calendar days or more.

```text
Procurement schedule — as of 2026-11-11 (Europe/Berlin)
Rule: latest_on_site = need_by - float; latest_dispatch = latest_on_site - delivery;
latest_fab_start = latest_dispatch - fabrication; order_by = latest_fab_start - submittal;
design_release_by = order_by - design. Calendar days. No holiday calendar.
Identity: design_release_by + all five legs = need_by, checked for every row.

PKG-FC-01  Facade panels
  Activity / need-by: Start facade install / 2027-02-02
  Legs (days): design 21, submittal 21, fabrication 70, delivery 14, float 7  (chain 133, long-lead)
  Lead times: confirmed
  design_release_by: 2026-09-22   OVERDUE (50 calendar days before as-of)
  order_by:          2026-10-13   OVERDUE (29 calendar days before as-of)
  latest_fab_start:  2026-11-03
  latest_dispatch:   2027-01-12
  latest_on_site:    2027-01-26
  Action for the lead: recovery required; re-compute if float, route or need-by changes.

PKG-DR-01  Timber door sets
  Activity / need-by: First-fix door hanging (level 1) / 2027-02-01
  Legs (days): design 0, submittal 7, fabrication 14, delivery 5, float 3  (chain 29)
  Lead times: assumed (not confirmed) — dates are provisional
  design_release_by: 2027-01-03
  order_by:          2027-01-03   (53 calendar days from as-of)
  latest_fab_start:  2027-01-10
  latest_dispatch:   2027-01-24
  latest_on_site:    2027-01-29
  Action for the lead: confirm the lead times before treating 2027-01-03 as a deadline.

PKG-EL-01  LV switchboard
  Activity / need-by: Install LV switchboard / 2027-03-15
  Legs (days): design 10, submittal 15, fabrication 42, delivery 7, float 5  (chain 79)
  Lead times: confirmed
  design_release_by: 2026-12-26
  order_by:          2027-01-05   (55 calendar days from as-of)
  latest_fab_start:  2027-01-20
  latest_dispatch:   2027-03-03
  latest_on_site:    2027-03-10
  Action for the lead: confirm the design release in December; order by 5 January 2027.

Look-ahead order: PKG-FC-01 (overdue), then PKG-DR-01 (order-by 2027-01-03, provisional), then PKG-EL-01 (order-by 2027-01-05).
```

## What it does not do

It does not place a purchase order, send an enquiry, or change the construction programme. It does not level quotes or match invoices. It does not invent a lead time when the supplier has not given one; an assumed duration stays labelled assumed. It does not, in this sketch, schedule every bag of plaster — only packages the team has put on the register. It does not apply a working-day or holiday calendar in the demo. It is not a substitute for the CIOB or RICS books, which were not bought.

## Rough build size

M, about 7 days. The backward pass and the flags are small; the work is joining programme activities to a package register, keeping assumed versus confirmed leads visible, and re-computing when an input changes.

Depends on: Programme Review and Update (need-by dates and later programme movements), Platform (the register and its audit trail), Studio (the schedule and look-ahead view). Purchase orders placed from a confirmed line would later meet Purchase order and invoice matching. Daily Site Reporting can later record actual arrivals against latest_on_site. Project Information Search can help gather specified product data. Quantities and Cost Tracking and Change and Claims Management are not required for the first build.

## Open questions for the owner

1. Should version one count working days (weekends off, plus a named holiday list) instead of calendar days, or offer both with calendar days as the default?
2. Do you want a second built-in sequence for specified catalogue items (approve, then order, then fabricate), selectable per package?
3. Is 84 calendar days the long-lead flag you want, a different threshold, or no automatic flag at all?
4. Who supplies the first need-by date — a file export from the planner, or a live link to the Programme Review and Update seat?
