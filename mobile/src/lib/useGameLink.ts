// Live play between two phones (POST /games/{id}/tick → game.tick): each phone runs its own side and sends what happened there.
// An event is sent again every second until the other side answers with a newer one, so a lost message never stops the game.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call } from './api';
import { onEvent } from './realtime';

export type Live = { n: number; v: number[] };
export function useGameLink(id: string | undefined, on: boolean, got: (m: Live) => void, at: (p: number[]) => void) {
  const seq = useRef(0), n = useRef(0), held = useRef<Live | null>(null), heard = useRef(0); const [here, setHere] = useState(true);
  const cb = useRef({ got, at }); cb.current = { got, at };
  const post = useCallback((m: object) => { if (id) call('POST', `/games/${encodeURIComponent(id)}/tick`, { seq: ++seq.current, m }).catch(() => {}); }, [id]);
  useEffect(() => {
    if (!id || !on) return; heard.current = Date.now(); seq.current = 0; n.current = 0; held.current = null;
    const off = onEvent('game.tick', (ev: any) => {
      if (ev?.gid !== id) return; heard.current = Date.now(); setHere(true); const m = ev.m ?? {};
      if (Array.isArray(m.p)) cb.current.at(m.p);
      if (Array.isArray(m.v) && m.n > n.current) { n.current = m.n; held.current = null; cb.current.got(m); }
    });
    const t = setInterval(() => { if (held.current) post(held.current); setHere(Date.now() - heard.current < 10_000); }, 1000);
    return () => { off(); clearInterval(t); };
  }, [id, on, post]);
  /** Something happened on my side. */
  const send = (v: number[]) => { held.current = { n: ++n.current, v }; post(held.current); };
  /** Where I stand: not repeated when lost. */
  const stand = (p: number[]) => post({ p });
  return { send, stand, here };
}
