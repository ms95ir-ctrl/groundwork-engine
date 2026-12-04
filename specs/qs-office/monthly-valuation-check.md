<!-- Source: earlier sketch #72 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #72. Name-scanned: yes (consultant seat, 2026-12-03).

# Monthly valuation check

Seat: quantities-cost. Intended path on the repo: `workflows/quantities-cost/01-monthly-valuation-check.md`. This is a sketch only; nothing here is built. Legal, fee and standards content is a researched summary with sources, not law. The JCT and NEC4 contract texts were not bought.

## Name

Monthly valuation check

A quantity surveyor checks a contractor's interim payment application against measured quantities and rates, and approves a recommended certified amount. Retention, previous certified amounts, materials on site, and variations are separate lines.

## Who runs it and when

The contractor submits an interim application at the project's valuation dates (monthly in the demo). Agents gather the application, the bill rates, the previous certificate, the variation register and the materials-on-site list. Code computes every line value, total, retention and the amount due this period. The quantity surveyor reviews the recommended amount and the line-by-line differences, then approves or amends it. A contract administrator or project manager may then issue the certificate under the contract; that later step is outside this workflow.

## Why people ask for it

Interim payment is how a contractor is paid as the works proceed, rather than waiting until completion. People ask for a check, not a rubber stamp: the application is a claim, and the certified amount is a different figure whenever measured quantities, unfixed materials or variations differ from what was claimed.

This paragraph is a researched summary of public sources, not legal advice and not a substitute for the contract.

- In England, Wales and Scotland, Part II of the Housing Grants, Construction and Regeneration Act 1996 (the Construction Act, as amended by the Local Democracy, Economic Development and Construction Act 2009) gives a party to a construction contract a right to stage payments unless the work is agreed to last less than 45 days (s.109). The contract must have an adequate mechanism for due dates and a final date for payment (s.110). A payment notice must state the sum considered due and the basis of that sum, and is due not later than five days after the payment due date (s.110A). If the payer or specified person fails to give that notice, the payee may give one, and a timely application can stand as that notice (s.110B). The payer must pay the notified sum by the final date unless a pay less notice, stating the sum considered due and the basis of it, is given in time (s.111). Sections 110A and 110B were read at [legislation.gov.uk s.110A](https://www.legislation.gov.uk/ukpga/1996/53/section/110A) and [s.110B](https://www.legislation.gov.uk/ukpga/1996/53/section/110B). Section 111 was read from [Part II](https://www.legislation.gov.uk/ukpga/1996/53/part/II) (the bare `/section/111` URL returned HTTP 404 from this box on 11 November 2026; the `/section/111/enacted` historical text is the unamended 1996 wording and was not used). These are statutory rules for UK construction contracts. They do not themselves compute a valuation.
- JCT's own explainer for the Standard Building Contract (With Quantities) describes a monthly cycle: the due date is seven days after the Interim Valuation Date; the architect or contract administrator issues an interim certificate within five days of the due date; the quantity surveyor prepares the valuation; the contractor may apply by the Interim Valuation Date, stating the sum considered due and the basis of it; the final date for payment is 14 days from the due date; a pay less notice, if used, is due not later than five days before the final date. If no certificate is issued, a compliant application can stand as the payment notice. Source: [JCT Explains… Interim Payments](https://corporate.jctltd.co.uk/jct-explains-interim-payments/), read 11 November 2026, Europe/Berlin. A companion JCT page states that the amount in the certificate is the gross valuation less the amounts in the deductions clause (retention, previous certificates and related deductions). Source: [JCT Standard Building Contract 2016: Simply Fair](https://corporate.jctltd.co.uk/jct-standard-building-contract-2016-simply-fair/), read the same day. The JCT contract text itself was not bought, so clause numbers in those articles are cited from JCT's public pages, not from the printed form.
- NEC payment is summarised, not quoted from the paid NEC4 book. A [CECA NEC4 Bulletin no. 36 (December 2023)](https://www.ceca.co.uk/wp-content/uploads/2023/12/CECA-NEC-Bulletin-No.36-Payments-December-2023.pdf) and a [CPMP guide](https://cpmp.co.uk/guides/how-payment-works-under-nec), both read 11 November 2026, describe the cycle as: the Contractor applies before the assessment date; the Project Manager assesses the amount due and certifies within one week; later payments are the change since the previous assessment; payment is due within three weeks of the assessment date unless Contract Data says otherwise. Under Option B, the Price for Work Done to Date is completed bill quantities at the rates (plus implemented compensation events). Those pages are secondary summaries. The NEC4 text was not bought.
- Under VOB/B § 16 (1), Abschlagszahlungen (interim payments) are due on application, at short intervals or at agreed dates, in the amount of the proven contractual works including the stated VAT (Umsatzsteuer). The contractor must submit a prüfbare Aufstellung (an itemisation that can be checked quickly and reliably). Goods and components delivered to site, or purpose-made and set aside, count as works only if title is transferred or equivalent security is given. The claim falls due within 21 days of receipt of the itemisation. An interim payment is not a Teilabnahme and does not change the contractor's liability. Text read from [dejure.org, VOB/B § 16](https://dejure.org/gesetze/VOB-B/16.html) and [hoai.de, VOB/B § 16](https://www.hoai.de/gesetze-recht/vob/volltext/vob-b/16/) on 11 November 2026, Europe/Berlin. VOB/B § 17 (security) is a different mechanism from UK retention and is not treated as the same thing in this sketch.
- RICS practice information *Interim valuations and payment*, 1st edition (originally a guidance note, August 2015; reissued April 2025 as practice information, with a statement that no material changes were made) is described on the [RICS landing page](https://www.rics.org/profession-standards/rics-standards-and-guidance/sector-standards/construction-standards/black-book/interim-valuations-and-payment), which was read on 11 November 2026. The landing page states the purpose of interim payments and lists coverage of contract conditions, payment mechanisms, retention and the valuation process. The PDF linked from that page returned HTTP 403 from this box, so the PDF itself was not retrieved here and is not quoted.

**Project rules used in the demo (assumptions, not a contract default):** currency is euro, exclusive of VAT/USt; valuation is cumulative to the valuation date; gross valuation = measured works + instructed variations + current materials on site; retention is 5% of that gross figure, including materials on site; the amount due this period is net after retention, less the previously certified net amount; materials on site are a current stock figure that replaces the previous stock figure, not a running total; only instructed variations with an agreed lump sum or rate are valued; title or security for materials on site is assumed to be satisfied and is flagged as an assumption, not checked by code. A different contract can substitute its own rates, percentages and inclusions; the workflow stays the same.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Agent | Contractor's application; bill of quantities with rates; previous certificate; variation register (from Change and Claims Management, instructed items only); materials-on-site list and invoices; measured quantities to date (from this seat's quantity records, with progress from Daily Site Reporting or Programme Review and Update where those seats already hold installed quantities) | A bundle of source files, each with a project id, a date and a revision or certificate number |
| Normalise | Agent, with code for units and identifiers | The bundle above | One row per bill item, variation and materials line: id, description, unit, rate, claimed quantity, measured or inspected quantity, previously certified quantity, source reference. Ambiguous matches are listed, not silently joined |
| Study | Agent | The normalised rows, plus any unmatched application lines | A short issue list: quantity differences, missing ids, variations not on the instructed register, materials lines without an inspection quantity, unit mismatches. No number is invented here |
| Calculate in code | Code | The normalised rows and the project's published rules (retention rate, what sits in gross, currency) | Every line value (`quantity × rate`), the four gross heads (measured works, variations, materials on site, total), retention, net, previous net, and the recommended amount due, each with its formula. The contractor's claimed figures are computed the same way, so the difference is also a computed number |
| Check | Code, then agent | The code result | Totals that must add up; refusal of a percent or a value where a rate, a quantity or a previous certificate is missing; a list of lines where claimed and recommended differ. Code does not approve the amount |
| Produce output | Code | The checked result | A draft valuation record: line schedules, the four heads, retention, previous certified net, recommended amount due, the claimed comparison, and the formula for each computed figure. Still a draft |
| Display | Studio, on Platform's artifact | The draft record | A screen the quantity surveyor can read on a laptop or a phone: recommended amount, difference from the application, and a way to open each disagreed line |

## Human sign-off points

The quantity surveyor is the sign-off. They see the recommended amount due, the contractor's claimed amount due, the difference, and the four heads (measured works, variations, materials on site, retention) plus the previous certified net. They can accept the draft, change a measured or inspected quantity, reject a materials or variation line, or send the draft back. Until they approve, the record is not a certificate and not a payment notice. Issuing the certificate, serving a statutory notice, or paying the contractor is a later human step under the contract, not this workflow.

## Synthetic demo

Fictional project only. All names, quantities and rates below are made up. Project: **SYN-Willow Reach Outfall**. Employer: North Fen Drainage Board (fictional). Contractor: Hedge & Kiln Civil Ltd (fictional). Application no. 4. Valuation date: 31 October 2026. Previous certificate: no. 3, net €136,016.25, computed from the previous quantities below so the arithmetic can be retraced. Currency: euro, exclusive of VAT/USt. Retention: 5% of gross, including materials on site, as a project assumption.

Figures were computed by `/workspace/qc-workflows/_demo/compute.py` with Python `Decimal`, rounded half-up to two decimal places. Nothing was typed by hand.

### Input

**Bill rates and quantities (CSV)**

```csv
item,description,unit,rate_eur,bill_qty,prev_certified_qty,claimed_qty,measured_qty
1.1.10,Excavation in soft material,m3,18.50,1200,750,1020,980
1.2.20,In-situ concrete C30/37 in walls,m3,245.00,320,200,280,280
1.3.15,Reinforcement bars,t,1850.00,42.000,28.000,39.200,38.400
2.1.05,Precast culvert units,nr,4200.00,12,6,8,8
```

**Instructed variations (CSV)**

```csv
vo_id,description,unit,agreed_rate_or_lump_eur,prev_certified_qty,claimed_qty,measured_or_agreed_qty
VO-03,Additional silt fence at inlet,item,1850.00,0,1,1
VO-05,Extra excavation at outlet,m3,22.00,0,40,32
```

**Materials on site, current stock (CSV)**

```csv
mos_id,description,unit,rate_eur,prev_certified_qty,claimed_qty,inspected_qty
MOS-1,Unfixed 16 mm reinforcement bars,t,1650.00,2.000,6.000,4.500
```

The previous materials-on-site figure is replaced, not added. Title or security for MOS-1 is assumed satisfied (see VOB/B § 16 (1) and the project rules above); code does not prove title.

### Output (computed)

**Recommended line values**

| Line | Formula (recommended) | Claimed € | Recommended € | Previous € |
|---|---|---|---|---|
| 1.1.10 | 980 × 18.50 = 18,130.00 | 18,870.00 | 18,130.00 | 13,875.00 |
| 1.2.20 | 280 × 245.00 = 68,600.00 | 68,600.00 | 68,600.00 | 49,000.00 |
| 1.3.15 | 38.400 × 1,850.00 = 71,040.00 | 72,520.00 | 71,040.00 | 51,800.00 |
| 2.1.05 | 8 × 4,200.00 = 33,600.00 | 33,600.00 | 33,600.00 | 25,200.00 |
| Measured works | sum of the four lines | 193,590.00 | 191,370.00 | 139,875.00 |
| VO-03 | agreed lump sum 1,850.00 | 1,850.00 | 1,850.00 | 0.00 |
| VO-05 | 32 × 22.00 = 704.00 | 880.00 | 704.00 | 0.00 |
| Variations | VO-03 + VO-05 | 2,730.00 | 2,554.00 | 0.00 |
| MOS-1 | 4.500 × 1,650.00 = 7,425.00 | 9,900.00 | 7,425.00 | 3,300.00 |
| Gross valuation | works + variations + materials on site | 206,220.00 | 201,349.00 | 143,175.00 |
| Retention 5% | 0.05 × gross | 10,311.00 | 10,067.45 | 7,158.75 |
| Net after retention | gross − retention | 195,909.00 | 191,281.55 | 136,016.25 |
| Amount due this period | net − previous certified net | 59,892.75 | **55,265.30** | — |

The recommended amount due is **€55,265.30**. The application, computed on the same rules, asks for €59,892.75. The difference is €4,627.45, which is the net of these gross gaps after 5% retention: excavation 40 m³ × 18.50 = €740.00; reinforcement 0.800 t × 1,850.00 = €1,480.00; VO-05 8 m³ × 22.00 = €176.00; materials on site 1.500 t × 1,650.00 = €2,475.00. Those four gaps sum to €4,871.00; retention on the gap is 0.05 × 4,871.00 = €243.55; 4,871.00 − 243.55 = 4,627.45.

Previous certificate no. 3 is itself computed, not typed in as an unexplained lump: previous gross 139,875.00 + 0.00 + 3,300.00 = 143,175.00; retention 0.05 × 143,175.00 = 7,158.75; net 143,175.00 − 7,158.75 = 136,016.25.

## What it does not do

- It does not read PDF, DWG or IFC drawings, and it does not take quantities off a drawing. Measured quantities arrive as a schedule or a record this seat already holds, or as installed quantities supplied by Daily Site Reporting or Programme Review and Update.
- It does not certify, serve a payment notice or a pay less notice, start a due-date clock, or pay anyone. The output is a draft for the quantity surveyor.
- It does not give legal advice, and it does not say that a draft complies with the Construction Act, JCT, NEC or VOB/B.
- It does not apply VAT or Umsatzsteuer (the demo is exclusive), delay damages, contra-charges, or a security under VOB/B § 17, unless those are later added as published project rules with their own formulas.
- It does not value a variation that is not on the instructed register, and it does not invent a rate.
- It does not prove title to materials on site, inspect a warehouse, or include off-site materials (a separate, stricter rule in many contracts).
- It does not treat VOB/B § 2 (3)'s 10% executed-quantity band as a measurement tolerance. That band is a price conversation, shown in the quantity-reconciliation sketch, not used here to change a rate.

## Rough build size

**M, 8–12 days.** The arithmetic is small. The work is in gathering and matching the application to rates, previous certificates, instructed variations and a materials list, then putting a checkable draft in front of the surveyor.

Depends on: **Platform** (artifact, project rules as data, a Proposal for the approved draft); **Studio** (the certificate-like display, including the four heads and the disagreed lines); **Change and Claims Management** (the instructed variation register and agreed rates or lumps); **Daily Site Reporting** and **Programme Review and Update** (installed or progress quantities, where those seats already hold them). **Procurement and Quote Comparison** may later supply invoice rates for materials on site; the first demo can take those rates as a file.

## Open questions for the owner

1. Should the first build stay contract-neutral, with project rules like the demo, or follow one form closely (JCT-like certificate, NEC Option B assessment, or VOB/B Abschlag with Umsatzsteuer and the 21-day due date)?
2. Is 5% retention on gross, including materials on site, an acceptable demo default, or should the percentage and the MOS inclusion be chosen before any build?
3. Should the approved draft also shape a payment notice (sum due and basis, with due dates), or is a valuation record for the surveyor enough?
4. Are quantities in this workflow always cumulative to the valuation date, as here, so that a previous over- or under-measure is corrected automatically?
