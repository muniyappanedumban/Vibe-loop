/* ADMIN-3 Transaction monitor: search payment orders and see per-provider health (paid rate, stuck orders, webhooks).
   GET /admin/money/orders, /admin/money/health (finance.read). Read-only; staging shows sandbox/test orders. */
import { useState } from 'react';
import { KIT } from '../App';
import { downloadCsv, useApi } from '../api';
import { Sales } from './Figures';
import { RiskFlags } from './RiskFlags';

type Order = { id: string; userId: string; kind: string; amount: number; provider: string; providerRef: string | null; status: string; testMode: boolean; sandbox: boolean; at: number };
type Health = { hours: number; providers: Record<string, { byStatus: Record<string, number>; total: number; paidRate: number | null; paidValue: number; stuck: number; webhooks: number }> };
const inr = (n: number) => `₹${(n / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function TxMonitor() {
  const { Card, Pill } = KIT;
  const [status, setStatus] = useState(''); const [provider, setProvider] = useState(''); const [q, setQ] = useState(''); const [hours, setHours] = useState(24); const [err, setErr] = useState('');
  const qs = new URLSearchParams({ ...(status && { status }), ...(provider && { provider }), ...(q.trim() && { q: q.trim() }) }).toString();
  const list = useApi<{ total: number; orders: Order[] }>(`/admin/money/orders?${qs}`);
  const health = useApi<Health>(`/admin/money/health?hours=${hours}`);
  return (
    <div className="grid">
      <Card title="Payment health" extra={<div className="row">{[1, 24, 168].map(h => <button key={h} className={'btn sm ' + (hours === h ? 'prism' : 'ghost')} onClick={() => setHours(h)}>{h === 168 ? '7d' : `${h}h`}</button>)}</div>}>
        {health.error ? <p className="muted">{health.error}</p> : !health.data ? <p className="muted">Loading…</p> : !Object.keys(health.data.providers).length ? <p className="muted">No orders in this window.</p> : (
          <table><thead><tr><th>Provider</th><th>Orders</th><th>Paid rate</th><th>Paid value</th><th>Stuck &gt;1h</th><th>Webhooks</th></tr></thead>
            <tbody>{Object.entries(health.data.providers).map(([p, h]) => (
              <tr key={p}><td><b>{p}</b></td><td>{h.total}</td><td>{h.paidRate == null ? '—' : `${Math.round(h.paidRate * 100)}%`}</td><td>{inr(h.paidValue)}</td>
                <td>{h.stuck ? <Pill tone="amber">{h.stuck}</Pill> : 0}</td><td>{h.webhooks}</td></tr>))}</tbody></table>)}
      </Card>
      <RiskFlags />
      <Sales />
      <Card title="Transactions" extra={<div className="row"><span className="small muted">{list.data ? `${list.data.total} found` : ''}</span><button className="btn sm ghost" disabled={!list.data?.total} onClick={() => { setErr(''); downloadCsv(`/admin/money/orders.csv?${qs}`, 'vibeloop-orders.csv').catch(e => setErr(e instanceof Error ? e.message : String(e))); }}>Download</button></div>}>
        {err ? <p className="small error" role="alert">{err}</p> : null}
        <div className="row">
          <input placeholder="Order id, provider ref or user id" value={q} onChange={e => setQ(e.target.value)} />
          <select value={status} onChange={e => setStatus(e.target.value)}>{['', 'creating', 'created', 'unknown', 'paid', 'refunded', 'failed', 'expired', 'cancelled', 'voided', 'chargeback'].map(s => <option key={s} value={s}>{s || 'any status'}</option>)}</select>
          <select value={provider} onChange={e => setProvider(e.target.value)}>{['', 'razorpay', 'cashfree'].map(s => <option key={s} value={s}>{s || 'any provider'}</option>)}</select>
        </div>
        {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.orders.length ? <p className="muted">No matching orders.</p> : (
          <table className="mt"><thead><tr><th>Order</th><th>Kind</th><th>Amount</th><th>Provider</th><th>Status</th><th>When</th></tr></thead>
            <tbody>{list.data.orders.map(o => (
              <tr key={o.id}><td><code>{o.id}</code><div className="small muted">{o.userId}{o.providerRef ? ` · ${o.providerRef}` : ''}</div></td><td>{o.kind}</td><td>{inr(o.amount)}</td>
                <td>{o.provider}{o.sandbox ? <Pill tone="amber">sandbox</Pill> : o.testMode ? <Pill tone="amber">test</Pill> : null}</td>
                <td><Pill tone={o.status === 'paid' ? 'green' : ['created', 'creating'].includes(o.status) ? 'amber' : 'red'}>{o.status}</Pill></td><td className="small">{when(o.at)}</td></tr>))}</tbody></table>)}
      </Card>
    </div>
  );
}
