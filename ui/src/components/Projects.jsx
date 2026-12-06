import React from 'react';
import { eur, day, SECTOR } from '../format.js';

export function Maturity({ m }) {
  if (!m) return null;
  return (
    <div className="flex items-center gap-2 text-xs" data-testid="maturity">
      <span className="text-ink">{m.word}</span>
      <span className="flex-1 h-1.5 bg-grid rounded-sm overflow-hidden min-w-[48px]" aria-hidden="true">
        <span className="block h-full bg-ink" style={{ width: `${m.percent}%` }} />
      </span>
      <span className="font-mono text-ink-2">{m.percent}%</span>
    </div>
  );
}

const track = (o) => (o.on_track === true ? 'text-done' : o.on_track === false ? 'text-sev-high' : 'text-ink-2');

// Key facts, what the synthetic data holds, and the objectives. Shown on hover or keyboard focus (desktop)
// and under the boxes for the chosen project (phone).
export function ProjectCard({ p }) {
  const a = p.status.activities;
  return (
    <div className="grid gap-3 text-xs" data-testid={`project-card-${p.id}`}>
      <p className="text-sm text-ink">{p.description}</p>
      <dl className="grid grid-cols-[max-content_1fr] gap-x-3 gap-y-0.5">
        <dt className="text-ink-2">Where</dt><dd>{p.location}</dd>
        <dt className="text-ink-2">Client</dt><dd>{p.client}</dd>
        <dt className="text-ink-2">Contractor</dt><dd>{p.contractor}</dd>
        <dt className="text-ink-2">Contract</dt><dd>{p.contract.form}, {eur(p.contract.sum_eur)}</dd>
        <dt className="text-ink-2">Dates</dt><dd>start {day(p.contract.start)}, completion {day(p.contract.planned_completion)}</dd>
        <dt className="text-ink-2">Forecast</dt><dd>completion {day(p.status.forecast_completion)} (data date {day(p.status.data_date)})</dd>
        <dt className="text-ink-2">Progress</dt><dd>{a.complete} activities complete, {a.in_progress} in progress, {a.not_started} not started; earned {eur(p.status.earned_value_eur)}</dd>
      </dl>
      <div>
        <div className="font-semibold text-ink mb-1">Objectives</div>
        <ul className="grid gap-1">
          {p.objectives.map((o) => (
            <li key={o.id}><span className="font-mono text-ink-2 mr-1">{o.id}</span>{o.text}
              {o.status && <span className={`block pl-6 ${track(o)}`}>{o.status}</span>}</li>
          ))}
        </ul>
      </div>
      <div>
        <div className="font-semibold text-ink mb-1">What the synthetic data contains</div>
        <ul className="grid gap-0.5">
          {(p.data.sets || []).map((s) => (
            <li key={s.tool_id}><span className="text-ink">{s.label}:</span> <span className="text-ink-2">{s.detail}</span></li>
          ))}
        </ul>
      </div>
      <div>
        <div className="font-semibold text-ink mb-1">Maturity of the data</div>
        <Maturity m={p.maturity} />
      </div>
    </div>
  );
}

export default function Projects({ projects, selected, onSelect }) {
  const chosen = projects.find((p) => p.id === selected);
  return (
    <section aria-labelledby="projects-h" data-testid="projects">
      <h2 id="projects-h" className="text-xs uppercase tracking-wide text-ink-2 mb-2">Projects</h2>
      <div className="grid grid-cols-3 gap-2 max-md:flex max-md:overflow-x-auto max-md:snap-x max-md:pb-1">
        {projects.map((p, i) => (
          <div key={p.id} className="relative group max-md:min-w-[72%] max-md:snap-start">
            <button type="button" onClick={() => onSelect(p.id)} aria-pressed={p.id === selected}
              data-testid={`project-${p.id}`}
              className={`w-full h-full text-left panel p-3 grid gap-1.5 content-start hover:border-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${p.id === selected ? 'border-ink ring-1 ring-ink' : ''}`}>
              <span className="text-xs uppercase tracking-wide text-ink-2">{SECTOR[p.sector] || p.sector}</span>
              <span className="font-semibold text-ink leading-snug">{p.name}</span>
              <span className="text-xs text-ink-2 line-clamp-2">{p.contract.form.split(' (')[0]}, {eur(p.contract.sum_eur)}</span>
              <Maturity m={p.maturity} />
            </button>
            {/* Hover card: desktop only; the phone shows the chosen project's card below the row. */}
            <div role="tooltip" className={`hidden md:group-hover:block md:group-focus-within:block absolute z-30 top-full mt-1 ${i === projects.length - 1 ? 'right-0' : 'left-0'} w-[440px] max-w-[80vw] panel p-3 shadow-lg`}>
              <ProjectCard p={p} />
            </div>
          </div>
        ))}
      </div>
      {chosen && (
        <details className="md:hidden mt-2 panel p-3">
          <summary className="text-sm font-semibold cursor-pointer">About {chosen.name}</summary>
          <div className="mt-2"><ProjectCard p={chosen} /></div>
        </details>
      )}
    </section>
  );
}
