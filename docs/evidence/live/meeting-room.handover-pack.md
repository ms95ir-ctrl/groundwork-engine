<!-- live-run: {"calls": 4, "cost_usd": 0.000692, "date": "2026-12-04T23:10:29", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "6e6f76594408", "status": "done", "tag": "", "tool_id": "meeting-room.handover-pack", "unsupported": []} -->
# meeting-room.handover-pack: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `6e6f76594408`, started 2026-12-04T23:10:29 (Europe/Berlin box time)
- cost: USD 0.000692 over 4 model call(s); item B1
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
The registers present in DATA.registers and their respective row counts are as follows:

- Early warning: 1 row
- NCR: 1 row
- RFI: 2 rows
- Submittal: 1 row
- Variation proposal: 1 row

A usual register that is absent is the "Issue Register."
```

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): none

```text
Please review the following status mapping for the records provided:

1. Closed
2. Open
3. Pending
4. Pending review

Please note that we have identified some registers that are missing from the file. Additionally, there are package aliases that we find unclear; these require confirmation from the outgoing manager.

Thank you for your attention to these matters. 

Best regards,

[Your Name]  
[Your Position]  
[Date]
```

## 3. prompt `study`

draft-level figure check (not the engine verdict): none

```text
**Open:**
- Early warning: RCB-EW-0003
- NCR: RCB-NCR-0014
- RFI: RCB-RFI-0061, RCB-RFI-0044
- Submittal: RCB-SUB-0077
- Variation proposal: RCB-VOP-0008

**Overdue:**
- None listed.

**Recently Closed:**
- None listed.

**Expected but Not Found:**
- None listed.
```

## 4. prompt `produce`

draft-level figure check (not the engine verdict): none

```text
**Cover Sheet**

Package TW-P2, as of 2026-06-15. Counts (code): 5 open items, of which 3 overdue; 1 pending decision with no due date; 1 expected document not found; 1 recently closed.

**Not Found:**
- As-built sketch of the east berm platform: not found in the file as of 2026-06-15 (source: RCB-A-012-01, package start-up note).

**Open Items:**
- **Open Overdue:**
  1. ID: RCB-NCR-0014
     - Title: Missing edge protection on the east berm
     - Issued: 2026-04-28
     - Due: 2026-05-20
     - Age Days: 48
     - Overdue Days: 26
     - Owner: Contractor, TW-P2
     - Status: Open
     - Register: NCR
     
  2. ID: RCB-RFI-0061
     - Title: MEWP exclusion zone at the east berm
     - Issued: 2026-05-18
     - Due: 2026-06-01
     - Age Days: 28
     - Overdue Days: 14
     - Owner: Engineer
     - Status: Open
     - Register: RFI
     
  3. ID: RCB-SUB-0077
     - Title: Revised MEWP lift plan
     - Issued: 2026-05-22
     - Due: 2026-06-05
     - Age Days: 24
     - Overdue Days: 10
     - Owner: Engineer review
     - Status: Pending review
     - Register: Submittal

- **Open No Due Date:**
  1. ID: RCB-EW-0003
     - Title: River level may cut east berm access
     - Issued: 2026-04-15
     - Age Days: 61
     - Owner: Contractor
     - Status: Open
     - Register: Early warning
     
  2. ID: RCB-VOP-0008
     - Title: Omit soffit scaffold at Pier 2
     - Issued: 2026-05-04
     - Age Days: 42
     - Owner: Engineer
     - Status: Pending
     - Register: Variation proposal

**Recently Closed:**
- ID: RCB-RFI-0044
  - Title: Cofferdam pump discharge point
  - Issued: 2026-04-02
  - Due: 2026-04-16
  - Closed On: 2026-04-15
  - Days Early: 1
  - Owner: Engineer
  - Status: Closed
  - Register: RFI
```
