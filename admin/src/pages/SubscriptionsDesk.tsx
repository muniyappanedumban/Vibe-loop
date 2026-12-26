/* R132 screen 40: subscriptions, over the existing routes_subs.py. Cancelling needs a reason the person sees. Totals: /admin/subscriptions/summary. */
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi, useShows } from '../api';
import { TurnOn } from '../TurnOn';
import { SealPrices } from './SealPrices';
import { PlansOutlook } from './SalesSplit';

type Sub = { id: string; planName: string; status: string; renewsAt: number; cancelAtPeriodEnd: boolean; graceUntil: number | null; failedRenewals: number; userId: string; handle: string };
type Rules = { graceDays: number; renewalNoticeDays: number; allowPlanChange: boolean; advanceEverySec: number };
const STATUS: [string, string][] = [['active', 'Active'], ['past_due', 'Payment late'], ['paused', 'Paused'], ['cancelled', 'Cancelled'], ['expired', 'Ended']];
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const PAGE = 100;

const FILES = [['plan', 'By plan'], ['region', 'By state'], ['renewal', 'Renewals'], ['cancellation', 'Cancellations']] as const;
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
/** Days are India days; the last one is included. */
const ms = (d: string) => Date.parse(`${d}T00:00:00+05:30`);
function Files() {
  const { Card } = KIT; const [from, setFrom] = useState(() => `${today().slice(0, 8)}01`); const [to, setTo] = useState(today); const [test, setTest] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const get = async (by: string) => { setBusy(true); setMsg(''); try { await downloadCsv(`/admin/money/plans.csv?by=${by}&from=${ms(from)}&to=${ms(to) + 86_400_000}&testMode=${test}`, `subscriptions-${by}-${from}-${to}.csv`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const ok = !!from && !!to && from <= to; useShows(ok ? `/admin/money/plans.csv?from=${ms(from)}&to=${ms(to) + 86_400_000}&testMode=${test}` : null);
  return <Card title="Files"><div className="row"><label className="small">From <input type="date" value={from} onChange={e => setFrom(e.target.value)} /></label><label className="small">To <input type="date" value={to} onChange={e => setTo(e.target.value)} /></label>
    <label className="small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test payments instead</label></div>
    <div className="row mt">{FILES.map(([k, l]) => <button key={k} className="btn sm ghost" disabled={busy || !ok} onClick={() => get(k)}>{l}</button>)}</div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

/** How long a paused plan may wait before it starts by itself (plan_pause.py, switch planPause OFF). */
function PauseDays() {
  const { Card } = KIT; const r = useApi<{ days: number; on: boolean; pausedNow: number }>('/admin/subscriptions/pause-days'); const [v, setV] = useState(''); const [msg, setMsg] = useState(''); const n = Number(v);
  const save = async () => { setMsg(''); try { await api('/admin/subscriptions/pause-days', { method: 'PUT', body: { days: n } }); setV(''); r.reload(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Pausing a plan">{!r.data ? <p className="muted small">{r.error ?? 'Loading…'}</p> : <>{r.data.on ? null : <TurnOn k="planPause" title="Pausing a plan" then={r.reload} />}<p className="muted small">{r.data.pausedNow} paused now. After {r.data.days} days a paused plan starts again by itself.</p>
    <div className="row"><label className="small">Longest pause in days (1 to 90) <input inputMode="numeric" style={{ width: 70 }} value={v} onChange={e => setV(e.target.value)} /></label><button className="btn sm" disabled={!Number.isInteger(n) || n < 1 || n > 90} onClick={() => void save()}>Save</button></div></>}{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

export function SubscriptionsDesk() {
  const { Card, Kpi, Pill, Toggle } = KIT; const sum = useApi<{ active: number; renewing7d: number; late: number; cancelled30d: number }>('/admin/subscriptions/summary');
  const [status, setStatus] = useState('active'); const [from, setFrom] = useState(0); const [rows, setRows] = useState<Sub[] | null>(null);
  const [r, setR] = useState<Rules | null>(null); const [days, setDays] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setRows(null);
    try { setRows(await api<Sub[]>(`/admin/subscriptions?status=${status}&limit=${PAGE}&offset=${from}`)); } catch (e) { setRows([]); setMsg((e as Error).message); }
  }, [status, from]);
  useEffect(() => { load(); }, [load]); useShows(rows ? `/admin/subscriptions?status=${status}` : null);
  useEffect(() => { api<Rules>('/admin/subscriptions/settings').then(setR).catch(e => setMsg((e as Error).message)); }, []);
  const run = async (f: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const put = (body: object) => run(async () => { setR(await api<Rules>('/admin/subscriptions/settings', { method: 'PUT', body })); setDays({}); }, 'Saved successfully.');
  const act = async (s: Sub, action: 'cancel_now' | 'extend' | 'reactivate') => {
    const n = action === 'extend' ? Number(await ask('How many days to add, free of charge? (1 to 365)') ?? '') : 0;
    if (action === 'extend' && !(Number.isInteger(n) && n >= 1 && n <= 365)) return;
    const reason = (await ask(action === 'reactivate' ? 'Why? (kept in the audit log)' : 'Why? The person sees this.') ?? '').trim(); if (reason.length < 3) return;
    run(async () => { await api(`/admin/subscriptions/${encodeURIComponent(s.id)}/action`, { method: 'POST', body: { action, days: n, reason } }); await load(); }, 'Saved successfully.');
  };
  const num = (k: 'graceDays' | 'renewalNoticeDays', label: string) => { const v = days[k] ?? String(r?.[k] ?? ''); const ok = /^\d+$/.test(v) && Number(v) <= 30;
    return <div className="frow"><div className="grow">{label}</div><input aria-label={label} inputMode="numeric" style={{ width: 70 }} value={v} onChange={e => setDays({ ...days, [k]: e.target.value })} />
      <button className="btn sm" disabled={busy || !ok || Number(v) === r?.[k]} onClick={() => put({ [k]: Number(v) })}>Save</button></div>; };
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {sum.data ? <div className="kpis"><Kpi label="Active" value={sum.data.active.toLocaleString('en-IN')} /><Kpi label="Renewing in 7 days" value={sum.data.renewing7d.toLocaleString('en-IN')} /><Kpi label="Payment late" value={sum.data.late.toLocaleString('en-IN')} /><Kpi label="Cancelled in 30 days" value={sum.data.cancelled30d.toLocaleString('en-IN')} /></div> : null}
    <Card title="Renewal rules">{r ? <>
      {num('renewalNoticeDays', 'Remind people this many days before renewal (0 to 30)')}{num('graceDays', 'Days to pay after a missed renewal (0 to 30)')}
      <div className="frow"><div className="grow">People can change plan</div><Toggle label="People can change plan" on={r.allowPlanChange} disabled={busy} onClick={() => put({ allowPlanChange: !r.allowPlanChange })} /></div>
    </> : <p className="muted small">Not available.</p>}</Card>
    <PauseDays />
    <SealPrices />
    <PlansOutlook /><Files />
    <Card title="Subscriptions">
      <select aria-label="Status" value={status} onChange={e => { setFrom(0); setStatus(e.target.value); }}>{STATUS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Person</th><th>Plan</th><th>Renews or ends</th><th>Notes</th><th /></tr></thead><tbody>
        {(rows ?? []).map(s => <tr key={s.id}><td>{s.handle ? s.handle : <code>{s.userId}</code>}</td><td>{s.planName}</td><td>{day(s.renewsAt)}</td>
          <td>{s.cancelAtPeriodEnd ? <Pill tone="gray">won't renew</Pill> : null} {s.graceUntil ? <Pill tone="amber">{`can pay until ${day(s.graceUntil)}`}</Pill> : null} {s.failedRenewals ? `${s.failedRenewals} failed` : ''}</td>
          <td><span className="row"><button className="btn sm ghost" disabled={busy} onClick={() => act(s, 'extend')}>Add days</button>
            {s.status === 'active' || s.status === 'past_due' ? <button className="btn sm danger" disabled={busy} onClick={() => act(s, 'cancel_now')}>Cancel now</button>
              : s.renewsAt > Date.now() ? <button className="btn sm ghost" disabled={busy} onClick={() => act(s, 'reactivate')}>Turn back on</button> : null}</span></td></tr>)}
        {rows && !rows.length ? <tr><td colSpan={5} className="muted small">None.</td></tr> : null}</tbody></table></div>
      <div className="row"><button className="btn sm ghost" disabled={!from} onClick={() => setFrom(from - PAGE)}>Newer</button><button className="btn sm ghost" disabled={(rows?.length ?? 0) < PAGE} onClick={() => setFrom(from + PAGE)}>Older</button></div>
    </Card>
  </div>;
}
