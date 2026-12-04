<!-- Source: earlier sketch #60 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #60. Name-scanned: yes (consultant seat, 2026-12-03).

# Purchase order and invoice matching

Legal, fee and standards statements in this sketch are researched summaries with sources, not law. Documents and amounts are synthetic. No real client data. Checked 11 November 2026 (Europe/Berlin). Spend: USD 0.

## Name

Purchase order, delivery note and invoice matching (three-way match)

## Who runs it and when

Accounts payable runs this when a supplier invoice arrives for a material or plant purchase that already has a purchase order, and again if a further delivery note or a duplicate invoice is received. Site staff capture delivery notes as goods arrive. Agents gather the three records and draft the exception list. Code computes every variance. Accounts approve payment. A match recommendation is not a payment.

## Why people ask for it

A three-way match checks that the invoice, the purchase order and the delivery record tell the same story before money leaves. The purchase order is what was agreed. The delivery note (or goods-received record) is what arrived. The invoice is what the supplier wants paid. If only the invoice and the PO are compared, an invoice can pass for goods that never reached the site. Partial deliveries are normal on construction projects, so the check is line by line and cumulative, not a single total.

Practice sources (control descriptions, not law):

- [Three-way matching for construction invoices (Vergo)](https://www.getvergo.com/learn/three-way-matching-and-why-does-it-matter-for-construction-invoices) — PO, delivery receipt and invoice must align on quantities, unit prices and totals; payment only for quantity actually received, including across partial deliveries.
- [The 3-way match, explained for construction AP (OS Construction)](https://os.construction/blog/three-way-match-construction-ap) — a two-way match (PO and invoice only) is faster and weaker; for materials the receiving record is a signed delivery ticket.
- [Three-way matching in construction: PO vs GRN vs invoice (Site Samurai)](https://www.sitesamurai.co.uk/resources/construction-procurement/three-way-matching) — typical flags include invoice quantity above goods received, a rate that does not match the PO, a duplicate invoice, and an invoice raised before any delivery.

Payment periods, once an invoice is due, are a separate question from the match itself. Researched summary, not law: [Directive 2011/7/EU](https://eur-lex.europa.eu/eli/dir/2011/7/oj/eng), as described in the [EUR-Lex summary on late payment](https://eur-lex.europa.eu/EN/legal-content/summary/combating-late-payment-in-business-dealings.html), sets a default commercial framework in the EU (among other points: a contractual payment period between undertakings not exceeding 60 days unless expressly agreed and not grossly unfair; interest and a minimum EUR 40 recovery sum when late-payment interest is payable). Where a contract incorporates VOB/B, a public English text of VOB/B 2016 hosted by the University of Bonn ([VOB/B English PDF](https://www.uni-bonn.de/de/universitaet/medien-universitaet/medien-organisation-und-einrichtungen/medien-dezernat-4/vob-b_2016_en.pdf/%40%40download/file/vob-b_2016_en.pdf)) states in § 16 that claims for instalment payments shall be due within 21 days of receipt of the statement. The official Beuth / DIN Media edition of VOB/B was not bought; that PDF may not be the current official text. This workflow computes match variances. It does not compute statutory interest or give legal advice.

The [GAEB data-exchange download page](https://www.gaeb.de/de/service/downloads/gaeb-datenaustausch/) publishes a "Paket Rechnung" (invoice package) for GAEB DA XML 3.3. Those XSDs and the Fachdokumentation were not extracted for this sketch, so no element names are quoted. The demo uses CSV.

Assumption: unit prices must match the PO within EUR 0.01 (one cent). There is no percentage tolerance in the demo. Assumption: this first sketch matches supplier invoices for goods on a purchase order. It does not certify a subcontractor pay application against a schedule of values.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Agent | The purchase order, delivery notes (or goods-received records) and supplier invoices for that PO, including any resubmission of an invoice already on file | A document pack keyed to the PO, with source files retained |
| Normalise | Agent | Raw pack | One key per PO line; quantities, units and rates as decimals; each invoice identified by supplier plus invoice number; each delivery note linked to PO lines |
| Study | Agent | Normalised lines and any site comments (shortage, damage, photo of the ticket) | Notes that a person should see beside the variances: damaged goods, a delivery with no PO number, or a credit expected but not yet received |
| Calculate in code | Code | Normalised lines, the tolerance, and the match rule below | For each invoice: billed total, matched amount at PO rates, quantity / price / missing-delivery / duplicate-invoice flags, and a recommended payable. The model does not invent a variance |
| Check | Agent | Code output and the source documents | A check that PO, delivery and invoice lines foot, that duplicates were caught, and that a held invoice still occupies its claimed quantity so a second invoice cannot be paid for the same goods |
| Produce output | Code | The checked match | A match report per invoice, plus a PO residual (ordered, received, claimed, recommended to pay) |
| Display | Code | The match report | An accounts queue: clear matches, and held items with the flags and the computed figures |

Match rule (visible, computed in code):

1. Invoices are read in date order, then invoice number. A second document with the same supplier and the same invoice number is a duplicate: flags `duplicate-invoice`, recommended payable EUR 0.00, and it does not change claimed quantities.
2. For each unique invoice line, `payable_qty = min(invoice_qty, max(0, received_qty - prior_claimed_qty), max(0, po_qty - prior_claimed_qty))`. `matched_at_po_rates = payable_qty × PO unit rate`.
3. Flag `price` if the absolute difference between the invoice unit rate and the PO unit rate is greater than EUR 0.01.
4. Flag `quantity` if `invoice_qty` is greater than the remaining received quantity or the remaining PO quantity.
5. Flag `missing-delivery` if `invoice_qty` is greater than the remaining received quantity and the goods received to date are short of the PO quantity (nothing, or only a partial, has arrived for that claim). If the line is already fully received and fully claimed, that is a quantity flag only.
6. A unique invoice without a price flag is recommended for payment of the matched amount at PO rates (which equals the billed total when every line matches). A price flag or a duplicate holds the invoice: recommended payable EUR 0.00, with the matched amount still shown for accounts. After a unique invoice is read, its claimed quantities (the invoiced quantities, not only the payable quantities) reduce the remaining room, so a later invoice cannot be paid for the same claim while the first is still on file.

## Human sign-off points

Accounts (accounts payable, with the project buyer if a flag is raised) approve, hold or part-pay each invoice. They see the PO line, the received quantity, the invoice quantity and rate, every computed variance, the flags, the matched amount at PO rates, and the recommended payable. They may release a held price difference, reject a duplicate, or wait for a missing delivery note. Site confirmation of a disputed delivery sits with the person who signed the ticket, not with the model. Approving the match is the payment decision; the workflow does not itself release funds.

## Synthetic demo

All suppliers, document numbers and amounts are synthetic. Currency: EUR, excluding VAT. Supplier: BetonNord GmbH. PO-1042.

Purchase order:

```csv
po,line,description,unit,qty,rate,amount
PO-1042,L1,Ready-mix C30/37,m3,40,128.00,5120.00
PO-1042,L2,Concrete pump hire,ls,1,850.00,850.00
PO-1042,L3,Fibre additive,m3,40,6.50,260.00
PO-1042,L4,Curing compound,L,20,4.00,80.00
```

PO total: EUR 6,310.00.

Delivery notes:

```csv
dn,date,line,qty
DN-551,2026-10-20,L1,25
DN-551,2026-10-20,L3,25
DN-552,2026-10-28,L1,15
DN-552,2026-10-28,L2,1
DN-552,2026-10-28,L3,15
```

Received to date: L1 40 m³, L2 1, L3 40 m³, L4 0 L.

Invoices:

```csv
invoice,date,line,qty,rate,amount
INV-9001,2026-10-22,L1,25,128.00,3200.00
INV-9001,2026-10-22,L3,25,6.50,162.50
INV-9001,2026-10-23,L1,25,128.00,3200.00
INV-9001,2026-10-23,L3,25,6.50,162.50
INV-9002,2026-10-30,L1,15,128.00,1920.00
INV-9002,2026-10-30,L2,1,900.00,900.00
INV-9002,2026-10-30,L3,15,6.50,97.50
INV-9003,2026-11-02,L4,20,4.00,80.00
INV-9004,2026-11-03,L1,5,128.00,640.00
```

The second INV-9001 (dated 2026-10-23) is the same invoice number resubmitted. Invoice totals that foot: INV-9001 EUR 3,362.50; INV-9002 EUR 2,917.50; INV-9003 EUR 80.00; INV-9004 EUR 640.00.

Exact output, computed on the box with the rule above (Python, decimal money to the cent). As of 11 November 2026 (Europe/Berlin):

```text
Three-way match report — PO-1042 BetonNord GmbH
Tolerance: unit price must match the PO within EUR 0.01. Payable quantity is the minimum of invoiced, remaining received and remaining ordered. Matched amounts are at PO rates.

INV-9001  2026-10-22  billed 3,362.50  matched 3,362.50  recommend pay 3,362.50  flags: none
  L1  inv 25 m3 x 128.00 = 3,200.00  received 40  prior claimed 0  payable 25  matched 3,200.00
  L3  inv 25 m3 x 6.50 = 162.50      received 40  prior claimed 0  payable 25  matched 162.50
  Action: approve payment of the invoice total (three-way match).

INV-9001  2026-10-23  billed 3,362.50  matched 0.00  recommend pay 0.00  flags: duplicate-invoice
  Action: hold — duplicate invoice number for this supplier. Claimed quantities are unchanged.

INV-9002  2026-10-30  billed 2,917.50  matched 2,867.50  recommend pay 0.00  flags: price
  L1  inv 15 m3 x 128.00 = 1,920.00  received 40  prior claimed 25  payable 15  matched 1,920.00
  L2  inv 1 ls x 900.00 = 900.00     received 1   prior claimed 0   payable 1  matched 850.00
      price variance +50.00 against PO rate 850.00
  L3  inv 15 m3 x 6.50 = 97.50       received 40  prior claimed 25  payable 15  matched 97.50
  Action: hold — price flag on L2. Accounts may release 2,867.50 at PO rates, or reject the line, after checking the invoice.

INV-9003  2026-11-02  billed 80.00  matched 0.00  recommend pay 0.00  flags: quantity, missing-delivery
  L4  inv 20 L x 4.00 = 80.00  received 0  prior claimed 0  payable 0  matched 0.00
  Action: hold — no delivery note for curing compound. Pay nothing until a receipt is posted and the row is re-run.

INV-9004  2026-11-03  billed 640.00  matched 0.00  recommend pay 0.00  flags: quantity
  L1  inv 5 m3 x 128.00 = 640.00  received 40  prior claimed 40  payable 0  matched 0.00
  Action: hold residual / pay matched quantity at PO rates only (here 0.00). L1 is already fully received and fully claimed on earlier invoices.

PO residual after this pack
  L1  ordered 40  received 40  claimed 45  (over-claimed by 5 on INV-9004)
  L2  ordered 1   received 1   claimed 1   (held with INV-9002 because of the price flag)
  L3  ordered 40  received 40  claimed 40
  L4  ordered 20  received 0   claimed 20  (held: missing delivery)
Total recommended payable: 3,362.50
```

## What it does not do

It does not release a bank payment, post to the accounting system, or calculate late-payment interest under Directive 2011/7/EU or VOB/B. Those legal texts are cited only as researched summaries. It does not certify subcontractor pay applications, retainage, or lien-waiver checks. It does not create or amend a purchase order, and it does not accept a change as an agreed extra — that belongs to Change and Claims Management. It does not, in this sketch, read a GAEB invoice file. It does not treat a two-way match (PO and invoice only) as sufficient.

## Rough build size

M, about 10 days. The arithmetic is small; the work is cumulative partial deliveries, a stable line key, duplicate detection, visible tolerances, and a queue accounts can sign. Reading delivery-note photos is a later agent aid, not in the 10-day estimate.

Depends on: Platform (document ingest and audit), Studio (the match queue), Quantities and Cost Tracking (the commitment / PO and the cost code on each line). Daily Site Reporting can later supply the field confirmation of a delivery ticket. Change and Claims Management is needed before an over-delivery or a rate change can be treated as an approved extra. Programme Review and Update and Project Information Search are not required for the first build.

## Open questions for the owner

1. On a price flag, should version one always hold the whole invoice (as in the demo), or recommend paying the matched amount at PO rates and holding only the variance?
2. Do you want a percentage price tolerance as well as the one-cent rule, and if so who sets it — a company default, or a figure on each PO?
3. Should subcontractor pay applications (progress against a schedule of values, plus retention) be a second workflow, or an extension of this one?
4. Is a photo of a signed delivery ticket an acceptable goods-received record for the first build, or must quantities be typed against the PO before a match can run?
