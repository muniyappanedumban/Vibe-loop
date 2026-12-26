/* R67 one person's billing: orders, plans, memberships, refunds and receipts. GET /admin/users/{id}/billing (finance; features.personBilling, OFF; looking is audited).
   The one action here already existed: POST /admin/subscriptions/{id}/action (extend, with a reason the person sees). */
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, TurnOn } from '../TurnOn';
import { codeWord } from '../plainWords';
import { PersonCredits } from './CheckCards';

type Order = { id: string; label: string; amount: number; currency: string; provider: string; status: string; testMode: boolean; at: number; receipt: { id: string; document: string } | null };
type Bill = { user: { id: string; handle: string; name: string }; walletBalance: number; totals: { currency: string; paid: number; orders: number; refunded: number }[]; orders: Order[]; next: string | null;
  subscriptions: { id: string; plan: string; status: string; renewsAt: number; cancelAtPeriodEnd: boolean }[]; memberships: { id: string; tier: string | null; creator: string | null; status: string; renewsAt: number }[];
  refunds: { id: string; orderId: string; amount: number; currency: string; reason: string; status: string; at: number }[]; refundRequests: { id: string; ticket: string; orderId: string; reason: string; status: string }[] };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const money = (n: number, c = 'INR') => (n / 100).toLocaleString('en-IN', { style: 'currency', currency: c });

export function PersonBilling() {
  const { Card } = KIT; const [q, setQ] = useState(''); const [id, setId] = useState<string | null>(null); const [found, setFound] = useState<{ id: string; handle: string; name: string }[]>([]); const [msg, setMsg] = useState<string | null>(null);
  const find = async () => {
    setMsg(null); setFound([]); setId(null); const v = q.trim(); if (!v) return;
    try { const r = await api<{ id: string; handle: string; name: string }[]>(`/admin/users?limit=10&q=${encodeURIComponent(v)}`); if (r.length === 1) setId(r[0].id); else if (r.length) setFound(r); else setId(v); }
    catch { setId(v); }   // finance staff who can't search people can enter the member's ID
  };
  return <div className="grid">
    <Card title="One person's billing">
      <form className="row" onSubmit={e => { e.preventDefault(); void find(); }}><input aria-label="Handle, name or member ID" placeholder="Handle, name or member ID" value={q} onChange={e => setQ(e.target.value)} /><button className="btn sm prism" disabled={!q.trim()}>Show</button></form>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {found.map(u => <button key={u.id} className="btn sm ghost" onClick={() => { setFound([]); setId(u.id); }}>{u.handle} · {u.name}</button>)}
    </Card>
    {id ? <Bills key={id} id={id} say={setMsg} /> : <Card title="What shows here"><p className="muted">Search for one person above. Their plans and memberships, orders with receipts, and refunds then show here, read from the payment records. Nothing is shown until you choose a person, and opening their billing is recorded.</p></Card>}
  </div>;
}

export function Bills({ id, say }: { id: string; say: (m: string) => void }) {
  const { Card, Pill } = KIT; const r = useApi<Bill>(`/admin/users/${encodeURIComponent(id)}/billing`); const [more, setMore] = useState<Order[]>([]); const [next, setNext] = useState<string | null | undefined>(undefined); const d = r.data;
  if (!d) return <Card title="Billing">{r.off ? <TurnOn k={r.off} title="One person’s billing" then={r.reload} /> : r.error ? <Off r={r} /> : <p className="muted">Loading…</p>}</Card>;
  const cursor = next === undefined ? d.next : next;
  const older = async () => { try { const x = await api<{ orders: Order[]; next: string | null }>(`/admin/users/${encodeURIComponent(id)}/billing?before=${cursor}`); setMore(m => [...m, ...x.orders]); setNext(x.next); } catch (e) { say((e as Error).message); } };
  const extend = async (sid: string) => {
    const days = Number(await ask('Extend by how many days? (1 to 365)') ?? ''); if (!Number.isInteger(days) || days < 1 || days > 365) return;
    const reason = (await ask('Reason (the person sees it)'))?.trim() ?? ''; if (reason.length < 3) return;
    try { await api(`/admin/subscriptions/${sid}/action`, { method: 'POST', body: { action: 'extend', days, reason } }); say(`Extended by ${days} days`); r.reload(); } catch (e) { say((e as Error).message); } };
  return <>
    <Card title={`${d.user.name} ${d.user.handle}`}>
      <p>{d.totals.length ? d.totals.map(t => `${money(t.paid, t.currency)} paid in ${t.orders} orders, ${money(t.refunded, t.currency)} refunded`).join(' · ') : 'No real payments yet'} · Credits: {d.walletBalance}</p>
      <p className="muted small">Test payments are not counted in the totals. Opening this page is recorded.</p></Card>
    <Card title="Plans and memberships">{!d.subscriptions.length && !d.memberships.length ? <p className="muted">None.</p> : <table><thead><tr><th>What</th><th>Status</th><th>Until</th><th /></tr></thead><tbody>
      {d.subscriptions.map(s => <tr key={s.id}><td>{codeWord(s.plan)}</td><td><Pill tone={s.status === 'active' ? 'mint' : 'gray'}>{s.status}</Pill>{s.cancelAtPeriodEnd ? ' ends then' : ''}</td><td>{day(s.renewsAt)}</td><td><button className="btn sm ghost" onClick={() => extend(s.id)}>Extend</button></td></tr>)}
      {d.memberships.map(m => <tr key={m.id}><td>{m.tier ?? 'Membership'} · {m.creator ?? 'deleted account'}</td><td>{codeWord(m.status)}</td><td>{day(m.renewsAt)}</td><td /></tr>)}</tbody></table>}</Card>
    <Card title="Orders and receipts">{!d.orders.length ? <p className="muted">No orders.</p> : <table><thead><tr><th>Date</th><th>What</th><th>Amount</th><th>Status</th><th>Receipt</th></tr></thead><tbody>
      {[...d.orders, ...more].map(o => <tr key={o.id}><td>{day(o.at)}</td><td>{o.label}<br /><small className="muted">{o.id} · {codeWord(o.provider)}</small></td><td>{money(o.amount, o.currency)}</td><td>{codeWord(o.status)}{o.testMode ? ' · test' : ''}</td><td>{o.receipt ? <>{o.receipt.document}<br /><small className="muted">{o.receipt.id}</small></> : '—'}</td></tr>)}</tbody></table>}
      {cursor ? <button className="btn sm ghost" onClick={older}>Older orders</button> : null}</Card>
    <PersonCredits id={d.user.id} />
    <Card title="Refunds">{!d.refunds.length && !d.refundRequests.length ? <p className="muted">None.</p> : <table><thead><tr><th>Order</th><th>Amount</th><th>Reason</th><th>Status</th></tr></thead><tbody>
      {d.refundRequests.map(x => <tr key={x.id}><td>{x.orderId}</td><td>Asked ({x.ticket})</td><td>{x.reason.replace(/_/g, ' ')}</td><td>{codeWord(x.status)}</td></tr>)}
      {d.refunds.map(x => <tr key={x.id}><td>{x.orderId}</td><td>{money(x.amount, x.currency)}</td><td>{x.reason}</td><td>{codeWord(x.status)}</td></tr>)}</tbody></table>}</Card>
  </>;
}
