/* Finance Centre additions (LS-5/6/7 — vibeloop3 #107/#108/#110): gateway fees & effective MDR from the journal position,
   deferred subscription revenue (balance, schedules, monthly releases, on/off), and "Sync settlements" from the gateway.
   Each card degrades to a short note when its API isn't deployed yet. Test-mode money is excluded unless you include it. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { GstSeriesCard } from './OwnerPricing';
import { Journal } from './Journal';
import { SettlementList } from './Settlements';
import { Fresh } from '../Fresh';

const inr = (p?: number | null) => (p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`);
const ym = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
const day = (t?: number | null) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', year: '2-digit' }) : '—');
type Flows = { billings: number; refunds: number; netBillings: number; settled: number; gatewayFees: number; gatewayFeeTax: number; effectiveMdrBps: number | null; recognisedAfterFees?: number };
type Position = { from: string; to: string; period: Flows; months: ({ month: string } & Flows)[]; trialBalanced: boolean };
type Deferred = { balance: number; enabled: boolean; releasedByMonth: { month: string; released: number }[]; schedules: { orderId: string; amount: number; unreleased: number; startAt: number; endAt: number; releasedTo: number | null }[] };

export function FinanceLedger() {
  const { Card, Kpi, Pill, Toggle } = KIT;
  const [test, setTest] = useState(false);
  const now = new Date(); const from = ym(new Date(now.getFullYear(), now.getMonth() - 5, 1)); const to = ym(now);
  const pos = useApi<Position>(`/admin/finance/position?from=${from}&to=${to}${test ? '&includeTest=true' : ''}`);
  const def = useApi<Deferred>(`/admin/finance/deferred${test ? '?includeTest=true' : ''}`);
  const [days, setDays] = useState(3); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, done: (r: any) => string) => { setBusy(true); setMsg(null); try { const r = await fn(); setMsg(done(r)); pos.reload(); def.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const missing = (e?: string | null) => !!e && /not found|404/i.test(e);
  const p = pos.data?.period;
  return (
    <>
      <Card title="Payment company fees and payouts to us" extra={<div className="row" style={{ gap: 8, alignItems: 'center' }}><Fresh r={pos} /><Toggle label="Include test money" on={test} onClick={() => setTest(!test)} />{pos.data ? <Pill tone={pos.data.trialBalanced ? 'green' : 'red'}>{pos.data.trialBalanced ? 'books balanced' : 'books NOT balanced'}</Pill> : null}</div>}>
        {pos.error ? <p className="muted small">{missing(pos.error) ? 'Fees & settlements arrive with the ledger update (LS-6/7).' : pos.error}</p> : !p ? <p className="muted">Loading…</p> : (<>
          <div className="kpis">
            <Kpi label={`Net billings · ${from} → ${to}`} value={inr(p.netBillings)} sub={`${inr(p.billings)} billed · ${inr(p.refunds)} refunded`} />
            <Kpi label="Sent to our bank" value={inr(p.settled)} />
            <Kpi label="Payment company fees" value={inr(p.gatewayFees)} sub={`+ GST on fees ${inr(p.gatewayFeeTax)}`} tone={p.gatewayFees ? 'bad' : ''} />
            <Kpi label="Effective MDR" value={p.effectiveMdrBps == null ? '—' : `${(p.effectiveMdrBps / 100).toFixed(2)}%`} />
            {p.recognisedAfterFees != null ? <Kpi label="Recognised after fees" value={inr(p.recognisedAfterFees)} tone="good" /> : null}
          </div>
          {pos.data!.months.length ? <table className="mt"><thead><tr><th>Month</th><th className="num">Billed</th><th className="num">Settled</th><th className="num">Fees</th><th className="num">MDR</th></tr></thead>
            <tbody>{pos.data!.months.map(m => <tr key={m.month}><td>{m.month}</td><td className="num">{inr(m.billings)}</td><td className="num">{inr(m.settled)}</td><td className="num">{inr(m.gatewayFees)}</td><td className="num">{m.effectiveMdrBps == null ? '—' : `${(m.effectiveMdrBps / 100).toFixed(2)}%`}</td></tr>)}</tbody></table> : null}
        </>)}
        <div className="row mt" style={{ gap: 8, alignItems: 'center' }}>
          <label className="inline">Days <input type="number" min={1} max={60} value={days} onChange={e => setDays(Math.max(1, Math.min(60, Number(e.target.value) || 1)))} style={{ width: 70 }} /></label>
          <button className="btn prism" disabled={busy} onClick={() => run(() => api(`/admin/finance/settlements/sync?days=${days}`, { method: 'POST' }), (r: any) => `Synced: ${r.booked?.length ?? 0} booked · ${r.duplicates?.length ?? r.duplicates ?? 0} already booked · ${r.skipped?.length ?? 0} skipped${r.errors?.length ? ` · ${r.errors.length} errors` : ''}`)}>Sync settlements</button>
          {msg ? <span className="small">{msg}</span> : null}
        </div>
        <p className="muted small">Fetches settlement reports from the payment companies and books gross, MDR and GST-on-fees into the journal. Safe to re-run: each settlement books once.</p>
      </Card>
      <SettlementList test={test} />
      <Card title="Deferred subscription revenue" extra={def.data ? <div className="row"><Fresh r={def} /><Toggle label="Defer subscription revenue" on={def.data.enabled} onClick={() => run(() => api('/admin/finance/deferred/settings', { method: 'PUT', body: { enabled: !def.data!.enabled } }), () => 'Saved successfully.')} /></div> : null}>
        {def.error ? <p className="muted small">{missing(def.error) ? 'Deferred revenue arrives with the ledger update (LS-5).' : def.error}</p> : !def.data ? <p className="muted">Loading…</p> : (<>
          <div className="kpis">
            <Kpi label="Unearned balance" value={inr(def.data.balance)} sub="paid in advance, not yet revenue" />
            <Kpi label="Open schedules" value={String(def.data.schedules.filter(s => s.unreleased > 0).length)} />
            <Kpi label="Released (last month)" value={inr(def.data.releasedByMonth.at(-1)?.released ?? 0)} tone="good" />
          </div>
          <div className="row mt" style={{ gap: 8 }}><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api('/admin/finance/deferred/release', { method: 'POST' }), (r: any) => `Released what was due${r?.released != null ? `: ${inr(r.released)}` : ''}`)}>Release due now</button></div>
          {def.data.schedules.length ? <><table className="mt"><thead><tr><th>Order</th><th className="num">Amount</th><th className="num">Still unearned</th><th>Period</th><th>Released to</th></tr></thead>
            <tbody>{def.data.schedules.slice(0, 50).map(s => <tr key={s.orderId}><td><code>{s.orderId}</code></td><td className="num">{inr(s.amount)}</td><td className="num">{inr(s.unreleased)}</td><td className="small">{day(s.startAt)} – {day(s.endAt)}</td><td className="small">{day(s.releasedTo)}</td></tr>)}</tbody></table>
            {def.data.schedules.length > 50 ? <p className="small muted">The first 50 of {def.data.schedules.length}; the figures above count all of them.</p> : null}</>
            : <p className="muted small">No subscription payments are being deferred yet.</p>}
        </>)}
      </Card>
      <GstSeriesCard />
      <Journal />
    </>
  );
}
