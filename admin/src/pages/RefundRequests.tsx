/* Refunds: what people asked for in the app (approve or refuse), and the small money stops. Finance only; everything is audited.
   GET /admin/money/refund-requests, POST …/{id}/approve and /reject, GET/PUT /admin/money/pauses. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { LinePicker, type MediaLine } from './MoneyReview';

type Req = { id: string; ticket: string; orderId: string; orderAmount: number | null; orderKind: string | null; reason: string; note?: string; status: string; message?: string | null; waiting?: boolean; at: number; refund: { amount: number; status: string } | null };
type Pause = { what: string; paused: boolean; by?: string; at?: number; reason?: string };
const rs = (p: number) => '₹' + (p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const words = (s: string) => s.replace(/_/g, ' ');

function Decide({ x, done }: { x: Req; done: (msg: string) => void }) {
  const [amount, setAmount] = useState(''); const [why, setWhy] = useState(''); const [line, setLine] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const lines = useApi<MediaLine[]>(`/admin/money/orders/${encodeURIComponent(x.orderId)}/media-lines`);
  const part = amount.trim() !== ''; const paise = Math.round(Number(amount) * 100); const badAmount = part && !(paise > 0 && paise <= (x.orderAmount ?? 0));
  const send = async (what: 'approve' | 'reject', body: object, ok: string) => { setBusy(true); setErr(''); try { await api(`/admin/money/refund-requests/${x.id}/${what}`, { method: 'POST', body }); done(ok); } catch (e) { if (e instanceof ApprovalPending) done(`${x.ticket}: ${e.message}`); else setErr((e as Error).message); } finally { setBusy(false); } };
  return <div className="mt">
    {x.note ? <p className="small">“{x.note}”</p> : null}
    <div className="row" style={{ flexWrap: 'wrap' }}>
      <input aria-label={`Amount to return for ${x.ticket}`} inputMode="decimal" placeholder="₹, empty = all that is left" value={amount} onChange={e => setAmount(e.target.value.replace(/[^\d.]/g, ''))} />
      {part && lines.data?.length ? <LinePicker lines={lines.data} value={line} onChange={setLine} /> : null}
      <button className="btn sm prism" disabled={busy || x.waiting || badAmount || lines.loading || (part && !!lines.data?.length && !line)} aria-busy={busy} onClick={() => send('approve', part ? { amount: paise, line: line || undefined } : {}, `${x.ticket}: refund approved`)}>Approve refund</button></div>
    <div className="row mt"><input className="grow" aria-label={`Reason for refusing ${x.ticket}`} placeholder="Reason, shown to the person" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm ghost" disabled={busy || why.trim().length < 5} onClick={() => send('reject', { reason: why.trim() }, `${x.ticket}: refused`)}>Refuse</button></div>
    {badAmount ? <p className="small" role="status">Enter an amount up to {rs(x.orderAmount ?? 0)}.</p> : null}{err ? <p className="small" role="alert">{err}</p> : null}
  </div>;
}

export function RefundRequests({ changed }: { changed: () => void }) {
  const { Card, Gate, Pill } = KIT; const [status, setStatus] = useState('open'); const [open, setOpen] = useState(''); const [msg, setMsg] = useState('');
  const r = useApi<Req[]>(`/admin/money/refund-requests?status=${status}`);
  return <Card title="Refund requests" extra={<select aria-label="Which requests" value={status} onChange={e => { setStatus(e.target.value); setOpen(''); }}><option value="open">Waiting</option><option value="actioned">Approved</option><option value="closed">Refused</option><option value="all">All</option></select>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => r.data!.length ? <>{r.data!.map(x => <div key={x.id} className="mt">
      <div className="row"><b>{x.ticket}</b><span>{words(x.reason)}</span><span className="muted small">{x.orderAmount === null ? 'order not found' : rs(x.orderAmount)} · {words(x.orderKind ?? '')} · {when(x.at)}</span><Pill tone={x.status === 'failed' ? 'coral' : x.status === 'refunded' ? 'mint' : 'amber'}>{x.waiting ? 'waiting for a second person' : x.status === 'approved' ? 'approved, not paid back yet' : x.status}</Pill>
        {x.status === 'requested' ? <button className="btn sm ghost" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? '' : x.id)}>{open === x.id ? 'Close' : 'Decide'}</button> : null}</div>
      {open === x.id ? <Decide x={x} done={m => { setMsg(m); setOpen(''); r.reload(); changed(); }} /> : null}</div>)}</> : <p className="empty">{status === 'open' ? 'Nobody is waiting for a refund decision.' : 'None.'}</p>}</Gate>
  </Card>;
}

const NAMES: Record<string, [string, string]> = { purchases: ['New purchases', 'Nothing new can be ordered, and advertisers can’t top up their wallets. Renewals go on.'], renewals: ['Renewals', 'Plans can’t be renewed. People keep what they paid for until it ends.'],
  refundRequests: ['Refund requests in the app', 'People are sent to support. You can still refund here.'], receipts: ['Opening receipts and invoices', 'The list stays, but none can be opened.'],
  // R193: one stop per kind of payment. Only new payments stop; paid ones keep their receipts and tax invoices.
  ...Object.fromEntries(([['subscription', 'Backstage Pass'], ['membership', 'Memberships'], ['product', 'Kiosk purchases'], ['shop', 'Shop orders'], ['tip', 'Props (tips)'], ['gift', 'Gifts'], ['ad_topup', 'Ad wallet top-ups'], ['coaching', 'Coaching sessions'], ['service', 'LoopVib services'], ['ticket', 'Live tickets'], ['booking', 'Booked services']] as const)
    .map(([k, n]) => [`buy.${k}`, [`New payments: ${n}`, 'Only new payments of this kind stop. Paid ones keep their receipts and invoices.']])) };
export function MoneyPauses() {
  const { Card, Gate, Toggle } = KIT; const r = useApi<Pause[]>('/admin/money/pauses'); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const set = async (x: Pause) => { setBusy(true); setErr(''); try { await api('/admin/money/pauses', { method: 'PUT', body: { what: x.what, paused: !x.paused, reason: why.trim() } }); setWhy(''); r.reload(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Pause parts of payments"><p className="small muted">For a problem with one part only. A payment somebody already started can still be finished.</p>
    <input className="wide" aria-label="Reason for the change" placeholder="Reason for the change (kept in the audit)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
    <Gate rs={[r]}>{() => <>{r.data!.map(x => <div key={x.what} className="row mt"><Toggle on={!x.paused} disabled={busy || why.trim().length < 5} label={NAMES[x.what]?.[0] ?? x.what} onClick={() => set(x)} />
      <span><b>{NAMES[x.what]?.[0] ?? x.what}</b> <span className="small muted">{x.paused ? `Paused by ${x.by}, ${when(x.at!)}: ${x.reason}. ${NAMES[x.what]?.[1] ?? ''}` : 'Working'}</span></span></div>)}</>}</Gate>
    {err ? <p className="small" role="alert">{err}</p> : null}</Card>;
}

/* Owner row 557 and 12 Dec (#3): India only, rupees only. GET /admin/money/currencies. Nothing to switch: the card states the rule. */
export function MoneyCurrencies() {
  const { Card, Gate } = KIT; const r = useApi<{ indiaOnly: boolean; taken: string[] }>('/admin/money/currencies');
  return <Card title="Currency"><Gate rs={[r]}>{() => <p className="small muted">India only: every payment, payout and invoice is in Indian Rupees ({r.data!.taken.join(', ')}). No other currency can be turned on.</p>}</Gate></Card>;
}
