<!-- Source: earlier sketch #71 (private archive, 11 Nov 2026 spec). Name-scanned 3 Dec 2026 by consultant seat; all names fictional. -->
> Source: PR #71. Name-scanned: yes (consultant seat, 2026-12-03).

# Budget against forecast

Seat: quantities-cost. Intended path on the repo: `workflows/quantities-cost/02-budget-against-forecast.md`. This is a sketch only; nothing here is built. Legal, fee and standards content is a researched summary with sources, not law. AACE Recommended Practice 80R-13 was not bought.

## Name

Budget against forecast

Agents combine commitments, invoices and progress into a cost-to-complete forecast. The commercial manager reviews the risks and decides which forecast and which risk lines to accept.

## Who runs it and when

A commercial manager (or cost engineer) runs this at a regular cost-report date, typically monthly and aligned with a valuation date. Agents gather the budget, the commitment register, invoices or certified amounts, and progress. Code computes earned value, open commitments, a commitment-based forecast, and a separate CPI-style forecast, each with its formula. The commercial manager reviews packages where the two forecasts diverge, and accepts, amends or rejects risk allowances. The output is a draft cost report, not a budget change.

## Why people ask for it

A budget on its own does not say what the job will cost. People ask for a forecast that uses what has already been committed and invoiced, and how far the work has got, so they can see an overrun or an underrun while there is still time to act. They also want risk items kept visible, rather than folded silently into the forecast.

This paragraph is a researched summary of public sources, not a recommended practice and not a forecast method prescribed by AACE.

- AACE International Recommended Practice 10S-90, *Cost Engineering Terminology* (public library, revision dated 18 February 2026), was read at [library.aacei.org/terminology](https://library.aacei.org/terminology/welcome.shtml) on 11 November 2026, Europe/Berlin. Definitions used below are from that page. **Budget at completion (BAC)** is the summation of time-phased costs at a work-breakdown level. **Earned value (EV)** (also BCWP) is the budgeted value of work performed to the data date, not the actual cost of that work. **Actual cost (AC)** is synonymous with ACWP. **Commitments** are the sum of financial obligations made, including costs already incurred and obligations that will be performed later; **committed cost** is a cost not yet paid where an agreement such as a purchase order or contract means the cost will be incurred. **Estimate at completion (EAC)** is an estimate of the total cost an activity or group of activities will accumulate upon final completion. **Estimate to complete (ETC)**, in earned value management, is an estimate of the remaining costs; the page gives the relation ETC = EAC − AC. **Cost to complete** is the amount an in-progress activity or group will cost to complete. **Cost performance index (CPI)** is EV / AC (BCWP / ACWP): greater than 1 means under budget, less than 1 means over budget; the same entry notes that dividing the original cost estimate by CPI is often used to project cost at completion. **Independent estimate at completion (IEAC)** is a calculation of the final estimated cost, usually through EVM efficiency rates such as CPI, and is typically a range of such equations rather than a single figure. **Variance at completion (VAC)** is the budget at completion less the estimate at completion; a negative result indicates that the project exceeds the budget.
- AACE Recommended Practice 80R-13, *Estimate at Completion (EAC)*, exists and treats EAC methods in more depth. Only the public table-of-contents file at [web.aacei.org … toc_80r-13.pdf](https://web.aacei.org/docs/default-source/toc/toc_80r-13.pdf) was confirmed reachable (HTTP 200) on 11 November 2026. The full recommended practice was not bought and is not a source of the formulas in this sketch.
- The demo therefore publishes its own two methods as **project rules**, and names the AACE terms they correspond to. It does not claim to implement 80R-13.

**Project rules used in the demo (assumptions):**

1. Progress on measured packages is `qty_installed / qty_budget`. Preliminaries use a stated time-related percent (here 4 of 8 planned months = 0.50), which is an assumption, not a measured quantity.
2. `EV = budget × progress`. Money is rounded half-up to two decimal places after this product.
3. `CPI = EV / invoiced`, using that rounded EV, when invoiced is not zero. If invoiced is zero, CPI and the CPI forecast are refused, not invented.
4. **Commitment-based forecast (the draft recommendation):** `open_commitment = max(committed − invoiced, 0)`; `uncommitted_budget = max(budget − committed, 0)`; `ETC_commit = open_commitment + uncommitted_budget`; `EAC_commit = invoiced + ETC_commit`. This spends remaining commitments and any budget not yet committed. It does not assume that an under-running CPI will reduce a signed subcontract.
5. **CPI-style forecast (shown for comparison, an IEAC-style figure, not the recommendation):** where progress comes from quantities, `EAC_cpi = invoiced × qty_budget / qty_installed`; otherwise `EAC_cpi = invoiced / progress`. `ETC_cpi = EAC_cpi − invoiced`. This is the “original estimate / CPI” projection named in the 10S-90 CPI entry, computed from quantities rather than from a rounded CPI so the cents stay exact.
6. `VAC = budget − EAC` for each method. Negative is an overrun.
7. A package is flagged for review when `|EAC_commit − EAC_cpi| / budget ≥ 10%`. The 10% threshold is a project rule, not an AACE variance threshold.
8. Risk lines are shown at their full allowance, not probability-weighted, and are outside `EAC_commit` until the commercial manager accepts them.

## Steps

| Step | Done by (agent, code or human) | Input | Output |
|---|---|---|---|
| Get data | Agent | Current budget by package; commitment register (from Procurement and Quote Comparison: purchase orders and subcontracts, including approved variations already in the commitment); invoices or certified amounts to date; installed quantities or progress (from Daily Site Reporting and Programme Review and Update); risk or pending-change list (from Change and Claims Management, clearly marked not instructed) | A dated bundle with a project id and a cutoff date |
| Normalise | Agent, with code for identifiers and currency | The bundle | One row per package: budget, committed, invoiced, quantity budget and installed (or a stated percent), unit. Risk lines kept in a separate list. Packages that do not match are listed, not silently merged |
| Study | Agent | The normalised rows | A short issue list: invoices above commitment, commitment above budget, missing progress, a risk that is already instructed and should have moved into the commitment, a package with no invoice and no commitment. No forecast is invented here |
| Calculate in code | Code | The normalised rows and the published project rules | For each package: progress, EV, CPI, open commitment, uncommitted budget, ETC and EAC under both methods, VAC under both methods, and the divergence flag. Portfolio totals are sums of the line figures, not a second method |
| Check | Code, then agent | The code result | Identities that must hold (`EAC = invoiced + ETC`, `VAC = budget − EAC`, the package totals add). Refusal where a divisor is zero. Code does not pick the forecast the manager should believe |
| Produce output | Code | The checked result | A draft cost report: package table, both forecasts, flags, risk lines at full allowance, and a total with and without accepted risks. Still a draft |
| Display | Studio, on Platform's artifact | The draft report | A screen the commercial manager can read: portfolio EAC, variance to budget, flagged packages, and the risk list to accept or reject |

## Human sign-off points

The commercial manager is the sign-off. They see, for the portfolio and for each package: budget, committed, invoiced, progress, EV, the commitment-based EAC (the draft recommendation), the CPI-style EAC (comparison only), VAC, and any divergence flag. They also see each risk line at its full allowance, marked unaccepted. They can accept the commitment-based forecast, substitute or blend another figure, accept or drop risk lines, or send the draft back. Until they approve, the report is not a revised budget and not an instruction.

## Synthetic demo

Fictional project only. All names and figures below are made up. Same project as sketch 01: **SYN-Willow Reach Outfall**, cutoff 31 October 2026, euro, exclusive of VAT/USt. Installed quantities for the measured packages match the measured quantities in the valuation demo. Preliminaries progress is a stated 0.50, not a quantity.

Figures were computed by `/workspace/qc-workflows/_demo/compute.py` with Python `Decimal`, rounded half-up to two decimal places. Nothing was typed by hand.

### Input

**Packages (CSV)**

```csv
package,description,budget_eur,committed_eur,invoiced_eur,qty_budget,qty_installed,unit,progress_basis
P-EXC,Earthworks,85000.00,82000.00,51000.00,1200,980,m3,quantity
P-CON,Concrete,210000.00,225000.00,126000.00,320,280,m3,quantity
P-RFT,Reinforcement,78000.00,78000.00,58500.00,42.000,38.400,t,quantity
P-PRE,Precast culvert units,50400.00,50400.00,33600.00,12,8,nr,quantity
P-PRM,Preliminaries,42000.00,42000.00,28000.00,,, ,stated_0.50
```

**Risk allowances, not yet accepted (CSV)**

```csv
risk_id,description,allowance_eur,status
R-VO07,Pending variation VO-07 outlet apron (not instructed),12500.00,unaccepted
R-WX,Winter working allowance (uninstructed),6000.00,unaccepted
```

### Output (computed)

**Package forecasts**

| Package | Progress and EV | CPI | ETC_commit | EAC_commit | EAC_cpi | VAC_commit | Flag |
|---|---|---|---|---|---|---|---|
| P-EXC | 980 / 1,200; EV = 85,000.00 × 980 / 1,200 = 69,416.67 | 69,416.67 / 51,000.00 = 1.3611 | 31,000.00 + 3,000.00 = 34,000.00 | 51,000.00 + 34,000.00 = 85,000.00 | 51,000.00 × 1,200 / 980 = 62,448.98 | 0.00 | yes, 26.53% |
| P-CON | 280 / 320 = 0.875; EV = 210,000.00 × 0.875 = 183,750.00 | 183,750.00 / 126,000.00 = 1.4583 | 99,000.00 + 0.00 = 99,000.00 | 126,000.00 + 99,000.00 = 225,000.00 | 126,000.00 × 320 / 280 = 144,000.00 | −15,000.00 | yes, 38.57% |
| P-RFT | 38.400 / 42.000; EV = 78,000.00 × 38.400 / 42.000 = 71,314.29 | 71,314.29 / 58,500.00 = 1.2190 | 19,500.00 + 0.00 = 19,500.00 | 58,500.00 + 19,500.00 = 78,000.00 | 58,500.00 × 42.000 / 38.400 = 63,984.38 | 0.00 | yes, 17.97% |
| P-PRE | 8 / 12; EV = 50,400.00 × 8 / 12 = 33,600.00 | 33,600.00 / 33,600.00 = 1.0000 | 16,800.00 + 0.00 = 16,800.00 | 33,600.00 + 16,800.00 = 50,400.00 | 33,600.00 × 12 / 8 = 50,400.00 | 0.00 | no |
| P-PRM | stated 0.50; EV = 42,000.00 × 0.50 = 21,000.00 | 21,000.00 / 28,000.00 = 0.7500 | 14,000.00 + 0.00 = 14,000.00 | 28,000.00 + 14,000.00 = 42,000.00 | 28,000.00 / 0.50 = 56,000.00 | 0.00 | yes, 33.33% |
| **Packages** | EV sum **379,080.96** | — | **183,300.00** | **480,400.00** | **376,833.36** | **−15,000.00** | — |

Formulas used in the totals: `ETC_commit = open_commitment + uncommitted_budget`; `EAC_commit = invoiced + ETC_commit`; `VAC_commit = budget − EAC_commit`. Portfolio figures are the sums of the lines. A single portfolio `invoiced × budget / EV` would be 297,100.00 × 465,400.00 / 379,080.96 = 364,751.48, which is a different method; it is not used in the table.

Open commitments: Earthworks max(82,000 − 51,000, 0) = 31,000; Concrete 99,000; Reinforcement 19,500; Precast 16,800; Preliminaries 14,000; sum 180,300. Uncommitted budget is only Earthworks max(85,000 − 82,000, 0) = 3,000. So ETC_commit = 180,300 + 3,000 = 183,300, and EAC_commit = 297,100 + 183,300 = 480,400. Budget sum is 465,400. The only commitment-based overrun in the packages is Concrete, 15,000, which is why VAC_commit totals −15,000.

**Risks and totals the commercial manager sees**

| Head | Formula | Amount € |
|---|---|---|
| Budget (BAC) | sum of package budgets | 465,400.00 |
| Committed | sum of package commitments | 477,400.00 |
| Invoiced (AC) | sum of package invoices | 297,100.00 |
| EAC_commit (recommended draft, risks excluded) | sum of package EAC_commit | 480,400.00 |
| VAC_commit, risks excluded | 465,400.00 − 480,400.00 | −15,000.00 |
| Risk R-VO07, unaccepted | full allowance | 12,500.00 |
| Risk R-WX, unaccepted | full allowance | 6,000.00 |
| Risks, if both accepted | 12,500.00 + 6,000.00 | 18,500.00 |
| EAC_commit with both risks | 480,400.00 + 18,500.00 | 498,900.00 |
| ETC_commit with both risks | 183,300.00 + 18,500.00 | 201,800.00 |
| VAC_commit with both risks | 465,400.00 − 498,900.00 | −33,500.00 |

What the flags are for: Concrete is committed 15,000 above budget, but the CPI-style forecast (144,000) is well under budget — the draft still recommends 225,000 because a subcontract is in place. Earthworks, reinforcement and preliminaries also diverge by more than 10% of budget: the first two look cheaper than the commitment; preliminaries look more expensive than the commitment (CPI 0.75). The commercial manager decides; code does not average the two forecasts.

## What it does not do

- It does not change the approved budget, issue a variation, or instruct work.
- It does not give legal advice, and it does not claim to implement AACE RP 80R-13 or an ANSI/EIA-748 earned-value system.
- It does not probability-weight risks, run a Monte Carlo, or produce a range other than the two deterministic forecasts plus the unaccepted risk list.
- It does not read invoices, purchase orders or programmes from PDF. Those arrive as structured files from Procurement, Daily Site Reporting, Programme Review and Update, and Change and Claims Management, or as a demo CSV.
- It does not forecast cash flow or a completion date (no earned-schedule EAC(t) is computed).
- It does not treat invoices as proof of progress, or progress as proof of payment. The two are separate inputs.
- It does not apply VAT/USt, foreign-exchange, or escalation, unless later added as published project rules.

## Rough build size

**M, 10–14 days.** Two published formulas and a risk list are enough for a demo. The work is in joining commitments, invoices and progress from other seats, keeping risk lines separate, and showing a divergence without burying it in a single number.

Depends on: **Platform** (artifact, project rules as data, a Proposal for the approved report); **Studio** (the cost-report display, flags and the accept/reject risk list); **Procurement and Quote Comparison** (commitments); **Daily Site Reporting** and **Programme Review and Update** (installed quantities and, for time-related packages, a stated progress); **Change and Claims Management** (pending variations and other risk items, labelled instructed or not).

## Open questions for the owner

1. Is the commitment-based figure the right default recommendation, with CPI only as a comparison, or should the first build present both and leave the choice blank until the commercial manager fills it in?
2. Should risk lines stay at full allowance, as here, or be held as a weighted expected value? The second needs a probability the code should not invent.
3. Is a 10% divergence flag, measured against the package budget, the threshold you want, or should it be an absolute amount, or owner-set per project (the same kind of choice as tolerance bands in sketch 03)?
4. For preliminaries and other time-related packages, is a stated percent acceptable, or must progress come from the programme seat only?
