---
name: groundwork-engine-bot-convention
description: Use whenever you work in this repo as a bot or seat (any change, test, live run, review or status report) to know where work is logged, how it is checked, and what a model may and may not do here.
metadata:
  provider: any
---

# How a bot works in this repo

Follows the Peon `SKILL.md` convention (frontmatter plus short sections; https://github.com/Salto7/Peon). This repo keeps its own history in `docs/`, not only in commit messages or chat transcripts.

## `docs/changelog/`: one file per calendar day

- Path: `docs/changelog/YYYY-MM-DD.md`, Europe/Berlin date. Append-only: add lines at the end as `HH:MM <seat>: <what>` (Europe/Berlin time). Never rewrite an earlier line; log a correction as a new line.
- If today's file does not exist, create it. `tests/test_changelog_format.py` checks the format of every dated file (header, `HH:MM <seat>:` lines, times in order, no duplicates). `scripts/check_changelog.py` also warns when today's file is missing during 4-6 Dec (exit 1 with `GW_CHANGELOG_STRICT=1`).
- Platform runs `python scripts/check_changelog.py --fix` before every merge (`--dry-run` prints the diff). It rewrites `- ...`, `- [seat] ...`, `- HH:MM seat: ...` and untimed `- seat: ...` lines into `HH:MM <seat>: ...`, never drops a line, reports duplicates (removes them only with `--dedupe`) and lists any line it cannot resolve. A missing time is the Europe/Berlin author time of the commit that added the line. The seat comes from the line, else the commit's `seat/<seat>/engine` branch, else its subject prefix (`KNOWN_SEATS` / `SUBJECT_SEAT` in the script); the shared git author is never used.
- Status reports for the owner are separate files (`docs/changelog/<date>-STATUS.md`, brief 4 Dec section 4).
- Blocked: write one changelog line and take the next task.

## `docs/plans/`: owner briefs and plans

- Briefs: `docs/plans/brief-YYYY-MM-DD.md` (for example `docs/plans/brief-2026-12-04.md`). Read the latest brief in full before you start; its hard rules and priority order apply.
- Longer plans live beside them (`docs/plans/engine.md`, `docs/plans/lib-port-notes.md`). Update a plan in place and add a changelog line pointing at it.
- Spec unclear: take the reading closest to the synthetic demo and record it as an `ASSUMPTION:` in the tool's catalog YAML (`catalog/<department>/<tool>.yaml`).

## Tests

- Whole suite, mock mode, no key: `.venv/bin/pytest -o addopts=""` (README section 3) or `uv run pytest -q` (`make test`). Smoke test of the served demo: `sh scripts/demo_smoke.sh`.
- Test paths are set in `pyproject.toml` (`engine`, `models`, `lib`, `api`, `tools`, `scripts`, `tests`). Tool tests sit next to the tool in `tools/<department>/<tool>/`.
- Never weaken or delete a test to make it pass. If a test is wrong, fix it and say why in the commit message.
- Run the suite with `OPENROUTER_API_KEY` and `GW_LIVE` unset.

## `docs/evidence/`

- Proof of real runs, tracked in git. `docs/evidence/live-runs.jsonl` holds one JSON line per live model call (`tool_id`, `mode`, `model`, `tokens`, `usd`, `ts`). `scripts/derive_status.py` and `scripts/status_table.py` read it to mark a tool `live`.
- The brief asks for live drafts in `docs/evidence/live/<tool-id>.md`, crew transcripts in `docs/evidence/crew/` and the fresh-clone run in `docs/evidence/fresh-clone.md`. Paste raw output; a claim without output counts as not done.

## Name scan

- Synthetic data and fictional names only. Scan anything copied into the repo before you commit it.
- Run `sh scripts/name_scan.sh <patterns file>` (or set `GW_NAME_PATTERNS`). It runs `git grep -I -i -f` over the tree, prints hits, and exits 1 on a hit, 0 when clean. Given no file, it prints `no pattern file given, skipped` and exits 0. The patterns file lives outside the repo, at `/workspace/groundwork/private/redact-patterns.txt` (`docs/plans/engine.md`); never copy it or any pattern in. For untracked output, use `rg -i -f` on the same file.
- On a hit, replace the name with a fictional one and log its location (file and line, never the name) in the changelog.

## The figure rule

- Code calculates, the agent drafts, a person signs off. A model never produces a figure or a date.
- `code` steps compute every number in `calc.py`. `agent` steps only word a draft from code results; the system prompt in `models/llm.py` says the same.
- `unsupported_figures(draft, *sources)` in `lib/common.py` returns figures in a draft that appear in none of the sources. Some tools call it in their agent steps. It is not yet enforced by the runner for every tool (brief 4 Dec, task C).

## Sign-off

- A `human` step (`engine/contract.py`, step kinds `code`, `agent`, `human`) returns a `SignOff` with a `question`, what the person `shows`, and `options`. The run pauses with status `waiting` until a person answers through `POST /api/runs/:id/signoff` (`api/app.py`).
- What a choice does comes from its explicit outcome (`continue`, `annotate`, `send_back`, `rerun`, `end`), never from the option's wording. The catalog YAML names the signer (`signoff_by`, or the preferred `signoff: {by, options}`).

## Branches and merging

- Each seat works on its own branch `seat/<seat>/engine` in its worktree under `/workspace/engine-wt/<seat>`, and commits there.
- Platform merges seat branches into `engine` when the full suite passes. Only the owner merges `engine` into `main`. Nothing is deployed or made public.

## Spend cap and mock mode

- Mock mode is the default: `models/llm.py` sends calls through `litellm.completion(mock_response=...)` at USD 0 with no key. `GW_MOCK=1` forces mock even when a key and `GW_LIVE=1` are set. `sh demo.sh` forces mock.
- Live mode needs `GW_LIVE=1` and `OPENROUTER_API_KEY` in the environment. Run it only with the owner's approval. Models are listed in `config/models.yaml`.
- Spend cap: USD 10 total for the whole run, all tools and all days (brief 4 Dec rule 7), enforced in `models/llm.py` (`TOTAL_CAP_USD = 10.0`; `total_cap_usd` in `config/models.yaml` may only lower it). Before every live call it re-reads spend (`spent_total`: live `usd` in tracked `docs/evidence/live-runs.jsonl` plus the cost log `var/cost-log.jsonl` or `GW_COST_LOG`, a line in both counted once) and falls back to mock once the cap is reached, so a fresh process or clone cannot reset it. Optional per-phase stop on top: `GW_PHASE` tags cost-log lines, `GW_PHASE_CAP_USD` stops live calls for that phase. The served app reports spend at `GET /api/cost`.
- Never print, log or commit a key.

## Rule of thumb

- Did it today → changelog line. Decided something lasting → plan doc plus a changelog line.
- Every figure comes from code. Every decision comes from a person. Every claim comes with output.
