/* R155: public sessions and posts of the Hush & Glow modules: approve, refuse or stop. /admin/loop-sessions and /admin/loop-posts (moderation perm); you can't decide your own.
   Private ones are not listed: staff see them only through a report. */
import { useState } from 'react';
import { KIT } from '../App';
import { API_URL, api, useApi } from '../api';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Item = { id: string; name: string; title: string; about: string; how?: string; area: string; startsAt?: number; minutes?: number; seats?: number; typeName?: string; kind?: string | null; price?: number | null; photo?: string | null; status: string; host?: string; at?: number };
const TABS = { sessions: [['review', 'Waiting'], ['open', 'Open'], ['live', 'Live']], posts: [['review', 'Waiting'], ['open', 'Open'], ['agreed', 'Agreed']] } as const;
const HOW: Record<string, string> = { video: 'Video', audio: 'Audio', in_person: 'In person' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

type Side = { people: number; today: number; made: number; active: number; waiting: number; done: number; ended: number; reports: number };
const COLS: [keyof Side, string][] = [['people', 'People'], ['today', 'People today'], ['made', 'Started'], ['active', 'Active'], ['waiting', 'Waiting'], ['done', 'Completed'], ['ended', 'Ended or refused'], ['reports', 'Reports']];
/** The last 30 days of every module, Hush and Glow apart. A module nobody used has no row. */
function ModuleNumbers() {
  const { Card, Gate } = KIT; const r = useApi<Record<string, { name: string; hush: Side; glow: Side }>>('/admin/loop-modules/stats');
  return <Card title="Hush & Glow modules, last 30 days"><Gate rs={[r]}>{() => { const rows = Object.entries(r.data!).flatMap(([k, m]) => (['hush', 'glow'] as const).filter(s => COLS.some(([c]) => m[s][c])).map(s => ({ key: k + s, name: m.name, side: s === 'hush' ? 'Hush' : 'Glow', n: m[s] })));
    return !rows.length ? <p className="muted small">Nothing yet.</p> : <table className="tbl"><thead><tr><th>Module</th><th>Side</th>{COLS.map(([c, l]) => <th key={c}>{l}</th>)}</tr></thead><tbody>
      {rows.map(x => <tr key={x.key}><td>{x.name}</td><td>{x.side}</td>{COLS.map(([c]) => <td key={c}>{x.n[c]}</td>)}</tr>)}</tbody></table>; }}</Gate></Card>;
}
export const LoopReviews = () => <><ModuleNumbers /><LoopReview of="sessions" /><LoopReview of="posts" /></>;
function LoopReview({ of }: { of: 'sessions' | 'posts' }) {
  const { Card, Gate } = KIT; const first = useUrgentFirst(of === 'sessions' ? 'sessions' : 'loopposts'); const [status, setStatus] = useState<string>('review'); const r = useApi<{ items: Item[] }>(`/admin/loop-${of}?status=${status}`);
  const [why, setWhy] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (s: Item, action: 'approve' | 'refuse' | 'stop') => {
    setBusy(true); setMsg('');
    try { await api(`/admin/loop-${of}/${encodeURIComponent(s.id)}`, { method: 'POST', body: { action, reason: why[s.id].trim() } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title={of === 'sessions' ? 'Public sessions' : 'Public posts'} extra={<div className="tabs">{TABS[of].map(([k, l]) => <button key={k} className={status === k ? 'on' : ''} aria-pressed={status === k} onClick={() => setStatus(k)}>{l}</button>)}</div>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted small">Nothing here.</p> : <table className="tbl"><thead><tr><th>{of === 'sessions' ? 'Session' : 'Post'}</th><th>By</th><th>Details</th><th>Decide</th></tr></thead><tbody>
      {first(r.data!.items, s => s.status === 'review' && s.id).map(s => { const ok = !busy && (why[s.id] ?? '').trim().length >= 5; const btn = (a: 'approve' | 'refuse' | 'stop', l: string) => <button className={a === 'approve' ? 'btn sm' : 'btn sm ghost'} disabled={!ok} onClick={() => act(s, a)}>{l}</button>;
        return <tr key={s.id}><td><b>{s.title}</b><div className="small muted">{s.name}{s.about ? ` · ${s.about}` : ''}</div>{s.status === 'review' ? of === 'sessions' ? <WorkLine q="sessions" id={s.id} at={s.at} label={s.title} /> : <WorkLine q="loopposts" id={s.id} at={s.at} label={s.title} /> : null}{s.photo ? <img src={s.photo.startsWith('/media/') ? API_URL + s.photo : s.photo} alt={s.title} style={{ maxWidth: 160, maxHeight: 120, marginTop: 6 }} /> : null}</td><td>{s.host ? s.host : '—'}</td>
          <td className="small">{[s.startsAt ? when(s.startsAt) : '', s.minutes ? `${s.minutes} min` : '', HOW[s.how ?? ''], s.typeName, s.kind, s.area, s.seats ? `${s.seats} places` : '', s.price ? `₹${s.price.toLocaleString('en-IN')}` : ''].filter(Boolean).join(' · ')}</td>
          <td><span className="row"><input aria-label={`Reason for ${s.title}`} placeholder="Reason (5–300)" maxLength={300} value={why[s.id] ?? ''} onChange={e => setWhy({ ...why, [s.id]: e.target.value })} />
            {s.status === 'review' ? <>{btn('approve', 'Approve')}{btn('refuse', 'Refuse')}</> : btn('stop', 'Remove')}</span></td></tr>; })}</tbody></table>}</Gate>
  </Card>;
}
