Section F rule fixtures for monthly-update-review. Fictional workshop programme (Cedar Plot). Each folder has activities.csv, rev03.csv, rev04.csv, dates.json and a one-line NOTE.txt.

- `finish-movement-fire`: monthly.finish_movement FIRE: A002 started late; forecast finish moves 5 working days (default thr_finish_move_wd 5). Duration is unchanged. Boundary: fails at 5, passes at 6.
- `finish-movement-pass`: monthly.finish_movement PASS: A002 started late; forecast finish moves 4 working days, just under the default 5. Duration is unchanged.
- `duration-grew-fire`: monthly.duration_grew FIRE: A002 grows 8 to 10 working days (+2), more than default thr_dur_growth_wd 1. Boundary: fails when the limit is 1, passes when the limit is 2.
- `duration-grew-pass`: monthly.duration_grew PASS: A002 grows 8 to 9 working days (+1), which is not more than the default 1.
- `not-started-late-fire`: monthly.not_started_late FIRE: A002 baseline start 2026-03-09 is before the data date 2026-03-10 and has no actual start (default thr_late_start_wd 0).
- `not-started-late-pass`: monthly.not_started_late PASS: A002 has an actual start (this pair is also on plan).
- `missed-tasks-fire`: monthly.missed_tasks FIRE: 1 of 1 activities due by the data date is not complete (100%), above default thr_missed_pct 5. Boundary: fails at 5, passes at 100.
- `missed-tasks-pass`: monthly.missed_tasks PASS: 0 of 1 activities due by the data date are incomplete (0%).
- `no-slip`: no-slip pair: the same completed programme in both months. compare() must not crash; finish movement 0; no slipped WBS; all four Section F rules pass.
