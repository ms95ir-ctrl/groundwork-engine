// Display helpers. Values sent back to the API (choices, ids) never go through these.
export const eur = (v) => (v == null ? '—' : `€${Math.round(v).toLocaleString('en-GB')}`);
export const day = (s) => {
  if (!s) return '—';
  const d = new Date(`${s}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? s : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
};
export const label = (v) => { const t = String(v ?? '').replace(/_/g, ' '); return t.charAt(0).toUpperCase() + t.slice(1); };
export const SECTOR = { infrastructure: 'Infrastructure', superstructure: 'Building', 'high-tech': 'High-tech' };
export const initials = (name) => String(name || '?').slice(0, 1).toUpperCase();
