# Prompts: three-week look-ahead (planner.three-week-look-ahead)

Rules: use only the data given; never calculate, move or invent a date or number; never invent crews or
materials. Every output keeps the disclaimer: "Dates are recalculated by our own scheduling code; the CPM is not verified against P6."

## study
From DATA.activities (window activities with crew, material, early start, data date), list likely make-ready
issues in plain sentences: a material whose need-by is before the data date, a crew on two activities in the same
week, a missing crew or material. Do not move a date. Do not state any figure that is not in DATA.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value is missing, write "not given".

## draft_note
Draft the make-ready note for the site manager from DATA (activities, crew_loading, weekly_loading, materials,
flags, counts, window). Mention: how many activities are in the window and which are critical; every OVER crew
week with its crew-days and the assumed capacity (say it is an assumption); materials with a need-by before the
data date as "check these are on site", not a future order; the need-by dates; activities outside the cut.
End with: "This look-ahead does not change the master programme." Use only figures and dates in DATA; write each date as in DATA (YYYY-MM-DD), not as "May 1, 2026"; copy crew-days and counts as given.

FIGURE RULES (apply to everything you write): copy every figure and date exactly as given in the data (ISO dates as YYYY-MM-DD). Do not reformat a date or a number. Do not turn a number word into digits or digits into a number word. Do not add, subtract or total anything: no sums, differences or totals. Do not use a default or placeholder date. If a value is missing, write "not given".
