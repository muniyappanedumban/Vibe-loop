/* How well the app runs (crashes, failed requests, services that don't answer), and which switches one person has and why. */
import { PersonBox } from './PersonBox';
import { useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { api, getUser, useApi } from '../api';
import { Off } from '../TurnOn';
import { Allowed } from './Allowed';
import { codeWord } from '../plainWords';
import { BlinkFrames } from './CheckCards';
import { Fresh } from '../Fresh';

type Day = { day: string; sessions?: number; crashed?: number; crashFreePct?: number | null; requests?: number; errors5xx?: number; availabilityPct?: number | null };
type Q = { target: number; windowDays: number; crashFreePct?: number | null; availabilityPct?: number | null; meetsTarget: boolean | null; days: Day[]; note: string };
function Quality({ path, title, field, of, bad }: { path: string; title: string; field: 'crashFreePct' | 'availabilityPct'; of: 'sessions' | 'requests'; bad: 'crashed' | 'errors5xx' }) {
  const { Card, Pill } = KIT; const r = useApi<Q>(`/admin/quality/${path}?days=30`); const d = r.data; const v = d?.[field] ?? null;
  return <Card title={title} extra={d && d.meetsTarget !== null ? <Pill tone={d.meetsTarget ? 'mint' : 'coral'}>{d.meetsTarget ? 'on target' : 'below target'}</Pill> : null}>
    {r.error ? <Off r={r} /> : !d ? <p className="muted">Loading…</p> : v === null ? <p className="muted">Nothing measured yet. {d.note}</p> : <><p><b>{v}%</b> in {d.windowDays} days. Target: {d.target}%.</p><p className="small muted">{d.note}</p>
      <details><summary className="small">Day by day</summary><table className="tbl"><thead><tr><th>Day</th><th>All</th><th>Failed</th><th>Good</th></tr></thead><tbody>{d.days.filter(x => x[of]).reverse().map(x => <tr key={x.day}><td>{x.day}</td><td>{x[of]}</td><td>{x[bad]}</td><td>{x[field]}%</td></tr>)}</tbody></table></details></>}</Card>;
}
const Crashes = () => <Quality path="crash-free" title="Sessions without a crash" field="crashFreePct" of="sessions" bad="crashed" />;
const Answers = () => <Quality path="availability" title="Requests the server answered" field="availabilityPct" of="requests" bad="errors5xx" />;

type Seen = { features: Record<string, { value: boolean; layers?: boolean; decidedBy: string }> };
function Inspector() { const { Card } = KIT; const [f, setF] = useState({ uid: '', platform: '', v: '' }); const [d, setD] = useState<Seen | null>(null); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const set = (x: Partial<typeof f>) => { setF({ ...f, ...x }); setD(null); };
  const look = async () => { setBusy(true); setMsg(''); const p = new URLSearchParams(); if (f.uid.trim()) p.set('uid', f.uid.trim()); if (f.platform) p.set('platform', f.platform); if (f.v.trim()) p.set('appVersion', f.v.trim());
    try { setD(await api<Seen>(`/admin/features/inspect?${p}`)); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const rows = Object.entries(d?.features ?? {}).filter(([k]) => k.toLowerCase().includes(q.trim().toLowerCase())).sort(([a], [b]) => a.localeCompare(b));
  return <Card title="Which switches one person has, and why"><p className="note">Leave the id empty to see what somebody who isn’t signed in gets.</p>
    <div className="row"><PersonBox aria-label="Person’s id" placeholder="Name, @name or ID" maxLength={40} value={f.uid} onChange={e => set({ uid: e.target.value })} /><select aria-label="Device" value={f.platform} onChange={e => set({ platform: e.target.value })}><option value="">any device</option><option value="android">Android</option><option value="ios">iPhone</option><option value="web">web</option></select>
      <input aria-label="App version" placeholder="App version" maxLength={20} value={f.v} onChange={e => set({ v: e.target.value })} /><button className="btn sm" disabled={busy} onClick={look}>Look</button></div>{msg ? <p className="small" role="alert">{msg}</p> : null}
    {d ? <><input className="mt" aria-label="Find a switch" placeholder="Find a switch" value={q} onChange={e => setQ(e.target.value)} /><div style={{ overflow: 'auto', maxHeight: 480 }}><table className="tbl"><thead><tr><th>Switch</th><th>For this person</th><th>Decided by</th></tr></thead><tbody>{rows.map(([k, x]) => <tr key={k}><td><a href={`#/switchdesk?q=${encodeURIComponent(k)}`}>{k}</a></td><td>{x.value ? 'on' : 'off'}</td><td className="small">{x.decidedBy}</td></tr>)}</tbody></table></div></> : null}</Card>; }

type Pii = { users: number; emailMissing: number; phoneMissing: number; verified: boolean; lookupsUseIndex: boolean; job: { state?: string; error?: string } };
function Encryption() { const { Card } = KIT; const r = useApi<Pii>('/admin/security/pii'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const d = r.data; const left = (d?.emailMissing ?? 0) + (d?.phoneMissing ?? 0);
  const go = async (p: string, body: unknown, ok: string) => { setBusy(true); setMsg(''); try { await api(`/admin/security/pii${p}`, { method: 'POST', body }); setMsg(ok); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  return <Card title="Encrypted e-mail addresses and phone numbers" extra={<button className="btn sm ghost" onClick={r.reload}>Reload</button>}>{r.error ? <Off r={r} /> : !d ? <p className="muted">Loading…</p> : <>
    <p>{left ? `${d.emailMissing} addresses and ${d.phoneMissing} numbers aren’t encrypted yet.` : 'All are encrypted.'} {d.verified ? 'Checked by the owner.' : 'Not checked by the owner yet.'} {d.lookupsUseIndex ? 'Sign-in uses the encrypted ones.' : 'Sign-in still uses the plain ones.'}</p>
    {d.job.state ? <p className="small">Encrypting: {codeWord(d.job.state)} {d.job.error}</p> : null}
    <div className="row"><button className="btn sm" disabled={busy || !left || d.job.state === 'running'} onClick={() => go('', undefined, 'Started')}>Encrypt the rest</button>
      {d.verified ? <button className="btn sm ghost" disabled={busy} onClick={() => go('/verify', { on: false }, 'Saved successfully.')}>Back to the plain ones</button> : <button className="btn sm ghost" disabled={busy || !!left} onClick={() => go('/verify', { on: true }, 'Saved successfully.')}>I checked it: the switch may take effect</button>}</div></>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>; }
const OwnerOnly = () => (getUser()?.role === 'owner' ? <Encryption /> : null);

type Devices = { activeDevices: Record<'day' | 'week' | 'month', number>; pushDevices: Record<string, number>; newDevicesByDay: { day: string; count: number }[]; accounts: { total: number; new7d: number }; note: string };
function Phones() { const { Card, Kpi } = KIT; const r = useApi<Devices>('/admin/installs'); const d = r.data;
  return <Card title="Devices" extra={<Fresh r={r} />}>{r.error ? <Off r={r} /> : !d ? <p className="muted">Loading…</p> : <><div className="kpis"><Kpi label="Active today" value={d.activeDevices.day.toLocaleString('en-IN')} /><Kpi label="Active in 7 days" value={d.activeDevices.week.toLocaleString('en-IN')} /><Kpi label="Active in 30 days" value={d.activeDevices.month.toLocaleString('en-IN')} /><Kpi label="Accounts" value={d.accounts.total.toLocaleString('en-IN')} sub={`${d.accounts.new7d.toLocaleString('en-IN')} new in 7 days`} /></div>
    <p className="small">Get notifications: {Object.entries(d.pushDevices).map(([k, n]) => `${k} ${n.toLocaleString('en-IN')}`).join(', ')}.</p>
    <details><summary>New devices by day</summary><table className="tbl"><tbody>{[...d.newDevicesByDay].reverse().map(x => <tr key={x.day}><td>{x.day}</td><td>{x.count.toLocaleString('en-IN')}</td></tr>)}</tbody></table></details><p className="note">{d.note}</p></>}</Card>; }

const CARDS: [string, () => ReactNode][] = [['analytics', Phones], ['ops', Crashes], ['ops', Answers], ['config', Inspector], ['moderation', BlinkFrames], ['security', OwnerOnly]];
export const SystemCheck = () => <Allowed cards={CARDS} />;
