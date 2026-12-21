<!-- live-run: {"calls": 4, "cost_usd": 0.001631, "date": "2026-12-05T05:56:08", "error": "", "item": "F", "live_ok": true, "mode": "live", "model": "openrouter/meta-llama/llama-3.3-70b-instruct", "run_id": "faea9789f491", "status": "done", "tag": "fallback1", "tool_id": "buyer.procurement-schedule", "unsupported": []} -->
# buyer.procurement-schedule (fallback1): agent draft(s)

- model: `openrouter/meta-llama/llama-3.3-70b-instruct` (live), run `faea9789f491`, started 2026-12-05T05:56:08 (Europe/Berlin box time)
- cost: USD 0.001631 over 4 model call(s); item F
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
Based on the provided DATA, the packages with their programme activity and need-by date are:

1. Package PKG-EL-01: "Install LV switchboard", need-by date "2027-03-15", lead time confirmed: yes
2. Package PKG-FC-01: "Start facade install", need-by date "2027-02-02", lead time confirmed: yes
3. Package PKG-DR-01: "First-fix door hanging (level 1)", need-by date "2027-02-01", lead time confirmed: no 

The lead times for packages PKG-EL-01 and PKG-FC-01 are confirmed, while the lead time for package PKG-DR-01 is assumed.
```

## 2. prompt `procurement-schedule.normalise`

draft-level figure check (not the engine verdict): none

```text
Each package has the following lead times in calendar days:

1. LV switchboard (PKG-EL-01): 
   - design: 10
   - submittal: 15
   - fabrication: 42
   - delivery: 7
   - float: 5
   Leads confirmed: yes

2. Facade panels (PKG-FC-01): 
   - design: 21
   - submittal: 21
   - fabrication: 70
   - delivery: 14
   - float: 7
   Leads confirmed: yes

3. Timber door sets (PKG-DR-01): 
   - design: 0
   - submittal: 7
   - fabrication: 14
   - delivery: 5
   - float: 3
   Leads confirmed: no

The package "Timber door sets" (PKG-DR-01) has a design lead time of 0, which looks wrong.
```

## 3. prompt `procurement-schedule.study`

draft-level figure check (not the engine verdict): none

```text
Notes for the procurement lead:

- The following package has an unconfirmed lead time: PKG-DR-01.
- The package with no design release leg is: PKG-DR-01.
- No information is provided to determine long-lead packages.
```

## 4. prompt `procurement-schedule.check`

draft-level figure check (not the engine verdict): none

```text
I, [Name], acknowledge that I have reviewed the provided data and confirm the following dates:

* For "PKG-FC-01", the design release by date is 2026-09-22, the latest dispatch date is 2027-01-12, the latest fabrication start date is 2026-11-03, and the latest on-site date is 2027-01-26.
* For "PKG-DR-01", the design release by date is 2027-01-03, the latest dispatch date is 2027-01-24, the latest fabrication start date is 2027-01-10, and the latest on-site date is 2027-01-29.
* For "PKG-EL-01", the design release by date is 2026-12-26, the latest dispatch date is 2027-03-03, the latest fabrication start date is 2027-01-20, and the latest on-site date is 2027-03-10.

I understand that any changes to the programme will require a re-run, not a hand edit, and that unconfirmed lead times are still labelled as assumed. 

Signed, 
[Name]
```
