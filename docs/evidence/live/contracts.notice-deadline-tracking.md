<!-- live-run: {"calls": 5, "cost_usd": 0.000991, "date": "2026-12-04T23:09:57", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "8a660da8188c", "status": "done", "tag": "", "tool_id": "contracts.notice-deadline-tracking", "unsupported": ["2026-01-01"]} -->
# contracts.notice-deadline-tracking: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `8a660da8188c`, started 2026-12-04T23:09:57 (Europe/Berlin box time)
- cost: USD 0.000991 over 5 model call(s); item B1
- run status: done
- sign-off answers given: confirm_awareness=confirm, decision=send
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 2026-01-01
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get_data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=true
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (produce): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `gather`

draft-level figure check (not the engine verdict): none

````text
```json
{
    "files": ["C-061"],
    "rule_packs_loaded": ["FIDIC-2017-20.2-lab-v1", "JCT-SBC-2.27-lab-v1", "NEC4-ECC-61.3-lab-v1", "VOB-B-2016-para6-lab-v1"],
    "notices_already_sent": [],
    "desk_date": "2026-03-20",
    "timezone": ""
}
```
````

## 2. prompt `normalise`

draft-level figure check (not the engine verdict): 2026-01-01

```text
{
  "desk_date": "2026-01-01",
  "timezone": "UTC",
  "example_dates": ["2026-01-01", "2026-01-06", "2026-03-03", "2026-03-10", "2026-03-18"],
  "events": [
    {
      "event_id": "EV-01",
      "description": "Late access to the west bank",
      "awareness_date": "2026-03-03",
      "awareness_stated_in": "C-061 (2026-03-03)",
      "rule_pack": "FIDIC-2017-20.2-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-02",
      "description": "Unforeseen ground at pit 3",
      "awareness_date": "2026-01-06",
      "awareness_stated_in": "SITE-017 (2026-01-06)",
      "rule_pack": "NEC4-ECC-61.3-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-03",
      "description": "Missing client setting-out for the east wing wall",
      "awareness_date": "2026-03-18",
      "awareness_stated_in": "C-070 (2026-03-18)",
      "rule_pack": "VOB-B-2016-para6-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-04",
      "description": "Delayed issue of the parapet drawing",
      "awareness_date": "2026-03-10",
      "awareness_stated_in": "MOM-018 item 3.1 (2026-03-10)",
      "rule_pack": "JCT-SBC-2.27-lab-v1",
      "notice_already_sent": "no"
    }
  ]
}
```

## 3. prompt `normalise`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "desk_date": "",
  "timezone": "",
  "example_dates": "",
  "events": [
    {
      "event_id": "EV-01",
      "description": "Late access to the west bank",
      "awareness_date": "2026-03-03",
      "awareness_stated_in": "C-061 (2026-03-03)",
      "rule_pack": "FIDIC-2017-20.2-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-02",
      "description": "Unforeseen ground at pit 3",
      "awareness_date": "2026-01-06",
      "awareness_stated_in": "SITE-017 (2026-01-06)",
      "rule_pack": "NEC4-ECC-61.3-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-03",
      "description": "Missing client setting-out for the east wing wall",
      "awareness_date": "2026-03-18",
      "awareness_stated_in": "C-070 (2026-03-18)",
      "rule_pack": "VOB-B-2016-para6-lab-v1",
      "notice_already_sent": "no"
    },
    {
      "event_id": "EV-04",
      "description": "Delayed issue of the parapet drawing",
      "awareness_date": "2026-03-10",
      "awareness_stated_in": "MOM-018 item 3.1 (2026-03-10)",
      "rule_pack": "JCT-SBC-2.27-lab-v1",
      "notice_already_sent": "no"
    }
  ]
}
```
````

## 4. prompt `study`

draft-level figure check (not the engine verdict): none

````text
```json
{
  "clocks_to_run": [
    {
      "event_id": "EV-01",
      "clocks": ["notice|particulars|no_fixed_day_count"]
    },
    {
      "event_id": "EV-02",
      "clocks": ["notice|particulars|no_fixed_day_count"]
    },
    {
      "event_id": "EV-03",
      "clocks": ["notice|particulars|no_fixed_day_count"]
    },
    {
      "event_id": "EV-04",
      "clocks": ["notice|particulars|no_fixed_day_count"]
    }
  ]
}
```
````

## 5. prompt `draft_notice`

draft-level figure check (not the engine verdict): none

```text
Draft notice | not sent

Event: Late access to the west bank  
Source: C-061 (2026-03-03)  
Stated awareness date: 20 March 2026  
Coded deadline: 31 March 2026  
Slack: 11 calendar days remaining  

This figure is an aid. It is not a legal determination.

This notice is issued only if the director decides to send it.
```
