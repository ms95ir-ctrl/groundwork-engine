<!-- live-run: {"calls": 4, "cost_usd": 0.001289, "date": "2026-12-05T05:56:44", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "ff30abc909b0", "status": "done", "tag": "fallback1", "tool_id": "meeting-room.handover-pack", "unsupported": []} -->
# meeting-room.handover-pack (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `ff30abc909b0`, started 2026-12-05T05:56:44 (Europe/Berlin box time)
- cost: USD 0.001289 over 4 model call(s); item F
- run status: done
- sign-off answers given: outgoing_manager_confirms=Confirm pack
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (produce): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `get_data`

draft-level figure check (not the engine verdict): none

```text
The registers present in DATA.registers are:
- Early warning with 1 row
- NCR with 1 row
- RFI with 2 rows
- Submittal with 1 row
- Variation proposal with 1 row

The usual register that is absent is: not found.
```

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
Based on the provided data, the mapping of each row's status to one model is as follows:

- closed: closed
- open: open
- pending: pending review
- pending review: pending review

No document id or verbatim quote is available as the data does not include any open-item claims. 
No package alias is mentioned in the data.
No dates are provided in the data other than the format YYYY-MM-DD.
```

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

```text
Here are the notes per register:

* Early warning: Open - RCB-EW-0003
* NCR: Open - RCB-NCR-0014
* RFI: Open - RCB-RFI-0061, RCB-RFI-0044
* Submittal: Open - RCB-SUB-0077
* Variation proposal: Open - RCB-VOP-0008 

No overdue, recently closed, or expected but not found items are mentioned in the data.
```

## 4. prompt `produce`

draft-level figure check (not the engine verdict): none

```text
Package TW-P2, as of 2026-06-15. Counts (code): 5 open items, of which 3 overdue; 1 pending decision with no due date; 1 expected document not found; 1 recently closed.

The following open items are listed:

Open items with no due date:
- RCB-EW-0003, "River level may cut east berm access", issued 2026-04-15, status: open
- RCB-VOP-0008, "Omit soffit scaffold at Pier 2", issued 2026-05-04, status: pending

Open overdue items:
- RCB-NCR-0014, "Missing edge protection on the east berm", due 2026-05-20
- RCB-RFI-0061, "MEWP exclusion zone at the east berm", due 2026-06-01
- RCB-SUB-0077, "Revised MEWP lift plan", due 2026-06-05

Recently closed item:
- RCB-RFI-0044, "Cofferdam pump discharge point", closed on 2026-04-15

The following document was not found:
- As-built sketch of the east berm platform, not found in the file as of 2026-06-15, source: RCB-A-012-01, package start-up note.
```
