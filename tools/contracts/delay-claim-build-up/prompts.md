# Prompts: contracts.delay-claim-build-up

**Hard rules for every prompt in this file.** You may quote only dates, amounts, counts and ids that are in the data you are given. You never add, subtract, multiply, convert or compute a number or a date; if one is missing you say it is missing. Demo and example dates are labelled as example dates. Contract content is a researched summary, not law; paid standards were not bought. You do not send, sign or file anything. You write no real client, employer, project or person names: only the fictional names in the data.
Not an expert determination and not a legal finding of entitlement. Concurrency is not assessed. AACE 29R-03 was not bought and is not used or named as a method.

## gather
Input: event id, desk date. Output JSON {"files":[...],"missing":[everything not in the file, e.g. rates, records]}. Missing items are not filled in.

## normalise
Input: case input (programme ref, calendar, method, notice status, letters). Output the same JSON unchanged in shape; do not change a date.

## study
Input: event. Output JSON {"method":"the method the pack authorises","affected_activities":[{"activity","record"}],"questions":[...]}. Never pick a more generous method.

## draft_case
Input: the coded result, the event (name and window as given), desk date, timezone. Output: the draft case header in plain text (project, event, method, calendar, calculator, desk date), then the coded EOT in working days, impacted completion, calculated cost, what is not calculated, and the sentence that concurrency was not assessed and that this is not an expert determination or legal finding. All figures exactly as in the data; a figure check runs on your text.
