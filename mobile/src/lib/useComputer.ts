// How much easier than the hardest the computer plays here (0 unless staff changed it: admin, Games). Nobody sees a level.
import { useEffect, useRef } from 'react';
import { call, online } from './api';

/** A ref, so that a game in play needs no redraw. 0 while unknown or offline. */
export function useComputer(game: string, on: boolean) {
  const ease = useRef(0);
  useEffect(() => { if (!on || !online()) return; let live = true; call<{ ease?: number }>('GET', `/games/${game}/computer`).then(r => { if (live) ease.current = Math.max(0, Math.min(4, Number(r.ease) || 0)); }).catch(() => {}); return () => { live = false; }; }, [game, on]);
  return ease;
}
