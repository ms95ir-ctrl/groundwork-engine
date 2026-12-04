# Findings coverage

> GENERATED FILE. Do not edit by hand. Regenerate with: `.venv/bin/python scripts/findings_coverage.py`

Specs found: 18 (expected 18). Tools with code: 18.

Heuristic (details in the script docstring): required items = the clauses of each spec's `Check` step output (plus the 'flag' clauses of `Calculate in code`), minus meta clauses about what the agent/model may not do. An item counts as implemented when >= 60% of its keyword stems appear in the strings of the tool's `Finding(...)` calls or catalog `findings:` rules, or >= 75% in identifiers/strings of `calc.py`. A tool without code counts 0. Keyword matching can give false hits and misses; use it as a review aid.

| Dept | Tool | Required | Implemented | Missing items |
|---|---|---:|---:|---|
| buyer | po-invoice-matching | 3 | 3 | none |
| buyer | procurement-schedule | 3 | 3 | none |
| buyer | quote-levelling | 4 | 4 | none |
| contracts | change-register | 1 | 1 | none |
| contracts | delay-claim-build-up | 4 | 4 | none |
| contracts | notice-deadline-tracking | 1 | 1 | none |
| meeting-room | decision-trail | 4 | 4 | none |
| meeting-room | handover-pack | 2 | 2 | none |
| meeting-room | minutes-action-tracker | 4 | 4 | none |
| planner | monthly-update-review | 4 | 4 | none |
| planner | programme-quality-check | 2 | 2 | none |
| planner | three-week-look-ahead | 4 | 4 | none |
| qs-office | budget-against-forecast | 2 | 2 | none |
| qs-office | monthly-valuation-check | 1 | 1 | none |
| qs-office | quantity-reconciliation | 3 | 3 | none |
| site-gate | daily-site-report | 3 | 3 | none |
| site-gate | labour-and-plant-records | 3 | 3 | none |
| site-gate | weekly-progress-report | 5 | 5 | none |

Total required 53, implemented 53.
