<!-- live-run: {"calls": 4, "cost_usd": 0.000664, "date": "2026-12-04T23:09:18", "error": "", "item": "B1", "live_ok": true, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "run_id": "309fbd5c40af", "status": "done", "tag": "", "tool_id": "buyer.procurement-schedule", "unsupported": []} -->
# buyer.procurement-schedule: agent draft(s)

- model: `openrouter/openai/gpt-4o-mini` (live), run `309fbd5c40af`, started 2026-12-04T23:09:18 (Europe/Berlin box time)
- cost: USD 0.000664 over 4 model call(s); item B1
- run status: done
- sign-off answers given: signoff=confirm
- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): none
- Figure check: clean
- unsupported_figures: none
- figure_check_detail (get-data): verified=true unsupported_figures=[] retried=false
- figure_check_detail (normalise): verified=true unsupported_figures=[] retried=false
- figure_check_detail (study): verified=true unsupported_figures=[] retried=false
- figure_check_detail (check): verified=true unsupported_figures=[] retried=false

Synthetic data only. A model drafted this wording; every figure and date comes from code. Not a legal or contractual statement.

## 1. prompt `procurement-schedule.get-data`

draft-level figure check (not the engine verdict): none

```text
I have been provided with the following packages, including their programme activity and need-by date:

1. Package: LV switchboard
   - Activity: Install LV switchboard
   - Need-by date: 2027-03-15
   - Lead time: Confirmed

2. Package: Facade panels
   - Activity: Start facade install
   - Need-by date: 2027-02-02
   - Lead time: Confirmed

3. Package: Timber door sets
   - Activity: First-fix door hanging (level 1)
   - Need-by date: 2027-02-01
   - Lead time: Assumed

Please sign off below to acknowledge your review of the above information. 

____________________  
[Your Name]  
[Date]  
```

## 2. prompt `procurement-schedule.normalise`

draft-level figure check (not the engine verdict): none

```text
I confirm that each package has five whole-number lead times (design, submittal, fabrication, delivery, float) in calendar days and a confirmed or assumed flag. 

**Packages for review:**

1. **LV switchboard (PKG-EL-01)**: All lead times are present and confirmed.
2. **Facade panels (PKG-FC-01)**: All lead times are present and confirmed.
3. **Timber door sets (PKG-DR-01)**: The design days lead time is missing (recorded as 0).

Please review the Timber door sets package for the missing design days leg.
```

## 3. prompt `procurement-schedule.study`

draft-level figure check (not the engine verdict): none

```text
**Procurement Lead Notes:**

- **Unconfirmed Lead Times:** PKG-DR-01
- **Packages with No Design Release Leg:** PKG-DR-01
- **Long-Lead Packages:** None reported.
```

## 4. prompt `procurement-schedule.check`

draft-level figure check (not the engine verdict): none

```text
I confirm that I have reviewed the computed rows and have verified the following:

1. Every date is present with no blanks.
2. Unconfirmed lead times have been labelled as "assumed."
3. A programme change means a re-run, not a hand edit.

The specific dates referenced in the data are:

- Design Release by for Facade panels: 2026-09-22
- Latest Dispatch for Facade panels: 2027-01-12
- Latest Fabrication Start for Facade panels: 2026-11-03
- Latest On-site for Facade panels: 2027-01-26
- Need by for Facade panels: 2027-02-02
- Order by for Facade panels: 2026-10-13

- Design Release by for Timber door sets: 2027-01-03
- Latest Dispatch for Timber door sets: 2027-01-24
- Latest Fabrication Start for Timber door sets: 2027-01-10
- Latest On-site for Timber door sets: 2027-01-29
- Need by for Timber door sets: 2027-02-01
- Order by for Timber door sets: 2027-01-03

- Design Release by for LV switchboard: 2026-12-26
- Latest Dispatch for LV switchboard: 2027-03-03
- Latest Fabrication Start for LV switchboard: 2027-01-20
- Latest On-site for LV switchboard: 2027-03-10
- Need by for LV switchboard: 2027-03-15
- Order by for LV switchboard: 2027-01-05

By signing below, I acknowledge the accuracy of the review based on the provided data.

___________________________  
[Your Name]  
[Date]  
```
