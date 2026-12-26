/* The box where staff say which person. Type a name or @name and choose; the person's ID goes into the form. An ID can still be typed.
   Used like an ordinary input. The search is GET /admin/users ("users" right): whoever may not search types the ID as before. */
import { useEffect, useRef, useState, type InputHTMLAttributes } from 'react';
import { api, type ApiError } from '../api';
import { found, inWords, toFind, type Found } from '../personBox';

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange'> & { value: string; onChange: (e: { target: { value: string } }) => void };
export function PersonBox({ value, onChange, onKeyDown, ...p }: Props) {
  const [chosen, setChosen] = useState<Found | null>(null), [hits, setHits] = useState<Found[] | null>(null), [typed, setTyped] = useState(false), refused = useRef(false);
  const q = typed ? toFind(value, chosen) : '';
  useEffect(() => {
    setHits(null); if (!q || refused.current) return;
    let live = true; const t = setTimeout(() => api<Found[] | { items?: Found[] }>(`/admin/users?limit=8&q=${encodeURIComponent(q)}`).then(r => { if (live) setHits(found(r)); },
      e => { refused.current = (e as ApiError).status === 403; }), 350);
    return () => { live = false; clearTimeout(t); };
  }, [q]);
  const choose = (h: Found) => { setChosen(h); setTyped(false); setHits(null); onChange({ target: { value: h.id } }); };
  return <span style={{ position: 'relative', display: 'inline-block', maxWidth: '100%' }}>
    <input {...p} autoComplete="off" value={value} onChange={e => { setTyped(true); const v = e.target.value; onChange({ target: { value: /^\s*usr_/.test(v) ? v.trim() : v } }); }} onKeyDown={e => { if (e.key === 'Escape' && hits) { e.stopPropagation(); setTyped(false); } onKeyDown?.(e); }} />
    {chosen && chosen.id === value ? <span className="small muted" role="status" style={{ display: 'block' }}>{inWords(chosen)}</span> : null}
    {hits?.length ? <span className="card" role="group" aria-label="People found" style={{ position: 'absolute', zIndex: 30, left: 0, top: '100%', padding: 6, minWidth: '100%', width: 'max-content', maxWidth: 280, maxHeight: 260, overflowY: 'auto', display: 'grid', gap: 4 }}>
      {hits.map(h => <button type="button" key={h.id} className="btn sm ghost" style={{ justifyContent: 'flex-start', textAlign: 'left', whiteSpace: 'normal' }} onClick={() => choose(h)}>{inWords(h)}</button>)}</span>
      : hits ? <span className="small muted" role="status" style={{ display: 'block' }}>Nobody found by that name.</span> : null}
  </span>;
}
