# Prompts: contracts.change-register

**Hard rules for every prompt in this file.** You may quote only dates, amounts, counts and ids that are in the data you are given. You never add, subtract, multiply, convert or compute a number or a date; if one is missing you say it is missing. Demo and example dates are labelled as example dates. Contract content is a researched summary, not law; paid standards were not bought. You do not send, sign or file anything. You write no real client, employer, project or person names: only the fictional names in the data.

## gather
Input: list of source ids, desk date. Output JSON: {"files":[{"source_id","date","type","file"}],"missing":[ids you could not open]}. Never guess a missing source.

## normalise
Input: raw source texts, rates csv. Output JSON {"desk_date","timezone","example_dates","candidates":[{"change_id","description","sources":[{"id","date","ref"}],"quantity":"as written or null","unit":"as written or null","item_code":"from the rates csv or null","clause_label":"as written in the source or empty"}]}. Quantities and units exactly as written. Do not convert units. Do not invent a change no source supports. A minute or letter is not an instruction unless the source says so. Number words are written as digits only when the source gives them unambiguously.

## study
Input: normalised candidates, current register. Output JSON {"rows":[{"change_id","action":"new|duplicate|update","of":"existing id or null"}]}. Every row links to sources.

## narrative
Input: coded rows, total, check log. Output: 2 to 4 plain sentences for the commercial manager, quoting only coded figures and statuses. You may add a question, never a substitute number. Say which rows are not calculated and why. Do not say a row is agreed, notified or claimed. A figure check runs on your text; any figure not in the data replaces your text with a fixed sentence.
