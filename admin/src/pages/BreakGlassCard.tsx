/* Emergency admin access (EM-19): a security admin with two-factor sign-in gets every staff permission for up to 60 minutes. The owner is told at once; everything is audited. /admin/break-glass */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

export function BreakGlassCard() {
  const { Card, Pill } = KIT; const r = useApi<{ active: boolean; until: number | null; reason: string | null }>('/admin/break-glass'); const [why, setWhy] = useState(''); const [min, setMin] = useState(30); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); setWhy(''); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  return <Card title="Emergency access" extra={r.data ? <Pill tone={r.data.active ? 'red' : 'gray'}>{r.data.active ? 'On' : 'Off'}</Pill> : null}>
    <p className="note">Only for security admins, when something can’t wait. You get every staff permission for a short time. The owner and the other security admins are told at once.</p>
    {r.data?.active ? <><p>Until {new Date(r.data.until!).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}: {r.data.reason}</p><button className="btn sm" disabled={busy} onClick={() => run(() => api('/admin/break-glass', { method: 'DELETE' }), 'Ended')}>End it now</button></>
      : <div className="row"><input aria-label="Why emergency access is needed" placeholder="Why (10 characters or more)" maxLength={500} value={why} onChange={e => setWhy(e.target.value)} /><select aria-label="For how long" value={min} onChange={e => setMin(Number(e.target.value))}>{[15, 30, 60].map(m => <option key={m} value={m}>{m} minutes</option>)}</select>
        <button className="btn sm danger" disabled={busy || why.trim().length < 10} onClick={() => run(() => api('/admin/break-glass', { method: 'POST', body: { reason: why.trim(), minutes: min } }), 'Emergency access is on')}>Turn on</button></div>}
    {r.error ? <p role="alert" className="small">{r.error}</p> : null}{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
