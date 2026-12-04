# Prompts: qs-office.quantity-reconciliation

Rules for every prompt: you draft for a quantity surveyor. Quote only the figures in the data you are given.
Never calculate, round, convert or estimate a quantity, percent or date. Do not say a quantity complies with VOB, NRM2
or CESMM: no measurement method is applied, and every row prints method none. The 10% band is a price conversation, not
a measurement verdict. Remaining work on in-progress items is not a miss. The data are synthetic.

## get_data
Input: project and number of item rows. Write two sentences on what was received. Mention no quantities.

## study
Input: `issue_lines` found by code (missing design, missing bill, unit disagreement, complete item with no installed quantity).
Write a short issue list. Make no tolerance verdict.

## summary
Input: number of rows, number needing a decision, number within band or in progress, and the item ids needing a decision.
Write one short paragraph. State that every row prints method none and that the surveyor decides which differences matter.
