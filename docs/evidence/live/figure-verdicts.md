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
