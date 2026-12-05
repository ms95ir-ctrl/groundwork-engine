import React, { useState } from 'react';
import { routeRequest } from '../api.js';
import { text as t } from '../copy.js';

// A1: plain request -> Coordinator's pick + one-sentence reason -> Confirm (starts run) or Change (back to the picker).
export default function RequestBox({ tools, running, onConfirm, onChange }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [route, setRoute] = useState(null);
  const [err, setErr] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true); setErr(''); setRoute(null);
    try { setRoute(await routeRequest(text.trim())); } catch (x) { setErr(`The Coordinator could not route this: ${x.message}`); }
    setBusy(false);
  };
  const tool = route?.tool_id && tools.find((t) => t.id === route.tool_id);
  const dept = tool?.department_name || route?.department;
  return (
    <section className="panel" aria-labelledby="req-h" data-testid="request-box">
      <form onSubmit={submit} className="p-3 flex flex-col sm:flex-row sm:items-end gap-2">
        <div className="flex-1 min-w-0">
        <label id="req-h" htmlFor="req-in" className="block text-sm font-semibold mb-1">What do you need checked?</label>
        <div className="min-w-0 grid">
          <textarea id="req-in" data-testid="request-input" rows={1} value={text} onChange={(e) => setText(e.target.value)} disabled={running}
            placeholder="e.g. Check this month's valuation against measured quantities"
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }}
            className="col-start-1 row-start-1 w-full resize-none overflow-hidden bg-sheet border border-line rounded px-2 py-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus text-base sm:text-sm leading-snug disabled:opacity-40" />
          {/* Invisible sizer: same padding/font/border as the field, so wrapped text is never clipped. */}
          <div aria-hidden className="col-start-1 row-start-1 invisible whitespace-pre-wrap break-words overflow-hidden px-2 py-1.5 text-base sm:text-sm leading-snug border border-transparent rounded pointer-events-none">
            {(text || "e.g. Check this month's valuation against measured quantities") + "\n"}
          </div>
        </div>
        </div>
        <button data-testid="request-submit" className="px-4 py-1.5 rounded border border-ink bg-ink text-sheet text-sm font-semibold disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus" disabled={busy || running || !text.trim()}>{busy ? 'Routing' : 'Start'}</button>
      </form>
      {err && <p role="alert" className="px-3 pb-2 text-sm text-sev-high">{err}</p>}
      {route && (
        <div className="px-3 pb-3 text-sm" aria-live="polite">
          {tool ? (
            <>
              <p data-testid="route-pick"><span className="text-ink-2">Coordinator picks: </span><b>{dept}</b> → <b>{t(tool.name)}</b></p>
              <p data-testid="route-reason" className="text-ink-2 mt-0.5">{t(route.reason)}</p>
              <div className="flex gap-2 mt-2">
                <button data-testid="route-confirm" className="px-4 py-1.5 rounded border border-ink bg-ink text-sheet text-sm font-semibold disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus" disabled={running} onClick={() => { onConfirm(tool, route.route_id); setRoute(null); }}>Confirm</button>
                <button data-testid="route-change" className="btn" onClick={() => { setRoute(null); onChange(); }}>Change</button>
              </div>
            </>
          ) : (
            <>
              <p data-testid="route-reason" className="text-ink-2">{t(route.reason) || 'No tool matched this request.'}</p>
              <p data-testid="route-pick" className="mt-1">{route.tool_id ? 'That tool is not available here.' : 'No pick. Choose a tool from the picker instead.'}</p>
              <button data-testid="route-change" className="btn mt-2" onClick={() => { setRoute(null); onChange(); }}>Open the picker</button>
            </>
          )}
        </div>
      )}
    </section>
  );
}
