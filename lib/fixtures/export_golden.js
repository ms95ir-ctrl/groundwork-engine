"use strict";
/* Exports golden fixtures from the JS schedule engine so lib/test_checks.py and lib/test_update.py can prove that
   the Python port gives the same figures from the same inputs. lib/cpm.py and lib/xer.py, when present, are used in the pytest run (calendars are rebuilt from the exported week/exceptions).

   Usage (read-only on the JS side):  node export_golden.js <dir holding the JS sources (update.js, checks.js, util.js, cpm.js, xer.js)> <out.json>
   The helper block (mkXer, task) is copied from test/run.js in the earlier JS tools
   (blob 66074cce8e2573820ef476a636580c35f066067c, lines 10-31). All data are synthetic (project "SYN"). */
const path = require("path"), fs = require("fs");
const dir = path.resolve(process.argv[2]), out = process.argv[3];
const X = require(path.join(dir, "xer.js")), C = require(path.join(dir, "cpm.js")), K = require(path.join(dir, "checks.js")), UP = require(path.join(dir, "update.js"));
const d = s => X.pd(s), iso = X.toISO;

/* ---- copied helper block ---- */
const exc = s => 25569 + d(s);
function clndr(week, holidays) {
  const days = week.map((h, i) => "(0||" + (i + 1) + "()" + (h > 0 ? "((0||0(s|08:00|f|" + String(8 + h).padStart(2, "0") + ":00)()))" : "()") + ")").join("");
  return "(0||CalendarData()((0||DaysOfWeek()(" + days + ")(0||Exceptions()(" + (holidays || []).map((h, i) => "(0||" + i + "(d|" + exc(h) + ")())").join("") + "))))";
}
function mkXer(o) {
  const L = [], T = (n, f, rows) => { L.push("%T\t" + n, "%F\t" + f.join("\t")); for (const r of rows) L.push("%R\t" + f.map(k => r[k] === undefined ? "" : r[k]).join("\t")); };
  L.push("ERMHDR\t23.12\t2026-10-24\tProject\tgw\t\tPM\tEUR");
  if (o.cals !== false) T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], (o.cals || [{ id: 1, name: "5d", week: [0, 8, 8, 8, 8, 8, 0], def: "Y" }]).map(c => ({ clndr_id: c.id, clndr_name: c.name, day_hr_cnt: Math.max(...c.week), week_hr_cnt: c.week.reduce((a, b) => a + b, 0), default_flag: c.def || "N", clndr_data: c.noData ? "" : clndr(c.week, c.hol) })));
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "plan_end_date", "last_recalc_date"], [{ proj_id: 1, proj_short_name: "SYN", clndr_id: 1, plan_start_date: "2026-11-02 08:00", plan_end_date: o.planEnd || "", last_recalc_date: o.dd || "2026-11-02 08:00" }]);
  T("PROJWBS", ["wbs_id", "proj_id", "parent_wbs_id", "wbs_short_name", "wbs_name"], [{ wbs_id: 10, proj_id: 1, parent_wbs_id: "", wbs_short_name: "ROOT", wbs_name: "Root" }]);
  const tf = ["task_id", "proj_id", "wbs_id", "clndr_id", "task_code", "task_name", "task_type", "status_code", "phys_complete_pct", "target_drtn_hr_cnt", "remain_drtn_hr_cnt", "act_start_date", "act_end_date", "cstr_type", "cstr_date"];
  T("TASK", tf, o.tasks.map((k, i) => Object.assign({ task_id: 100 + i, proj_id: 1, wbs_id: 10, clndr_id: 1, task_name: k.code, task_type: "TT_Task", status_code: "TK_NotStart", phys_complete_pct: 0, remain_drtn_hr_cnt: k.target_drtn_hr_cnt }, k)));
  const idx = {}; o.tasks.forEach((k, i) => { idx[k.task_code || k.code] = 100 + i; });
  T("TASKPRED", ["task_pred_id", "task_id", "pred_task_id", "proj_id", "pred_proj_id", "pred_type", "lag_hr_cnt"], (o.preds || []).map((p, i) => ({ task_pred_id: 500 + i, task_id: idx[p[1]], pred_task_id: idx[p[0]], proj_id: 1, pred_proj_id: 1, pred_type: "PR_" + (p[2] || "FS"), lag_hr_cnt: p[3] || 0 })));
  L.push("%E"); return L.join(o.crlf ? "\r\n" : "\n") + "\n";
}
const task = (code, days, extra) => Object.assign({ task_code: code, task_name: code, target_drtn_hr_cnt: days * 8, remain_drtn_hr_cnt: days * 8 }, extra || {});
const model = o => X.toModel(X.parseXER(mkXer(o)), {});

/* ---- serialisation: typed arrays to arrays, non-finite numbers tagged, calendars sampled, Maps and functions dropped ---- */
let CAL_LO = 0, CAL_HI = 0;
const num = v => typeof v === "number" && !isFinite(v) ? { $n: String(v) } : v;
function ser(x, sampleRange) {
  const rep = function (k, v) {
    if (v instanceof Map || typeof v === "function") return undefined;
    if (ArrayBuffer.isView(v)) return Array.from(v, num);
    if (k === "defCal" || k === "cal" || k === "cals") return k === "defCal" ? { lo: sampleRange[0], cnt: Array.from({ length: sampleRange[1] - sampleRange[0] + 1 }, (_, j) => v.cnt(sampleRange[0] + j)) } : undefined;
    return num(v);
  };
  return JSON.parse(JSON.stringify(x, rep));
}
function calInfo(cal) {
  const exc = [];
  if (cal && cal.def && cal.def.exc) for (const [d, h] of cal.def.exc) exc.push([d, h]);
  return { week: Array.from(cal.week), base: cal.base, span: cal.span, hpd: cal.hpd, id: cal.id, name: cal.name, source: cal.source, exc };
}
function dateRange(m, rs) {
  const vals = [m.dataDate, m.mustFinish];
  for (const r of rs) { for (const k of ["es", "ef"]) for (const v of Array.from(r[k] || [])) vals.push(v); vals.push(r.start, r.fin); }
  for (const a of m.acts) { vals.push(a.as, a.af, a.cstr && a.cstr.d, a.stored && a.stored.es, a.stored && a.stored.ef, a.stored && a.stored.tf); }
  const f = vals.filter(v => typeof v === "number" && isFinite(v) && v > 10000 && v < 40000);
  return [Math.min(...f) - 400, Math.max(...f) + 400];
}

const cases = { checks: [], update: [], csv: [], sheet: [] };

/* ---- checks ---- */
function checkCase(name, o, params, ctx, cpt) {
  const m = model(o), r = C.run(m, {}), p = params || {};
  const M = K.compute(m, r, p, ctx || { keyDates: [] });
  const entry = { name, params: p, ctx: ctx || { keyDates: [] } };
  const rs = [r], extra = {};
  if (cpt) { const c = K.criticalPathTest(m, r, p, {}); M.push(c); const path = C.longestPath(r).filter(i => !r.loe[i] && m.acts[i] && m.acts[i].status !== "cp"); if (path.length) { const r2 = C.run(m, { delay: new Map([[path[0], p.cpt_days || 200]]) }); extra.cpt = { delay_run: { fin: r2.fin, error: r2.error || null }, expected: c }; rs.push(r2); } else extra.cpt = { delay_run: null, expected: c }; }
  const range = dateRange(m, rs);
  entry.model = ser(m, range); entry.res = ser(r, range); entry.cal = calInfo(m.defCal); entry.longest = Array.from(C.longestPath(r));
  entry.expected = { propose: ser(K.propose(m, r, ctx || { keyDates: [] }), range), compute: ser(M, range), build: ser(K.build(m, r, M, p, ctx || {}), range) };
  Object.assign(entry, extra); cases.checks.push(entry);
}
const tConn = { tasks: [task("S", 1), task("A", 3), task("B", 3), task("C", 60), task("D", 2), task("E", 2, { cstr_type: "CS_MANDFIN", cstr_date: "2026-12-01 17:00" })], preds: [["S", "A"], ["A", "B", "SS", -8], ["B", "C", "FS", 8], ["C", "D", "FF"], ["S", "E"]] };
checkCase("run.js checks test: leads, lags, rel types, hard constraint, high duration", tConn, {}, { keyDates: [] }, false);
checkCase("run.js critical path test: connected path, cpt_days 50", { tasks: [task("A", 3), task("B", 3)], preds: [["A", "B"]] }, { cpt_days: 50 }, null, true);
const rich = { dd: "2026-11-16 08:00", planEnd: "2027-01-15 17:00", cals: [{ id: 1, name: "5d", week: [0, 8, 8, 8, 8, 8, 0], def: "Y", hol: ["2026-12-24", "2026-12-25"] }],
  tasks: [task("A", 4, { status_code: "TK_Complete", act_start_date: "2026-11-02 08:00", act_end_date: "2026-11-05 17:00", remain_drtn_hr_cnt: 0, phys_complete_pct: 100 }),
    task("B", 10, { status_code: "TK_Active", act_start_date: "2026-11-06 08:00", remain_drtn_hr_cnt: 40, phys_complete_pct: 50 }),
    task("C", 50), task("D", 5, { cstr_type: "CS_MANDSTART", cstr_date: "2026-12-14 08:00" }), task("E", 0, { task_type: "TT_FinMile", task_name: "Completion milestone", cstr_type: "CS_MANDFIN", cstr_date: "2027-01-15 17:00" }),
    task("F", 3, { act_start_date: "2026-11-20 08:00" }), task("G", 70)],
  preds: [["A", "B"], ["B", "C"], ["C", "D", "FS", 16], ["D", "E"], ["A", "F", "SS", -8], ["F", "E", "FF", 24]] };
checkCase("richer: data date, progress, hard constraints, lags, high durations, planned finish", rich, {}, { keyDates: [] }, true);
checkCase("richer with params: soft other hard, contract codes, tight float limit", rich, { thr_float: 1, treat_other_hard: "soft", thr_lag_long: 1, contract_codes: ["E"] }, { keyDates: ["2027-01-15"] }, false);

/* ---- update ---- */
const base = { dd: "2026-11-02 08:00", cals: [{ id: 1, name: "5d", week: [0, 8, 8, 8, 8, 8, 0], def: "Y", hol: ["2026-12-25"] }],
  tasks: [task("A", 5), task("B", 10), task("C", 10), task("D", 8), task("E", 6), task("F", 3), task("KD", 0, { task_type: "TT_FinMile", task_name: "Key date handover" }), task("MS", 0, { task_type: "TT_FinMile", task_name: "Section completion", cstr_type: "CS_MANDFIN", cstr_date: "2026-12-18 17:00" }), task("L", 0, { task_type: "TT_LOE", task_name: "Site management" })],
  preds: [["A", "B"], ["B", "C"], ["A", "D"], ["D", "E"], ["C", "F"], ["E", "F"], ["F", "KD"], ["C", "MS"], ["A", "L"], ["L", "KD"]] };
const upd = { ...base, dd: "2026-11-23 08:00", tasks: [
  task("A", 5, { status_code: "TK_Complete", act_start_date: "2026-11-02 08:00", act_end_date: "2026-11-10 17:00", remain_drtn_hr_cnt: 0, phys_complete_pct: 100 }),
  task("B", 10, { status_code: "TK_Active", act_start_date: "2026-11-11 08:00", remain_drtn_hr_cnt: 56, phys_complete_pct: 30 }),
  task("C", 10), task("D", 8, { status_code: "TK_Active", act_start_date: "2026-11-12 08:00", remain_drtn_hr_cnt: 24, phys_complete_pct: 60 }), task("E", 6, { status_code: "TK_Active", act_start_date: "2026-11-19 08:00", remain_drtn_hr_cnt: 40, phys_complete_pct: 10 }), task("F", 3),
  task("KD", 0, { task_type: "TT_FinMile", task_name: "Key date handover" }), task("MS", 0, { task_type: "TT_FinMile", task_name: "Section completion", cstr_type: "CS_MANDFIN", cstr_date: "2026-12-18 17:00" }), task("L", 0, { task_type: "TT_LOE", task_name: "Site management" }), task("N", 4)],
  preds: base.preds.concat([["E", "N"], ["N", "F"]]) };

function updateCase(name, bo, uo, mode, ps, ctx) {
  const bm = model(bo), um = model(uo);
  const rb = C.run(bm, {}), ru = C.run(um, { mode });
  const p = Object.assign({}, UP.DEF, ps || {});
  const range = dateRange(bm, [rb]); const range2 = dateRange(um, [ru]); const rg = [Math.min(range[0], range2[0]), Math.max(range[1], range2[1])];
  const cmp = UP.compare(bm, um, rb, ru, p), la = UP.lookAhead(um, ru, p), drv = UP.driver(um, ru, cmp), cx = ctx || {};
  cases.update.push({ name, params: p, ctx: cx, base: ser(bm, rg), upd: ser(um, rg), rb: ser(rb, rg), ru: ser(ru, rg), base_cal: calInfo(bm.defCal), upd_cal: calInfo(um.defCal), longest_ru: Array.from(C.longestPath(ru)),
    expected: { propose: ser(UP.propose(bm, um, cx), rg), lookAhead: la, compare: ser(cmp, rg), driver: ser(drv, rg), keyRows: ser(UP.keyRows(bm, um, rb, ru, cx), rg), build: ser(UP.build(bm, um, rb, ru, cmp, la, drv, p, cx), rg) } });
}
updateCase("monthly update: slip, progress, out of sequence, new task, milestones", base, upd, "retained", {}, {});
updateCase("same with a 6-week look-ahead and a critical threshold of 5 days", base, upd, "retained", { lookahead_weeks: 6, critical_thr: 5 }, {});
updateCase("key dates named in project meta", base, upd, "retained", {}, { keyInfo: { dates: [{ name: "Handover", date: "2027-01-08" }, { name: "Section 1", date: "2026-12-18" }], milestones: { "Handover": "KD", "Section 1": "MS" } } });
const noPin = o => ({ ...o, tasks: o.tasks.map(k => k.task_code === "MS" ? task("MS", 0, { task_type: "TT_FinMile", task_name: "Section completion" }) : k) });
updateCase("real slip: no pinned milestone, key dates at risk and late", noPin(base), noPin(upd), "retained", {}, { keyInfo: { dates: [{ name: "Handover", date: "2027-01-08" }, { name: "Section 1", date: "2026-12-18" }], milestones: { "Handover": "KD", "Section 1": "MS" } } });
updateCase("real slip, override logic, 2-week look-ahead", noPin(base), noPin(upd), "override", { lookahead_weeks: 2 }, {});
updateCase("update equals baseline", base, base, "retained", {}, {});

/* ---- csv + sheet ---- */
const csvs = ["id,pct,actual start,actual finish,remaining\nA,100,2026-11-02,2026-11-06,0\nB,40,2026-11-09,,30\nZZ,10,,,\n", "\ufeffActivity;Percent complete;Start\r\nC;25;11-Nov-26\r\nD;100\r\n\r\n", "name,pct\nA,5\n", "", "id\n\"A,1\",\nB\n", "code\tpercent\tfinish\nA\t12abc\t03.11.2026\nB\t\t\n"];
for (const t of csvs) cases.csv.push({ text: t, expected: ser(UP.parseCSV(t), [0, 0]) });
{
  const um = model(upd), ru = C.run(um, {}); const rng = dateRange(um, [ru]);
  const sheet = UP.parseCSV("id,pct,actual start,actual finish,remaining\nC,40,2026-11-23,,20\nE,100,2026-11-16,2026-11-20,0\nF,0\nB,,2026-11-11,,\nQQ,5,,,\nD,100\n");
  const ap = UP.applySheet(um, sheet.rows, d("2026-11-23"));
  cases.sheet.push({ name: "apply sheet to the update model", model: ser(um, rng), cal: calInfo(um.defCal), rows: sheet.rows, dataDate: d("2026-11-23"), expected: { matched: ap.matched, unmatched: ap.unmatched, applied: ap.applied, acts: ser(ap.model.acts, rng), oosList: ap.model.oosList, dataDate: ap.model.dataDate, byCodeKeys: Array.from(ap.model.byCode.keys()) } });
}
fs.writeFileSync(out, JSON.stringify(cases));
console.log("checks", cases.checks.length, "update", cases.update.length, "csv", cases.csv.length, "sheet", cases.sheet.length);
