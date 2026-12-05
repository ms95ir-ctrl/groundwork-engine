<!-- live-run: {"calls": 2, "cost_usd": 0.000952, "date": "2026-12-05T05:57:12", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "d455770e2b73", "status": "done", "tag": "fallback1", "tool_id": "site-gate.daily-site-report", "unsupported": []} -->
# site-gate.daily-site-report (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `d455770e2b73`, started 2026-12-05T05:57:12 (Europe/Berlin box time)
- cost: USD 0.000952 over 2 model call(s); item F
- run status: done
- sign-off answers given: signoff=sign
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (draft): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `daily_study`

draft-level figure check (not the engine verdict): none

```text
Here are five short questions a site manager should ask before signing:
1. Is N-D16-01 from Lukas Weber complete?
2. Is the duplicate N-D16-02-DUP from Samir Haddad necessary?
3. Was N-D16-02 sent by Samir Haddad on the correct date?
4. Are there any issues with the 17 minutes later notation for N-D16-02-DUP?
5. Has N-D16-03 from Yusuf Mansour been reviewed?
```

## 2. prompt `daily_flags`

draft-level figure check (not the engine verdict): none

```text
This report is a contemporary site record, not a written hindrance notice or a Notice of Claim, as a researched summary of public sources, not law. 

The flags are as follows: 
- The "headcount_match" flag is an info flag indicating the headcount sheet matches the notes, both showing 30 people and 240 hours.
- The "duplicate_note" flag is an info flag indicating this report is a duplicate of N-D16-02, with the same author and figures, sent 17 minutes later.
- The "weather_two_readings" flag is a low severity flag showing two different weather readings: 28 °C at 14:00 at Shaft 4 compound station and 34 °C at 13:00 at Column A1, which were not averaged.
- The "weather_unlabelled" flag is an info flag indicating a weather reading was shown as stated by the foreman, not as a measured reading, for N-D16-03.
- The "delivery_order_unchecked" flag is an info flag indicating that DN-4418, a delivery order, was not checked due to no purchase-order register being available in this demo.
- The "not_a_notice" flag is an info flag reiterating this report is not a formal notice, as it is a contemporary site record.
- The "idle_delay_match" flag is an info flag indicating the delay hours, 4 hours, match the idle plant hours, also 4 hours, which were totalled separately.
```
