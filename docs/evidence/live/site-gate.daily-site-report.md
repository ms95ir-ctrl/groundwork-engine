<!-- live-run: {"calls": 2, "cost_usd": 0.000423, "date": "2026-12-04T23:11:29", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "fb38efc978a5", "status": "done", "tag": "", "tool_id": "site-gate.daily-site-report", "unsupported": []} -->
# site-gate.daily-site-report: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `fb38efc978a5`, started 2026-12-04T23:11:29 (Europe/Berlin box time)
- cost: USD 0.000423 over 2 model call(s); item B1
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
1. Are all relevant notes from 2027-06-16 accounted for, including N-D16-01, N-D16-02, and N-D16-03?
2. Have you reviewed the duplicate note N-D16-02-DUP sent by Samir Haddad 17 minutes later than the original?
3. Is there a clear distinction between the notes authored by Samir Haddad and Yusuf Mansour?
4. Are there any missing details regarding the parties involved in the notes from Al-Nahr Civil LLC and Bauhof Nord GmbH?
5. Have all notes been properly associated with the correct timestamps for the date of 2027-06-16?
```

## 2. prompt `daily_flags`

draft-level figure check (not the engine verdict): none

```text
This report is a contemporary site record and not a written hindrance notice or a Notice of Claim. It is a researched summary of public sources, not law.

1. **Headcount sheet matches notes**: This flag indicates that the headcount sheet lists 30 people working for a total of 240 hours, which aligns with the notes recorded.
   
2. **N-D16-02-DUP ignored as duplicate**: This flag indicates that this report is a duplicate of N-D16-02, authored by the same individual and sent 17 minutes later.

3. **Two weather readings, different places and times**: This flag highlights that there were two distinct weather readings: 28 °C at 14:00 from Shaft 4 compound station and 34 °C at 13:00 from Column A1, without averaging the values.

4. **Weather reading has no labelled source**: This flag notes that the weather included in N-D16-03 is presented as reported by the foreman and lacks an official measured reading.

5. **DN-4418: order not checked**: This flag signifies that the delivery order DN-4418 was not checked because there was no purchase-order register available in this demonstration.

6. **Delay present; this report is not a formal notice**: This flag clarifies that the report documents a delay, framing it as a contemporary site record rather than a formal hindrance notice or a Notice of Claim.

7. **Delay hours match idle plant hours**: This flag confirms that the reported delay hours of 4 hours correspond with the idle plant hours, totaling separately and not enforced to be equal.
```
