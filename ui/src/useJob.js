import { useEffect, useRef, useState } from 'react';
import { getJob } from './api.js';

export const LIVE = new Set(['starting', 'running', 'asking']);
export const DONE = new Set(['signed_off', 'sent_back']);

// Follows a job by asking the engine for it: often while it works or asks, slowly while it waits for the
// final sign-off. GET /api/jobs/:id also takes an overdue question's default, so the run never stalls here.
export function useJob(id) {
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const timer = useRef(null);
  const nonce = useRef(0);
  useEffect(() => {
    setJob(null); setError('');
    if (!id) return undefined;
    const mine = ++nonce.current;
    const tick = async () => {
      let next = 600;
      try {
        const j = await getJob(id);
        if (mine !== nonce.current) return;
        setJob(j); setError('');
        if (DONE.has(j.status)) return;
        if (j.status === 'signoff') next = 2000;
      } catch (e) {
        if (mine !== nonce.current) return;
        setError(e.message); next = 2000;
      }
      timer.current = setTimeout(tick, next);
    };
    tick();
    return () => { nonce.current++; clearTimeout(timer.current); };
  }, [id]);
  const refresh = async () => { try { const j = await getJob(id); setJob(j); } catch (e) { setError(e.message); } };
  return { job, error, refresh };
}
