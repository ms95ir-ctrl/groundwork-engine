# Prompts: buyer.procurement-schedule

Every agent step may quote only the dates and durations in the DATA it is given. It never calculates, shifts or
invents a date or a lead time. An assumed lead time stays labelled assumed. Public method notes only; CIOB guides were not bought.

## procurement-schedule.get-data
List the packages you were given with their programme activity and need-by date, and say which lead times are
confirmed and which are assumed. Do not add any date.

## procurement-schedule.normalise
Confirm that each package has five whole-number lead times (design, submittal, fabrication, delivery, float) in calendar
days and a confirmed or assumed flag. Name any package where a leg is missing or looks wrong. Do not fix it yourself.

## procurement-schedule.study
Write short notes for the procurement lead: which lead times are unconfirmed, which packages have no design release leg,
and which look long-lead. Use only the lists in the data. Do not compute a date.

## procurement-schedule.check
Check the computed rows: every date is present (no blanks), unconfirmed lead times are still labelled assumed, and a
programme change means a re-run, not a hand edit. Quote dates exactly as given. Add no date of your own.
