# The three demo projects: sizing (R1 result, draft for the owner, 5 Dec 2026)

All names are invented. Figures come from `SOURCES.md` (sourced, derived, or a marked assumption). Prices are net of VAT. Data date for all three: **30 Nov 2026**.

## As built by code (6 Dec 2026)

The figures below come from `facts.yaml` (computed by `projects/_build/`) and replace the sizing estimates further down where they differ.

| Project | Activities | Contract sum | Start | Planned completion | Forecast completion | Maturity |
|---|---|---|---|---|---|---|
| Nordtor Stormwater Upgrade | 40 | EUR 7.49 m | 2026-03-02 | 2027-06-14 | 2027-07-16 | Construction 65 % |
| Lindenhof Office Building | 38 | EUR 28.08 m | 2025-09-01 | 2027-07-30 | 2027-08-17 | Fit-out 75 % |
| Mainfeld Data Centre FRA-M1 | 38 | EUR 107.44 m | 2026-04-01 | 2028-03-21 | 2028-04-19 | Shell and core 21 % |

## 1. Infrastructure: Nordtor Stormwater Upgrade (fictional town of Eschenau, Hesse)

| | |
|---|---|
| Scope | closed reinforced-concrete retention tank of 4,800 m³; 1,100 m of DN 600 and 650 m of DN 1000 storm sewer, open cut; flow-control chamber; outfall headwall |
| Contract | VOB/B unit-price contract, municipal water utility as client |
| Cost | tank 4,800 m³ × 950 = 4.56 m; sewer 1,100 m × 1,050 + 650 m × 1,450 = 2.10 m; chambers and outfall 0.45 m; site overheads 0.70 m → **about EUR 7.8 m** (derived) |
| Time | Mar 2026 – May 2027, 15 months (assumption) |
| Maturity | **Construction · 55 %** |
| Story in the data | the tank excavation hit groundwater and ran late; a change for extra dewatering; a notice of hindrance that may be late; the sewer crew is ahead |

The facts file Grok started (`evals/northgate/project/facts.yaml`) is UK-styled. It is reused for structure only; names, contract and rates are rebuilt in the German setting.

## 2. Superstructure: Lindenhof Office Building (fictional, Leipzig)

| | |
|---|---|
| Scope | 6 storeys plus basement, about 12,000 m² BGF, reinforced-concrete frame, unitised facade, medium standard |
| Contract | VOB/B, general contractor, developer as client |
| Cost | 12,000 m² × 2,700 EUR/m² gross = 32.4 m gross → **about EUR 27.2 m net** (KG 300+400; the 2,700 is an assumption until checked against BKI) |
| Time | Sep 2025 – Jul 2027, 22 months (assumption) |
| Maturity | **Fit-out · 62 %** |
| Story in the data | the facade supplier is late; the building-services quantities differ from the design; a disputed variation for client-changed floor layouts; the minutes show actions slipping |

## 3. High-tech: Mainfeld Data Centre FRA-M1 (fictional, Frankfurt region)

| | |
|---|---|
| Scope | 10 MW IT load, air-cooled, one building, Tier III design intent |
| Contract | VOB/B construction contract plus client-supplied long-lead equipment |
| Cost | 10 MW × 11.6 m USD × 0.92 = **about EUR 106.7 m** (derived). Electrical 45 %, mechanical 20 %, shell and core 18 %, rest 17 %. |
| Time | Apr 2026 – Mar 2028, 24 months (within the sourced 18–30 month range) |
| Maturity | **Shell and core · 28 %** |
| Story in the data | the transformer and switchgear lead times threaten energisation; quote levelling for the generator package; procurement dates are already too late for some items |

## What each project contains (so all 18 tools have sensible input)

One shared facts file per project (parties, people, contract, activities with quantities and rates, dates). Every other file is generated from it by a script, so the files agree with each other. The planted problems are listed in advance.

| Department | Tool | Data the project provides |
|---|---|---|
| Planner | programme quality check | submitted programme of 35–45 activities, with logic and constraints |
| Planner | monthly update review | two progress cuts, one month apart |
| Planner | three-week look-ahead | programme at the data date, crews, capacities |
| QS office | monthly valuation check | interim application: works, variations, materials on site |
| QS office | quantity reconciliation | design, bill and installed quantities |
| QS office | budget against forecast | packages with budget, committed, invoiced; risk allowances |
| Site gate | daily site report | 20 working days of site notes and headcount sheets |
| Site gate | labour and plant records | weekly labour and plant rows |
| Site gate | weekly progress report | signed dailies and photo references |
| Buyer | procurement schedule | packages with need dates and lead times |
| Buyer | quote levelling | 3 quotes for one package |
| Buyer | PO / invoice matching | order, delivery notes, invoices |
| Contracts | change register | instructions, minutes and letters with change candidates, rates |
| Contracts | notice deadline tracking | events with awareness dates; VOB/B rule pack |
| Contracts | delay claim build-up | delay event, affected programme, cost rates |
| Meeting room | minutes action tracker | progress minutes with 8–12 actions, later replies |
| Meeting room | decision trail | the documents behind one design decision |
| Meeting room | handover pack | registers and documents for one package handover |

Size limits per project: 35–45 activities, 20 diary days, 15–25 valuation lines, 8–12 actions, 3 quotes, 5–8 changes, 3–5 notices.

## Checks before R2 starts

- The owner agrees the three projects (names, size, stories).
- The BKI office value is checked. If it differs a lot from 2,700 EUR/m², the office cost changes.
