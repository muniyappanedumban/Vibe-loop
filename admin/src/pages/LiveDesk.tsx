/* Live streams running now, the ones to look at first on top (routes_live.py). Stopping one needs a reason: the host reads it, and it is audited. */
import { useState } from 'react';
import { api, useApi } from '../api';
import { KIT } from '../App';

type Live = { id: string; title: string; hostId: string; host?: { handle: string; name: string }; status: string; audience: string; startedAt: number | null; endedAt: number | null; peakViewers: number; mode: string; reasons?: string[] };
const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : '—');

export function LiveDesk() {
  const { Card, Pill, ApiErr } = KIT;
  const [status, setStatus] = useState('live'); const r = useApi<Live[]>(`/admin/live?status=${status}`);
  const [pick, setPick] = useState<string | null>(null); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const stop = async (id: string) => {
    setBusy(true); setMsg('');
    try { const d = await api<{ roomClosed: boolean }>(`/admin/live/${encodeURIComponent(id)}/stop`, { method: 'POST', body: { reason: reason.trim() } }); setMsg(d.roomClosed ? 'Stopped' : 'Stopped here, but the video server did not confirm that the room is closed. Check it there.'); setPick(null); setReason(''); r.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title="Live streams" extra={<div className="row"><select aria-label="Which streams" value={status} onChange={e => { setStatus(e.target.value); setPick(null); }}><option value="live">Running now</option><option value="stopped">Stopped by staff</option><option value="ended">Ended</option></select>
    <button className="btn sm ghost" onClick={() => r.reload()}>Refresh</button></div>}>
    {msg ? <p className="note" role="status">{msg}</p> : null}
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : !r.data.length ? <p className="empty">No streams here.</p> : <table className="tbl"><thead><tr><th>Stream</th><th>Host</th><th>For</th><th>Most viewers</th><th>Started</th><th>Look because</th><th></th></tr></thead><tbody>
      {r.data.map(v => <tr key={v.id}><td>{v.title} {v.mode === 'audio' ? <Pill>audio</Pill> : null}</td><td>{v.host?.handle ?? v.hostId}</td><td>{v.audience}</td><td>{v.peakViewers}</td><td className="small">{when(v.startedAt)}</td>
        <td className="small">{v.reasons?.join(', ')}</td>
        <td>{v.status !== 'live' ? null : pick !== v.id ? <button className="btn sm danger" onClick={() => { setPick(v.id); setReason(''); }}>Stop</button>
          : <div className="row"><input aria-label="Reason, the host reads it" placeholder="Reason, the host reads it" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} />
            <button className="btn sm danger" disabled={busy || reason.trim().length < 5} onClick={() => stop(v.id)}>Stop the stream</button><button className="btn sm ghost" onClick={() => setPick(null)}>Cancel</button></div>}</td></tr>)}
    </tbody></table>}
  </Card>;
}
