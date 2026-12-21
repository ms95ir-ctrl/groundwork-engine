"use strict";
// Captures expected values from the ORIGINAL JS (cpm.js + xer.js, byte-identical to main) for the cpm test cases.
const fs = require("fs");
const src = fs.readFileSync(__dirname + "/run.js", "utf8").split("\n");
// reuse the test file's synthetic XER builder (lines 7-32) without loading checks/update/jobs
const X = require("./xer.js"), C = require("./cpm.js");
const iso = X.toISO, d = s => X.pd(s);
const prelude = src.slice(6, 32).join("\n");   // exc, clndr, mkXer, task, model, sched
eval(prelude.replace(/const iso = X.toISO, d = s => X.pd\(s\);/, "").replace('plan_start_date: "2026-11-02 08:00"', 'plan_start_date: (o.ps || "2026-11-02") + " 08:00"').replace('o.dd || "2026-11-02 08:00"', 'o.dd || ((o.ps || "2026-11-02") + " 08:00")') + "; globalThis.model = model;");

const cases = [];
function add(name, o, copt) { cases.push({ name, o, copt: copt || {} }); }
const wk5 = [0, 8, 8, 8, 8, 8, 0], wk7 = [8, 8, 8, 8, 8, 8, 8];
const k = (code, days, extra) => Object.assign({ code, days }, extra || {});
const T5 = { id: 1, name: "5d", week: wk5, def: "Y" };
// the "cpm:" cases of the earlier JS tools (run.js) (same inputs)
add("fs_weekend_holiday", { cals: [{ id: 1, name: "5d", week: wk5, def: "Y", hol: ["2026-11-09"] }], tasks: [k("A", 5), k("B", 2)], preds: [["A", "B"]] });
add("ss_ff_sf_lags", { tasks: [k("A", 5), k("S", 3), k("F", 2), k("G", 1)], preds: [["A", "S", "SS", 16], ["A", "F", "FF", 8], ["A", "G", "SF", 0]] });
add("negative_lag", { tasks: [k("A", 5), k("B", 3)], preds: [["A", "B", "FS", -16]] });
const c57 = [T5, { id: 2, name: "7d", week: wk7 }];
add("lag_pred_calendar", { cals: c57, tasks: [k("A", 4, { clndr_id: 2 }), k("B", 1, { clndr_id: 1 })], preds: [["A", "B", "FS", 24]] });
add("per_activity_calendars", { cals: c57, tasks: [k("A", 3), k("B", 4, { clndr_id: 2 }), k("C", 1)], preds: [["A", "B"], ["B", "C"]] });
add("start_milestone", { tasks: [k("A", 2), k("M", 0, { task_type: "TT_Mile" })], preds: [["A", "M"]] });
add("finish_milestone", { tasks: [k("A", 2), k("M", 0, { task_type: "TT_FinMile" }), k("B", 1)], preds: [["A", "M"], ["M", "B"]] });
add("start_milestone_successor", { tasks: [k("A", 2), k("M", 0, { task_type: "TT_Mile" }), k("B", 1)], preds: [["A", "M"], ["M", "B"]] });
add("float_critical", { tasks: [k("A", 3), k("B", 5), k("C", 3), k("Z", 1)], preds: [["A", "Z"], ["B", "C"], ["C", "Z"]] });
add("float_threshold5", { tasks: [k("A", 3), k("B", 5), k("C", 3), k("Z", 1)], preds: [["A", "Z"], ["B", "C"], ["C", "Z"]] }, { threshold: 5 });
add("cstr_snet", { tasks: [k("A", 2, { cstr_type: "CS_MSOA", cstr_date: "2026-11-10 08:00" })] });
add("cstr_fnlt", { tasks: [k("A", 5), k("B", 5, { cstr_type: "CS_MEOB", cstr_date: "2026-11-10 17:00" })], preds: [["A", "B"]] });
add("cstr_mand_start", { tasks: [k("A", 2, { cstr_type: "CS_MANDSTART", cstr_date: "2026-11-16 08:00" })] });
add("loop", { tasks: [k("A", 1), k("B", 1), k("C", 1), k("D", 1)], preds: [["A", "B"], ["B", "C"], ["C", "B"], ["C", "D"]] });
add("loe_hammock", { tasks: [k("A", 3), k("L", 1, { task_type: "TT_LOE" }), k("B", 4)], preds: [["A", "L", "SS"], ["A", "B"]] });
const prog = { dd: "2026-11-09 08:00", tasks: [k("A", 5, { status_code: "TK_NotStart" }), k("B", 4, { status_code: "TK_Active", act_start_date: "2026-11-03 08:00", remain_drtn_hr_cnt: 16 }), k("P", 2, { status_code: "TK_Complete", act_start_date: "2026-11-02 08:00", act_end_date: "2026-11-03 17:00", remain_drtn_hr_cnt: 0, phys_complete_pct: 100 })], preds: [["A", "B"], ["P", "A"]] };
add("progress_retained", prog, { mode: "retained" });
add("progress_override", prog, { mode: "override" });
add("delay", { tasks: [k("A", 3), k("B", 2)], preds: [["A", "B"]] }, { delay: { A: 4 } });
add("no_delay", { tasks: [k("A", 3), k("B", 2)], preds: [["A", "B"]] });
// Northgate quality-check demo (planted defects), as the planner's ★ tool uses it
add("northgate_qc", { ps: "2026-03-02", tasks: [k("A001", 5), k("A002", 8), k("A003", 10), k("A004", 6), k("A005", 60), k("A006", 8), k("A007", 6), k("A008", 4), k("A009", 5),
  k("A010", 8, { cstr_type: "CS_MANDSTART", cstr_date: "2026-07-13 08:00" }), k("A011", 5), k("A013", 6), k("A014", 4), k("A015", 15),
  k("MS12", 0, { task_type: "TT_FinMile", cstr_type: "CS_MEOB", cstr_date: "2026-05-29 17:00" })],
  preds: [["A001", "A002"], ["A002", "A003"], ["A003", "A004"], ["A004", "A005"], ["A004", "A006", "FS", 240], ["A005", "A007", "SS", -16], ["A006", "A008"], ["A005", "A009"], ["A006", "A009"], ["A007", "A010"], ["A008", "A010"], ["A009", "A010"], ["A010", "A011"], ["A011", "MS12"], ["A001", "A013"], ["A013", "MS12"], ["A001", "A015"]] });
// seeded random networks: all link types, lags, two calendars, holidays, constraints, milestones, progress
let seed = 20261203; const rnd = () => (seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296; const ri = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const CST = ["CS_MSOA", "CS_MEOA", "CS_MSOB", "CS_MEOB", "CS_MSO", "CS_MEO", "CS_MANDSTART", "CS_MANDFIN"];
for (let c = 0; c < 40; c++) {
  const n = ri(4, 14), tasks = [], preds = [];
  for (let i = 0; i < n; i++) {
    const ex = {}; const r = rnd();
    if (r < 0.1) ex.task_type = "TT_Mile"; else if (r < 0.2) ex.task_type = "TT_FinMile";
    if (rnd() < 0.3) ex.clndr_id = 2;
    if (rnd() < 0.15) { ex.cstr_type = CST[ri(0, CST.length - 1)]; ex.cstr_date = "2026-" + (ri(11, 12)) + "-" + String(ri(1, 28)).padStart(2, "0") + " 08:00"; }
    tasks.push(k("T" + i, ex.task_type ? 0 : ri(1, 9), ex));
  }
  for (let j = 1; j < n; j++) { const m = ri(1, 2); const used = new Set(); for (let q = 0; q < m; q++) { const i = ri(0, j - 1); if (used.has(i)) continue; used.add(i); preds.push(["T" + i, "T" + j, ["FS", "FS", "SS", "FF", "SF"][ri(0, 4)], rnd() < 0.4 ? ri(-3, 5) * 8 : 0]); } }
  add("random_" + c, { cals: [{ id: 1, name: "5d", week: wk5, def: "Y", hol: ["2026-11-27", "2026-12-24"] }, { id: 2, name: "6d", week: [0, 8, 8, 8, 8, 8, 8] }], tasks, preds }, rnd() < 0.3 ? { threshold: ri(1, 5) } : {});
}
const out = [];
for (const cs of cases) {
  const o = JSON.parse(JSON.stringify(cs.o));
  const tasks = o.tasks.map(t => { const x = Object.assign({}, t); x.task_code = t.code; x.task_name = t.code; x.target_drtn_hr_cnt = t.days * 8; if (x.remain_drtn_hr_cnt === undefined) x.remain_drtn_hr_cnt = t.days * 8; delete x.code; delete x.days; return x; });
  const o2 = Object.assign({}, o, { tasks });
  const m = model(o2);
  const copt = Object.assign({}, cs.copt); if (copt.delay) copt.delay = new Map(Object.entries(copt.delay).map(([c, v]) => [m.byCode.get(c).i, v]));
  const r = C.run(m, copt);
  const rec = { name: cs.name, spec: { cals: o.cals || null, tasks: o.tasks, preds: o.preds || [], dd: o.dd || null, ps: o.ps || null }, copt: cs.copt, dataDate: iso(m.dataDate), planStart: iso(m.planStart) };
  if (r.error) rec.expected = { error: r.error, loop: r.loop };
  else {
    const dn = x => Number.isNaN(x) ? null : x;
    rec.expected = { fin: iso(r.fin), start: iso(r.start), acts: {}, longest: C.longestPath(r).map(i => m.acts[i].code) };
    for (const a of m.acts) { const i = a.i; rec.expected.acts[a.code] = { es: iso(r.es[i]), ef: iso(r.ef[i]), ls: iso(r.ls[i]), lf: iso(r.lf[i]), tf: dn(r.tf[i]), ff: dn(r.ff[i]), crit: r.crit[i], drv: r.drv[i] < 0 ? null : m.acts[r.drv[i]].code }; }
  }
  out.push(rec);
}
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
console.log(out.length + " cases written; errors: " + out.filter(c => c.expected.error).length);
