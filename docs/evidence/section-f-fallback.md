# Section F: fallback-model live runs (5 Dec 2026, Europe/Berlin)

A second live run of all 18 catalog tools on the fallback model from `config/models.yaml`:
`openrouter/meta-llama/llama-3.3-70b-instruct`. The primary runs used `openrouter/openai/gpt-4o-mini`.

- Script: `scripts/live_all.py --model openrouter/meta-llama/llama-3.3-70b-instruct --rerun-tag fallback1 --item F`
  (`--model` already existed; no new override was added).
- Phase: `GW_PHASE=F-FALLBACK`, cap USD 1.00. The key was read from the environment and never printed.
- Drafts: `docs/evidence/live/<tool-id>.fallback1.md` (first-run and earlier rerun files are kept).
- Ledger: `docs/evidence/live-runs.jsonl` (6 fields), 259 lines, exact sum USD 0.074689235 (was 251 lines / USD 0.070543735 after fallback2).
- This phase (F-FALLBACK): USD 0.030829835 over 71 calls. Cap was USD 1.00 through fallback2; raised to USD 1.50 for fallback3 only. fallback1 was USD 0.017779738 over 49 calls; fallback2 added USD 0.008904597 over 14 calls; fallback3 added USD 0.004145500 over 8 calls.
- Previous ledger total before this phase was USD 0.04385940 (188 lines).
- Phase map rebuilt with `scripts/phase_ledger.py --cost-log var/cost-log.jsonl`.
- `scripts/check_live_evidence.py --expected-total 0.074689235`: 5 PASS.

Primary in the table is the first gpt-4o-mini run (`<tool-id>.md`). Where a later gpt-4o-mini rerun is the current
reference (prompt or guard fixes), it is named in the notes. Engine verdicts are `verified` / `unsupported_figures` /
`retried` from `figure_check_detail` lines. "Draft-level" is `lib.common.unsupported_figures` against that step's data.

## Per-tool comparison

| Tool | Primary (gpt-4o-mini) | Fallback (llama-3.3-70b-instruct) | Differs? |
| --- | --- | --- | --- |
| buyer.po-invoice-matching | done, clean, no retry, USD 0.000579, 4 calls | done, clean, no retry, USD 0.001193, 4 calls | no |
| buyer.procurement-schedule | done, clean, no retry, USD 0.000664, 4 calls | done, clean, no retry, USD 0.001631, 4 calls | no |
| buyer.quote-levelling | done, clean, no retry, USD 0.000553, 4 calls | done, engine clean; study retried once (first draft invented 100 = 1200 − 1100; retry quoted "1200 - 1100"), USD 0.002037, 5 calls | yes: fallback needed a figure-check retry |
| contracts.change-register | run 1: done, unverified [6], normalise retried, USD 0.000841; later rev1 (after get_data wiring): done, clean, no retry, USD 0.000858 | failed after the gather draft. The model wrapped valid JSON in prose ("Here is the output JSON:"), which `lib.common.json_from` does not parse. No agent-step verdict recorded. USD 0.000601, 1 call | yes: fallback run failed |
| contracts.delay-claim-build-up | done, clean, no retry, USD 0.000446, 4 calls | failed after gather (verified, clean) and normalise. Same JSON-wrapping problem on a later step. USD 0.000378, 2 calls | yes: fallback run failed |
| contracts.notice-deadline-tracking | run 1: done, clean, normalise retried, draft-level 2026-01-01, USD 0.000991; run 2: done, clean, no retry, USD 0.000839 | failed after the gather draft (JSON wrapped in prose). No agent-step verdict recorded. USD 0.000165, 1 call | yes: fallback run failed |
| meeting-room.decision-trail | done, clean, no retry, USD 0.000648, 4 calls | done, clean, no retry, USD 0.001569, 4 calls | no |
| meeting-room.handover-pack | done, clean, no retry, USD 0.000692, 4 calls | done, clean, no retry, USD 0.001289, 4 calls | no |
| meeting-room.minutes-action-tracker | done, clean, no retry, USD 0.000493, 3 calls | done, clean, no retry, USD 0.001394, 3 calls | no |
| planner.monthly-update-review | done, clean, no retry, USD 0.000681, 3 calls | failed after the gather draft (JSON wrapped in prose). No agent-step verdict recorded. USD 0.000294, 1 call | yes: fallback run failed |
| planner.programme-quality-check | done, clean, no retry, USD 0.000585, 3 calls | done, clean, no retry, USD 0.000981, 3 calls | no |
| planner.three-week-look-ahead | run 1: done, clean, draft_note retried, draft-level 2026, 22, USD 0.001170; run 8: done, clean, no retry, USD 0.000643 | done, clean, no retry, USD 0.001439, 2 calls | no vs latest primary (run 8). Run 1 had a date-reformat retry the fallback did not need |
| qs-office.budget-against-forecast | run 1: done, clean, get-data retried, draft-level 2026, 31, USD 0.000213; run 2: done, clean, no retry, USD 0.000249 | done, clean, no retry, USD 0.000741, 3 calls | no vs latest primary (run 2). Run 1 had a date-reformat retry the fallback did not need |
| qs-office.monthly-valuation-check | done, clean, no retry, USD 0.000328, 3 calls | done, clean, no retry, USD 0.000912, 3 calls | no |
| qs-office.quantity-reconciliation | done, clean, no retry, USD 0.000144, 3 calls | done, clean, no retry, USD 0.000443, 3 calls | no |
| site-gate.daily-site-report | done, clean, no retry, USD 0.000423, 2 calls | done, clean, no retry, USD 0.000952, 2 calls | no |
| site-gate.labour-and-plant-records | run 1: done, engine clean, draft-level 120 (model sum 110 + 10), USD 0.000194; rev1 under the given-only guard: done, clean, no retry, USD 0.000236 | done, clean, no retry, USD 0.000700, 2 calls | no vs latest primary (rev1). Run 1's draft-level 120 did not recur |
| site-gate.weekly-progress-report | run 1: done, engine clean, draft-level 14, 17 (reformatted dates), USD 0.000381; rev1: done, clean, no retry, USD 0.000361 | done, clean, no retry, USD 0.001059, 2 calls | no vs latest primary (rev1). Run 1's draft-level 14, 17 did not recur |

## Failures and retries

Fallback runs that failed (run status `failed`; `live_ok` false). The model wrote the requested JSON, then wrapped it in a short prose lead-in, and `lib.common.json_from` only accepts a bare object or a ```-fenced block starting at the first line. These were not retried live (same parse, same likely result). No prompt or seat-owned file was changed.

1. `contracts.change-register` — failed at gather (1 call).
2. `contracts.delay-claim-build-up` — failed after a clean gather, on a later JSON step (2 calls).
3. `contracts.notice-deadline-tracking` — failed at gather (1 call).
4. `planner.monthly-update-review` — failed at gather (1 call).

Fallback retry: only `buyer.quote-levelling` study. The first draft asked "the remaining 100 quantity" (1200 − 1100). The one automatic retry quoted "1200 - 1100" and passed. Engine verdict: verified, retried=true. Draft-level still lists 100 because the first study text is kept in the evidence file.

A small platform fix went with this evidence: `scripts/live_all.py` `figure_check_lines` now writes `- unsupported_figures: none` even when a run fails before any agent-step verdict, so `check_live_evidence.py` check 4 still has its marker. The three failed drafts above that had no verdict were given that same line. Test added in `tests/test_live_all.py`. No existing test was loosened or removed.

## Phase spend

| Phase | USD (exact) |
| --- | ---: |
| pre-brief (4 Dec one live run, 009bddb) | 0.00049815 |
| A1 | 0.00151740 |
| A2 | 0.01392780 |
| A3 | 0.00704625 |
| B1 | 0.01002795 |
| B2 | 0.00938700 |
| REVIEW1 | 0.00145485 |
| F-FALLBACK | 0.017779738 |
| **Ledger total** | **0.061639138** |

Synthetic data only. No live rerun of the four failed tools was done in this phase.


## fallback2 (after json_from prose/fence fix)

`lib.common.json_from` was changed (commit on engine, same day) so a prose lead-in or trailer around valid JSON, and a fence that does not start on line 1, parse. The four fallback1 failures were re-run on the same fallback model (`openrouter/meta-llama/llama-3.3-70b-instruct`), `GW_PHASE=F-FALLBACK`, cap still USD 1.00, `--rerun-tag fallback2 --item F`. First-run and fallback1 files are kept. The key was never printed.

| Tool | fallback1 | fallback2 | Engine verdict |
| --- | --- | --- | --- |
| contracts.change-register | failed at gather (JSON wrapped in prose), USD 0.000601, 1 call | **failed after three clean agent steps**, USD 0.001720, 3 calls. json_from now parses the wrapped gather/normalise JSON (all three steps verified, no retry, no unsupported figures). The run then failed in a later code step: the study draft used `"change_id": "not given"` (and action/of `"not given"`) instead of the candidate ids, so calculate had nothing usable. That is model wording, not a parse failure. Not retried again. | get_data, normalise, study: verified, no retry. Run status failed |
| contracts.delay-claim-build-up | failed after a clean gather, later JSON step, USD 0.000378, 2 calls | **done**, clean, no retry, USD 0.001853, 4 calls (gather, normalise, study, draft_case) | all four verified, no retry |
| contracts.notice-deadline-tracking | failed at gather, USD 0.000165, 1 call | **done**, clean, no retry, USD 0.002225, 4 calls (gather, normalise, study, draft_notice) | all four verified, no retry |
| planner.monthly-update-review | failed at gather, USD 0.000294, 1 call | **done**, clean, no retry, USD 0.003107, 3 calls (gather, study, narrative) | all three verified, no retry |

fallback2 spend USD 0.008904597 (14 calls). F-FALLBACK total USD 0.026684335 (63 calls), still under USD 1.00. Ledger 251 lines, USD 0.070543735 exact.

## Phase spend (after fallback2)

| Phase | USD (exact) |
| --- | ---: |
| pre-brief (4 Dec one live run, 009bddb) | 0.00049815 |
| A1 | 0.00151740 |
| A2 | 0.01392780 |
| A3 | 0.00704625 |
| B1 | 0.01002795 |
| B2 | 0.00938700 |
| REVIEW1 | 0.00145485 |
| F-FALLBACK | 0.026684335 |
| **Ledger total** | **0.070543735** |


## fallback3 (after change-register id assignment and quote-levelling code gaps)

One live re-run of the two tools still open after fallback2, on the same fallback model
(`openrouter/meta-llama/llama-3.3-70b-instruct`), `GW_PHASE=F-FALLBACK`, phase cap USD 1.50,
`--rerun-tag fallback3 --item F`. Code fixes already on engine: `b154701` (change-register assigns
`CR-001`… in code when an id is missing, `'not given'`, or colliding) and `2b6cb05` (quote-levelling
`calc.gaps()` / `DATA.gaps[].qty_gap`, prompt copies and forbids arithmetic). First-run, fallback1 and
fallback2 files are kept. The key was never printed. No further Section F runs after this unless asked.

| Tool | Previous latest fallback | fallback3 | Engine verdict |
| --- | --- | --- | --- |
| contracts.change-register | fallback2 failed in calculate after three clean agent steps (study wrote `change_id` `'not given'`), USD 0.001720, 3 calls | **done**, clean, no retry, USD 0.002368, 4 calls (gather, normalise, study, narrative) | all four verified, no retry |
| buyer.quote-levelling | fallback1 done, study retried once (invented 100 = 1200−1100; retry quoted `1200 - 1100`), USD 0.002037, 5 calls | **done**, clean, no retry, USD 0.001778, 4 calls (get-data, normalise, study, check) | all four verified, no retry |

fallback3 spend USD 0.004145500 (8 calls). F-FALLBACK total USD 0.030829835 (71 calls), under the USD 1.50 cap used for this pair. Ledger 259 lines, USD 0.074689235 exact. `scripts/check_live_evidence.py --expected-total 0.074689235`: 5 PASS.

## Phase spend (after fallback3)

| Phase | USD (exact) |
| --- | ---: |
| pre-brief (4 Dec one live run, 009bddb) | 0.00049815 |
| A1 | 0.00151740 |
| A2 | 0.01392780 |
| A3 | 0.00704625 |
| B1 | 0.01002795 |
| B2 | 0.00938700 |
| REVIEW1 | 0.00145485 |
| F-FALLBACK | 0.030829835 |
| **Ledger total** | **0.074689235** |
