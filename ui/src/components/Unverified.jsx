import React from 'react';
import { text } from '../copy.js';

const jumpTo = (id) => (e) => {
  e.preventDefault();
  const el = document.getElementById(`finding-${id}`);
  if (el) { el.scrollIntoView({ block: 'center' }); el.focus({ preventScroll: true }); }
};

// C1. flag = {verified, unsupported[], retried}; shows nothing when the engine sent no verdict (code/human steps, older runs).
//  - verified === false: amber text badge `unverified` (no icon), figures listed, linked to the High figure_check finding of the step.
//  - retried && verified: no badge, only a quiet note `passed on retry`, linked to the Info finding for the step.
export default function Unverified({ stepId, flag, findings = [] }) {
  if (!flag || typeof flag.verified !== 'boolean') return null;
  const forStep = (x) => stepId !== undefined && x.step_id === stepId;
  if (flag.verified) {
    if (!flag.retried) return null;
    const info = findings.find((x) => forStep(x) && x.code === 'figure_check' && x.severity === 'Info')
      || findings.find((x) => forStep(x) && /passed the figure check on retry/i.test(x.title || ''));
    return (
      <span data-testid="retry-passed-note" data-step={stepId} className="text-xs font-mono text-ink-2">
        passed on retry{info && <> <a href={`#finding-${info.id}`} onClick={jumpTo(info.id)} data-testid="retry-finding-link" className="underline underline-offset-2">finding {info.id}</a></>}
      </span>
    );
  }
  const list = (flag.unsupported || []).map((x) => text(String(x)));
  const f = findings.find((x) => forStep(x) && x.code === 'figure_check' && x.severity === 'High')
    || findings.find((x) => forStep(x) && x.severity === 'High');
  const why = list.length ? `Figures not found in the run data: ${list.join(', ')}` : 'Some figures could not be matched to the run data';
  return (
    <span data-testid="unverified-badge" data-step={stepId} title={why}
      className="inline-flex flex-col rounded border border-sev-med bg-sheet px-2 py-1 text-xs font-mono text-sev-med align-middle max-w-full">
      <span className="flex flex-wrap items-baseline gap-x-1.5">
        <b className="font-semibold">unverified</b>
        <span className="sr-only">. {why}.</span>
        {list.length > 0 && <span aria-hidden className="text-sev-med break-words min-w-0">figure {list.join(', ')}</span>}
      </span>
      {(flag.retried || f) && (
        <span className="flex flex-wrap items-center gap-x-2 text-sev-med">
          {flag.retried && <span data-testid="retried-note" className="font-sans">retried once</span>}
          {f && <a href={`#finding-${f.id}`} onClick={jumpTo(f.id)} data-testid="unverified-finding-link" className="underline underline-offset-2 text-sev-med  focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus">finding {f.id}</a>}
        </span>
      )}
    </span>
  );
}
