/* App feedback (CAT10K M054.A09): answers to the in-app "How is LoopVib for you?" prompt — average, spread and notes,
   without names. GET /admin/feedback?app=. Needs analytics.read. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { MetaCells, MetaHead, useWorkMeta } from './WorkMeta';
import { byUrgency } from '../workMeta';

type Sum = { count: number; average: number | null; byScore: Record<string, number>; notes: { id?: string; app: string; score: number; note: string; at: number }[] };
export function AppFeedbackPage() {
  const { Gate, Card } = KIT; const [app, setApp] = useState('');
  const r = useApi<Sum>(`/admin/feedback${app ? `?app=${app}` : ''}`); const wm = useWorkMeta('feedback', true);      // UX 59: each note is worked like a ticket
  return <Card title="App feedback (last 180 days)" extra={<select value={app} onChange={e => setApp(e.target.value)} aria-label="App"><option value="">Glow + Hush</option><option value="glow">Glow</option><option value="hush">Hush</option></select>}>
    <Gate rs={[r]}>{() => { const d = r.data!; const max = Math.max(1, ...Object.values(d.byScore));
      return <>
        <p><b>{d.average ?? '—'}</b> average from {d.count} answers</p>
        <table><tbody>{[5, 4, 3, 2, 1].map(s => <tr key={s}><td>{s}</td><td style={{ width: 240 }}><div style={{ height: 10, width: `${(100 * (d.byScore[s] ?? 0)) / max}%`, background: '#6C3BFF', borderRadius: 4 }} /></td><td>{d.byScore[s] ?? 0}</td></tr>)}</tbody></table>
        <h4>Notes</h4>{wm.msg ? <p className="small" role="status">{wm.msg}</p> : null}
        {!d.notes.length ? <p className="muted">No notes yet.</p> : wm.ok && d.notes.every(n => n.id) ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Note</th><th>Score</th><MetaHead wm={wm} /></tr></thead><tbody>
          {byUrgency(d.notes.filter(n => !['fixed', 'wont_fix'].includes(wm.meta[n.id!]?.state ?? '')), n => wm.meta[n.id!], n => n.at).concat(d.notes.filter(n => ['fixed', 'wont_fix'].includes(wm.meta[n.id!]?.state ?? ''))).map(n =>
            <tr key={n.id}><td className="small">{n.note}<div className="muted">{n.app} · week of {new Date(n.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</div></td><td>{n.score}/5</td><MetaCells wm={wm} id={n.id!} at={n.at} label={n.note.slice(0, 40)} /></tr>)}
        </tbody></table><p className="small muted">Open notes first, the most urgent on top. Fixed and Not doing go to the end. Notes carry no name.</p></div>
        : d.notes.map((n, i) => <p key={i} className="small"><b>{n.score}/5 · {n.app}</b> — {n.note} <span className="muted">{new Date(n.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</span></p>)}
      </>; }}</Gate>
  </Card>;
}
