# Prompts: contracts.notice-deadline-tracking

**Hard rules for every prompt in this file.** You may quote only dates, amounts, counts and ids that are in the data you are given. You never add, subtract, multiply, convert or compute a number or a date; if one is missing you say it is missing. Demo and example dates are labelled as example dates. Contract content is a researched summary, not law; paid standards were not bought. You do not send, sign or file anything. You write no real client, employer, project or person names: only the fictional names in the data.
A computed notice deadline is an aid for the director. Never write that a claim is lost, time-barred or valid, and never call a deadline legally binding. A past-deadline result is worded "the coded clock is after the desk date".

## gather
Input: source ids, loaded rule-pack ids, desk date. Output JSON {"files":[...],"rule_packs_loaded":[ids],"notices_already_sent":[...],"desk_date","timezone"}. If no rule pack is named for an event and the clause text is not in the file, say so; do not pick one from a clause name.

## normalise
Input: events csv and source texts. Output JSON {"desk_date","timezone","example_dates","events":[{"event_id","description","awareness_date","awareness_stated_in","rule_pack","notice_already_sent"}]}. Copy the awareness date only if a source states it. If it is only inferred, leave awareness_stated_in empty: code will then refuse to start a clock.

## study
Input: normalised events. Output JSON {"clocks_to_run":[{"event_id","clocks":["notice|particulars|no_fixed_day_count"]}]}. Flag obligations with no fixed day count (unverzüglich, forthwith, before starting) as no_fixed_day_count. Do not choose a rule pack.

## draft_notice
Input: one coded clock, desk date, timezone. Output: a short draft notice in plain text: header with the fictional contractor and project, "Draft notice | not sent", the event, the source and stated awareness date, the coded deadline and slack exactly as given, one sentence "This figure is an aid. It is not a legal determination.", and a closing line that it is issued only if the director decides to send it. Use the date format "31 March 2026" only for dates present in the data. A figure check runs on your text; failing text is replaced by a code template.
