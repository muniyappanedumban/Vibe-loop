// The paid-AI lock (owner 13 Dec: all AI at zero cost). GET/PUT /admin/paid-ai. While locked no paid AI service is called anywhere and the
// model address must be on the server's own list. Owner, 16 Dec: closed for good (closed: true), so there is no button then. Otherwise only the owner can open it, with the second check; any config admin can lock it again.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Lock = { closed?: boolean; on: boolean; reason: string | null; by: string | null; at: number | null; hosts: string[] };

export default function PaidAiCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Lock | null>(null); const [reason, setReason] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { api<Lock>('/admin/paid-ai').then(setD).catch(e => setMsg((e as Error).message)); }, []);
  const save = async (on: boolean) => {
    setBusy(true); setMsg('');
    try { setD(await api<Lock>('/admin/paid-ai', { method: 'PUT', body: { on, reason: reason.trim() } })); setReason(''); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const short = reason.trim().length < 10;
  return <Card title="Paid AI services" extra={d ? <Pill tone={d.on ? 'coral' : 'mint'}>{d.on ? 'allowed: may cost money' : d.closed ? 'closed: zero cost' : 'locked: zero cost'}</Pill> : undefined}>
    {d ? <>
      <p>{d.on ? 'Paid AI services may be called. Each use can cost money.' : 'No paid AI service is called anywhere. RAJI uses only the free model on our own server, and its address must be on the server’s own list.'}</p>
      {d.by ? <p>Last changed by {d.by}{d.at ? ' on ' + new Date(d.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : ''}: {d.reason}</p> : null}
      <p>Services this lock covers: {d.hosts.join(', ')}</p>
      {d.closed ? <p>This is the owner’s rule and cannot be changed here.</p> : <><label>Reason (10 letters or more) <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <div className="row" style={{ gap: 12 }}>
        {d.on ? <button type="button" className="btn sm" disabled={busy || short} onClick={() => save(false)}>Lock again</button>
          : <button type="button" className="btn sm ghost" disabled={busy || short} onClick={() => save(true)}>Allow paid AI (owner only, asks for the second check)</button>}
      </div></>}
    </> : null}
    {msg ? <p>{msg}</p> : null}
  </Card>;
}
