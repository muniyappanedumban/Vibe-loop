/* ADMIN-3 Transaction monitor: search payment orders and see per-provider health (paid rate, stuck orders, webhooks).
   GET /admin/money/orders, /admin/money/health (finance.read); staging shows sandbox/test orders.
   An order that isn't settled can be checked with the payment provider again, or closed when there is no payment (finance; audited). */
import { Fragment, useRef, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { exportLater } from './ExportTray';
import { Off } from '../TurnOn';
import { todayIST } from '../financeHome';
import { usePeriod } from '../period';
import { Sales } from './Figures';
import { SalesSplit } from './SalesSplit';
import { RiskFlags } from './RiskFlags';
import { SavedFilterBar } from './SavedFilterBar';
import { PageActions } from '../PageHead';

type Order = { id: string; userId: string; payerName?: string; payerHandle?: string; kind: string; amount: number; provider: string; providerRef: string | null; status: string; testMode: boolean; sandbox: boolean; at: number; way?: string | null; failReason?: string | null; standingName?: string; payUrl?: string };
type Health = { hours: number; providers: Record<string, { byStatus: Record<string, number>; total: number; paidRate: number | null; paidValue: number; stuck: number; webhooks: number }> };
type Line = { key: string | null; name?: string; orders: number; paid: number; paidRate: number; value: number };
type By = Record<'gateway' | 'way' | 'kind' | 'plan' | 'day', Line[]>;
const PARTS: [keyof By, string][] = [['gateway', 'Gateway'], ['way', 'Way to pay'], ['kind', 'Bought'], ['plan', 'Plan'], ['day', 'Day']];
const inr = (n: number) => `₹${(n / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const WAY_NAME: Record<string, string> = { razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU', upi_direct: 'Our own UPI ID', cashfree_subs: 'Cashfree' };
const OPEN = ['created', 'creating', 'unknown', 'expired', 'failed'];      // the provider may still know of a payment
/** May the server ask the provider about live orders by itself? Only the owner can change it. */
function LiveChecks() {
  const r = useApi<{ on: boolean }>('/admin/money/recheck-live'); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const flip = async () => { if (!r.data) return; setBusy(true); setMsg(''); try { await api('/admin/money/recheck-live', { method: 'PUT', body: { on: !r.data.on } }); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return r.data ? <p className="small">Automatic checks of live orders are {r.data.on ? 'on' : 'off'}. <button className="btn sm ghost" disabled={busy} onClick={flip}>{r.data.on ? 'Turn off' : 'Turn on'}</button> <span className="muted">Only the owner can change this.</span> {msg ? <span role="status">{msg}</span> : null}</p> : null;
}
function OrderActions({ o, done }: { o: Order; done: () => void }) {
  const [closing, setClosing] = useState<'' | 'close' | 'void'>(''); const [note, setNote] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const go = async (path: string, body?: unknown) => { setBusy(true); setMsg(''); try { await api(`/admin/money/orders/${encodeURIComponent(o.id)}/${path}`, { method: 'POST', body }); done(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!OPEN.includes(o.status)) return null;
  return <><div className="row"><button className="btn sm ghost" disabled={busy} onClick={() => go('recheck')}>Check again</button>
    {['creating', 'unknown'].includes(o.status) && !closing ? <button className="btn sm ghost" onClick={() => { setNote(''); setClosing('close'); }}>No payment</button> : null}
    {o.payUrl && !closing ? <button className="btn sm ghost" onClick={() => void navigator.clipboard.writeText(o.payUrl!).then(() => setMsg('Copied. Send it only to the person who has to pay. It is the same payment, so nobody can pay it twice.'), () => setMsg('It could not be copied.'))}>Copy the payment link</button> : null}
    {o.status === 'created' && !closing ? <button className="btn sm ghost" onClick={() => { setNote(''); setClosing('void'); }}>Cancel this payment</button> : null}</div>
    {closing === 'void' ? <div className="row"><input aria-label="Why it is cancelled" placeholder="Why it is cancelled (kept in the history)" maxLength={200} value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm danger" disabled={busy || note.trim().length < 3} onClick={() => go('void', { why: note.trim() })}>Cancel the payment</button><button className="btn sm ghost" onClick={() => setClosing('')}>Keep it</button>
      <p className="muted small">Nobody can pay it after that. If money still comes in for it, finance gets an alert and gives it back.</p></div> : null}
    {closing === 'close' ? <div className="row"><input aria-label="What the provider's dashboard shows" placeholder="What the provider's dashboard shows" maxLength={200} value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm danger" disabled={busy || note.trim().length < 10} onClick={() => go('close-unknown', { note: note.trim() })}>Close the order</button><button className="btn sm ghost" onClick={() => setClosing('')}>Cancel</button></div> : null}
    {msg ? <div className="small" role="status">{msg}</div> : null}</>;
}

type Told = { status: string; payer?: { title: string; say: string }; steps: { from: string | null; to: string; at: number; unexpected?: boolean }[] };
/** One order: every change of its status, and what the payer reads about it now. */
function Story({ o }: { o: Order }) {
  const r = useApi<Told>(`/admin/money/orders/${encodeURIComponent(o.id)}/history`); if (r.error) return <Off r={r} />; if (!r.data) return <p className="muted small">Loading…</p>; const d = r.data;
  return <>{d.payer ? <p className="small">The payer reads: <b>{d.payer.title}</b>. {d.payer.say}</p> : null}
    {d.steps.length ? <ol className="small">{d.steps.map((s, i) => <li key={i}>{when(s.at)}: {s.from ? `${s.from} → ${s.to}` : s.to}{s.unexpected ? <b> (not an expected change)</b> : null}</li>)}</ol> : <p className="muted small">No change of its status was written down.</p>}
    {o.status === 'paid' ? <a className="btn sm ghost" href={`#/refunds?order=${encodeURIComponent(o.id)}`}>Give money back</a> : null}</>;
}

export function TxMonitor() {
  const [open, setOpen] = useState('');
  const { Card, Pill } = KIT;
  const [status, setStatus] = useState(''); const [provider, setProvider] = useState(''); const [q, setQ] = useState(''); const [hours, setHours] = useState(24); const [err, setErr] = useState('');
  const [kind, setKind] = useState(''); const [way, setWay] = useState(''); const [plan, setPlan] = useState(''); const [real, setReal] = useState(''); const [p, setP] = usePeriod({ from: `${todayIST().slice(0, 7)}-01`, to: todayIST() });
  const names = useRef<Record<string, string> | undefined>(undefined); const qs = new URLSearchParams({ ...(status && (status.startsWith('=') ? { standing: status.slice(1) } : { status })), ...(provider && { provider }), ...(kind && { kind }), ...(way && { way }), ...(plan && { plan }), ...(real && { testMode: real }), ...(q.trim() ? { q: q.trim() } : { from: String(Date.parse(`${p.from}T00:00:00+05:30`)), to: String(Date.parse(`${p.to}T00:00:00+05:30`) + 86_400_000) }) }).toString();
  const list = useApi<{ total: number; orders: Order[]; standings?: Record<string, string> }>(`/admin/money/orders?${qs}`);
  if (list.data?.standings) names.current = list.data.standings; const stands = names.current;      // payStatuses: the words of the server, kept while a filter loads
  const by = useApi<By>(`/admin/money/orders-by?${qs}`);
  const health = useApi<Health>(`/admin/money/health?hours=${hours}`);
  const keys = (k: keyof By, now: string): Line[] => { const r = (by.data?.[k] ?? []).filter(x => x.key); return now && !r.some(x => x.key === now) ? [{ key: now, orders: 0, paid: 0, paidRate: 0, value: 0 }, ...r] : r; };      // what is picked stays in its list
  return (
    <div className="grid">
      <Card title="Payment health" extra={<div className="row">{[1, 24, 168].map(h => <button key={h} className={'btn sm ' + (hours === h ? 'prism' : 'ghost')} aria-pressed={hours === h} onClick={() => setHours(h)}>{h === 168 ? '7d' : `${h}h`}</button>)}</div>}>
        {health.error ? <Off r={health} /> : !health.data ? <p className="muted">Loading…</p> : !Object.keys(health.data.providers).length ? <p className="muted">No orders in this window.</p> : (
          <table><thead><tr><th>Provider</th><th>Orders</th><th>Paid rate</th><th>Paid value</th><th>Stuck &gt;1h</th><th>Webhooks</th></tr></thead>
            <tbody>{Object.entries(health.data.providers).map(([p, h]) => (
              <tr key={p}><td><b>{p}</b></td><td>{h.total}</td><td>{h.paidRate == null ? '—' : `${Math.round(h.paidRate * 100)}%`}</td><td>{inr(h.paidValue)}</td>
                <td>{h.stuck ? <Pill tone="amber">{h.stuck}</Pill> : 0}</td><td>{h.webhooks}</td></tr>))}</tbody></table>)}
      </Card>
      <RiskFlags />
      <Sales /><SalesSplit />
      <Card title="Transactions" extra={<div className="row"><span className="small muted">{list.data ? `${list.data.total} found` : ''}</span><PageActions><button className="btn sm ghost" disabled={!list.data?.total} onClick={() => { setErr(''); exportLater(`/admin/money/orders.csv?${qs}`, 'loopvib-orders.csv').catch(e => setErr(e instanceof Error ? e.message : String(e))); }}>Download</button></PageActions></div>}>
        {err ? <p className="small error" role="alert">{err}</p> : null}
        <LiveChecks />
        <div className="row">
          <input placeholder="Name, @ID, order or bank number (UTR)" aria-label="Find payments by name, @ID, order or bank number" value={q} onChange={e => setQ(e.target.value)} />
          <select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['', 'creating', 'created', 'unknown', 'paid', 'refunded', 'failed', 'expired', 'cancelled', 'voided', 'chargeback'].filter(s => !s || !stands).map(s => <option key={s} value={s}>{s || 'any status'}</option>)}{stands ? Object.entries(stands).map(([k, n]) => <option key={k} value={`=${k}`}>{n}</option>) : null}</select>
          <select aria-label="Provider" value={provider} onChange={e => setProvider(e.target.value)}>{['', 'razorpay', 'cashfree', 'phonepe', 'paytm', 'payu', 'upi_direct'].map(s => <option key={s} value={s}>{s ? WAY_NAME[s] : 'any provider'}</option>)}</select>
          <select aria-label="what was bought" value={kind} onChange={e => { setKind(e.target.value); if (e.target.value !== 'subscription') setPlan(''); }}><option value="">anything bought</option>{keys('kind', kind).map(x => <option key={x.key} value={x.key!}>{x.name ?? x.key}</option>)}</select>
          <select aria-label="way to pay" value={way} onChange={e => setWay(e.target.value)}><option value="">any way to pay</option>{keys('way', way).map(x => <option key={x.key} value={x.key!}>{x.key}</option>)}</select>
          <select aria-label="plan" value={plan} onChange={e => setPlan(e.target.value)}><option value="">any plan</option>{keys('plan', plan).map(x => <option key={x.key} value={x.key!}>{x.name ?? x.key}</option>)}</select>
          <select aria-label="real or test" value={real} onChange={e => setReal(e.target.value)}><option value="">real and test</option><option value="false">real only</option><option value="true">test only</option></select>
          <input type="date" aria-label="from" max={p.to} value={p.from} onChange={e => e.target.value && setP({ from: e.target.value })} /><input type="date" aria-label="to" min={p.from} value={p.to} onChange={e => e.target.value && setP({ to: e.target.value })} />
        </div>
        <SavedFilterBar table="transactions" f={{ status: [status, setStatus], provider: [provider, setProvider], kind: [kind, setKind], way: [way, setWay], plan: [plan, setPlan], real: [real, setReal] }} />
        {q.trim() ? <p className="muted small">A search looks at every day.</p> : null}
        {by.error ? <Off r={by} /> : by.data?.gateway.length ? <details><summary>Counted by gateway, way to pay, plan and day</summary>{PARTS.map(([k, name]) => by.data![k].length ? <table className="tbl" key={k}>
          <thead><tr><th>{name}</th><th>Orders</th><th>Paid</th><th>Paid rate</th><th>Money paid</th></tr></thead><tbody>{by.data![k].map(x => <tr key={x.key ?? ''}><td>{x.name ?? x.key ?? 'not told by the gateway'}</td><td>{x.orders}</td><td>{x.paid}</td><td>{Math.round(x.paidRate * 100)}%</td><td>{inr(x.value)}</td></tr>)}</tbody></table> : null)}</details> : null}
        {list.error ? <Off r={list} /> : !list.data ? <p className="muted">Loading…</p> : !list.data.orders.length ? <p className="muted">No matching orders.</p> : (
          <table className="mt"><thead><tr><th>Order</th><th>Kind</th><th>Amount</th><th>Provider</th><th>Status</th><th>When</th><th></th></tr></thead>
            <tbody>{list.data.orders.map(o => <Fragment key={o.id}>
              <tr><td><code>{o.id}</code>{o.payerHandle ? <div className="small">{o.payerName} · @{o.payerHandle.replace(/^@/, '')}</div> : null}<div className="small muted">{o.userId}{o.providerRef ? ` · ${o.providerRef}` : ''}</div></td><td>{o.kind}</td><td>{inr(o.amount)}</td>
                <td>{WAY_NAME[o.provider] ?? o.provider}{o.sandbox ? <Pill tone="amber">sandbox</Pill> : o.testMode ? <Pill tone="amber">test</Pill> : null}</td>
                <td><Pill tone={o.status === 'paid' ? 'green' : ['created', 'creating'].includes(o.status) ? 'amber' : 'red'}>{o.standingName ?? o.status}</Pill>{o.way || o.failReason ? <div className="muted small">{[o.way, o.failReason].filter(Boolean).join(': ')}</div> : null}</td><td className="small">{when(o.at)}</td><td><button className="btn sm ghost" aria-expanded={open === o.id} onClick={() => setOpen(open === o.id ? '' : o.id)}>{open === o.id ? 'Close' : 'What happened'}</button><OrderActions o={o} done={list.reload} /></td></tr>
              {open === o.id ? <tr><td colSpan={7}><Story o={o} /></td></tr> : null}</Fragment>)}</tbody></table>)}
      </Card>
    </div>
  );
}
