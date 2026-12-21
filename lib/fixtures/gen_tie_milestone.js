"use strict";
// Captures the ORIGINAL JS (cpm.js + xer.js, byte-identical to main) on a network where a finish milestone (MS12)
// ties the last activity (A011): both finish on the same day. Usage: node gen_tie_milestone.js <cpm-port dir> > tie_milestone_expected.json
const fs = require("fs"), dir = process.argv[2] || "/workspace/cpm-port";
const X = require(dir + "/xer.js"), C = require(dir + "/cpm.js");
const net = JSON.parse(fs.readFileSync(__dirname + "/tie_milestone_network.json", "utf8"));
const pd = s => s ? X.pd(s) : null;
const cal = X.makeCalendar({ id: "_d", name: "d", week: [0, 8, 8, 8, 8, 8, 0], exc: new Map(), source: "assumed", hpd: 8 }, pd(net.plan_start) - 400, 5000);
const by = {};
const acts = net.activities.map((a, i) => { const st = a.status || "ns", k = a.cstr;
  const m = { i, code: a.id, name: a.name || "", cal, kind: a.kind || (a.dur === 0 ? "ms" : "task"), finMs: !!a.finMs, dur: a.dur, rem: st === "cp" ? 0 : (a.rem != null ? a.rem : a.dur), status: st, as: pd(a.as), af: pd(a.af), cstr: k ? { k: k.k, d: pd(k.d), hard: !!k.hard } : null, preds: [], succs: [], stored: {} };
  by[a.id] = m; return m; });
net.relationships.forEach(r => { const p = by[r.from], s = by[r.to], rel = { from: p.i, to: s.i, type: r.type, lag: r.lag || 0 }; p.succs.push(rel); s.preds.push(rel); });
const model = { acts, rels: [], planStart: pd(net.plan_start), dataDate: pd(net.data_date), ddNext: net.dd_next, ddMin: null, defCal: cal, mustFinish: null, byCode: by };
model.rels = acts.flatMap(a => a.succs);
const r = C.run(model), iso = X.toISO, out = {};
acts.forEach(a => { out[a.code] = { es: iso(r.es[a.i]), ef: iso(r.ef[a.i]), ls: iso(r.ls[a.i]), lf: iso(r.lf[a.i]), tf: Number.isNaN(r.tf[a.i]) ? null : r.tf[a.i], crit: r.crit[a.i] }; });
console.log(JSON.stringify({ fin: iso(r.fin), acts: out, longest: C.longestPath(r).map(i => acts[i].code) }, null, 1));
