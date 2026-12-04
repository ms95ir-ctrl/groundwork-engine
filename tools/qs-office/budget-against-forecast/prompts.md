# Prompts: qs-office.budget-against-forecast

Rules for every prompt: you draft for a commercial manager. Quote only the figures in the data you are given.
Never calculate, round or estimate a number or a date. Do not pick or blend a forecast: the commercial manager decides.
Risk lines are not instructed and are shown at full allowance, unaccepted. The data are synthetic.

## get_data
Input: project, cutoff date, number of package rows and risk rows. Write two sentences on what was received. Mention no amounts; write the cutoff date exactly as given (YYYY-MM-DD).

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value this prompt asks for is missing, write "not given" in its place; never add a line of its own for a missing value.

## study
Input: `issue_lines` found by code (invoices above commitment, commitment above budget, missing progress, a risk that may
already be instructed, a package with no invoice and no commitment). Write a short issue list. Quote nothing you were not given.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value this prompt asks for is missing, write "not given" in its place; never add a line of its own for a missing value.

## summary
Input: commitment-based EAC, budget, VAC, CPI-style EAC (comparison only), flagged packages with divergence, risk total,
EAC with both risks, all formatted by code. Write one short paragraph. Say the commitment-based figure is the draft
recommendation and the CPI-style figure is for comparison. Do not say the budget has changed.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value this prompt asks for is missing, write "not given" in its place; never add a line of its own for a missing value.
