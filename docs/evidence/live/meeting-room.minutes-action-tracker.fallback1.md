<!-- live-run: {"calls": 3, "cost_usd": 0.001394, "date": "2026-12-05T05:56:47", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "50a345c0b8b6", "status": "done", "tag": "fallback1", "tool_id": "meeting-room.minutes-action-tracker", "unsupported": []} -->
# meeting-room.minutes-action-tracker (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `50a345c0b8b6`, started 2026-12-05T05:56:47 (Europe/Berlin box time)
- cost: USD 0.001394 over 3 model call(s); item F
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

````text
```json
{
  "actions": [
    {"id": "12.1", "owner": "Contractor", "due": "2026-05-11", "quote": "Contractor to issue the revised MEWP method statement for Pier 2 by 2026-05-11."},
    {"id": "12.2", "owner": "Engineer", "due": "2026-05-18", "quote": "Engineer to confirm the pile-cap bolt layout at Pier 2 by 2026-05-18."},
    {"id": "12.3", "owner": "Employer", "due": "2026-05-25", "quote": "Employer to issue the east berm access dates for June by 2026-05-25."},
    {"id": "12.4", "owner": "Contractor", "due": "2026-06-01", "quote": "Contractor to close out NCR-0014 (edge protection on the east berm) by 2026-06-01."}
  ],
  "skipped": [
    {"reason": "No owner and no due date", "text": "The Contractor noted that river levels would be watched daily."}
  ]
}
```
````

## 2. prompt `match_replies`

draft-level figure check (not the engine verdict): none

```text
{"matches": [
{"action_id": "12.1", "doc_id": "RCB-EML-0240", "completes": true, "quote": "Please find attached the revised MEWP method statement for Pier 2, issued today in response to Action 12.1 of Progress Meeting 12."},
{"action_id": "12.2", "doc_id": "RCB-LET-0031", "completes": true, "quote": "We confirm the pile-cap bolt layout at Pier 2 is as shown on drawing RCB-STR-221 Rev C, in response to Action 12.2."},
{"action_id": "12.4", "doc_id": "RCB-NCR-0014", "completes": false, "quote": "RCB-NCR-0014 Edge protection on the east berm, status open, target close 2026-05-20."}
]}
```

## 3. prompt `draft_agenda`

draft-level figure check (not the engine verdict): none

```text
Meeting RCB-MOM-0012 (2026-05-04). Tracked as of 2026-06-15. Counts (code): 4 actions extracted; 2 closed (1 late); 2 open and overdue (21, 14 days).
12.3, Employer, 2026-05-25, 21
12.4, Contractor, 2026-06-01, 14
```
