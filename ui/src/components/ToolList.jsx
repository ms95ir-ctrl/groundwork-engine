import React from 'react';

// The 18 tools, small and folded away: the agents choose them, the user does not need to.
export default function ToolList({ agents }) {
  const n = agents.reduce((k, a) => k + a.tools.length, 0);
  return (
    <details className="text-xs text-ink-2" data-testid="tool-list">
      <summary className="cursor-pointer hover:text-ink">The {n} tools the agents use</summary>
      <div className="mt-2 grid grid-cols-3 max-sm:grid-cols-1 gap-x-4 gap-y-2">
        {agents.map((a) => (
          <div key={a.id}>
            <div className="text-ink">{a.name}, {a.title.toLowerCase()}</div>
            <ul>{a.tools.map((t) => <li key={t.id}>{t.name}</li>)}</ul>
          </div>
        ))}
      </div>
    </details>
  );
}
