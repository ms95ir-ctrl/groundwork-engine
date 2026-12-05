# docs/ops: what used to live only on the crew machine

Copied here on 5 Dec 2026 so a single builder does not depend on the crew machine. No secrets, no real names.

| File | What it is |
|---|---|
| `review-comments.md` | The reviewer's three commit comments (on `ccca3a5`, `edeb2e2`, `7fcf11a`), verbatim. Statuses are in `docs/evidence/review-comments.json` and `docs/HANDOVER.md` section 5. |
| `publish-script.md` | Prose description of the old publish script (historical). The script itself is not in the repo. |
| `../plans/brief-2026-12-04.md`, `../plans/brief-2026-12-05.md` | The owner briefs. They already live in `docs/plans/`; not duplicated here. |

A private pattern file (kept outside the repo, never copied) lists names and strings that must not appear in a published tree. Its job is to stop real client or personal names from leaving the machine; the patterns themselves are deliberately not written down anywhere in this repo. If you need that check, write your own list of real names to scan for and keep it outside the repo.
