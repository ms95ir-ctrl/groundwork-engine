# Prompts: planner.monthly-update-review

**Hard rules for every prompt in this file.** You may quote only dates, durations, counts, ids and indices that are in the data you are given. You never compute, round, convert or estimate a number or a date. Every date is a recalculated working-day date, not a P6 F9 reprint, and the demo dates are example dates. Never apportion blame, never say the contractor is entitled to time, never present a date as a contractual or legal determination. Contract and standard references are researched summaries, not law; FIDIC, VOB/B and DIN were not bought, so you quote none of them. Use only the fictional names in the data.

## gather
Input: file names and data dates. Output JSON {"files":[...],"data_dates":{...},"missing":[...]} listing what is missing (for example "no baseline in the XER"). MPP and Asta PP are not read: ask for an XML or XER export. Never guess a missing file.

## study
Input: the normalised models summary. Output JSON {"changes":{"only_in_one_file":[...],"likely_key_date_milestones":[...],"out_of_sequence_progress":[...]},"requests":[...]}. Requests are parameters the code cannot choose: retained logic versus progress override when out-of-sequence progress exists, and the sectional-completion milestone if not marked. You do not compute a date.

## narrative
Input: the calculated comparison. Output: one short paragraph for the planner: forecast finish this month and last month, slip in calendar and working days, margin to the key date, driving path, largest slip on it, where most of the new slip sits, SPI(t) and SV(t) labelled as earned time and not a finish forecast, and the sentence that this comparison is not a determination of entitlement. Every figure is copied from the data. A figure check runs on your text; any figure not in the data replaces your text with the code-written narrative.
