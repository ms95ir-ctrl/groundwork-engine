<!-- live-run: {"calls": 3, "cost_usd": 0.000493, "date": "2026-12-04T23:10:40", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "2fd067a4d711", "status": "done", "tag": "", "tool_id": "meeting-room.minutes-action-tracker", "unsupported": []} -->
# meeting-room.minutes-action-tracker: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `2fd067a4d711`, started 2026-12-04T23:10:40 (Europe/Berlin box time)
- cost: USD 0.000493 over 3 model call(s); item B1
- run status: done
- sign-off answers given: chair_12_1=Confirm closure, chair_12_2=Confirm closure, chair_agenda=Confirm agenda
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (read_minutes): verified=true unsupported_figures=[] retried=false
- figure_check_detail (match_replies): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft_agenda): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `read_minutes`

draft-level figure check (not the engine verdict): none

```text
{
  "actions": [
    {
      "id": "12.1",
      "owner": "Contractor",
      "due": "2026-05-11",
      "quote": "Contractor to issue the revised MEWP method statement for Pier 2"
    },
    {
      "id": "12.2",
      "owner": "Engineer",
      "due": "2026-05-18",
      "quote": "Engineer to confirm the pile-cap bolt layout at Pier 2"
    },
    {
      "id": "12.3",
      "owner": "Employer",
      "due": "2026-05-25",
      "quote": "Employer to issue the east berm access dates for June"
    },
    {
      "id": "12.4",
      "owner": "Contractor",
      "due": "2026-06-01",
      "quote": "Contractor to close out NCR-0014 (edge protection on the east berm)"
    }
  ],
  "skipped": [
    {
      "reason": "Discussion item, not listed under Actions: The Contractor noted that river levels would be watched daily."
    }
  ]
}
```

## 2. prompt `match_replies`

draft-level figure check (not the engine verdict): none

```text
{"matches":[{"action_id":"12.1","doc_id":"RCB-EML-0240","completes":true,"quote":"Please find attached the revised MEWP method statement for Pier 2, issued today in response to Action 12.1 of Progress Meeting 12."},{"action_id":"12.2","doc_id":"RCB-LET-0031","completes":true,"quote":"We confirm the pile-cap bolt layout at Pier 2 is as shown on drawing RCB-STR-221 Rev C, in response to Action 12.2."}]}
```

## 3. prompt `draft_agenda`

draft-level figure check (not the engine verdict): none

```text
Meeting RCB-MOM-0012 (2026-05-04). Tracked as of 2026-06-15. Counts (code): 4 actions extracted; 2 closed (1 late); 2 open and overdue (21, 14 days).

- 12.3: Employer - Due: 2026-05-25 - Overdue days: 21 - Employer to issue the east berm access dates for June
- 12.4: Contractor - Due: 2026-06-01 - Overdue days: 14 - Contractor to close out NCR-0014 (edge protection on the east berm)
```
