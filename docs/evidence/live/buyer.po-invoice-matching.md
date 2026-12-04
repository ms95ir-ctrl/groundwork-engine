<!-- live-run: {"calls": 4, "cost_usd": 0.000579, "date": "2026-12-04T23:09:08", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "7856b1a83c91", "status": "done", "tag": "", "tool_id": "buyer.po-invoice-matching", "unsupported": []} -->
# buyer.po-invoice-matching: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `7856b1a83c91`, started 2026-12-04T23:09:08 (Europe/Berlin box time)
- cost: USD 0.000579 over 4 model call(s); item B1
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
The purchase order is PO-1042 from supplier BetonNord GmbH. The delivery notes provided are DN-551 and DN-552. The invoice numbers include INV-9001, which appears more than once, along with INV-9002, INV-9003, and INV-9004.
```

## 2. prompt `po-invoice-matching.normalise`

draft-level figure check (not the engine verdict): none

```text
I confirm that every PO line has one key, that quantities and rates are decimals, that each invoice is identified by supplier plus invoice number, and that each delivery note points to a PO line.

The delivery note with line "L4" does not point to a PO line. 

Signed, ______________________  
Date: ______________________
```

## 3. prompt `po-invoice-matching.study`

draft-level figure check (not the engine verdict): none

```text
**Notes:**

- The PO line L4 has no associated delivery note.
- Invoice number INV-9001 appears twice in the records.
- There is a possible credit that has not yet been received.
```

## 4. prompt `po-invoice-matching.check`

draft-level figure check (not the engine verdict): none

```text
I hereby confirm the details of the invoices as follows:

- **Invoice Number**: INV-9001
  - Billed Amount: 3362.50
  - Date: 2026-10-22
  - Matched Amount: 3362.50
  - Recommended Amount: 3362.50
  
- **Invoice Number**: INV-9001 (Duplicate)
  - Billed Amount: 3362.50
  - Date: 2026-10-23
  - Matched Amount: 0
  - Recommended Amount: 0
  
- **Invoice Number**: INV-9002
  - Billed Amount: 2917.50
  - Date: 2026-10-30
  - Matched Amount: 2867.50
  - Recommended Amount: 0
  
- **Invoice Number**: INV-9003
  - Billed Amount: 80.00
  - Date: 2026-11-02
  - Matched Amount: 0.00
  - Recommended Amount: 0.00
  
- **Invoice Number**: INV-9004
  - Billed Amount: 640.00
  - Date: 2026-11-03
  - Matched Amount: 0.00
  - Recommended Amount: 0.00

The total recommended amount is 3362.50. 

I acknowledge the issues regarding over-claimed quantities and held invoices as noted, including:
- Over-claimed by 5 on INV-9004
- Held with INV-9002 because of the price flag
- Held due to missing delivery on line L4.

By signing below, I confirm my agreement with the information presented.

________________________  
[Signature]  
[Date]  
```
