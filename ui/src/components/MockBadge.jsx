import React from 'react';

// Review item 2 (7fcf11a): a draft that came from the mock during a model run.
// Wire reason is one of: 'cap reached' | 'phase cap reached' | 'no key'.
// Visitor copy never says mock/demo/live; the CEO's 'demo text' is shown as 'Synthetic text, not a model'.
export const REASON_LABEL = {
  'cap reached': 'model call cap reached',
  'phase cap reached': 'phase call cap reached',
  'no key': 'no model key set',
};

export default function MockBadge({ stepId, reason }) {
  if (!reason) return null;
  const why = REASON_LABEL[reason] || reason;
  const label = `Synthetic text, not a model. ${why}.`;
  return (
    <span data-testid="mock-badge" data-step={stepId ?? ''} data-reason={reason} aria-label={label}
      className="inline-flex flex-col rounded border border-sky-400/70 bg-sky-400/10 px-2 py-1 text-xs font-mono text-sky-200 align-middle max-w-full">
      <b className="font-semibold">Synthetic text, not a model</b>
      <span className="font-sans text-sky-100/90">{why}</span>
    </span>
  );
}
