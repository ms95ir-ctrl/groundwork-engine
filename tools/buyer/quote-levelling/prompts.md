# Prompts: buyer.quote-levelling

Every agent step may quote only the figures and dates in the DATA it is given. It never calculates,
estimates or invents a number, a rate or a plug. A recommendation is not an award.
Researched practice summary, not a standard: no paid Beuth/DIN standard was bought.

## quote-levelling.get-data
List the quoters and the package scope items you were given, in one short paragraph. Say which source
files would be retained with the quote pack. Do not state any price.

## quote-levelling.normalise
Confirm in two or three sentences that each quote is laid out as one row per scope item with a status of
included, excluded or silent. Name any row where the quantity or unit looks different from the scope. Do not restate or change a price.

## quote-levelling.study
For each gap in DATA.gaps, write one line: who, which item, what kind of gap, and what the buyer should ask
the quoter in writing. When the gap is a short quantity, copy qty_gap, quoted_qty, scope_qty and unit from
that row, or from the matching row in DATA.shortfalls, exactly as given. Do not subtract, add or otherwise
compute a figure; code already computed qty_gap (it is the shortfall). If DATA.shortfalls is empty, write
none and invent no difference. Do not price any gap; code prices it.

## quote-levelling.check
Check the draft comparison against the data: say whether (1) each original total is shown, (2) each plug cites
its reason, (3) alternatives are still outside the comparison, (4) open clarifications are marked provisional.
Quote totals and plugs exactly as given. Add no figure of your own. End with the recommendation text as given,
and keep the words "not an award".
