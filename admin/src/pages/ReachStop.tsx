/* Vibe Reach emergency stop (EM-16-044): one press halts paid ads, promotions and campaign notifications. Stopping needs no second person; resuming does. /admin/reach/* (reach_stop.py). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Stop = { stopped: boolean; at?: number; by?: string; reason?: string; pausedCampaigns?: string[] };
const when = (t?: number) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');

export function ReachStop() {
  const { Card, Pill } = KIT; const r = useApi<Stop>('/admin/reach/stop'); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); setWhy(''); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  const stop = () => run(async () => { const s = await api<Stop>('/admin/reach/stop', { method: 'POST', body: { reason: why.trim() } }); return `Stopped. ${s.pausedCampaigns?.length ?? 0} running campaigns were paused.`; });
  const resume = () => run(async () => { const s = await api<{ resumedCampaigns?: number; promotionsKilled?: boolean }>('/admin/reach/resume', { method: 'POST' }); return `Resumed. ${s.resumedCampaigns ?? 0} campaigns run again.${s.promotionsKilled ? ' Promotions stay stopped until somebody resumes them in Promotion Centre.' : ''}`; });
  const s = r.data;
  return <Card title="Emergency stop for ads and promotions" extra={s ? <Pill tone={s.stopped ? 'red' : 'green'}>{s.stopped ? 'Stopped' : 'Running'}</Pill> : null}>
    <p className="note">Pauses every running ad campaign, holds campaign notifications and stops promotions. The stop in Promotion Centre only stops what people see.</p>
    {r.error ? <p className="small" role="alert">{r.error}</p> : null}
    {s?.stopped ? <><p>Stopped {when(s.at)} by {s.by}: {s.reason}</p><button className="btn sm" disabled={busy} onClick={resume}>Start again</button><p className="small muted">A second person may have to approve. Only the campaigns this stop paused start again.</p></>
      : s ? <div className="row"><input aria-label="Why everything stops" placeholder="Why (3 characters or more)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm danger" disabled={busy || why.trim().length < 3} onClick={stop}>Stop all ads and promotions now</button></div> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
