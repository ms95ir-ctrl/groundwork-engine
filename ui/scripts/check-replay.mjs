// Replay evidence: start a run on the replay server (UI_URL proxies to it) and print the verdicts, the findings and the narrative text.
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const r = await (await fetch(`${U}/api/runs`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ tool_id: 'contracts.change-register' }) })).json();
await new Promise((ok) => setTimeout(ok, 6000));
// the stream stays open while the run waits for sign-off, so read it for a few seconds and stop
let txt = ''; const ac = new AbortController(); setTimeout(() => ac.abort(), 3000);
try { const res = await fetch(`${U}/api/runs/${r.run_id}/events`, { signal: ac.signal }); const rd = res.body.getReader(); const dec = new TextDecoder();
  for (;;) { const { done, value } = await rd.read(); if (done) break; txt += dec.decode(value); } } catch { /* aborted on purpose */ }
const ev = txt.split('\n').filter((l) => l.startsWith('data:')).map((l) => JSON.parse(l.slice(5)));
const fin = ev.filter((e) => e.type === 'step.finished' && typeof e.verified === 'boolean').map((e) => `${e.step_id}:${e.verified}:${JSON.stringify(e.unsupported_figures)}:${e.retried}`);
const high = ev.filter((e) => e.type === 'finding.created' && e.finding?.code === 'figure_check' && e.finding.severity === 'high').length;
const narr = ev.some((e) => JSON.stringify(e).includes('The total amount is \\u20ac41,500.00') || JSON.stringify(e).includes('The total amount is €41,500.00'));
console.log('steps', fin.join(' | ')); console.log('High figure_check findings:', high, '| recorded narrative text present:', narr);
