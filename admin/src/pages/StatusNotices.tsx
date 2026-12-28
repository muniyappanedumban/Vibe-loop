/* Service status notices (EM-17-128): what people see on the public status page (GET /status/public). Live checks
   (API, database, realtime) are automatic; post a notice for anything else — level, affected part, optional end time.
   Planned work: give a start time. Until then it changes nothing on the status page, and the app shows a note people can close (maintenanceHeadsUp). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { istToMs } from '../schedules';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { PageActions } from '../PageHead';

type N = { title: string; body: string; level: 'info' | 'degraded' | 'outage'; part: string | null; until: number | null; startsAt?: number | null };
const PARTS = ['', 'api', 'database', 'realtime', 'media', 'payments', 'notifications', 'calls'];
export function StatusNoticesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<N[]>('/admin/status/notices'); const pub = useApi<any>('/status/public');
  const [list, setList] = useState<N[]>([]); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setList(r.data); }, [r.data]);
  const save = async () => { setMsg(null); try { await api('/admin/status/notices', { method: 'PUT', body: list }); setMsg('Published'); r.reload(); pub.reload(); } catch (e: any) { setMsg(e?.message ?? 'Save failed'); } };
  const set = (i: number, k: keyof N, v: any) => setList(l => l.map((n, j) => (j === i ? { ...n, [k]: v } : n)));
  return <>
    <Card title="Public status right now"><Gate rs={[pub]}>{() => <p><b>{pub.data.overall}</b> · {Object.entries(pub.data.parts).map(([k, v]) => `${k}: ${v === 'operational' && !pub.data.checked?.includes(k) ? 'not checked' : v}`).join(' · ')}</p>}</Gate></Card>
    <p className="small muted">Maintenance that pauses the app, one part or one zone between two times: <a href="#/schedules">Scheduled switches</a>. It is listed here by itself.</p>
    <Card title="Notices" extra={<span className="muted small">Shown to everyone, signed in or not. Don't include internal details.</span>}>
      <Gate rs={[r]}>{() => <>
        {list.map((n, i) => <div key={i} className="row" style={{ gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
          <input aria-label="Title" placeholder="Title" value={n.title} maxLength={120} onChange={e => set(i, 'title', e.target.value)} />
          <input aria-label="Details (optional)" placeholder="Details (optional)" value={n.body} maxLength={600} onChange={e => set(i, 'body', e.target.value)} style={{ minWidth: 280 }} />
          <select value={n.level} onChange={e => set(i, 'level', e.target.value)} aria-label="Level"><option value="info">Info</option><option value="degraded">Degraded</option><option value="outage">Outage</option></select>
          <select value={n.part ?? ''} onChange={e => set(i, 'part', e.target.value || null)} aria-label="Part">{PARTS.map(p => <option key={p} value={p}>{p ? codeWord(p) : 'Whole service'}</option>)}</select>
          <label className="small muted">Starts <input type="datetime-local" aria-label="Planned work starts (India time)" title="Planned work: the app shows a note before it starts (switch maintenanceHeadsUp)" onChange={e => set(i, 'startsAt', istToMs(e.target.value))} /></label>
          <label className="small muted">Until <input type="datetime-local" aria-label="Until (India time)" onChange={e => set(i, 'until', istToMs(e.target.value))} /></label>
          <button className="btn sm ghost" onClick={() => setList(l => l.filter((_, j) => j !== i))}>Remove</button>
        </div>)}
        <PageActions><button className="btn sm ghost" onClick={() => setList(l => [...l, { title: '', body: '', level: 'info', part: null, until: null }])}>Add notice</button></PageActions>{' '}
        <button className="btn sm ink" onClick={save}>Publish</button>{msg && <p className="note">{msg}</p>}
      </>}</Gate>
    </Card>
  </>;
}
