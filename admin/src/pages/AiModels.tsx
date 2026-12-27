/* R71 LoopVib's own AI models: what is live, how good each version is, train a new one, put one live, go back. A new version never goes live by itself,
   and the server refuses one that scores too low or is too slow. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Version = { id: string; name: string; version: number; mode: string; status: string; metrics: { score?: number; elsewhere?: boolean; liveScore?: number; liveVersion?: number; p95ms?: number; n?: number }; trainedAt: number; trainedBy: string; parentVersion: number | null };
type Got = { registered: { name: string; modes: string[]; floor: number }[]; versions: Version[]; waiting?: Record<string, { handle: string; at: number; reason: string }> };
const SIDE: Record<string, string> = { hush: 'Hush', glow: 'Glow', both: 'Hush and Glow' };
/** The server's short name in words. */
const said = (k: string) => k === 'raji_topic' ? 'RAJI finds the topic' : (k[0].toUpperCase() + k.slice(1)).replace(/_/g, ' ');
export function AiModels() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Got | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [reason, setReason] = useState('');
  const load = useCallback(async () => { try { setD(await api<Got>('/admin/ai/models')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(done); setReason(''); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!d) return <Card title="AI models"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const why = reason.trim().length >= 5;
  return <Card title="AI models">
    <p className="muted small">These models run on our own servers. Training makes a new version; it goes live only when you choose it. Private Hush content is never used for training.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <label className="small">Reason (needed to put a version live or go back) <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
    {d.registered.map(r => { const own = d.versions.filter(v => v.name === r.name); return <section key={r.name}>
      {Object.entries(d.waiting ?? {}).filter(([k]) => k.startsWith(`${r.name}:`)).map(([k, w]) => <p key={k} role="status"><Pill tone="amber">waits for a second person</Pill> Version {k.split(':')[1]}: asked by {w.handle}, “{w.reason}”. Somebody else has to put it live.</p>)}
      <h4>{said(r.name)} <span className="muted small">lowest score allowed: {r.floor}</span></h4>
      <div className="row">{r.modes.map(m => <button key={m} className="btn sm" disabled={busy} onClick={() => run(() => api(`/admin/ai/models/${r.name}/train`, { method: 'POST', body: { mode: m } }), 'A new version was trained. It is not live.')}>Train for {SIDE[m] ?? m}</button>)}</div>
      {own.length ? <table className="tbl"><thead><tr><th>Version</th><th>For</th><th>Score</th><th>Speed</th><th>State</th><th /></tr></thead><tbody>
        {own.map(v => <tr key={v.id}><td>{v.version}</td><td>{SIDE[v.mode] ?? v.mode}</td><td>{v.metrics.score ?? '–'}{v.metrics.elsewhere ? <small className="muted"><br />not measured here</small> : v.metrics.liveScore != null ? <small className="muted"><br />version {v.metrics.liveVersion}: {v.metrics.liveScore} on the same sentences</small> : null}</td><td>{v.metrics.p95ms != null ? `${v.metrics.p95ms} ms` : '–'}</td>
          <td><Pill tone={v.status === 'active' ? 'mint' : 'violet'}>{v.status === 'active' ? 'live' : v.status}</Pill></td>
          <td>{v.status === 'active' ? (v.parentVersion ? <button className="btn sm ghost" disabled={busy || !why} onClick={() => run(() => api(`/admin/ai/models/${r.name}/rollback?mode=${v.mode}`, { method: 'POST', body: { reason: reason.trim() } }), `Version ${v.parentVersion} is live again.`)}>Go back to {v.parentVersion}</button> : null)
            : <button className="btn sm" disabled={busy || !why} onClick={() => { let wait = false; void run(async () => { wait = !!(await api<{ waiting?: object }>(`/admin/ai/models/${r.name}/versions/${v.version}/activate`, { method: 'POST', body: { reason: reason.trim() } })).waiting; }, '').then(() => setMsg(m => m || (wait ? 'Your yes is written down. A second person has to put it live too.' : `Version ${v.version} is live.`))); }}>Put live</button>}</td></tr>)}
      </tbody></table> : <p className="muted small">No version trained yet.</p>}
    </section>; })}
    {!d.registered.length ? <p className="muted small">No models on this server.</p> : null}
  </Card>;
}
