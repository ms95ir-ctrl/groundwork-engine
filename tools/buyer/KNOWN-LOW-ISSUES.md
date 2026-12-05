# Buyer tools: known LOW issues (logged 2026-12-05; B-L1 to B-L6 fixed on CEO instruction 05:30)

Found while adding the section F fixture variants (2026-12-05). Each is reproducible with the pack named; none changes a figure
that code computes. Fixed items stay listed so the history is visible. Format: id | tool | issue | repro | severity | status.

| id | tool | issue | repro | severity | status |
|---|---|---|---|---|---|
| B-L1 | po-invoice-matching | An invoice from a supplier that is not the PO's supplier is matched against the PO with no flag | `fixtures/variants/duplicate-invoice-and-same-number-other-supplier.json` (RE-700 from "Befestigung Test KG", PO-2212 is Daemmstoff Test GmbH): recommended 450.00, flags none | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L2 | po-invoice-matching | Over-delivery (received above the PO quantity) raises no finding of its own; it only shows as a quantity flag on the invoice and an over-claim line | `fixtures/variants/lines-not-on-po-footing-error-and-over-delivery.json` (520 received, 500 ordered) | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L3 | quote-levelling | A quoter name longer than 13 characters runs into the Original column on the levelling sheet (`ljust(14)`), e.g. "Aldersgate Roofing35,500.00" | any pack with a quoter named "Aldersgate Roofing" (18 characters); the section F packs use short names to avoid it | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L4 | quote-levelling | A tie on adjusted total raises no finding; the quoter name decides the rank order silently | `fixtures/variants/tie-on-adjusted-total.json` (Aldersgate and Cobalt both 38,000.00) | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L5 | quote-levelling | When nobody can be ranked, the sheet prints a trailing "Ranking by adjusted total: " line with nothing after it, then a blank recommendation line | `fixtures/variants/all-quotes-unpriced-gap.json` | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L6 | po-invoice-matching | A pack with no `po` object fails at the first step with the bare message `'po'` (a KeyError) instead of saying the PO is missing | delete `po` from any pack; the run status is `failed`, step get-data, result `{"error": "'po'"}` | LOW | fixed, commit 94672110b654eab01a517ee2c2fb7c710c85eb0a |
| B-L7 | po-invoice-matching | Credit notes are not modelled. A credit with the same number and date as an invoice (negative qty) is folded into that invoice's document and nets it to 0.00 with no finding; a credit with its own number is recommended as a negative payment (-2,800.00) with no flag | take `fixtures/variants/duplicate-invoice-and-same-number-other-supplier.json`, set RE-700 L1 qty 200 (amount 2800.00) and add a row on the same number and date with qty -200 (document 0.00, flags none), or with number GS-701 on 2027-01-22 (recommend -2,800.00) | LOW (reviewer: Change-claims, on b9970c5) | open |
| B-L8 | po-invoice-matching | Near-miss invoice numbers count as new invoices: RE-700-A, RE-700/A and "RE-700 Rev.1" are paid again after RE-700. Suggest an info or medium "possible duplicate" finding when a number contains another number of the same supplier as a prefix | same pack, RE-700 L1 qty 200 on 2027-01-20 and RE-700-A (or RE-700/A, or "RE-700 Rev.1") for the same qty on 2027-01-22: both recommended, total 5,600.00, no flag | LOW | open |
| B-L9 | po-invoice-matching (and any tool using the same `D()`) | `D()` cannot read German amounts: "7.000,00" reads as 7.00000 and "14,00" as 1400, because every comma is removed. Pre-existing | `calc.D("7.000,00")` and `calc.D("14,00")`. Needs an owner decision on the accepted input formats before a parser is written | LOW (pre-existing) | open |
| B-L10 | po-invoice-matching | A delivery note dated after the invoice still counts as received: all delivery notes in the pack are summed whatever their date, so the invoice is recommended for payment as a clean three-way match with no flag. Real practice is to flag goods received after the invoice date (invoice before delivery) for the buyer to see | t6 pack `delivery-note-dated-after-the-invoice`: invoice RE-880 dated 2027-01-20, DN-440 dated 2027-01-25; the invoice is recommended at 9,100.00 with no finding. Needs an owner decision on whether a later delivery date holds the invoice or only warns | LOW (pre-existing) | open |

Note: the only `REGISTRY.md` files on this box (for example `/workspace/groundwork/workshop/names/REGISTRY.md`) are the product-names registry
in another repository and have a different format; it was not touched. This file is the procurement seat's own log.

## Fix notes (2026-12-05)

- B-L1: an invoice whose supplier is not the PO supplier (compared case- and space-insensitively) gets flag `supplier`, a high finding, and is held at 0.00; its quantities are not counted against the PO. The same number from another supplier is still not a duplicate (numbers belong to a supplier); it is now covered by this flag.
- B-L2: received above ordered is noted on the PO residual ("over-delivered by N") and raises a medium finding; only the ordered quantity can be paid.
- B-L3: the quoter column is sized from the data (longest name + 1, never below 14), so the demo sheet is byte-identical and long names never touch the next column.
- B-L4: tied adjusted totals raise an info finding naming the tied quoters and add one line under the ranking; the order inside a tie (original total, then name) is stated, not a judgement.
- B-L5: with nobody ranked the sheet ends "Ranking by adjusted total: none (every quote has an unpriced gap, so none is ranked)." with no empty line.
- B-L6: a pack missing `po`, `po.po`, `po.supplier`, `po.lines` or `invoices` fails with "po-invoice-matching input is missing: ..." naming each missing input.

## Duplicate rule after the Change-claims review (2026-12-05, 05:4x)

- One helper, `calc.norm()`, strips and collapses spaces and compares case-insensitively. The duplicate test (supplier + invoice number) and the off-PO supplier test (B-L1) both use it, so they always agree: "RE-700", "re-700", "RE-700 " and "  RE-700" are one number; "Daemmstoff Test GmbH", "daemmstoff test gmbh" and " Daemmstoff   Test GmbH " are one supplier. A hyphen is not a space ("RE-700" is not "RE 700").
- Every extra identical copy of an invoice gets its own duplicate document (copy 1, copy 2, ...) and its own finding, each billed one copy.
