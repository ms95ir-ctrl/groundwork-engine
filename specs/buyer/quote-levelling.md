<!-- Source: earlier sketch #58 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #58. Name-scanned: yes (consultant seat, 2026-12-03).

# Quote levelling

Legal, fee and standards statements in this sketch are researched summaries with sources, not law. Figures are synthetic. No real client data. Checked 11 November 2026 (Europe/Berlin). Spend: USD 0.

## Name

Quote levelling (like-for-like comparison of supplier and subcontractor quotes)

## Who runs it and when

A buyer, estimator or procurement lead runs this whenever two or more quotes arrive for the same package — a subcontract trade, a material supply, or a plant hire — and again if a clarification or a revised quote comes in before the package is let. Agents gather the quotes and the scope, and they draft the comparison. Code computes every total and every plug. The buyer chooses. A recommendation is not an award, and it does not conclude a contract.

## Why people ask for it

A low cover price often describes a smaller job. Levelling puts every quote against the same scope before anyone compares totals: inclusions, exclusions, silences, qualifications, quantities and commercial extras (access, testing, tax treatment) are marked, and gaps are priced with a rule that can be inspected.

Practice sources (method descriptions, not instructions to copy a product):

- [How to level subcontractor quotes: a worked example (CIM.BUILD, 15 October 2026)](https://www.cim.build/au/blog/how-to-level-subcontractor-quotes) — write the scope first, mark each quote included / excluded / silent, carry an allowance or a clarification for each gap, preserve the original offer, and keep alternatives outside the selected comparison.
- [How to level subcontractor bids like for like (ScopeMark)](https://www.scopemark.ca/bid-leveling/) — the same three states (included, excluded, not stated); a bid with unresolved gaps and no allowance is not yet comparable.
- [Subcontractor quotes, scope sheets and bid levelling (HSM University, CON-300 Lesson 7)](https://www.hsmuniversity.org/ca/course/con-300-estimating-ii-and-bidding/lesson-7-subcontractor-quotes-scope-sheets-and-bid-levelling) — a teaching note on adjusting quotes so they cover the same scope, with plugs on excluded items.

On German bills, the usual exchange files are GAEB DA XML X83 (invitation / unpriced bill) and X84 (priced offer). That is a researched summary of the phase names on the [GAEB data-exchange download page](https://www.gaeb.de/de/service/downloads/gaeb-datenaustausch/) and of the Leistungsverzeichnis pack (current published version GAEB DA XML 3.3, dated 2023-01; XSD packs were not extracted for this sketch). The Preisspiegel phase remains a beta pack on that page. A paid Beuth / DIN Media standard was not bought.

Assumption: amounts in the demo are euro, net of VAT. VAT, retention, bonds and discounts are recorded as qualifications and are not folded into the comparison total until the owner sets a rule for them.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
| --- | --- | --- | --- |
| Get data | Agent | Enquiry pack, scope notes from the drawings and specification, and each supplier or subcontractor quote (PDF, spreadsheet, or later a GAEB X84) | A quote pack keyed to one package, with the source file retained |
| Normalise | Agent | Raw quote pack and the package scope register | One row per scope item and one column per quoter: quantity, unit, rate, amount, and a status of included, excluded or silent; the original quoted total, which must foot to the priced lines |
| Study | Agent | The normalised table, covering letters and qualifications | A list of gaps, silences, qualifications, quantity differences and alternatives, each with a pointer to the source words |
| Calculate in code | Code | Normalised lines, the written gap-fill rule below, and any buyer allowance held for an item that nobody priced | Original total, each plug, the adjusted like-for-like total, and a ranking by adjusted total. The model does not invent a figure |
| Check | Agent | Code output plus the source quotes | A confirmation that original totals foot, that every plug cites the rule, and that alternatives are still outside the comparison; open clarifications are marked provisional |
| Produce output | Code | The checked comparison | A levelling sheet: original versus adjusted totals, plugs with reasons, open items, and a recommendation labelled as not an award |
| Display | Code | The levelling sheet | A side-by-side table the buyer can read, with the gap-fill rule printed on the sheet |

Gap-fill rule (visible, computed in code):

1. An included line uses the quoted amount.
2. If the quoted quantity is short of the scope quantity and a usable unit rate was quoted for that item, the shortfall is plugged at that same rate.
3. An excluded or silent line is plugged at the lowest included amount for that same item among the other quotes. If no other quote included it, the plug is the buyer allowance stored on the scope register.
4. Alternatives and provisional sums stay out of the adjusted total and are listed beside it.
5. The original quoted total is never overwritten. The adjusted total is a comparison figure, not a revised offer.

## Human sign-off points

The buyer (estimator or procurement lead) signs the levelling sheet before anyone is taken forward to award or negotiation. They see, on one page: each original total, each plug and its reason, each adjusted total, silences versus exclusions, and any provisional ranking. They may accept a plug, replace it with a written clarification, or refuse to rank a quote that still has an unpriced gap. Letting the package — the award itself — is a later human act. The sheet is an aid, not a contract.

## Synthetic demo

All names, quantities and prices are synthetic. Currency: EUR, excluding VAT. Package: metal-stud dry lining for a small commercial floor, scope quantity 1,200 m², plus mobilisation, fire stopping, specified testing, and scaffold.

Scope register:

```csv
item,description,qty,unit
PW-01,Metal stud dry lining,1200,m2
PW-02,Mobilisation and welfare share,1,ls
PW-03,Fire stopping at penetrations,1,ls
PW-04,Specified testing and certificates,1,ls
PW-05,Scaffold and access,1,ls
```

Buyer allowances (used only if no other quote included the item; not needed in this run):

```csv
item,allowance_eur
PW-03,9000.00
PW-04,2500.00
PW-05,4000.00
```

Quotes:

```csv
quoter,item,status,qty,rate,amount
NordFit,PW-01,included,1100,48.00,52800.00
NordFit,PW-02,included,1,4500.00,4500.00
NordFit,PW-03,excluded,,,0.00
NordFit,PW-04,silent,,,0.00
NordFit,PW-05,included,1,3200.00,3200.00
WallCraft,PW-01,included,1200,46.00,55200.00
WallCraft,PW-02,included,1,5000.00,5000.00
WallCraft,PW-03,included,1,8400.00,8400.00
WallCraft,PW-04,included,1,2100.00,2100.00
WallCraft,PW-05,excluded,,,0.00
PutzPartner,PW-01,included,1200,52.00,62400.00
PutzPartner,PW-02,included,1,4200.00,4200.00
PutzPartner,PW-03,included,1,7800.00,7800.00
PutzPartner,PW-04,included,1,2400.00,2400.00
PutzPartner,PW-05,included,1,3600.00,3600.00
```

Original quoted totals (sum of priced lines, checked in code): NordFit EUR 60,500.00; WallCraft EUR 70,700.00; PutzPartner EUR 80,400.00.

Exact output, computed on the box with the rule above (Python, decimal money to the cent):

```text
Levelling sheet — dry lining package (synthetic)
Gap-fill rule: shortfall at the quoter's own rate; excluded/silent at the lowest included amount from the other quotes; buyer allowance only if nobody included the item. Alternatives: none in this pack.

Quoter        Original    PW-01 plug   PW-03 plug   PW-04 plug   PW-05 plug   Adjusted
NordFit       60,500.00    4,800.00     7,800.00     2,100.00         0.00   75,200.00
WallCraft     70,700.00        0.00         0.00         0.00     3,200.00   73,900.00
PutzPartner   80,400.00        0.00         0.00         0.00         0.00   80,400.00

Plug reasons
- NordFit PW-01: quantity shortfall 100 m2 x quoted rate 48.00 = 4,800.00
- NordFit PW-03: excluded; lowest included = PutzPartner 7,800.00
- NordFit PW-04: silent; lowest included = WallCraft 2,100.00
- WallCraft PW-05: excluded; lowest included = NordFit 3,200.00

Ranking by adjusted total: 1 WallCraft 73,900.00; 2 NordFit 75,200.00; 3 PutzPartner 80,400.00
On the cover prices, NordFit is 10,200.00 below WallCraft. After levelling, WallCraft is 1,300.00 below NordFit.
Recommendation (not an award): take WallCraft forward, subject to a written confirmation of scaffold (excluded) and to the buyer's usual checks on programme, qualifications and capacity.
```

## What it does not do

It does not award a contract, issue a letter of intent, or rewrite the supplier's offer. It does not score MEAT quality criteria or apply unpublished award weights. It does not parse GAEB X83/X84 in this first sketch (that is a later loader, and schema element names were not extracted here). It does not price a gap by inventing a rate in the model. It does not compare quotes that are still missing a plug. It does not replace a quantity take-off; it uses the scope quantity the buyer has already adopted.

## Rough build size

M, about 8 days. The comparison engine and the synthetic fixture are small; the work is the gap-fill rule, the visible plugs, and a table a person can sign. A GAEB X83/X84 loader would move this to L and is not in the 8-day estimate.

Depends on: Platform (file ingest and audit of source files), Studio (the side-by-side table and the printed rule), Project Information Search (drawings and specification behind the scope register). Quantities and Cost Tracking can later supply the buyer allowance and the package budget. This sketch does not depend on Daily Site Reporting, Programme Review and Update, or Change and Claims Management.

## Open questions for the owner

1. Is the default plug "lowest included from the other quotes, else the buyer allowance" the rule you want in code, or should the first build always use the buyer allowance and only show the other quotes as a cross-check?
2. Should VAT, retention, a bond or an unconditional discount be folded into the adjusted total in version one, or stay as qualifications beside it?
3. Do you want a GAEB X84 import in the first build, or is a CSV/JSON pack enough to demo the rule?
4. Who is the named signer on the sheet — the estimator, the procurement lead, or both?
