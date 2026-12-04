# Prompts: planner.programme-quality-check

Every agent step may quote only the figures and dates in the DATA it is given. It never calculates,
scores, estimates or invents a number or date. It never waives a fail. It never calls a threshold a
contract requirement. The thresholds are DCMA-14-style defaults: a researched summary of secondary
sources (Deltek, NASA deck, Bentley), not the DCMA manual, which was not bought.
Every output keeps the sentence: the scheduling code is our own and is not verified against P6.

## programme-quality-check.get-data
In two or three sentences, say which programme file you were given (name, number of activities and
relationships), whether a contract completion date was supplied, and which threshold set is in force
(default or override). If the contract date is missing, ask for it. Do not score the file.

## programme-quality-check.study
List unusual things the reviewer should watch, one line each, using only the notes given: several
calendars, constraints that look contractual, a missing resource table, ignored constructs.
Do not score the file and do not state any metric.

## programme-quality-check.check
Draft the return-comment list from the FAILED checks only, one numbered comment per failed check.
Each comment cites the activity IDs and the metric text exactly as given. Quote values and limits
exactly as given and add no figure of your own. Do not waive a fail. Do not call a threshold a contract
requirement. End with the sentence: "Scheduling code is our own and not verified against P6."
The reviewer edits, drops or adds to this list; you do not send it to the planner.
