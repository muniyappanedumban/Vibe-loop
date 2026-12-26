/* What people wrote about places (tips and questions), and the "Visited by staff" mark. GET /admin/places/said, POST and DELETE /admin/places/{id}/visited, DELETE .../tips/{id}, .../questions/{id}. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { TurnOn } from '../TurnOn';

type Said = { id: string; kind: 'tips' | 'questions'; text: string; answer?: string | null; by: string; at: number };
type Row = { id: string; name: string; area: string; visited: { by: string; at: number } | null; said: Said[] };
const PARTS: [string, string][] = [['placeTips', 'Tips from people'], ['placeQA', 'Questions about a place'], ['placeBadges', 'Marks of a place']];
const day = (ms: number) => new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' });

export function PlaceSaid() {
  const { Card, Gate } = KIT; const [q, setQ] = useState(''), [ask, setAsk] = useState(''), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  const r = useApi<{ items: Row[]; on: Record<string, boolean> }>(`/admin/places/said?q=${encodeURIComponent(ask)}`);
  const run = async (path: string, method: string, done: string) => { setBusy(true); setMsg(''); try { await api(path, { method }); setMsg(done); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const at = (p: Row) => `/admin/places/${encodeURIComponent(p.id)}`;
  return <Card title="What people wrote about places">
    <form className="row" onSubmit={e => { e.preventDefault(); setMsg(''); setAsk(q.trim()); }}><input aria-label="Name of a place" placeholder="Name of a place" value={q} maxLength={60} onChange={e => setQ(e.target.value)} /><button className="btn sm">Search</button>
      {ask ? <button type="button" className="btn sm ghost" onClick={() => { setQ(''); setAsk(''); }}>Newest words</button> : null}</form>
    <p className="note">Without a name: the places with the newest tips and questions. Search a place to mark it as visited by staff.</p>
    <Gate rs={[r]}>{() => <>{PARTS.filter(([k]) => !r.data!.on[k]).map(([k, n]) => <TurnOn key={k} k={k} title={n} then={r.reload} />)}
      {r.data!.items.length ? r.data!.items.map(p => <div key={p.id} className="mt"><div className="row wrap"><b>{p.name}</b><span className="small muted">{p.area}{p.visited ? ` · visited, marked by ${p.visited.by} on ${day(p.visited.at)}` : ''}</span>
        {p.visited ? <button className="btn sm ghost" disabled={busy} onClick={() => void run(at(p) + '/visited', 'DELETE', 'Mark taken away')}>Take the mark away</button> : <button className="btn sm ghost" disabled={busy} onClick={() => void run(at(p) + '/visited', 'POST', 'Marked as visited')}>We visited it</button>}</div>
        {p.said.map(x => <div key={x.id} className="row wrap small"><span className="grow">{x.kind === 'tips' ? 'Tip' : 'Question'}, {x.by}, {day(x.at)}: {x.text}{x.answer ? ` (Answer: ${x.answer})` : ''}</span>
          <button className="btn sm danger" disabled={busy} onClick={async () => { if (await sure('Remove this text? It cannot be put back.')) void run(`${at(p)}/${x.kind}/${encodeURIComponent(x.id)}`, 'DELETE', 'Removed'); }}>Remove</button></div>)}</div>)
        : <p className="empty">{ask ? 'No place with that name.' : 'Nobody wrote about a place yet.'}</p>}</>}</Gate>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
