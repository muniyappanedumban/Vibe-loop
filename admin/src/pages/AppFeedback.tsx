/* App feedback (CAT10K M054.A09): answers to the in-app "How is VibeLoop for you?" prompt — average, spread and notes,
   without names. GET /admin/feedback?app=. Needs analytics.read. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Sum = { count: number; average: number | null; byScore: Record<string, number>; notes: { app: string; score: number; note: string; at: number }[] };
export function AppFeedbackPage() {
  const { Gate, Card } = KIT; const [app, setApp] = useState('');
  const r = useApi<Sum>(`/admin/feedback${app ? `?app=${app}` : ''}`);
  return <Card title="App feedback (last 180 days)" extra={<select value={app} onChange={e => setApp(e.target.value)} aria-label="App"><option value="">Glow + Hush</option><option value="glow">Glow</option><option value="hush">Hush</option></select>}>
    <Gate rs={[r]}>{() => { const d = r.data!; const max = Math.max(1, ...Object.values(d.byScore));
      return <>
        <p><b>{d.average ?? '—'}</b> average from {d.count} answers</p>
        <table><tbody>{[5, 4, 3, 2, 1].map(s => <tr key={s}><td>{s}</td><td style={{ width: 240 }}><div style={{ height: 10, width: `${(100 * (d.byScore[s] ?? 0)) / max}%`, background: '#6C3BFF', borderRadius: 4 }} /></td><td>{d.byScore[s] ?? 0}</td></tr>)}</tbody></table>
        <h4>Notes</h4>{d.notes.length ? d.notes.map((n, i) => <p key={i} className="small"><b>{n.score}/5 · {n.app}</b> — {n.note} <span className="muted">{new Date(n.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</span></p>) : <p className="muted">No notes yet.</p>}
      </>; }}</Gate>
  </Card>;
}
