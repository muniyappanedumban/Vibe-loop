/* ADMIN-3 Transaction monitor: search payment orders and see per-provider health (paid rate, stuck orders, webhooks).
   GET /admin/money/orders, /admin/money/health (finance.read); staging shows sandbox/test orders.
   An order that isn't settled can be checked with the payment provider again, or closed when there is no payment (finance; audited). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { Sales } from './Figures';
import { RiskFlags } from './RiskFlags';

type Order = { id: string; userId: string; kind: string; amount: number; provider: string; providerRef: string | null; status: string; testMode: boolean; sandbox: boolean; at: number; way?: string | null; failReason?: string | null };
type Health = { hours: number; providers: Record<string, { byStatus: Record<string, number>; total: number; paidRate: number | null; paidValue: number; stuck: number; webhooks: number }> };
const inr = (n: number) => `₹${(n / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const OPEN = ['created', 'creating', 'unknown', 'expired', 'failed'];      // the provider may still know of a payment
/** May the server ask the provider about live orders by itself? Only the owner can change it. */
function LiveChecks() {
  const r = useApi<{ on: boolean }>('/admin/money/recheck-live'); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const flip = async () => { if (!r.data) return; setBusy(true); setMsg(''); try { await api('/admin/money/recheck-live', { method: 'PUT', body: { on: !r.data.on } }); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return r.data ? <p className="small">Automatic checks of live orders are {r.data.on ? 'on' : 'off'}. <button className="btn sm ghost" disabled={busy} onClick={flip}>{r.data.on ? 'Turn off' : 'Turn on'}</button> <span className="muted">Only the owner can change this.</span> {msg ? <span role="status">{msg}</span> : null}</p> : null;
}
function OrderActions({ o, done }: { o: Order; done: () => void }) {
  const [closing, setClosing] = useState(false); const [note, setNote] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const go = async (path: string, body?: unknown) => { setBusy(true); setMsg(''); try { await api(`/admin/money/orders/${encodeURIComponent(o.id)}/${path}`, { method: 'POST', body }); done(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!OPEN.includes(o.status)) return null;
  return <><div className="row"><button className="btn sm ghost" disabled={busy} onClick={() => go('recheck')}>Check again</button>
    {['creating', 'unknown'].includes(o.status) && !closing ? <button className="btn sm ghost" onClick={() => setClosing(true)}>No payment</button> : null}</div>
    {closing ? <div className="row"><input aria-label="What the provider's dashboard shows" placeholder="What the provider's dashboard shows" maxLength={200} value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm danger" disabled={busy || note.trim().length < 10} onClick={() => go('close-unknown', { note: note.trim() })}>Close the order</button><button className="btn sm ghost" onClick={() => setClosing(false)}>Cancel</button></div> : null}
    {msg ? <div className="small" role="status">{msg}</div> : null}</>;
}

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
        <LiveChecks />
        <div className="row">
          <input placeholder="Order id, provider ref or user id" value={q} onChange={e => setQ(e.target.value)} />
          <select value={status} onChange={e => setStatus(e.target.value)}>{['', 'creating', 'created', 'unknown', 'paid', 'refunded', 'failed', 'expired', 'cancelled', 'voided', 'chargeback'].map(s => <option key={s} value={s}>{s || 'any status'}</option>)}</select>
          <select value={provider} onChange={e => setProvider(e.target.value)}>{['', 'razorpay', 'cashfree', 'phonepe', 'paytm', 'payu'].map(s => <option key={s} value={s}>{s || 'any provider'}</option>)}</select>
        </div>
        {list.error ? <p className="muted">{list.error}</p> : !list.data ? <p className="muted">Loading…</p> : !list.data.orders.length ? <p className="muted">No matching orders.</p> : (
          <table className="mt"><thead><tr><th>Order</th><th>Kind</th><th>Amount</th><th>Provider</th><th>Status</th><th>When</th><th></th></tr></thead>
            <tbody>{list.data.orders.map(o => (
              <tr key={o.id}><td><code>{o.id}</code><div className="small muted">{o.userId}{o.providerRef ? ` · ${o.providerRef}` : ''}</div></td><td>{o.kind}</td><td>{inr(o.amount)}</td>
                <td>{o.provider}{o.sandbox ? <Pill tone="amber">sandbox</Pill> : o.testMode ? <Pill tone="amber">test</Pill> : null}</td>
                <td><Pill tone={o.status === 'paid' ? 'green' : ['created', 'creating'].includes(o.status) ? 'amber' : 'red'}>{o.status}</Pill>{o.way || o.failReason ? <div className="muted small">{[o.way, o.failReason].filter(Boolean).join(': ')}</div> : null}</td><td className="small">{when(o.at)}</td><td><OrderActions o={o} done={list.reload} /></td></tr>))}</tbody></table>)}
      </Card>
    </div>
  );
}
