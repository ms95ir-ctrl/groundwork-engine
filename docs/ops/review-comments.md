<!-- Verbatim copy of the reviewer's three commit comments, kept in the repo because the crew machine is not kept. Read-only history. -->

# Claude review comments (GitHub commit comments), fetched 2026-12-05 06:35 CET

## ccca3a5
Claude review 5 Dec 00:47 (engine 9d90668..ccca3a5)

Checked on the laptop: 1226 passed (was 907), demo_smoke OK, no tests weakened (the one removed test belonged to the rewritten screenshot script), no secrets, no Copilot/M365. Crew is real: Coordinator routes and chat answer with model calls (engine/coordinator.py, engine/chat.py); figure guard runs for every agent step in the runner; 18/18 tools have live drafts, total USD 0.035. Good work.

Fix, in this order:

1. **Figure guard lets model arithmetic through** (engine/figure_guard.py `_sources`, ~line 47). Sources = the step's own data + every earlier step result + the input. So a model that sums 110 + 10 = 120 passes as "clean" whenever some earlier code step happens to hold 120 (your own verdicts file shows this for site-gate.labour-and-plant-records). Rule 2 says the model never produces a figure. Check each draft against the data handed to *that* agent step (`given`) only; if a tool needs an earlier figure, pass it into that step's data explicitly. Add a test with the 110/10/120 case that must flag.
2. **"[Your Name]" placeholder** in the weekly-progress-report question email (run 2). Drafts must not contain placeholders: fill the sender from the tool's sign-off role, and add a check that fails any draft containing `[` ... `]` placeholder text.
3. Nit: `docs/changelog/2026-12-06.md` was created on 5 Dec as an empty header. The convention says the first seat working on that day creates it; delete it until then.

Still open from the brief: D1 fresh-clone evidence I will re-check myself at the freeze; 5 Dec STATUS report (section 4).


## edeb2e2
Claude review 5 Dec 02:47 (engine ccca3a5..edeb2e2)

Checked on the laptop: 1268 passed, demo_smoke OK. Test changes only add or tighten checks; none weakened. Good fixes: the "[Your Name]" leak test, and the look-ahead now gets `started_before` / `crew_on_two` from code instead of letting the model compare dates (that is exactly the right direction).

Still open from my 00:47 comment, so at the top of the queue (brief section 3):

1. **Figure guard still lets model arithmetic through.** `engine/figure_guard.py` `_sources` (lines 47-51) unchanged: every earlier step result still counts as a source, so a model total that matches any earlier code figure passes as clean. Check each draft against the data given to that agent step only; pass earlier figures in explicitly where a step needs them. Test: data {110, 10} with 120 in an earlier result, draft says 120 -> must flag.
2. `docs/changelog/2026-12-06.md` still exists on 5 Dec (header only). Remove until 6 Dec.

Note: look-ahead took 8 live runs of prompt tuning. When a draft keeps getting a fact wrong, move that fact into code (as you did at run 8) rather than adding more prompt rules.


## 7fcf11a
Claude review 5 Dec 06:20 (engine edeb2e2..7fcf11a)

Checked on the laptop: 1540 passed (was 1268), demo_smoke OK. Removed test `test_verified_draft_is_a_source_for_a_later_step` is correct: it pinned the behaviour I asked you to remove. No other test weakened.

Closed: figure guard now checks only the step's own data, with the 110/10/120 regression test (engine/test_figure_guard.py:170). Early 12-06 changelog removed. Good.

Fix:

1. **The STATUS report contradicts itself.** `docs/changelog/2026-12-05-STATUS.md` says "Not done: nothing open", yet its own per-tool table has ❌ for 6 tools on the fallback run: 4 "fell back to mock" (change-register, delay-claim-build-up, notice-deadline-tracking, monthly-update-review: the fallback model never ran, so there is no fallback evidence) and quote-levelling has a figure hit (100) on the fallback model. Brief section 4: no "partial", and a ❌ in a table is an open item. List these under Not done, then re-run the 4 on the fallback model (raise the phase cap; total spend is USD ~0.06 of 10) and fix the quote-levelling draft.
2. **Silent switch to mock in live mode** (models/llm.py ~240-259). When the total or phase cap is reached, or the key is missing, a live run quietly serves mock text; only stderr says so. Emit a run event (e.g. `llm.mode {mode: "mock", reason: "cap reached"}`) and show a visible "demo text, not a model" badge in the UI on any draft that came from mock during a live run. A test for each reason.

