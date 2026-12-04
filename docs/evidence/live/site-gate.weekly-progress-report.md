<!-- live-run: {"calls": 2, "cost_usd": 0.000381, "date": "2026-12-04T23:11:40", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "ed1cd6e09684", "status": "done", "tag": "", "tool_id": "site-gate.weekly-progress-report", "unsupported": ["14", "17"]} -->
# site-gate.weekly-progress-report: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `ed1cd6e09684`, started 2026-12-04T23:11:40 (Europe/Berlin box time)
- cost: USD 0.000381 over 2 model call(s); item B1
- run status: done
- sign-off answers given: signoff=issue
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 14, 17
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `weekly_study`

draft-level figure check (not the engine verdict): none

```text
Subject: Daily Site Reporting Questions

Dear Project Manager,

I hope this message finds you well. I have reviewed the daily reporting data and have a few questions for clarification:

1. There are 5 daily rows recorded. Are there any unsigned or missing days that need to be addressed?
2. I noticed that there are activities on the dailies that may not be included in the plan. Could you please confirm if there were any additional activities undertaken?
3. There are 3 plan items listed, but I would like to verify if there are any plan items with no work reported.

Thank you for your attention to these matters. I look forward to your response.

Best regards,

[Your Name]  
Daily Site Reporting Agent
```

## 2. prompt `weekly_issues`

draft-level figure check (not the engine verdict): 14, 17

```text
**Issues Paragraph:**

During the reporting week, several delays have influenced project progress. The total delay hours recorded are 10, with notable instances including 1 hour on June 14 due to a mobile crane idling while waiting on rebar at Bauhof Nord, 4 hours on June 16 caused by a MTBM idle for 2 hours waiting on segments and a pump idling for 2 hours due to a late mixer at Al-Nahr, 3 hours on June 17 for MTBM idling in wind at Al-Nahr, and 2 hours on June 18 for a pump idling again due to a late mixer at Al-Nahr. The plant idle hours correspond to the delay hours, with both totalling 10 hours this week. 

It is reported that the project is currently behind plan, with pipe jacking at 49.2 meters completed, which is 98.4% of the planned 50.0 meters. The data presented in this report is derived from signed daily records and should not be construed as a written hindrance notice or a Notice of Claim, aligning with researched summaries and insights rather than legal interpretations.
```
