/* R155: public sessions of the Hush & Glow modules: approve, refuse or stop. /admin/loop-sessions (moderation perm); you can't decide your own.
   Private sessions are not listed: staff see them only through a report. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Item = { id: string; name: string; title: string; about: string; how: string; area: string; startsAt: number; minutes: number; seats: number; status: string; host?: string };
const TABS = [['review', 'Waiting'], ['open', 'Open'], ['live', 'Live']] as const;
const HOW: Record<string, string> = { video: 'Video', audio: 'Audio', in_person: 'In person' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function LoopSessionReview() {
  const { Card, Gate } = KIT; const [status, setStatus] = useState<string>('review'); const r = useApi<{ items: Item[] }>(`/admin/loop-sessions?status=${status}`);
  const [why, setWhy] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (s: Item, action: 'approve' | 'refuse' | 'stop') => {
    setBusy(true); setMsg('');
    try { await api(`/admin/loop-sessions/${encodeURIComponent(s.id)}`, { method: 'POST', body: { action, reason: why[s.id].trim() } }); setMsg('Saved'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title="Public sessions" extra={<div className="tabs">{TABS.map(([k, l]) => <button key={k} className={status === k ? 'on' : ''} onClick={() => setStatus(k)}>{l}</button>)}</div>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted small">Nothing here.</p> : <table className="tbl"><thead><tr><th>Session</th><th>Host</th><th>When and how</th><th>Decide</th></tr></thead><tbody>
      {r.data!.items.map(s => { const ok = !busy && (why[s.id] ?? '').trim().length >= 5; const btn = (a: 'approve' | 'refuse' | 'stop', l: string) => <button className={a === 'approve' ? 'btn sm' : 'btn sm ghost'} disabled={!ok} onClick={() => act(s, a)}>{l}</button>;
        return <tr key={s.id}><td><b>{s.title}</b><div className="small muted">{s.name}{s.about ? ` · ${s.about}` : ''}</div></td><td>{s.host ? `@${s.host}` : '—'}</td>
          <td className="small">{[when(s.startsAt), `${s.minutes} min`, HOW[s.how], s.area, `${s.seats} places`].filter(Boolean).join(' · ')}</td>
          <td><span className="row"><input aria-label={`Reason for ${s.title}`} placeholder="Reason (5–300)" maxLength={300} value={why[s.id] ?? ''} onChange={e => setWhy({ ...why, [s.id]: e.target.value })} />
            {s.status === 'review' ? <>{btn('approve', 'Approve')}{btn('refuse', 'Refuse')}</> : btn('stop', 'Stop session')}</span></td></tr>; })}</tbody></table>}</Gate>
  </Card>;
}
