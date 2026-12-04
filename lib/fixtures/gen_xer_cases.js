"use strict";
// Captures expected values from the ORIGINAL JS (xer.js + cpm.js, byte-identical to main) for synthetic XER inputs.
// All inputs are synthetic / fictional (Northgate Pumping Station and generic A/B/C activities). No real project data.
const fs = require("fs");
const src = fs.readFileSync(__dirname + "/run.js", "utf8").split("\n");
const X = require("./xer.js"), C = require("./cpm.js");
const iso = X.toISO, d = s => X.pd(s);
const prelude = src.slice(6, 32).join("\n");
eval(prelude.replace(/const iso = X.toISO, d = s => X.pd\(s\);/, "").replace('plan_start_date: "2026-11-02 08:00"', 'plan_start_date: (o.ps || "2026-11-02") + " 08:00"').replace('o.dd || "2026-11-02 08:00"', 'o.dd || ((o.ps || "2026-11-02") + " 08:00")') + "; globalThis.mkXer = mkXer; globalThis.task = task; globalThis.clndrF = clndr;");

const cases = [];
const add = (name, text, mopts) => cases.push({ name, xer: text, mopts: mopts || {} });
const wk5 = [0, 8, 8, 8, 8, 8, 0], wk7 = [8, 8, 8, 8, 8, 8, 8];
// -- cases built with the test file's own XER builder (same inputs as the xer.js tests of run.js)
add("basic_chain", mkXer({ tasks: [task("A", 2), task("B", 3)], preds: [["A", "B"]] }));
add("crlf_bom", "\ufeff" + mkXer({ crlf: true, tasks: [task("A", 2)] }).replace(/\t\n|\t\r\n/g, "\r\n"));
add("short_rows", "ERMHDR\t1\r\n%T\tTASK\r\n%F\ta\tb\tc\r\n%R\t1\r\n%E\r\n");
add("clndr_holiday", mkXer({ cals: [{ id: 1, name: "5d", week: [0, 8, 8, 8, 8, 4, 0], def: "Y", hol: ["2026-11-09"] }], tasks: [task("A", 5), task("B", 2)], preds: [["A", "B"]] }));
add("calendar_no_data", mkXer({ cals: [{ id: 1, name: "noData", week: wk5, def: "Y", noData: true }], tasks: [task("A", 1)] }));
add("no_calendars", mkXer({ cals: false, tasks: [task("A", 1)] }));
add("missing_task_calendar", mkXer({ tasks: [task("A", 1, { clndr_id: 99 })] }));
add("wbs_loe_9h", mkXer({ cals: [{ id: 1, name: "9h", week: [0, 9, 9, 9, 9, 9, 0], def: "Y" }], tasks: [task("W", 0, { task_type: "TT_WBS" }), task("L", 10, { task_type: "TT_LOE" }), task("A", 0, { target_drtn_hr_cnt: 90, remain_drtn_hr_cnt: 90 })] }));
add("status_conflict", mkXer({ tasks: [task("A", 2, { status_code: "TK_Active", act_start_date: "2026-11-02 08:00", act_end_date: "2026-11-03 17:00" }), task("B", 2, { status_code: "" })] }));
add("duplicates_neg_lag", mkXer({ tasks: [task("A", 1), task("A", 1), task("B", 1)], preds: [["A", "B", "FS", -8]] }));
add("oos_after_dd", mkXer({ dd: "2026-11-05 08:00", tasks: [task("A", 5), task("B", 3, { status_code: "TK_Active", act_start_date: "2026-11-03 08:00", remain_drtn_hr_cnt: 16 }), task("C", 1, { status_code: "TK_Complete", act_start_date: "2026-11-09 08:00", act_end_date: "2026-11-09 17:00", remain_drtn_hr_cnt: 0 })], preds: [["A", "B"]] }));
add("constraint_codes", mkXer({ tasks: [task("A", 1, { cstr_type: "CS_MSOA", cstr_date: "2026-11-10 08:00" }), task("B", 1, { cstr_type: "CS_WEIRD", cstr_date: "2026-11-10 08:00" })] }));
add("two_calendars_7d", mkXer({ cals: [{ id: 1, name: "5d", week: wk5, def: "Y" }, { id: 2, name: "7d", week: wk7 }], tasks: [task("A", 3), task("B", 4, { clndr_id: 2 }), task("C", 1)], preds: [["A", "B"], ["B", "C"]] }));
add("milestones_loe", mkXer({ tasks: [task("A", 2), task("M", 0, { task_type: "TT_Mile" }), task("F", 0, { task_type: "TT_FinMile" }), task("L", 1, { task_type: "TT_LOE" }), task("B", 1)], preds: [["A", "M"], ["M", "F"], ["F", "B"], ["A", "L", "SS"]] }));
add("progress_ip", mkXer({ dd: "2026-11-09 08:00", tasks: [task("A", 5), task("B", 4, { status_code: "TK_Active", act_start_date: "2026-11-03 08:00", remain_drtn_hr_cnt: 16 }), task("P", 2, { status_code: "TK_Complete", act_start_date: "2026-11-02 08:00", act_end_date: "2026-11-03 17:00", remain_drtn_hr_cnt: 0, phys_complete_pct: 100 })], preds: [["A", "B"], ["P", "A"]] }));
add("data_date_midday", mkXer({ dd: "2026-11-09 12:00", tasks: [task("B", 4, { status_code: "TK_Active", act_start_date: "2026-11-03 08:00", remain_drtn_hr_cnt: 16 })] }));
add("force_hours", mkXer({ cals: [{ id: 1, name: "6d", week: [0, 8, 8, 8, 8, 8, 8], def: "Y" }], tasks: [task("A", 7)] }), { forceHours: true });
add("force_hours_uae", mkXer({ cals: [{ id: 1, name: "6d", week: [8, 8, 8, 8, 8, 0, 8], def: "Y" }], tasks: [task("A", 7)] }), { forceHours: true, region: "uae" });
add("lag_not_whole_day", mkXer({ tasks: [task("A", 2), task("B", 2)], preds: [["A", "B", "FS", 12]] }));
add("oos_tolerance_0", mkXer({ dd: "2026-11-05 08:00", tasks: [task("A", 5), task("B", 3, { status_code: "TK_Active", act_start_date: "2026-11-03 08:00", remain_drtn_hr_cnt: 16 })], preds: [["A", "B"]] }), { oosTolerance: 0 });
// -- hand-written XER text: other date formats, restart_date, resources, activity codes, two projects, unknown relationship type
const T = (n, f, rows) => ["%T\t" + n, "%F\t" + f.join("\t")].concat(rows.map(r => "%R\t" + r.join("\t")));
const xer = (...blocks) => ["ERMHDR\t23.12\t2026-10-24\tProject\tgw\t\tPM\tEUR"].concat(...blocks, ["%E"]).join("\n") + "\n";
const cal = (id, week, hol) => [id, "Std " + id, 8, 40, id === 1 ? "Y" : "N", clndrF(week, hol || [])];
add("date_formats_two_projects", xer(
  T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [cal(1, wk5, ["2026-12-25"])]),
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "plan_end_date", "last_recalc_date", "project_flag"], [[1, "ALPHA", 1, "02-Nov-26 08:00", "", "09.11.2026 08:00", "N"], [2, "BETA", 1, "2026-11-02 08:00", "", "2026-11-02 08:00", "Y"]]),
  T("PROJWBS", ["wbs_id", "proj_id", "parent_wbs_id", "wbs_short_name", "wbs_name"], [[10, 1, "", "R1", "Root one"], [20, 2, "", "R2", "Root two"], [21, 2, 20, "SUB", "Sub package"]]),
  T("TASK", ["task_id", "proj_id", "wbs_id", "clndr_id", "task_code", "task_name", "task_type", "status_code", "target_drtn_hr_cnt", "remain_drtn_hr_cnt", "act_start_date", "act_end_date", "restart_date", "early_start_date", "early_end_date"], [
    [1, 1, 10, 1, "X1", "Excavation", "TT_Task", "TK_NotStart", 24, 24, "", "", "", "", ""],
    [2, 2, 21, 1, "Y1", "Piles", "TT_Task", "TK_Active", 40, 16, "2026-11-02 08:00", "", "2026-11-03 08:00", "2026-11-03 08:00", "2026-11-04 17:00"],
    [3, 2, 21, 1, "Y2", "Caps", "TT_Task", "TK_NotStart", 16, 16, "", "", "", "2026-11-05 08:00", "2026-11-06 17:00"]]),
  T("TASKPRED", ["task_pred_id", "task_id", "pred_task_id", "proj_id", "pred_proj_id", "pred_type", "lag_hr_cnt"], [[1, 3, 2, 2, 2, "PR_FS", 0], [2, 3, 2, 2, 2, "PR_XX", 0], [3, 3, 3, 2, 2, "PR_FS", 0], [4, 3, 99, 2, 2, "PR_FS", 0]]),
  T("RSRC", ["rsrc_id", "rsrc_short_name", "rsrc_name"], [[7, "CRW", "Piling crew"]]),
  T("TASKRSRC", ["taskrsrc_id", "task_id", "rsrc_id"], [[1, 2, 7]]),
  T("ACTVCODE", ["actv_code_id", "short_name", "actv_code_name"], [[5, "CIV", "Civils"]]),
  T("TASKACTV", ["task_id", "actv_code_id"], [[2, 5]])));
add("date_formats_project_selected", xer(
  T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [cal(1, wk5)]),
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "last_recalc_date", "project_flag"], [[1, "ALPHA", 1, "02-Nov-26 08:00", "09.11.2026 08:00", "N"], [2, "BETA", 1, "2026-11-02 08:00", "2026-11-02 08:00", "Y"]]),
  T("TASK", ["task_id", "proj_id", "clndr_id", "task_code", "target_drtn_hr_cnt", "remain_drtn_hr_cnt"], [[1, 1, 1, "X1", 24, 24], [2, 2, 1, "Y1", 16, 16]])), { projId: "1" });
add("restart_same_day", xer(
  T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [cal(1, wk5)]),
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "last_recalc_date"], [[1, "ALPHA", 1, "2026-11-02 08:00", "2026-11-05 08:00"]]),
  T("TASK", ["task_id", "proj_id", "clndr_id", "task_code", "status_code", "target_drtn_hr_cnt", "remain_drtn_hr_cnt", "act_start_date", "restart_date"], [[1, 1, 1, "B", "TK_Active", 40, 16, "2026-11-02 08:00", "2026-11-05 08:00"]])));
add("no_data_date", xer(
  T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [cal(1, wk5)]),
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date"], [[1, "ALPHA", 1, "2026-11-02 08:00"]]),
  T("TASK", ["task_id", "proj_id", "clndr_id", "task_code", "status_code", "target_drtn_hr_cnt", "act_start_date", "act_end_date"], [[1, 1, 1, "A", "TK_Complete", 16, "2026-11-02 08:00", "2026-11-03 17:00"], [2, 1, 1, "B", "TK_NotStart", 16, "", ""]])));
add("calendar_two_shifts_exceptions", xer(
  T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [[1, "Shifts", "", 40, "Y", clndrF([0, 10, 10, 10, 10, 10, 0], ["2026-11-11", "2026-11-12"])], [2, "Fallback7", 8, 56, "N", ""], [10, "Late", 8, 40, "N", clndrF(wk7, [])]]),
  T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "last_recalc_date"], [[1, "ALPHA", 1, "2026-11-02 08:00", "2026-11-02 08:00"]]),
  T("TASK", ["task_id", "proj_id", "clndr_id", "task_code", "target_drtn_hr_cnt", "remain_drtn_hr_cnt"], [[1, 1, 1, "A", 40, 40], [2, 1, 2, "B", 24, 24], [3, 1, 10, "C", 8, 8]]),
  T("TASKPRED", ["task_pred_id", "task_id", "pred_task_id", "proj_id", "pred_proj_id", "pred_type", "lag_hr_cnt"], [[1, 2, 1, 1, 1, "PR_FS", 20], [2, 3, 2, 1, 1, "PR_SS", 8]])));
// Northgate Pumping Station: the planner's quality-check demo network as XER (fictional). Same network as the demo CSV.
const NG = (() => {
  const tk = [["A001", "Site establishment", 5], ["A002", "Excavate wet well", 8], ["A003", "Drive piles", 10], ["A004", "Cast pile caps", 6], ["A005", "Inlet chamber walls", 60], ["A006", "Outlet chamber walls", 8], ["A007", "Install inlet MEICA", 6], ["A008", "Install outlet MEICA", 4], ["A009", "Cast wet well roof", 5], ["A010", "Electrical and ICA", 8, "CS_MANDSTART", "2026-07-13"], ["A011", "Testing and commissioning", 5], ["A013", "Landscaping and make-good", 6], ["A014", "Perimeter land drainage", 4], ["A015", "ICA supplier design", 15], ["MS12", "Sectional completion", 0, "CS_MEOB", "2026-05-29"]];
  const pr = [["A001", "A002"], ["A002", "A003"], ["A003", "A004"], ["A004", "A005"], ["A004", "A006", "FS", 240], ["A005", "A007", "SS", -16], ["A006", "A008"], ["A005", "A009"], ["A006", "A009"], ["A007", "A010"], ["A008", "A010"], ["A009", "A010"], ["A010", "A011"], ["A011", "MS12"], ["A001", "A013"], ["A013", "MS12"], ["A001", "A015"]];
  const id = c => 100 + tk.findIndex(t => t[0] === c);
  return xer(
    T("CALENDAR", ["clndr_id", "clndr_name", "day_hr_cnt", "week_hr_cnt", "default_flag", "clndr_data"], [[1, "Mon-Fri", 8, 40, "Y", clndrF(wk5, [])]]),
    T("PROJECT", ["proj_id", "proj_short_name", "clndr_id", "plan_start_date", "plan_end_date", "last_recalc_date", "project_flag"], [[1, "NORTHGATE", 1, "2026-03-02 08:00", "", "2026-03-02 08:00", "Y"]]),
    T("PROJWBS", ["wbs_id", "proj_id", "parent_wbs_id", "wbs_short_name", "wbs_name"], [[10, 1, "", "NG", "Northgate Pumping Station"]]),
    T("TASK", ["task_id", "proj_id", "wbs_id", "clndr_id", "task_code", "task_name", "task_type", "status_code", "target_drtn_hr_cnt", "remain_drtn_hr_cnt", "act_start_date", "act_end_date", "cstr_type", "cstr_date"],
      tk.map(t => [id(t[0]), 1, 10, 1, t[0], t[1], t[0] === "MS12" ? "TT_FinMile" : "TT_Task", "TK_NotStart", t[2] * 8, t[2] * 8, "", "", t[3] || "", t[4] ? t[4] + " 08:00" : ""])),
    T("TASKPRED", ["task_pred_id", "task_id", "pred_task_id", "proj_id", "pred_proj_id", "pred_type", "lag_hr_cnt"], pr.map((p, i) => [500 + i, id(p[1]), id(p[0]), 1, 1, "PR_" + (p[2] || "FS"), p[3] || 0])));
})();
add("northgate_demo", NG);
fs.writeFileSync(process.argv[3] || "northgate-submitted-quality.xer", NG);

// random networks through the XER route (all link types, lags, constraints, milestones, progress, two calendars)
let seed = 7812; const rnd = () => (seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296; const ri = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const CST = ["CS_MSOA", "CS_MEOA", "CS_MSOB", "CS_MEOB", "CS_MSO", "CS_MEO", "CS_MANDSTART", "CS_MANDFIN", "CS_ALAP"];
for (let c = 0; c < 12; c++) {
  const n = ri(4, 12), tasks = [], preds = [];
  for (let i = 0; i < n; i++) {
    const ex = {}, r = rnd();
    if (r < 0.1) ex.task_type = "TT_Mile"; else if (r < 0.2) ex.task_type = "TT_FinMile"; else if (r < 0.25) ex.task_type = "TT_LOE";
    if (rnd() < 0.3) ex.clndr_id = 2;
    if (rnd() < 0.15) { ex.cstr_type = CST[ri(0, CST.length - 1)]; ex.cstr_date = "2026-" + ri(11, 12) + "-" + String(ri(1, 28)).padStart(2, "0") + " 08:00"; }
    if (!ex.task_type && rnd() < 0.2) { ex.status_code = "TK_Active"; ex.act_start_date = "2026-11-0" + ri(2, 5) + " 08:00"; ex.remain_drtn_hr_cnt = ri(1, 4) * 8; }
    tasks.push(task("T" + i, ex.task_type ? 0 : ri(1, 9), ex));
  }
  for (let j = 1; j < n; j++) { const used = new Set(); for (let q = 0; q < ri(1, 2); q++) { const i = ri(0, j - 1); if (used.has(i)) continue; used.add(i); preds.push(["T" + i, "T" + j, ["FS", "FS", "SS", "FF", "SF"][ri(0, 4)], rnd() < 0.4 ? ri(-3, 5) * 8 : 0]); } }
  add("random_" + c, mkXer({ dd: "2026-11-06 08:00", cals: [{ id: 1, name: "5d", week: wk5, def: "Y", hol: ["2026-11-27"] }, { id: 2, name: "6d", week: [0, 8, 8, 8, 8, 8, 8] }], tasks, preds }));
}

const dn = x => (typeof x === "number" && Number.isNaN(x)) ? null : x;
function dumpModel(m) {
  const cals = Object.keys(m.cals).map(k => { const c = m.cals[k]; return { key: k, id: c.id, name: c.name, hpd: c.hpd, week: c.week, nd: c.nd, source: c.source, excCount: c.excCount, d0: c.dates[0], dN: c.dates[c.nd - 1], probe: [0, 100, 400, 1000, 5000].map(i => c.date(i)), cnt: [m.base, m.base + 200, m.base + 777, m.base + m.span].map(x => c.cnt(x)) }; });
  const acts = m.acts.map(a => ({ i: a.i, code: a.code, name: a.name, taskId: a.taskId, wbsId: a.wbsId, wbs: a.wbs, calId: a.calId, kind: a.kind, finMs: a.finMs, type: a.type, durH: a.durH, remH: a.remH, dur: a.dur, rem: a.rem, status: a.status, statusCode: a.statusCode, as: a.as, af: a.af, pct: a.pct, cstr: a.cstr, nrsrc: a.nrsrc, tags: a.tags, stored: a.stored, preds: a.preds.length, succs: a.succs.length }));
  const o = { projId: m.projId, name: m.name, dataDate: m.dataDate, ddMin: m.ddMin, planStart: m.planStart, planEnd: m.planEnd, mustFinish: m.mustFinish, ddNext: m.ddNext, base: m.base, span: m.span, hasStored: m.hasStored, hasResources: m.hasResources, oosList: m.oosList, afterDD: m.afterDD, skippedWbs: m.skippedWbs, loeCodes: m.loeCodes, counts: m.counts, notes: m.notes, defCalId: m.defCal.id, cals, acts, rels: m.rels, byCodeKeys: [...m.byCode.keys()], byTaskKeys: [...m.byTask.keys()] };
  return o;
}
function dumpRun(m) {
  const r = C.run(m);
  if (r.error) return { error: r.error, loop: r.loop };
  const arr = a => Array.from(a, dn);
  return { fin: r.fin, start: r.start, es: arr(r.es), ef: arr(r.ef), ls: arr(r.ls), lf: arr(r.lf), tf: arr(r.tf), ff: arr(r.ff), crit: arr(r.crit), drv: arr(r.drv), longest: C.longestPath(r) };
}
const out = [];
for (const cs of cases) {
  const rec = { name: cs.name, xer: cs.xer, mopts: cs.mopts };
  try {
    const p = X.parseXER(cs.xer);
    rec.parsed = { header: p.header, order: p.order, tables: p.tables };
    rec.roundtrip = X.serialise(p);
    const m = X.toModel(p, cs.mopts);
    rec.model = dumpModel(m);
    rec.run = dumpRun(m);
  } catch (e) { rec.error = e.code || String(e); }
  out.push(rec);
}
// error cases (parse level)
for (const [name, t] of [["not_xer_text", "hello world"], ["not_xer_empty", ""], ["not_xer_no_task", "%T\tFOO\n%F\ta\n%R\t1\n%E\n"]]) {
  let err = null; try { X.parseXER(t); } catch (e) { err = e.code; } out.push({ name, xer: t, mopts: {}, error: err });
}
// pure helper vectors
const helpers = { pd: ["2026-11-02", "2026-11-02 08:00", "02-Nov-26", "2-NOV-2026", "09.11.2026", "2026-02-30", "garbage", "", null, "1970-01-01"].map(s => [s, X.pd(s)]),
  ptime: ["2026-11-02 08:00", "12:30", "x", "2026-11-02 8:05", null].map(s => [s, X.ptime(s)]),
  toISO: [0, 20000, 20759, -1].map(n => [n, X.toISO(n)]), dow: [0, 3, 20759, -5].map(n => [n, X.dow(n)]),
  clndr: [[clndrF([0, 8, 8, 8, 8, 4, 0], ["2026-11-09"])], ["(0||CalendarData()((0||DaysOfWeek()(" + "(0||1()((0||0(s|22:00|f|06:00)())))" + ")(0||Exceptions()))))"], ["nothing"], [""], [null]].map(([s]) => { const r = X.parseClndr(s); return [s, r && { week: r.week, exc: [...r.exc.entries()] }]; }),
  describeWeek: [[0, 8, 8, 8, 8, 8, 0], [8, 8, 8, 8, 8, 8, 8], [0, 0, 0, 0, 0, 0, 0]].map(w => [w, X.describeWeek(w)]), HARD: X.HARD, CK: X.CK };
fs.writeFileSync(process.argv[2], JSON.stringify({ cases: out, helpers }, null, 1));
console.log(out.length + " cases; errors " + out.filter(c => c.error).length);
