/* Vitals: live system health from GET /admin/vitals (ops.read). Every number is measured by the API when the page
   loads (or on Refresh). A probe that fails shows its error instead of a number; nothing is sampled or invented. */
import { ServerCalls } from './StaffTools';
import { KIT } from '../App';
import { useState } from 'react';
import { sure } from '../Ask';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { AppQuality } from './AppQuality';
import { ErrorDesk, HealthBoard } from './ErrorDesk';

type Probe = { ok: boolean | null; ms?: number; error?: string; status?: string };
type Sender = Probe & { plug: string | null; sent: number; failed: number };
type V = {
  at: number; env: string; probeMs: number;
  api: { ok: boolean; version: string; uptimeSec: number; pid: number };
  db: Probe & { sizeBytes?: number; connections?: number; revision?: string | null };
  redis: Probe & { memoryBytes?: number; keys?: number };
  realtime: { socketsThisProcess: number; usersThisProcess: number; usersOnline: number; scope: string };
  media: Probe & { path: string; totalBytes?: number; usedBytes?: number; freeBytes?: number };
  backups: Probe & { newest?: string; ageHours?: number; sizeBytes?: number; count?: number; drill?: { ok: boolean; at: number; tables?: number | null; rows?: number | null; seconds?: number | null; ageDays: number; stale: boolean; dump?: string; users?: number; error?: string } | null };
  work: { key: string; label: string; byStatus: Record<string, number> | null }[];
  push: { ok: boolean | null; last24h?: Record<string, number>; total?: number; failureRate?: number };
  rtc: { turnConfigured: boolean; note: string };
  sms?: Sender; email?: Sender; certs?: Record<string, number | null>;
};
type Obs = { sentry: boolean; release: string | null; lastHour: { requests: number; e5: number; e4: number; p95ms: number | null };
  series: { minute: number; n: number; e5: number }[]; alerts: { key: string; firing: boolean; severity: string; title: string; detail: string; runbook: string }[];
  groups?: { count: number; source: string; message: string; where?: string | null; first: number; last: number }[];
  errors: { at: number; source: string; message: string; stack: string; route?: string; path?: string; platform?: string; version?: string; fatal?: string }[] };
/** The last practice restore with its day: done or failed, how much was compared, how long it took. */
const drillLine = (d: V['backups']['drill']) => !d ? 'Not done yet' : `${d.ok ? 'Done' : 'FAILED'} on ${new Date(d.at * 1000).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' })}${d.stale ? ', due again' : ''}`
  + (d.ok ? d.tables ? `. ${d.tables} tables, ${(d.rows ?? 0).toLocaleString('en-IN')} rows the same${d.seconds != null ? `, ${d.seconds} s` : ''}` : '' : d.error ? `. ${d.error}` : '');
const OPEN = new Set(['open', 'pending', 'investigating', 'requested', 'review', 'queued', 'held']);
const bytes = (b?: number) => b == null ? '—' : b > 1e9 ? (b / 1e9).toFixed(1) + ' GB' : b > 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.round(b / 1e3) + ' KB';
const dur = (s: number) => s >= 86400 ? `${Math.floor(s / 86400)} d ${Math.floor(s % 86400 / 3600)} h` : s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min` : `${Math.floor(s / 60)} min`;

type Sink = { enabled: boolean; webhookUrl: string; minSeverity: 'low' | 'medium' | 'high'; tellStaff: boolean; emailOwner: boolean; news?: Record<string, News> };
type News = { app: boolean; mail: boolean };
const NEWS: [string, string][] = [['accounts', 'New accounts'], ['papers', 'Papers are waiting'], ['ending', 'Papers end within 30 days'], ['signins', 'Failed sign-ins'], ['errors', 'Server errors']];
function WhoIsTold() {
  const { Card, Gate, Toggle } = KIT;
  const r = useApi<Sink>('/admin/ops/alert-sink'); const [url, setUrl] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<string>) => { if (busy) return; setBusy(true); setMsg(''); try { setMsg(await f()); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'That did not work'); } finally { setBusy(false); } };
  const put = (body: Partial<Omit<Sink, 'news'>> & { news?: Record<string, Partial<News>> }) => run(async () => { await api('/admin/ops/alert-sink', { method: 'PUT', body }); return 'Saved successfully.'; });
  return <Card title="Who is told about alerts"><Gate rs={[r]}>{() => { const s = r.data!; return <>
    <p><Toggle label="Notice for staff" disabled={busy} on={s.tellStaff} onClick={() => put({ tellStaff: !s.tellStaff })} /> A notice in the app for the owner and staff who may see Vitals, once a day for each alert</p>
    <p><Toggle label="Email to the owner" disabled={busy} on={s.emailOwner} onClick={() => put({ emailOwner: !s.emailOwner })} /> An email to the owner, through your own mail server (Plugs)</p>
    <p><Toggle label="Webhook" disabled={busy || !s.webhookUrl} on={s.enabled} onClick={() => put({ enabled: !s.enabled })} /> A message to your own web address: {s.webhookUrl || 'none set'}. Only this one works while the database is down.</p>
    <div className="row"><input type="password" autoComplete="off" maxLength={500} aria-label="Webhook address" placeholder="https://…" value={url} onChange={e => setUrl(e.target.value)} />
      <button className="btn sm" disabled={busy || !url.startsWith('https://')} onClick={() => run(async () => { await api('/admin/ops/alert-sink', { method: 'PUT', body: { webhookUrl: url.trim() } }); setUrl(''); return 'Saved successfully.'; })}>Save address</button>
      <button className="btn sm ghost" disabled={busy || !s.webhookUrl} onClick={() => run(async () => (await api<{ ok: boolean }>('/admin/ops/alert-sink/test', { method: 'POST' })).ok ? 'The test message arrived' : 'The test message did not arrive')}>Send a test</button>
      {s.webhookUrl ? <button className="btn sm ghost" disabled={busy} onClick={async () => { if (await sure('Remove the address? No more messages are sent there.')) put({ webhookUrl: '', enabled: false }); }}>Remove</button> : null}
      <select aria-label="From which severity" value={s.minSeverity} disabled={busy} onChange={e => put({ minSeverity: e.target.value as Sink['minSeverity'] })}><option value="low">All alerts</option><option value="medium">Medium and high</option><option value="high">High only</option></select></div>
    {s.news ? <><h6 className="dsec">News for staff</h6><p className="note">Once a day for each line, only when there is something. Numbers only, no names. An email goes to the owner and needs your own mail server (Plugs).</p>
      <table><thead><tr><th>What</th><th>Notice in the app</th><th>Email to the owner</th></tr></thead><tbody>{NEWS.map(([k, name]) => { const v = s.news![k] ?? { app: false, mail: false }; return <tr key={k}><td>{name}</td>
        <td><Toggle label={`${name}: notice in the app`} disabled={busy} on={v.app} onClick={() => put({ news: { [k]: { app: !v.app } } })} /></td><td><Toggle label={`${name}: email to the owner`} disabled={busy} on={v.mail} onClick={() => put({ news: { [k]: { mail: !v.mail } } })} /></td></tr>; })}</tbody></table></> : null}
    {msg && <p className="note" role="status">{msg}</p>}
  </>; }}</Gate></Card>;
}

export function VitalsPage() {
  const { Card, Pill } = KIT;
  const r = useApi<V>('/admin/vitals'); const v = r.data;
  const o = useApi<Obs>('/admin/observability');
  const cs = useApi<{ hits: number; misses: number; errors: number; hitRate: number | null; scope?: string }>('/admin/cache/stats');  // CAT10K M079
  const tone = (ok: boolean | null | undefined) => ok === true ? 'mint' : ok === false ? 'red' : 'gray';
  const word = (p: Probe) => p.ok === true ? 'ok' : p.ok === false ? (p.error ?? p.status ?? 'failing') : (p.status ?? 'n/a');
  const svc = (name: string, p: Probe, rows: [string, string][]) => <Card key={name} className="svc">
    <div className="svc-h"><span className={'dot ' + (p.ok === true ? 'ok' : p.ok === false ? 'off' : 'warn')} /><b>{name}</b></div>
    <Pill tone={tone(p.ok)}>{word(p)}</Pill>
    <div className="svc-m">{rows.map(([k, x]) => <div key={k}><small>{k}</small><b>{x}</b></div>)}</div></Card>;
  if (r.error) return <Card title="Vitals"><div className="errbox">{r.error}</div></Card>;
  if (!v) return <Card title="Vitals"><p className="muted">Measuring…</p></Card>;
  const pct = v.media.totalBytes ? Math.round((v.media.usedBytes ?? 0) / v.media.totalBytes * 100) : null;
  return <>
    {cs.data ? <Card title="Answers kept ready"><p className="small">Ready at once: {cs.data.hitRate == null ? '—' : `${(cs.data.hitRate * 100).toFixed(1)}%`} · {cs.data.hits.toLocaleString('en-IN')} times ready · {cs.data.misses.toLocaleString('en-IN')} times fetched again · {cs.data.errors} errors <span className="muted">({cs.data.scope === 'all servers' ? 'all servers together' : cs.data.scope ?? 'this server process only'})</span></p></Card> : null}
    <p className="note">Measured {new Date(v.at).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' })} on the server ({v.env}) in {v.probeMs} ms. <button className="btn sm ghost" onClick={r.reload}>Refresh</button></p>
    <div className="grid g3">
      {svc('LoopVib API', { ok: v.api.ok }, [['Version', v.api.version], ['Process uptime', dur(v.api.uptimeSec)]])}
      {svc('Database', v.db, [['Round trip', v.db.ms != null ? v.db.ms + ' ms' : '—'], ['Size', bytes(v.db.sizeBytes)], ['Connections', String(v.db.connections ?? '—')], ['Migration', v.db.revision ?? '—']])}
      {svc('Redis', v.redis, [['Round trip', v.redis.ms != null ? v.redis.ms + ' ms' : '—'], ['Memory', bytes(v.redis.memoryBytes)], ['Keys', String(v.redis.keys ?? '—')]])}
      {svc('Realtime', { ok: true }, [['Users online', String(v.realtime.usersOnline)], ['Sockets (this process)', String(v.realtime.socketsThisProcess)], ['Scope', v.realtime.scope]])}
      {svc('Media disk', v.media, [['Used', `${bytes(v.media.usedBytes)}${pct != null ? ` (${pct}%)` : ''}`], ['Free', bytes(v.media.freeBytes)]])}
      {svc('Backups', v.backups, [['Practice restore', drillLine(v.backups.drill)], ['Newest', v.backups.newest ?? '—'], ['Age', v.backups.ageHours != null ? v.backups.ageHours + ' h' : '—'], ['Kept', String(v.backups.count ?? '—')], ['Size', v.backups.sizeBytes != null ? (v.backups.sizeBytes / 1048576).toFixed(1) + ' MB' : '—']])}
      {svc('Push (24 h)', { ok: v.push.ok === null ? null : (v.push.failureRate ?? 0) < 0.05 }, [['Sent', String(v.push.last24h?.sent ?? 0)], ['Failed', String(v.push.last24h?.failed ?? 0)], ['Failure rate', ((v.push.failureRate ?? 0) * 100).toFixed(1) + '%']])}
      {v.sms && svc('SMS codes (today)', v.sms, [['Sent', String(v.sms.sent)], ['Failed', String(v.sms.failed)]])}
      {v.email && svc('Email (today)', v.email, [['Sent', String(v.email.sent)], ['Failed', String(v.email.failed)]])}
      {v.certs && svc('Certificates', { ok: Object.values(v.certs).some(n => n !== null && n < 14) ? false : Object.values(v.certs).some(n => n !== null) ? true : null, status: 'not checked yet', error: 'ends soon' }, Object.entries(v.certs).map(([h, n]) => [h, n === null ? 'not reachable from here' : `${n} days left`]))}
      {svc('Calls relay (TURN)', { ok: v.rtc.turnConfigured ? true : null, status: 'not configured' }, [['Note', v.rtc.note]])}
    </div>
    <SecondCopy />
    <BackupKeys />
    {o.data && <Card title="Alerts (evaluated now)" extra={<Pill tone={o.data.alerts.some(a => a.firing) ? 'red' : 'mint'}>{o.data.alerts.filter(a => a.firing).length} firing</Pill>}>
      <table><thead><tr><th>Rule</th><th>State</th><th>Now</th><th>Runbook</th></tr></thead><tbody>
        {o.data.alerts.map(a => <tr key={a.key}><td>{a.title} <span className="muted small">({a.severity})</span></td>
          <td><Pill tone={a.firing ? 'red' : 'mint'}>{a.firing ? 'FIRING' : 'ok'}</Pill></td><td className="small">{a.detail}</td><td className="muted small">{a.runbook}</td></tr>)}
      </tbody></table>
      <p className="note">Last hour: {o.data.lastHour.requests.toLocaleString('en-IN')} requests · {o.data.lastHour.e5} server errors · {o.data.lastHour.e4} client errors · p95 ≈ {o.data.lastHour.p95ms ?? '—'} ms.
        Error tracking: {o.data.sentry ? <Pill tone="mint">Sentry on</Pill> : <Pill tone="gray">built-in only (set SENTRY_DSN to forward)</Pill>}{o.data.release ? ` · release ${o.data.release.slice(0, 7)}` : ''}</p>
    </Card>}
    <AppQuality />
    <WhoIsTold />
    <ErrorDesk />
    <HealthBoard />
    {o.data && <Card title={`Recent errors (${o.data.errors.length})`}>
      {!o.data.errors.length ? <p className="muted">No errors recorded.</p> : <table><thead><tr><th>When</th><th>Where</th><th>Message</th></tr></thead><tbody>
        {o.data.errors.slice(0, 30).map((e, i) => <tr key={i}><td className="small">{new Date(e.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td>
          <td className="small"><Pill tone={e.source === 'api' ? 'red' : 'amber'}>{e.source}</Pill> {e.path ?? e.route ?? ''} {e.platform ?? ''}</td>
          <td className="small"><details><summary>{e.message}</summary><pre style={{ whiteSpace: 'pre-wrap', fontSize: 11 }}>{e.stack}</pre></details></td></tr>)}
      </tbody></table>}
    </Card>}
    <Card title="Work waiting (live counts by status)">
      <table><thead><tr><th>Queue</th><th>Waiting</th><th>All statuses</th></tr></thead><tbody>
        {v.work.map(w => { const waiting = w.byStatus ? Object.entries(w.byStatus).filter(([s]) => OPEN.has(s)).reduce((a, [, n]) => a + n, 0) : null;
          return <tr key={w.key}><td>{w.label}</td><td>{waiting == null ? <span className="muted">unavailable</span> : <Pill tone={waiting ? 'amber' : 'mint'}>{waiting}</Pill>}</td>
            <td className="muted small">{w.byStatus ? Object.entries(w.byStatus).map(([s, n]) => `${s} ${n}`).join(' · ') || 'empty' : '—'}</td></tr>; })}
      </tbody></table>
    </Card>
    <ServerCalls />
  </>;
}

type Seen = { ok: boolean; at: number; age: number; name: string | null; bytes: number | null; users: number | null; error: string | null; place: string; kind: string } | null;
/** ENT-10: backups in a second place (backend second_copy.py). The owner sets the place, the limit and the price here; the key that locks a copy is on the server only. */
function SecondCopy() {
  const { Card, Pill } = KIT; const r = useApi<{ on: boolean; days: number; last: Seen; drill: Seen; problem: string | null; placeFixed: boolean; place: string; region: string; mostGb: number | null; price: number | null; needGb: number | null; monthly: number | null; monthlyMost: number | null }>('/admin/vitals/second-copy'); const me = useApi<{ role: string }>('/admin/me/permissions');
  const [x, setX] = useState<Partial<Record<'place' | 'region' | 'mostGb' | 'price', string>>>({}); const [days, setDays] = useState(''); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const d = r.data;
  if (!d) return r.error ? <Card title="Backups in a second place"><Off r={r} /></Card> : null;
  const n = Number(days || d.days); const ok = !busy && why.trim().length >= 5 && n >= 7 && n <= 45; const when = (t: number) => new Date(t * 1000).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const save = async (on: boolean) => { setBusy(true); setMsg(''); try { await api('/admin/vitals/second-copy', { method: 'PUT', body: { on, days: n, reason: why.trim(), ...(x.place != null ? { place: x.place } : {}), ...(x.region != null ? { region: x.region } : {}), ...(x.mostGb != null ? { mostGb: Number(x.mostGb) || 0 } : {}), ...(x.price ? { price: Number(x.price) } : {}) } }); setX({}); setWhy(''); setDays(''); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Backups in a second place" extra={<Pill tone={!d.on ? 'gray' : d.problem ? 'red' : 'mint'}>{!d.on ? 'Off' : d.problem ? 'Look at this' : 'On'}</Pill>}>
    <p className="small">A locked copy of every backup of the database, kept away from the first one. Photos and videos are not in it.</p>
    {d.problem ? <p className="note" role="alert">{d.problem}</p> : null}
    <p className="small">Last copy: {d.last ? `${d.last.ok ? 'arrived' : `failed, ${d.last.error ?? ''}`}, ${when(d.last.at)}${d.last.ok ? `, ${((d.last.bytes ?? 0) / 1048576).toFixed(1)} MB` : ''}${d.last.place ? `, ${d.last.place}` : ''}` : 'none yet'}<br />
      Last test of bringing it back: {d.drill ? `${d.drill.ok ? `worked, ${d.drill.users ?? 0} people found` : `failed, ${d.drill.error ?? ''}`}, ${when(d.drill.at)}` : 'none yet'}</p>
    {d.last?.kind === 'folder' ? <p className="small muted">The second place is a folder. It only helps when that folder is on another machine.</p> : null}
    <p className="small">{d.monthly != null ? `About ₹${d.monthly.toLocaleString('en-IN')} a month (${d.needGb} GB at ₹${d.price} a GB)` : d.price == null ? 'Type the price of a GB to see the cost of a month.' : 'The cost shows after the first copy.'}{d.monthlyMost != null ? `. Never above ₹${d.monthlyMost.toLocaleString('en-IN')}: no copy is sent past ${d.mostGb} GB.` : ''}</p>
    {me.data?.role === 'owner' ? <><div className="grid g2">{d.placeFixed ? <p className="small muted">The place is set on the server itself.</p> : <><label>Place<input placeholder="s3://another-bucket/backups" maxLength={200} value={x.place ?? d.place} onChange={e => setX({ ...x, place: e.target.value.trim() })} /></label>
        <label>Region<input placeholder="ap-south-2" maxLength={20} value={x.region ?? d.region} onChange={e => setX({ ...x, region: e.target.value.trim() })} /></label></>}
        <label>Most storage, GB (0: no limit)<input type="number" min={0} max={10000} value={x.mostGb ?? String(d.mostGb ?? '')} onChange={e => setX({ ...x, mostGb: e.target.value })} /></label>
        <label>Price of a GB for a month, ₹<input type="number" min={0} max={1000} step="0.01" value={x.price ?? String(d.price ?? '')} onChange={e => setX({ ...x, price: e.target.value })} /></label></div>
      <div className="row"><label className="inline">Keep copies for <input className="narrow" type="number" min={7} max={45} aria-label="days to keep copies" value={days || d.days} onChange={e => setDays(e.target.value)} /> days</label>
      <input aria-label="why" placeholder="Why" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /></div>
      <div className="row mt"><button className="btn" disabled={!ok} onClick={() => void save(d.on)}>Save</button>
        <button className={`btn${d.on ? ' danger' : ' prism'}`} disabled={!ok} onClick={() => void save(!d.on)}>{d.on ? 'Switch off' : 'Switch on'}</button></div></> : <p className="small muted">Only the owner can change this.</p>}
    <p className="small muted">The key that locks the copies is set on the server only, never here. The place may cost money: you pay its owner, not LoopVib.</p>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

type Kept = { items: { key: string; name: string; at: number | null; by: string | null; due: boolean }[]; againDays: number };
/** backupKeyCheck (OFF: no card): a backup can only be opened with its key. The owner notes the day they looked; there is no field where a key could be typed. */
function BackupKeys() {
  const { Card, Pill } = KIT; const r = useApi<Kept>('/admin/vitals/backup-keys'); const me = useApi<{ role: string }>('/admin/me/permissions'); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState(''); const d = r.data;
  if (!d) return null;      // switched off, or not for this person
  const say = async (key: string, kept: boolean) => { setBusy(key); setMsg(''); try { await api('/admin/vitals/backup-keys', { method: 'PUT', body: { key, kept } }); setMsg('Saved'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Not saved. Try again.'); } setBusy(''); };
  const open = d.items.filter(x => x.due).length;
  return <Card title="Keys of the backups" extra={<Pill tone={open ? 'red' : 'mint'}>{open ? `${open} to check` : 'Checked'}</Pill>}>
    <p className="small">Without its key a backup can't be opened. Keep each key in a safe place outside the server too, and look again every {d.againDays} days. Never type a key here.</p>
    {d.items.map(x => <div className="row" key={x.key}><span className="small" style={{ flex: 1 }}>{x.name}<br /><span className="muted">{x.at ? `Checked on ${new Date(x.at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' })} by ${x.by}${x.due ? ', due again' : ''}` : 'Nobody has checked it yet'}</span></span>
      {me.data?.role === 'owner' ? <><button className="btn" disabled={!!busy} aria-label={`I checked: ${x.name}`} onClick={() => void say(x.key, true)}>I checked it</button>{x.at ? <button className="btn" disabled={!!busy} aria-label={`Take back: ${x.name}`} onClick={() => void say(x.key, false)}>Take back</button> : null}</> : null}</div>)}
    <p className="small muted">Our goal after a failure: at most 15 minutes of data lost, and back within 4 hours. A goal, not a measurement: the practice restore above shows what was really tried.</p>
    {me.data && me.data.role !== 'owner' ? <p className="small muted">Only the owner can note this.</p> : null}{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
