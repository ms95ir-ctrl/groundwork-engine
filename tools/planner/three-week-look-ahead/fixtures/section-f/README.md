Section F rule fixtures for three-week-look-ahead. Fictional workshop programme (Cedar Plot). Each JSON is a tool input (network, dates, capacity). Neutral made-up names only.

- `start-soon-fire.json`: lookahead.start_soon_unstarted_predecessor FIRE: A003 starts 2026-05-15, 14 calendar days after the data date 2026-05-01, while finish-to-start predecessor A002 has not started (default thr_start_soon_days 14). Boundary: fails at 14, passes at 13.
- `start-soon-pass.json`: lookahead.start_soon_unstarted_predecessor PASS: A003 is in the window but predecessor A002 is already in progress.
