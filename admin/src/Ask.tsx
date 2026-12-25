/* Questions in LoopVib's own window instead of the browser's grey one. `if (!await sure('Delete it?')) return;`  `const why = await ask('Why?');` (null: cancelled).  tell('Done') only says it.
   Mounted once in App. One question at a time: a second one waits. Without the window (not mounted) the answer is no. */
import { useEffect, useRef, useState } from 'react';
import { typedOk } from './noted';

type Q = { text: string; initial: string | null; only?: boolean; done: (v: string | null) => void };
let show: ((q: Q) => void) | null = null; let last: Promise<unknown> = Promise.resolve();
const put = (text: string, initial: string | null, only = false) => { const mine = last.then(() => new Promise<string | null>(done => { if (show) show({ text, initial, only, done }); else done(null); })); last = mine; return mine; };
export const sure = (text: string): Promise<boolean> => put(text, null).then(v => v !== null);
export const tell = (text: string): Promise<unknown> => put(text, null, true);
export const ask = (text: string, initial = ''): Promise<string | null> => put(text, initial);
/** UX 45: type a word to confirm a high-impact change. true only for the exact word (any case). */
export const typed = (text: string, word: string): Promise<boolean> => put(`${text}\nType ${word} to confirm.`, '').then(v => typedOk(v, word));

export function AskWindow() {
  const [q, setQ] = useState<Q | null>(null); const [v, setV] = useState(''); const box = useRef<HTMLDialogElement>(null); const open = useRef<Q | null>(null);
  useEffect(() => { show = x => { open.current = x; setV(x.initial ?? ''); setQ(x); }; return () => { show = null; open.current?.done(null); open.current = null; }; }, []);
  useEffect(() => { if (q && box.current && !box.current.open) box.current.showModal(); }, [q]);
  // Somebody who went to another page (Back in the browser) answered no.
  useEffect(() => { if (!q) return; const away = () => { if (open.current !== q) return; open.current = null; box.current?.close(); setQ(null); q.done(null); }; window.addEventListener('hashchange', away); return () => window.removeEventListener('hashchange', away); }, [q]);
  if (!q) return null;
  const end = (a: string | null) => { if (open.current !== q) return; open.current = null; box.current?.close(); setQ(null); q.done(a); };
  return <dialog ref={box} className="card ask" aria-labelledby="ask-h" onCancel={e => { e.preventDefault(); end(null); }}>
    <form onSubmit={e => { e.preventDefault(); end(v); }}><p id="ask-h">{q.text}</p>
      {q.initial !== null ? <input autoFocus aria-labelledby="ask-h" value={v} onChange={e => setV(e.target.value)} /> : null}
      <div className="row end mt">{q.only ? null : <button type="button" className="btn ghost" autoFocus={q.initial === null} onClick={() => end(null)}>Cancel</button>}<button type="submit" className="btn prism" autoFocus={q.only}>{q.only || q.initial !== null ? 'OK' : 'Yes'}</button></div></form></dialog>;
}
