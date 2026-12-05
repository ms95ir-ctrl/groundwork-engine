# Buyer tools: known LOW issues (logged, not fixed)

Found while adding the section F fixture variants (2026-12-05). Each is reproducible with the pack named; none changes a figure
that code computes. Fix only on an explicit instruction. Format: id | tool | issue | repro | severity | status.

| id | tool | issue | repro | severity | status |
|---|---|---|---|---|---|
| B-L1 | po-invoice-matching | An invoice from a supplier that is not the PO's supplier is matched against the PO with no flag | `fixtures/variants/duplicate-invoice-and-same-number-other-supplier.json` (RE-700 from "Befestigung Test KG", PO-2212 is Daemmstoff Test GmbH): recommended 450.00, flags none | LOW | open |
| B-L2 | po-invoice-matching | Over-delivery (received above the PO quantity) raises no finding of its own; it only shows as a quantity flag on the invoice and an over-claim line | `fixtures/variants/lines-not-on-po-footing-error-and-over-delivery.json` (520 received, 500 ordered) | LOW | open |
| B-L3 | quote-levelling | A quoter name longer than 13 characters runs into the Original column on the levelling sheet (`ljust(14)`), e.g. "Aldersgate Roofing35,500.00" | any pack with a quoter named "Aldersgate Roofing" (18 characters); the section F packs use short names to avoid it | LOW | open |
| B-L4 | quote-levelling | A tie on adjusted total raises no finding; the quoter name decides the rank order silently | `fixtures/variants/tie-on-adjusted-total.json` (Aldersgate and Cobalt both 38,000.00) | LOW | open |
| B-L5 | quote-levelling | When nobody can be ranked, the sheet prints a trailing "Ranking by adjusted total: " line with nothing after it, then a blank recommendation line | `fixtures/variants/all-quotes-unpriced-gap.json` | LOW | open |
| B-L6 | po-invoice-matching | A pack with no `po` object fails at the first step with the bare message `'po'` (a KeyError) instead of saying the PO is missing | delete `po` from any pack; the run status is `failed`, step get-data, result `{"error": "'po'"}` | LOW | open |

Note: the only `REGISTRY.md` files on this box (for example `/workspace/groundwork/workshop/names/REGISTRY.md`) are the product-names registry
in another repository and have a different format; it was not touched. This file is the procurement seat's own log.
