import { useState } from 'react';
import { api, useApi } from '../api';
import { KIT } from '../App';

type Emergency = { on: boolean; reason: string; by: string; at: number | null };
type History = { items: { by: string; at: number; serverModel: string; phoneModelName: string }[] };

/** RAJI off for everyone now: one admin turns it on at once (reason required); off is the owner or a second person. Audited. */
export default function RjiEmergencyCard({ state, onChange }: { state?: Emergency; onChange: () => void }) {
  const { Card, Pill } = KIT; const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const on = !!state?.on;
  const go = async () => { try { const r = await api<Emergency & { status?: string }>('/admin/rji/emergency', { method: 'POST', body: { on: !on, reason } }); setMsg(r && 'on' in r ? null : 'Sent for a second person to approve.'); setReason(''); onChange(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="RAJI emergency stop" extra={<Pill tone={on ? 'coral' : 'mint'}>{on ? 'RAJI is OFF for everyone' : 'running'}</Pill>}>
    {on && state ? <p className="small">Stopped by {state.by}{state.at ? ` at ${new Date(state.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}` : ''}: {state.reason}</p> : null}
    <div className="row" style={{ gap: 6 }}>
      <input aria-label="Reason (required)" placeholder="Reason (required)" value={reason} onChange={e => setReason(e.target.value)} style={{ flex: 1 }} />
      <button className={on ? 'btn' : 'btn danger'} disabled={reason.trim().length < 5} onClick={go}>{on ? 'Turn RAJI back on' : 'Turn RAJI off for everyone now'}</button>
    </div>
    <p className="muted small">Turning it back on needs the owner or a second person.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

/** Earlier model settings and a one-step rollback (reason required, audited). */
export function RjiModelRollbackCard({ onDone }: { onDone: () => void }) {
  const { Card } = KIT; const h = useApi<History>('/admin/rji/models/history'); const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const back = async () => { try { await api('/admin/rji/models/rollback', { method: 'POST', body: { reason } }); setReason(''); setMsg('Rolled back.'); h.reload(); onDone(); } catch (e) { setMsg((e as Error).message); } };
  const items = h.data?.items ?? [];
  return <Card title="Model settings history">
    {items.length ? <table className="tbl"><tbody>{items.map((x, i) => <tr key={i}><td>{new Date(x.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{x.by}</td><td>{x.serverModel}</td><td className="muted">{x.phoneModelName || '-'}</td></tr>)}</tbody></table> : <p className="muted">No earlier settings saved yet.</p>}
    <div className="row" style={{ gap: 6 }}>
      <input aria-label="Reason (required)" placeholder="Reason (required)" value={reason} onChange={e => setReason(e.target.value)} style={{ flex: 1 }} />
      <button className="btn" disabled={!items.length || reason.trim().length < 5} onClick={back}>Roll back to the previous setting</button>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
