<!-- live-run: {"calls": 4, "cost_usd": 0.001193, "date": "2026-12-05T05:55:59", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "bde38b169f04", "status": "done", "tag": "fallback1", "tool_id": "buyer.po-invoice-matching", "unsupported": []} -->
# buyer.po-invoice-matching (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `bde38b169f04`, started 2026-12-05T05:55:59 (Europe/Berlin box time)
- cost: USD 0.001193 over 4 model call(s); item F
- run status: done
- sign-off answers given: signoff=approve
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get-data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (check): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `po-invoice-matching.get-data`

draft-level figure check (not the engine verdict): none

```text
The purchase order is PO-1042, the supplier is BetonNord GmbH, the delivery notes are DN-551 and DN-552, and the invoices are INV-9001, INV-9002, INV-9003, and INV-9004. The invoice number INV-9001 appears more than once.
```

## 2. prompt `po-invoice-matching.normalise`

draft-level figure check (not the engine verdict): none

```text
Each PO line has one key. Quantities and rates are decimals. Each invoice is identified by supplier plus invoice number, but the supplier is not given in the data. Each delivery note points to a PO line.

The following lines do not have a matching delivery note or invoice: None of the PO lines are missing a matching delivery note or invoice, but L4 has an invoice (INV-9003) with a date of "2026-11-02" and L1 has an invoice (INV-9004) with a date of "2026-11-03" that do not have a matching delivery note with the same line.
```

## 3. prompt `po-invoice-matching.study`

draft-level figure check (not the engine verdict): none

```text
Please review the following notes:

* PO line L4 does not have a corresponding delivery note.
* Invoice number INV-9001 has been seen more than once.
* There is a possibility that a credit has not yet been received, however, this requires further investigation.
```

## 4. prompt `po-invoice-matching.check`

draft-level figure check (not the engine verdict): none

```text
I, [Your Name], acknowledge the following:

* Invoice INV-9001: billed "3362.50", matched "3362.50", recommended "3362.50"
* Invoice INV-9001 (duplicate): billed "3362.50", matched "0", recommended "0"
* Invoice INV-9002: billed "2917.50", matched "2867.50", recommended "0"
* Invoice INV-9003: billed "80.00", matched "0.00", recommended "0.00"
* Invoice INV-9004: billed "640.00", matched "0.00", recommended "0.00"

Total recommended: "3362.50" 

Signature: _______________________ 
Date: _______________________
```
