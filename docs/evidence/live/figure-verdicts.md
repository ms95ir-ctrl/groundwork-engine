## Figure-check verdicts for the 18 run-1 drafts (brief B2)

Not generated from the runs: hand-kept in `figure-verdicts.md`, appended here by `scripts/live_all.py`. Run-1 drafts are untouched; re-runs are saved as `<tool-id>.run2.md`.

- **Real hit**: a figure or date in a model draft that is not in the data it was given (a sum, a reformatted date, a number word turned into a digit, an invented date). Found by `lib.common.unsupported_figures`.
- **List-marker hit**: a number that is only a numbered-list marker (`1.`, `2)`). Counted by the first B1 check, skipped since `figures_in(..., skip_list_markers=True)`; never a real figure. Approximate: the data was rebuilt from a mock run of the same tool.
- **engine verdict** = `{verified, unsupported_figures, retried}` from `engine/figure_guard.py`, as recorded in each draft (`Figure check:` / `unsupported_figures:` lines, which `scripts/status_report.py` reads). It judges the output the engine kept: after one retry, or where code replaced the model wording. A real hit can sit in a first draft the engine then replaced; the run-1 file keeps that draft, so the hit stays visible below.

| Tool | Real hits | List-marker hits | Verdict | Action |
| --- | --- | --- | --- | --- |
| buyer.po-invoice-matching | none | none | engine: clean | none needed (no real hit) |
| buyer.procurement-schedule | none | none | engine: clean | none needed (no real hit) |
| buyer.quote-levelling | none | none | engine: clean | none needed (no real hit) |
| contracts.change-register | 6 | none | engine: unverified; retried yes; draft-level: real hit(s) in a model draft, see note | normalise wrote the number word 'six' (six trial pits) as the digit 6 and filled desk_date/timezone itself. prompt fixed (number words stay words; missing desk_date -> "not given"; rule block), re-run done, see run 2 below |
| contracts.delay-claim-build-up | none | none | engine: clean | none needed (no real hit) |
| contracts.notice-deadline-tracking | 2026-01-01 | none | engine: clean; retried yes; draft-level: real hit(s) in a model draft, see note | normalise invented desk_date 2026-01-01 (not in its data). prompt fixed (missing -> "not given", no default date; rule block), re-run done, see run 2 below |
| meeting-room.decision-trail | none | none | engine: clean | none needed (no real hit) |
| meeting-room.handover-pack | none | none | engine: clean | none needed (no real hit) |
| meeting-room.minutes-action-tracker | none | none | engine: clean | none needed (no real hit) |
| planner.monthly-update-review | none | none | engine: clean | none needed (no real hit) |
| planner.programme-quality-check | none | 4, 6, 7, 8 | engine: clean | none needed (no real hit) |
| planner.three-week-look-ahead | 2026, 22 | none | engine: clean; retried yes; draft-level: real hit(s) in a model draft, see note | dates reformatted as 'May 1, 2026' (gives 2026, 22). prompt fixed (ISO dates as given; rule block), re-run done, see run 2 below |
| qs-office.budget-against-forecast | 2026, 31 | none | engine: clean; retried yes; draft-level: real hit(s) in a model draft, see note | dates reformatted (gives 2026, 31). prompt fixed (ISO dates as given; rule block), re-run done, see run 2 below |
| qs-office.monthly-valuation-check | none | none | engine: clean | none needed (no real hit) |
| qs-office.quantity-reconciliation | none | none | engine: clean | none needed (no real hit) |
| site-gate.daily-site-report | none | 3, 5, 6, 7 | engine: clean | none needed (no real hit) |
| site-gate.labour-and-plant-records | 120 | none | engine: none (code's own weekly plant total 120 is in an earlier step result, which the engine counts as a source); draft-level: REAL HIT 120 | the model summed 110 + 10 = 120 itself (that step's data had only 110 and 10); counted as a real hit. prompt fixed (no sums or totals; rule block), re-run done, see run 2 below |
| site-gate.weekly-progress-report | 14, 17 | none | engine: clean; draft-level: real hit(s) in a model draft, see note | dates reformatted (gives 14, 17). prompt fixed (ISO dates as given; rule block), re-run done, see run 2 below |

Six tools have a prompt fix and are waiting for a live re-run with `--rerun-tag run2` (done by Platform): contracts.change-register, site-gate.labour-and-plant-records, planner.three-week-look-ahead, contracts.notice-deadline-tracking, qs-office.budget-against-forecast, site-gate.weekly-progress-report. The prompt loader reads only the `## <name>` sections of `prompts.md`, so the figure-rules block was added inside every section of those six files (text above the first `## ` is never sent to the model).

## Run 2 (brief B2, live re-runs of the six fixed tools, 4 Dec 23:35 Berlin)

Run by Platform: `GW_PHASE=B2 GW_PHASE_CAP_USD=0.50 GW_LIVE=1 scripts/live_all.py --only <id> --rerun-tag run2`, after the prompt loader fix (the `prompts.md` preamble with the hard rules is now prepended to every section, engine/registry.py). Model openrouter/openai/gpt-4o-mini. Drafts in `<tool-id>.run2.md`; run-1 files untouched. Real hits checked with `lib.common.unsupported_figures` per draft and by reading each draft.

| Tool | Run 1 real hits | Run 1 engine verdict | Run 2 real hits | Run 2 engine verdict | Run 2 calls / USD |
| --- | --- | --- | --- | --- | --- |
| contracts.change-register | 6 (word to digit) | unverified, retried | none ("six" kept as a word) | clean, no retry | 4 / 0.000788 |
| contracts.notice-deadline-tracking | 2026-01-01 (invented desk_date) | clean after retry | none | clean, no retry | 4 / 0.000839 |
| planner.three-week-look-ahead | 2026, 22 (reformatted dates) | clean after retry | none (ISO dates as given) | clean, no retry | 2 / 0.000614 |
| qs-office.budget-against-forecast | 2026, 31 (reformatted date) | clean after retry | none (cutoff 2026-10-31 as given) | clean, no retry | 3 / 0.000249 |
| site-gate.labour-and-plant-records | 120 (sum 110 + 10) | clean | none (110 and 10 quoted, no total) | clean, no retry | 2 / 0.000196 |
| site-gate.weekly-progress-report | 14, 17 (reformatted dates) | clean | none (ISO dates as given) | clean, no retry | 2 / 0.000371 |

Run 2 total USD 0.00305745 exact (B1 + B2 USD 0.0130854 exact). Remaining wording issue, not a figure: the weekly-progress-report question email ends with a "[Your Name]" placeholder.

### Cost note: planner.programme-quality-check

Exact sums (Decimal over the ledger's usd values; figures with fewer digits are exact, not rounded). The table above gives this tool's B1 run cost: USD 0.000585, 3 calls. `scripts/status_report.py` shows the sum of every live line with that tool_id in `../live-runs.jsonl`: 32 lines, USD 0.01705215 at this commit. By phase (from `phase-ledger.jsonl`): first live run before the brief 3 lines USD 0.00049815 (untagged); A1 coordinator transcripts 5 lines USD 0.00078855; A3 handover transcripts 15 lines USD 0.0022767; A2 chat transcripts 6 lines USD 0.01290375 (each chat call sends about 34k tokens of run context); B1 3 lines USD 0.000585. Only the B-phase lines count as B coverage (`scripts/check_live_evidence.py`, `scripts/status_report.py`). Nothing is double-counted; the ledger keeps its 6 fields and is not changed.

### Totals (exact)

- Ledger total at engine bb7ab13: USD 0.0253779 (86 lines).
- B1: USD 0.01002795 (62 lines). B2: USD 0.00305745 (17 lines). B1 + B2: USD 0.0130854.
- Ledger total at this commit: USD 0.0322083 (131 lines): untagged 0.00049815, A1 0.0015174, A2 0.01290375, A3 0.0042036, B1 0.01002795, B2 0.00305745.

### Run 2 (`<tool-id>.run2.md`, prompt fix of B2) — review by the Procurement seat

Own recompute: `lib.common.unsupported_figures` of every run2 model draft against the tool's data (rebuilt from a mock run), plus a scan for month-name dates, number words, sums and bracketed placeholders. The run2 files also record `Figure check: clean` and draft-level `none`.

| Tool | Run2 real hits | Run2 wording issue | Action |
| --- | --- | --- | --- |
| contracts.change-register | none ("six" kept as a word, desk_date "not given") | none | done |
| contracts.notice-deadline-tracking | none (desk_date copied 2026-03-20 where given, else "not given") | none | sign-off rule added to draft_notice (preventive); no re-run needed |
| planner.three-week-look-ahead | none (ISO dates) | study calls MEICA on 2026-05-04 and 2026-05-13 "the same week" (they are not); draft_note says "no activities outside the cut, except for A011" | study: crew clash only when DATA puts both in one week; sign-off rule on draft_note; run3 |
| qs-office.budget-against-forecast | none (cutoff 2026-10-31 as given) | "EAC with both risks calculated at" (code calculated it; wording only, minor) | none; no re-run needed |
| site-gate.labour-and-plant-records | none (120 gone) | still calls figures "the sum of idle and delay hours" and "a combination of 110 ... and an additional 10" | labour_flags: no sum/combination wording; run3 |
| site-gate.weekly-progress-report | none (ISO dates) | weekly_study drafted an e-mail ending "Best regards, [Your Name] / Daily Site Reporting Agent" | sign-off rule (no bracketed placeholders; signer role from data or no sign-off) on both sections; run3 |

### Runs 3 and 4 (`<tool-id>.run3.md`, `.run4.md`): the two tools still under prompt work — Procurement seat review

Own check against the tool's data (rebuilt from a mock run and the tool's calc). Data facts: weekly_loading MEICA W2 = 2 crew-days, capacity 4, flag ok; OVER only Concrete W1 and W2 at 5 against 4; flags.need_by_past = Formwork, ready-mix (2026-04-23) only; weekly report delay_h = 10 and 2027-06-16 = 4 hours are given figures.

| Tool | Run | Real hits | Wording issues |
| --- | --- | --- | --- |
| planner.three-week-look-ahead | run3 | none by the figure check, but MEICA W2 written as 6 crew-days (days added across activities; 6 is A007's own duration, so the check could not catch it) | study: MEICA dates called "the same week" (2026-05-04, 2026-05-13 are W1 and W2); draft_note lists four not-yet-due materials under "check these are on site"; ends "Sign-off as the Site Manager." |
| planner.three-week-look-ahead | run4 | none (MEICA W2 2/4 ok; OVER only Concrete W1, W2 at 5; no week claim; no sums; master-programme line present) | ends with a bare "Site Manager" line; study item 3 muddles Precast roof units ("not classified as a missing material ... noted as 'not given'") |
| site-gate.weekly-progress-report | run3 | none | questions list ends with a stray "no name" line (rule wording leaked) |
| site-gate.weekly-progress-report | run4 | none (10 h and the 4 h on 2027-06-16 are given) | both sections end with "Role: not given" |

History: run2 [Your Name] placeholder (weekly), same-week claim and sum wording -> run3 rule "no placeholder, role or no sign-off" leaked as "no name" / "Sign-off as" -> run4 conditional rule leaked "Role: not given" / "Site Manager" -> now (for run5) one positive ENDING sentence with no mention of roles or names, "not given" scoped to values a prompt asks for, and the study's material instruction limited to cases DATA supports. Run5 pending for both tools.

### Run 5 (`<tool-id>.run5.md`) — Procurement seat review

| Tool | Run5 real hits | Run5 wording issues | Action |
| --- | --- | --- | --- |
| planner.three-week-look-ahead | none (MEICA W2 2/4 ok; OVER only Concrete W1, W2 at 5; materials to check = Formwork, ready-mix 2026-04-23 only; master-programme line; nothing after it) | study still lists A007 and A009 with their materials (Precast roof units) under a "make-ready issues" heading, though neither is a listed case | study now writes four fixed lines ("No crew:", "No material:", "Started before the data date:", "Crew on two activities:", each "or none") plus the disclaimer, no heading; passes per Platform, no re-run required |
| site-gate.weekly-progress-report | none | weekly_study opens "Project Manager," and ends "Thank you for your assistance."; claims "It appears that there are plan items with no work reported" — unsupported: its DATA is only {"daily_rows": 5, "plan_lines": 3, "unsigned": []}, and the calc shows all three plan items with work (Rebar soffit 60.4 of 60.0 m2, Pipe jacking 49.2 of 50.0 m, Concrete 80.0 of 80.0 m3) and unplanned = [] | OPENING rule and extended ENDING (no thank-you or closing sentence) in all four ENDING sections; weekly_study asks one question per unsigned date or writes "Unsigned days: none", no status preamble; run6 pending |

### Run 6 (`<tool-id>.run6.md`) — Procurement seat review

| Tool | Run6 real hits | Run6 wording issues | Action (prompt only; run7 pending) |
| --- | --- | --- | --- |
| planner.three-week-look-ahead | none by the figure check | study: writes "not given" for empty cases and puts quote marks around its lines. draft_note: lists all 5 materials as "needed on site" (only Formwork, ready-mix is in flags.need_by_past) and says "no activities that fall outside the cut" (outside_window = A011); regressed with an unchanged prompt because the model was asked to write both lists | study: unquoted labels, empty case ends with none, "not given" only for a null or empty quoted field. draft_note: the two lists removed from the model's job (code shows materials and the outside-the-cut list beside the note; part code does not render yet: see the proposal in the seat report) |
| site-gate.weekly-progress-report | none (the 4 h on 2027-06-16 is that day's own figure in the data) | weekly_issues: "totaling 4 hours of delay" presents the day's figure as a sum | weekly_issues: quote a day's total hours as that day's total as given; no summing language |

History, look-ahead draft_note: run4 and run5 passed with "list only materials in flags.need_by_past"; run6 listed all five because the model was still the author of the list. Code-rendered lists are the stable fix.

### Run 7 (`<tool-id>.run7.md`) — Procurement seat review

| Tool | Run7 real hits | Run7 wording issues | Action |
| --- | --- | --- | --- |
| planner.three-week-look-ahead | none by the figure check | study writes "Started before the data date: none", which is false: A005 (Inlet chamber walls) started 2026-04-23, before data date 2026-05-01 (run 6 listed it correctly). Also "Crew on two activities: MEICA: A008, A007" omits the dates the prompt asked for. draft_note is clean (no materials list, no outside-the-cut claim, master-programme line present). | Option (ii): study DATA has no started_before field (study runs before calculate and receives only {data_date, activities with id, name, early_start, crew, material}). Prompt now copies DATA.started_before and forbids date comparison. Programme must pass that list in tool.py study() (proposal in the seat report); the two land together. Run8 waits for that. |
| site-gate.weekly-progress-report | none (passes per Platform; weekly_study is "Unsigned days: none"; weekly_issues no longer uses summing language for the 4 h on 2027-06-16) | none | done; no re-run |

Audit of the four study lines (all currently model-derived; no code list is in the study DATA):
- No crew: model-derived (empty crew field). Code later computes flags.no_crew and missing_assignments, after study.
- No material: model-derived (empty material field). Same, later in missing_assignments.
- Started before the data date: model-derived (compares early_start to data_date). Forbidden. Later code has need_by_past / check_on_site (es < dd AND a material is set) and a finding "work already started", shown at sign-off; that list is not identical (it drops a start-before activity with no material).
- Crew on two activities: model-derived (groups by crew). Code later has crew_loading.activities / breakdown, after study.

### Run 8 (`planner.three-week-look-ahead.run8.md`) — Procurement seat review

From Platform's side, B2 is closed. weekly-progress was already done at run7; only the look-ahead was re-run.

| Tool | Run8 real hits | Run8 wording | Action |
| --- | --- | --- | --- |
| planner.three-week-look-ahead | none (Figure check: clean; study copies A005 as started before 2026-05-01; crew-on-two lists Concrete and MEICA with dates; draft_note: MEICA W2 2/4 ok not listed as OVER, OVER only Concrete W1 and W2 at 5, no materials list, no outside-the-cut claim, master-programme line present) | Non-blocking nit: "There are 5 activities in the window, with 4 being critical: A005, A007, A009, and A010" lists only the four critical ids after the count of five, so it can read as if those are all five (the fifth is A008, not critical). DATA already includes the code-computed list: counts.in_window, counts.critical, counts.critical_ids, and a critical flag on each activity. | draft_note prompt now copies those count fields and labels the ids as "Critical (copy ids as given): ...". Optional run9. |
