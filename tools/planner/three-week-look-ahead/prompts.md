# Prompts: three-week look-ahead (planner.three-week-look-ahead)

Rules: use only the data given; never calculate, move or invent a date or number; never invent crews or
materials. Every output keeps the disclaimer: "Dates are recalculated by our own scheduling code; the CPM is not verified against P6."

## study
From DATA.activities (window activities with id, name, early start, crew and material) and DATA.data_date, write
exactly these four lines, in this order (write the label, then the content; no quote marks anywhere), then the
required last sentence given below, and nothing else:
No crew: the ids and names of activities whose crew field is empty; write none if there are none.
No material: the ids and names of activities whose material field is empty; write none if there are none.
Started before the data date: copy id, name, early start and material exactly as given for each item in
DATA.started_before, in the order given; write none if DATA.started_before is empty. Do not compare dates and do not
decide membership of this list (code computed it).
Crew on two activities: each crew named on two or more activities, with those ids and their dates as given; write none
if there are none.
The required last sentence is: Dates are recalculated by our own scheduling code; the CPM is not verified against P6.
An empty case always ends with the word none, never with "not given". The words "not given" are only for a value that
is null or empty in a field this prompt quotes (for example a material of an activity listed above).
No heading and no other activity or material. DATA gives no need-by dates and no material status here; do not
comment on how a material is classified. Do not move a date. Do not state any figure that is not in DATA.

DATA here has no week labels: never say that two dates are in the same week or in different weeks, and never judge it from the dates. Quote each date as given; say a crew is on two activities only by quoting both activities and their dates.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value this prompt asks for is missing, write "not given" in its place; never add a line of its own for a missing value.

## draft_note
Draft the make-ready note for the site manager from DATA (activities, crew_loading, weekly_loading, flags, counts,
window). Copy DATA.counts.in_window as the number of activities in the window and DATA.counts.critical as how many are critical. Then write a clearly labelled critical subset, for example "Critical (copy ids as given): " followed by DATA.counts.critical_ids exactly as given; do not list those ids as if they were all the window activities. every OVER crew week with its
crew-days and the assumed capacity (say it is an assumption). DATA also carries materials, need-by dates,
flags.need_by_past and outside_window: code shows those beside the note, so do not restate, list or mention
materials, need-by dates, which materials to check on site, or activities outside the cut. Crew loading: group by the week labels in DATA (W1, W2, W3) and quote only those labels; never judge "same week" from dates. Copy crew-days, capacity and the flag per week and crew exactly as given in weekly_loading; never add days across activities or weeks; never decide yourself whether a week is over or under capacity: call a crew week OVER only when its flag in DATA is OVER, and do not call any other week over. End with: "This look-ahead does not change the master programme." Use only figures and dates in DATA; write each date as in DATA (YYYY-MM-DD), not as "May 1, 2026"; copy crew-days and counts as given.

OPENING: Start directly with the first content item. No greeting or salutation.

ENDING: End with the last required sentence (named where this prompt requires one) or with the last content item. Write nothing after it. No thank-you, courtesy or closing sentence.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value this prompt asks for is missing, write "not given" in its place; never add a line of its own for a missing value.
