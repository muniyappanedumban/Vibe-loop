/* Emergency location stop. "Everything" switches every feature off for everyone at once (location_rules.put_emergency). A single
   feature is stopped India-wide through its place rule. Both need a second admin: nothing changes until they approve. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Pending = { id: string; target: string; key: string | null; off: boolean | null; asked: string; at: number; summary: string };
type Current = { emergencyOff: boolean; by: string | null; at: number | null; version?: string; pending?: Pending[] };
const ALL = '__all__';

export function EmergencyStopCard({ keys, reason, run, off }: { keys: string[]; reason: string; run: (f: () => Promise<unknown>, done: string) => Promise<unknown>; off: boolean }) {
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
    <p className="muted small">Takes effect on every server at the next request (shared cache). A single local dev server without Redis can lag up to CONFIG_CACHE_TTL_SEC.</p>
    <div className="row">
      <label className="small">Scope <select value={scope} onChange={e => setScope(e.target.value)} disabled={off}>
        <option value={ALL}>Everything, everywhere</option>
        {keys.map(k => <option key={k} value={k}>{k} (India-wide)</option>)}
      </select></label>
      <button className="btn sm" disabled={off || !reason || (scope === ALL && cur?.emergencyOff === true)} onClick={() => ask(true)}>Ask to stop</button>
      <button className="btn sm ghost" disabled={off || !reason || (scope === ALL && cur?.emergencyOff !== true)} onClick={() => ask(false)}>Ask to lift</button>
    </div>
    {(scope === ALL ? (cur?.pending ?? []) : featPending).map(p => <p key={p.id} className="small">Waiting for a second admin: {p.off ? 'stop' : 'lift'} {p.key ?? 'everything'}, asked by {p.asked} at {new Date(p.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</p>)}
    <p className="muted small">A single feature is stopped India-wide. For one state or district, use Where on the feature.</p>
    {err ? <p className="small" style={{ color: 'var(--danger, #b00)' }}>{err}</p> : null}
  </Card>;
}
