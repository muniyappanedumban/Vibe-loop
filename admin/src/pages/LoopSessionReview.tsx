/* R155: public sessions and posts of the Hush & Glow modules: approve, refuse or stop. /admin/loop-sessions and /admin/loop-posts (moderation perm); you can't decide your own.
   Private ones are not listed: staff see them only through a report. */
import { useState } from 'react';
import { KIT } from '../App';
import { API_URL, api, useApi } from '../api';

type Item = { id: string; name: string; title: string; about: string; how?: string; area: string; startsAt?: number; minutes?: number; seats?: number; typeName?: string; kind?: string | null; price?: number | null; photo?: string | null; status: string; host?: string };
const TABS = { sessions: [['review', 'Waiting'], ['open', 'Open'], ['live', 'Live']], posts: [['review', 'Waiting'], ['open', 'Open'], ['agreed', 'Agreed']] } as const;
const HOW: Record<string, string> = { video: 'Video', audio: 'Audio', in_person: 'In person' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export const LoopReviews = () => <><LoopReview of="sessions" /><LoopReview of="posts" /></>;
function LoopReview({ of }: { of: 'sessions' | 'posts' }) {
  const { Card, Gate } = KIT; const [status, setStatus] = useState<string>('review'); const r = useApi<{ items: Item[] }>(`/admin/loop-${of}?status=${status}`);
  const [why, setWhy] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (s: Item, action: 'approve' | 'refuse' | 'stop') => {
    setBusy(true); setMsg('');
    try { await api(`/admin/loop-${of}/${encodeURIComponent(s.id)}`, { method: 'POST', body: { action, reason: why[s.id].trim() } }); setMsg('Saved'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title={of === 'sessions' ? 'Public sessions' : 'Public posts'} extra={<div className="tabs">{TABS[of].map(([k, l]) => <button key={k} className={status === k ? 'on' : ''} onClick={() => setStatus(k)}>{l}</button>)}</div>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted small">Nothing here.</p> : <table className="tbl"><thead><tr><th>{of === 'sessions' ? 'Session' : 'Post'}</th><th>By</th><th>Details</th><th>Decide</th></tr></thead><tbody>
      {r.data!.items.map(s => { const ok = !busy && (why[s.id] ?? '').trim().length >= 5; const btn = (a: 'approve' | 'refuse' | 'stop', l: string) => <button className={a === 'approve' ? 'btn sm' : 'btn sm ghost'} disabled={!ok} onClick={() => act(s, a)}>{l}</button>;
        return <tr key={s.id}><td><b>{s.title}</b><div className="small muted">{s.name}{s.about ? ` · ${s.about}` : ''}</div>{s.photo ? <img src={s.photo.startsWith('/media/') ? API_URL + s.photo : s.photo} alt={s.title} style={{ maxWidth: 160, maxHeight: 120, marginTop: 6 }} /> : null}</td><td>{s.host ? `@${s.host}` : '—'}</td>
          <td className="small">{[s.startsAt ? when(s.startsAt) : '', s.minutes ? `${s.minutes} min` : '', HOW[s.how ?? ''], s.typeName, s.kind, s.area, s.seats ? `${s.seats} places` : '', s.price ? `₹${s.price.toLocaleString('en-IN')}` : ''].filter(Boolean).join(' · ')}</td>
          <td><span className="row"><input aria-label={`Reason for ${s.title}`} placeholder="Reason (5–300)" maxLength={300} value={why[s.id] ?? ''} onChange={e => setWhy({ ...why, [s.id]: e.target.value })} />
            {s.status === 'review' ? <>{btn('approve', 'Approve')}{btn('refuse', 'Refuse')}</> : btn('stop', 'Remove')}</span></td></tr>; })}</tbody></table>}</Gate>
  </Card>;
}
