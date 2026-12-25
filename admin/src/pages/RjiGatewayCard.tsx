// RAJI's own model server (RAJI command 05 and 07): limits, install with licence, and counts. GET/PUT /admin/rji/models, /figures, /install. Admin only; people never see this.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { sure } from '../Ask';
import { codeWord } from '../plainWords';

type Sum = { asked: number; failed: number; refused: number; shared: number; avgMs: number | null; avgWaitMs: number | null };
type Row = Sum & { name: string };
type Fig = { paidSpendInr: number; total: Sum; model: Row[]; feature: Row[]; plan: Row[]; warnings: string[]; note: string; installs: Record<string, { state: string; pct?: number; error?: string | null }>;
  now: { answering: number; waiting: number; resting: boolean; load: number; processors: number; freeRamMb: number | null; freeDiskGb: number } };
type Cat = Record<string, { size: string; ram: string; licence?: string; business?: boolean; licenceNote?: string }>;
type Cfg = Record<string, unknown> & { catalogue: Cat; serverModel: string; fallbackModel: string; modelByFeature: Record<string, string>; modelByPlan: Record<string, string> };
const LIMITS: [string, string, number, number, number][] = [['maxAtOnce', 'Answers at the same time', 1, 64, 1], ['queueMax', 'Most people waiting', 0, 1000, 1], ['queueSec', 'Longest wait (seconds)', 0, 60, 1], ['contextTokens', 'Memory of the talk (tokens)', 512, 32768, 1],
  ['temperature', 'Freedom of the answers (0 strict, 1.5 free)', 0, 1.5, 0.1], ['keepAliveMin', 'Unload the model after (minutes idle)', 0, 1440, 1], ['minFreeRamMb', 'Stop when free memory is under (MB, 0 = never)', 0, 512000, 1]];
const PLANS = ['free', 'plus', 'pro', 'business', 'enterprise']; const PART_NAMES: Record<string, string> = { chat: 'Chat', support: 'Help answers', translate: 'Translation', content: 'Captions and posts', biz: 'Business help', assist: 'Writing help', tools: 'Document tools', leads: 'Leads', auto: 'Automatic replies', editor: 'Editor' };
const PARTS = ['chat', 'support', 'translate', 'content', 'biz', 'assist', 'tools', 'leads', 'auto', 'editor'];

export default function RjiGatewayCard({ installed }: { installed: string[] }) {
  const { Card, Pill } = KIT; const [c, setC] = useState<Cfg | null>(null); const [f, setF] = useState<Fig | null>(null); const [days, setDays] = useState(7); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => Promise.all([api<Cfg>('/admin/rji/models').then(setC), api<Fig>(`/admin/rji/models/figures?days=${days}`).then(setF)]).then(() => undefined).catch(e => setMsg((e as Error).message)), [days]);
  useEffect(() => { void load(); }, [load]);
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); setMsg(''); try { await fn(); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = (body: Record<string, unknown>) => run(() => api('/admin/rji/models', { method: 'PUT', body }));
  if (!c || !f) return <Card title="Model server: limits and figures"><p>{msg || 'Loading…'}</p></Card>;
  const ok = Object.keys(c.catalogue).filter(m => c.catalogue[m].business); const sec = (n: number | null) => (n === null ? '–' : `${(n / 1000).toFixed(1)} s`);
  const pick = (label: string, value: string, none: string, on: (m: string) => void) => <label key={label}>{label} <select aria-label={`model for ${label}`} value={value} disabled={busy} onChange={e => on(e.target.value)}><option value="">{none}</option>{ok.map(m => <option key={m} value={m}>{codeWord(m)}</option>)}</select></label>;
  const choose = (key: 'modelByFeature' | 'modelByPlan', k: string, m: string) => { const v = { ...c[key] }; if (m) v[k] = m; else delete v[k]; void save({ [key]: v }); };
  const table = (title: string, rows: Row[]) => <div><b>{title}</b>{rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>{title}</th><th>Asked</th><th>Failed</th><th>No place</th><th>Shared</th><th>Answer time</th><th>Wait</th></tr></thead>
    <tbody>{rows.map(r => <tr key={r.name}><td>{r.name}</td><td>{r.asked}</td><td>{r.failed}</td><td>{r.refused}</td><td>{r.shared}</td><td>{sec(r.avgMs)}</td><td>{sec(r.avgWaitMs)}</td></tr>)}</tbody></table></div> : <p>Nothing yet.</p>}</div>;
  return <>
    {msg ? <p role="status">{msg}</p> : null}
    <Card title="Models and licences" extra={<Pill tone="mint">free models only</Pill>}><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Model</th><th>Size · memory</th><th>Licence</th><th>On the server</th></tr></thead><tbody>
      {Object.entries(c.catalogue).map(([m, x]) => { const p = f.installs[m]; const here = installed.includes(m); const going = p?.state === 'starting' || p?.state === 'downloading';
        return <tr key={m}><td>{m}</td><td>{x.size} · {x.ram}</td><td>{x.licence} {x.business ? null : <Pill tone="coral">not for business</Pill>}{x.licenceNote ? <span className="muted"> {x.licenceNote}</span> : null}</td>
          <td>{here ? <><Pill tone="mint">installed</Pill> <button type="button" className="btn sm ghost" disabled={busy} onClick={async () => (await sure(`Remove ${m} from the server?`)) && run(() => api('/admin/rji/models/install', { method: 'DELETE', body: { model: m } }))}>Remove</button></>
            : going ? `Downloading ${p.pct ?? 0}%` : x.business ? <button type="button" className="btn sm" disabled={busy} onClick={() => run(() => api('/admin/rji/models/install', { method: 'POST', body: { model: m } }))}>Install</button> : 'Blocked'}{p?.state === 'failed' ? <span className="muted"> Failed: {p.error}</span> : null}</td></tr>; })}</tbody></table></div></Card>
    <Card title="Which model answers"><div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{pick('Second try', c.fallbackModel, 'None', m => save({ fallbackModel: m }))}{PLANS.map(t => pick(`${t[0].toUpperCase()}${t.slice(1)} plan`, c.modelByPlan[t] ?? '', 'Main model', m => choose('modelByPlan', t, m)))}{PARTS.map(t => pick(PART_NAMES[t] ?? t, c.modelByFeature[t] ?? '', 'Main model', m => choose('modelByFeature', t, m)))}</div>
      <p className="muted">A choice for a part wins over a choice for a plan.</p></Card>
    <Card title="Limits"><div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{LIMITS.map(([k, l, min, max, step]) => <label key={k}>{l} <input key={String(c[k])} type="number" className="narrow" min={min} max={max} step={step} defaultValue={Number(c[k])} disabled={busy} onBlur={e => e.target.value !== '' && Number(e.target.value) !== Number(c[k]) && save({ [k]: Number(e.target.value) })} /></label>)}</div>
      <p className="muted">For each server process. When there is no place, RAJI answers by its rules.</p></Card>
    <Card title="Figures" extra={<Pill tone="mint">Paid AI spend: ₹{f.paidSpendInr}</Pill>}>
      <div className="row" style={{ gap: 12 }}><label>Days <select value={days} onChange={e => setDays(Number(e.target.value))}>{[1, 7, 30, 90].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></label><button type="button" className="btn sm" disabled={busy} onClick={() => run(async () => undefined)}>Refresh</button></div>
      {f.warnings.map(w => <p key={w}><Pill tone="amber">Look</Pill> {w}</p>)}
      <p>{f.total.asked} asked, {f.total.failed} failed, {f.total.refused} with no place, {f.total.shared} shared. Answer time {sec(f.total.avgMs)}, wait {sec(f.total.avgWaitMs)}.</p>
      <p>Now: {f.now.answering} answering, {f.now.waiting} waiting. Processor load {f.now.load} of {f.now.processors}. Free memory {f.now.freeRamMb === null ? 'not known here' : `${f.now.freeRamMb} MB`}. Free disk {f.now.freeDiskGb} GB.</p>
      {table('Model', f.model)}{table('Part of RAJI', f.feature)}{table('Plan', f.plan)}<p className="muted">{f.note} No person, question or answer is kept in these figures.</p></Card>
  </>;
}
