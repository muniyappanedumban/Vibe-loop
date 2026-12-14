/* Emergency location stop. "Everything" switches every feature off for everyone at once (location_rules.put_emergency). A single
   feature is stopped India-wide through its place rule. Both need a second admin: nothing changes until they approve. */
import { useEffect, useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Pending = { id: string; target: string; key: string | null; off: boolean | null; asked: string; at: number; summary: string };
type Current = { emergencyOff: boolean; by: string | null; at: number | null; version?: string; pending?: Pending[] };
const ALL = '__all__';

export function EmergencyStopCard({ keys, reason, run, off, nameOf, inside }: { keys: string[]; reason: string; run: (f: () => Promise<unknown>, done: string) => Promise<unknown>; off: boolean; nameOf?: (key: string) => string; inside?: ReactNode }) {
  const { Card } = KIT;
  const [cur, setCur] = useState<Current | null>(null);
  const [scope, setScope] = useState(ALL);
  const [err, setErr] = useState<string | null>(null);
  const [featPending, setFeatPending] = useState<Pending[]>([]);
  const [featVersion, setFeatVersion] = useState<string | undefined>(undefined);
  const load = () => api<Current>('/admin/features/where-emergency').then(setCur).catch(e => setErr((e as Error).message));
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (scope === ALL) { setFeatPending([]); return; }
    api<{ pending: Pending[] }>(`/admin/features/where/${encodeURIComponent(scope)}/pending`).then(r => setFeatPending(r.pending)).catch(() => setFeatPending([]));
    api<{ stopVersion: string }>(`/admin/features/where/${encodeURIComponent(scope)}`).then(r => setFeatVersion(r.stopVersion)).catch(() => setFeatVersion(undefined));
  }, [scope]);
  const when = cur?.at ? new Date(cur.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : null;

  const ask = (stop: boolean) => run(async () => {
    if (scope === ALL) await api('/admin/features/where-emergency', { method: 'PUT', body: { off: stop, reason, version: cur?.version } });
    else await api(`/admin/features/where/${encodeURIComponent(scope)}/emergency`, { method: 'PUT', body: { off: stop, reason, version: featVersion } });
  }, stop ? 'Sent for a second admin: stop' : 'Sent for a second admin: lift');

  return <Card title="Emergency location stop">
    <p className="small">{cur === null ? 'Loading…' : cur.emergencyOff ? <b>Stopped: everything is off for everyone right now</b> : 'Not stopped: features run as their switches and place rules say'}
      {cur?.by ? ` (set by ${cur.by}${when ? `, ${when}` : ''})` : ''}</p>
    <p className="muted small">It can take up to a minute to reach everyone.</p>
    {inside}
    <div className="row">
      <label className="small">What to stop <select value={scope} onChange={e => setScope(e.target.value)} disabled={off}>
        <option value={ALL}>Everything, everywhere</option>
        {keys.map(k => <option key={k} value={k}>{nameOf ? nameOf(k) : k} (all of India)</option>)}
      </select></label>
      <button className="btn sm" disabled={off || !reason || (scope === ALL && cur?.emergencyOff === true)} onClick={() => ask(true)}>Ask to stop</button>
      <button className="btn sm ghost" disabled={off || !reason || (scope === ALL && cur?.emergencyOff !== true)} onClick={() => ask(false)}>Ask to lift</button>
    </div>
    {(scope === ALL ? (cur?.pending ?? []) : featPending).map(p => <p key={p.id} className="small">Waiting for a second admin: {p.off ? 'stop' : 'lift'} {p.key ?? 'everything'}, asked by {p.asked} at {new Date(p.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</p>)}
    <p className="muted small">A single feature is stopped India-wide. For one state or district, use Where on the feature.</p>
    {err ? <p className="small" style={{ color: 'var(--danger, #b00)' }}>{err}</p> : null}
  </Card>;
}

/** The card on its own page (Emergency stops): it loads the list of switches, asks for the reason and shows the answer itself. */
export function EmergencyLocationStop({ nameOf }: { nameOf?: (key: string) => string }) {
  const [keys, setKeys] = useState<string[]>([]); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { api<{ key: string }[]>('/admin/features/registry').then(r => setKeys((Array.isArray(r) ? r : []).map(x => x.key))).catch(() => setKeys([])); }, []);
  const run = async (f: () => Promise<unknown>, done: string) => {
    setBusy(true); setMsg(null);
    try { await f(); setMsg(done); setReason(''); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <EmergencyStopCard keys={keys} reason={reason.trim().length >= 5 ? reason.trim() : ''} run={run} off={busy} nameOf={nameOf} inside={<>
    <label className="small" style={{ display: 'grid', gap: 4 }}>Reason (5–300 characters, kept in the history)
      <input className="wide" aria-label="Reason for the emergency stop" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
    {msg ? <p className="muted small" role="status">{msg}</p> : null}
  </>} />;
}
