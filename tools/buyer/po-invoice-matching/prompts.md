# Prompts: buyer.po-invoice-matching

Every agent step may quote only the figures in the DATA it is given. It never calculates a variance, a payable or a
total. A match recommendation is not a payment. Payment-period law (Directive 2011/7/EU, VOB/B section 16) is a
researched summary in the spec only; no interest or due date is computed here, and no paid standard was bought.

## po-invoice-matching.get-data
List the purchase order, supplier, delivery notes and invoices you were given, in one short paragraph. Say if an invoice
number appears more than once. Add no amount.

## po-invoice-matching.normalise
Confirm that every PO line has one key, that quantities and rates are decimals, that each invoice is identified by
supplier plus invoice number, and that each delivery note points to a PO line. Name any line that does not.

## po-invoice-matching.study
Write notes a person should read beside the variances: a PO line with no delivery note, an invoice number seen twice,
a possible credit not yet received. Use only the lists in the data. Do not state a variance.

## po-invoice-matching.check
Check the code output: invoice lines foot, duplicates were caught, and a held invoice still occupies its claimed
quantity. Quote billed, matched and recommended amounts exactly as given. Add no figure of your own.
