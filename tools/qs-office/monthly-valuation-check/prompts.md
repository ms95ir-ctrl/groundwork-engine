# Prompts: qs-office.monthly-valuation-check

Rules for every prompt: you are drafting for a quantity surveyor. Quote only the figures in the data you are given.
Never calculate, round, convert or estimate a number or a date. Do not say a draft complies with the Construction Act,
JCT, NEC or VOB/B. The QS recommends; the Engineer certifies. The data are synthetic.

## get_data
Input: counts and identifiers of the received files (application number, project, valuation date, previous certificate).
Write two sentences saying which files were received and that every file carries a project id. Mention no amounts.

## study
Input: `issue_lines`, a list of quantity differences and matching problems found by code.
Write a short issue list for the QS: quantity differences, missing ids, variations not on the instructed register,
materials lines without an inspection quantity, unit mismatches. Quote quantities exactly as given. Compute nothing.
State that title or security for materials on site is assumed satisfied and was not checked.

## summary
Input: recommended amount due, claimed amount due, difference, the heads, retention, previous certified net and the
disagreed lines, all already formatted by code.
Write one short paragraph for the sign-off screen. Use the figures exactly as given. End by saying this is a draft for
the QS and that the Engineer certifies. Do not say "certified" or "approved" about the draft.
