# Run chat API (A2) — for Studio

Chat answers questions about **one run** from that run's own data: its events, step results and findings.
Figures and dates in a reply come only from that data, checked in code with `lib/common.py` `unsupported_figures`.
Code: `engine/chat.py` (Runner.chat delegates to it; `Engine.rerun_from` re-runs from a step).

## Endpoint

`POST /api/runs/:id/chat` (existing route; all new fields are additive)

Request
```json
{"text": "Re-run from step calculate",
 "action": "rerun",          // optional: "rerun" | "explain"; wins over parsing the text
 "step_id": "calculate",     // with action "rerun": step id (also accepts so-<id>, the step title, or a 1-based number)
 "finding_id": "f3",         // with action "explain": finding id (also accepts words from its title)
 "detail": false}            // optional; true = also return the answer in the response body
```
Without `action`, the text is parsed: `re-run from step <X>` / `rerun from <X>`, and `explain finding <Y>`.
Anything else is a question about the run.

Response, default (unchanged): `{"ok": true}` — the answer arrives on SSE as `chat.message`.

Response with `"detail": true`
```json
{"ok": true, "intent": "explain_finding", "actor": "Coordinator",
 "reply": "Finding f1 (low, Open) was raised by step calculate (Calculate in code): NordFit quoted short on PW-01. Evidence recorded with it: ...",
 "verified": true, "unsupported_figures": [], "retried": false, "fallback": false,
 "refs": [{"type": "finding", "id": "f1", "label": "NordFit quoted short on PW-01"},
          {"type": "step", "id": "calculate", "label": "Calculate in code"}],
 "finding": {"id": "f1", "step_id": "calculate", "severity": "low", "title": "...", "detail": "...", "status": "Open"}}
```
- `intent`: `question` | `explain_finding` | `rerun_from`.
- `explain_finding` adds `finding`. `rerun_from` adds `step_id`, `run` (`{id, tool_id, status, next_step}`) and `rerun` (see `run.rerun`).
- `verified=false` with `fallback=true` means the draft quoted a figure that is not in the run data twice in a row
  (one retry). The reply is then the fixed text: "I can't confirm that figure from this run's data, so I won't quote it. Ask about a named step, a finding, or the run status." `unsupported_figures` lists the rejected figures.

Errors (`{"detail": "<message>"}`)
| Status | When |
|---|---|
| 404 | unknown run, unknown finding (`unknown finding 'f9'; this run has f1, f2`), unknown step (`unknown step 'x'; steps are: ...`) |
| 400 | `bad action 'x': use 'rerun' or 'explain'`; `bad request: action 'rerun' needs step_id` (or 'explain' needs finding_id) |
| 409 | re-run while the run is queued/running; re-run from a step the run has not reached yet; ambiguous step/finding reference |

A rejected request writes no event.

## Events (SSE `GET /api/runs/:id/events`)

Every chat writes, in order:
1. `chat.message` `{actor: "You", text}`
2. for a re-run only: the re-run events below
3. `chat.message` `{actor: "Coordinator", text, refs, intent, verified, unsupported_figures, retried, fallback}`

```
event: chat.message
data: {"type":"chat.message","run_id":"14b86ae2b7d1","seq":31,"ts":"2026-12-04T21:53:10.120Z",
       "actor":"Coordinator","text":"From this run's data: calculate.rows[0].adjusted = 75200.00; ...",
       "refs":[{"type":"step","id":"calculate","label":"Calculate in code"}],
       "intent":"question","verified":true,"unsupported_figures":[],"retried":false,"fallback":false}
```
`refs` = each step and finding the answer cites, in order of first mention: `{type: "step"|"finding", id, label}`
(label = step title or finding title). A fallback reply has `refs: []`.

### Re-run event sequence (consistent with `execute()`)
A re-run is the **same run** continuing, so it emits **no second `run.started`**. Sequence:
1. `finding.updated` `{finding_id, status: "Superseded"}` for each finding raised by a step being recomputed
2. `run.rerun` `{from_step, from_index, kept: [...], recomputed: [...], superseded_findings: [...], withdrawn_signoffs: [...], previous_status}`
3. `agent.message` `{actor: "Coordinator", text: "Re-running from step X; earlier steps are kept."}`
4. then exactly what `execute()` emits when it continues a run: `node.status`, and per step `step.started` → (`finding.created`…) → `code.result` | `agent.message` → `step.finished`
5. it ends like `execute()`: at a human step with `signoff.requested` + `run.waiting` (the run pauses again; answer with `/signoff`), or with `run.finished` when it reaches the end, or `step.failed` + `run.failed`.

The stream closes after `run.finished` / `run.failed`. If a run had already finished and you re-run it, reopen the stream with `?after=<last seq>` (or `Last-Event-ID`); the chat and re-run events follow from there.

Findings with status `Superseded` stay in `GET /api/runs/:id` (audit trail); hide or grey them. Chat counts and summaries ignore them.

## Live mode
Free-text questions (and finding explanations) go through `models/llm.py` `Llm.complete` with prompt names
`run_chat` / `run_chat_strict` (the retry), so the cost log and the USD 10 total cap apply (at the cap, Llm falls back to its mock draft, which is still figure-checked). Re-run replies and mock-mode replies
are composed in code. Mock mode is deterministic (same question, same run state, same answer).

## ASSUMPTIONs
- ASSUMPTION: "the run's own data" = the run's steps (results), findings and events, **excluding** `chat.message` events, so a figure a person types in chat never becomes an allowed source. Counts the code computes from that data (steps done, findings by severity, step plan) are also allowed.
- ASSUMPTION: re-run marks the recomputed steps' old findings `Superseded` (not deleted: deleting would break the `fN` numbering, which counts rows) and withdraws an unanswered sign-off of a recomputed step; earlier answered sign-offs are kept.
- ASSUMPTION: re-run is allowed from any step the run has reached (index ≤ the run's current step), from runs that are waiting, done, ended, failed or rejected; not while queued/running.
- ASSUMPTION: the default response body stays `{"ok": true}` (an existing test pins it); `detail: true` opts in to the full answer. The UI reads the answer from SSE.

## Model context (live mode)

Live answers send the model a trimmed, deterministic view of the run (`engine/chat.py: model_context`), not the whole run:
run status; facts (counts); steps (id, title, status); all findings (id, step, code, severity, status, title, short
evidence); the result of the step(s) the question names (`step <id>`, its title, an id of 3+ characters, `step <n>`) or
the explained finding's step, otherwise the last done step only; the last 10 events. Fields are capped, cuts never split
a number, secret-looking keys and values are redacted. Budget: 6,000 tokens for the whole prompt by a chars/4 estimate
(DATA at most 22,000 chars); if the caps are not enough, the lowest-severity findings, then the oldest events are left
out and counted in `omitted`. The figure check still runs against the run's FULL data. Mock answers do not use it.
Before/after on the biggest demo run (qs-office.quantity-reconciliation): 121,523 -> 15,719 prompt chars (~30.4k -> ~3.9k tokens).

## Sign-off claims (rule 2)

The Coordinator never signs off, approves, certifies or confirms anything; only the named person signs off. The live
system prompt and the instruction say so, and every reply (live and mock) is checked by `engine/chat.py:
signoff_claims` for first-person or performative sign-off phrases (EN: hereby, the undersigned, I/we approve|certify|
confirm|sign off, I have signed, approved by me, my approval; DE: hiermit, unterzeichne, ich bestätige|genehmige|gebe
... frei, von mir freigegeben, freigegeben/genehmigt unless negated or pending). Neutral mentions ("waiting for the QS
to sign off", "sign-off is pending", "noch nicht freigegeben") pass. A claim counts like an unsupported figure: one
strict retry, then the fixed `SIGNOFF_FALLBACK`. Additive reply and chat.message field: `signoff_claim` (bool).
