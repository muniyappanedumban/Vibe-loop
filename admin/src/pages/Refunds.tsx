/* Refunds: give back all of a payment or a part of it, then the next step of each refund. Writing one down moves no money by itself.
   GET /admin/money/orders/{id}/back and /media-lines; GET, POST /admin/money/refunds; POST …/{id}/send; PUT …/{id}. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { amountProblem, backLine, mayRepeat, money, nextStep, paiseOf, partOf, recordWord, sendWord, type Back, type Refund } from '../refundModel';
import { DisputeReview, LinePicker, type MediaLine } from './MoneyReview';
import { PlacePayoutShares } from './PlaceRules';
import { MoneyCurrencies, RefundRequests } from './RefundRequests';
import { useRun } from './SmallCards';
import { RefundTools } from './StaffTools';
import { WorkLine, useUrgentFirst } from './WorkMeta';

const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const STATE: Record<string, [string, string]> = { requested: ['To send', 'amber'], processing: ['On its way', 'amber'], processed: ['Given back', 'mint'], failed: ['Failed', 'coral'] };
type Draft = { n: number; orderId: string; amount: string; reason: string; /** the failed refund it takes the place of */ again?: string };

function NewRefund({ first, done }: { first: Draft; done: () => void }) {
  const { Card } = KIT; const { busy, run, said } = useRun(done); const [id, setId] = useState(first.orderId), [asked, setAsked] = useState(first.orderId), [amount, setAmount] = useState(first.amount), [reason, setReason] = useState(first.reason), [line, setLine] = useState('');
  const at = asked ? `/admin/money/orders/${encodeURIComponent(asked)}` : null; const b = useApi<Back>(at && `${at}/back`), lines = useApi<MediaLine[]>(at && `${at}/media-lines`);
  const seen = asked && asked === id.trim() && b.data?.id === asked ? b.data : null, problem = seen ? amountProblem(amount, seen) : '', why = reason.trim().length >= 3, open = !!seen && seen.left > 0, pick = open && paiseOf(amount) !== null && !lines.loading && !!lines.data?.length;
  const record = () => void run(async () => {
    const p = paiseOf(amount); if (!seen || p === undefined) return;
    const r = await api<Refund & { message: string; remaining: number }>('/admin/money/refunds', { method: 'POST', body: { orderId: seen.id, ...(p === null ? {} : { amount: p }), reason: reason.trim(), line: line || undefined, ...(first.again && seen.id === first.orderId ? { again: first.again } : {}) } });
    setAmount(''); setReason(''); setLine(''); setId(''); setAsked('');      // the next refund starts from nothing: a second tap can't write this payment down again
    return r.status === 'processed' ? r.message : `${money(r.amount)} written down. ${r.remaining > 0 ? `${money(r.remaining)} of this payment is left.` : 'Nothing of this payment is left.'} The next step is in the list below.`;
  });
  return <Card title="Give money back">{said}
    <form className="row" style={{ flexWrap: 'wrap' }} onSubmit={e => { e.preventDefault(); setAsked(id.trim()); setLine(''); }}><label className="small">Number of the payment <input value={id} placeholder="ord_…" onChange={e => setId(e.target.value)} onBlur={() => { if (id.trim() !== asked) { setAsked(id.trim()); setLine(''); } }} /></label><button className="btn sm ghost" disabled={!id.trim()}>Show it</button></form>
    {asked && asked === id.trim() && b.error ? <p className="small error" role="alert">{b.error}</p> : null}
    {seen ? <p className="small" role="status">{backLine(seen)}</p> : null}
    {open ? <div className="row" style={{ flexWrap: 'wrap' }}><label className="small">Amount, ₹ <input inputMode="decimal" placeholder={`empty: all ${money(seen!.left)}`} value={amount} onChange={e => setAmount(e.target.value)} /></label>
      <label className="small grow">Reason, kept in the history <input maxLength={200} value={reason} onChange={e => setReason(e.target.value)} /></label>{pick ? <LinePicker lines={lines.data!} value={line} onChange={setLine} /> : null}
      <button className="btn prism" disabled={busy || !!problem || !why || lines.loading || pick && !line} onClick={record}>{recordWord(amount, seen!)}</button></div> : null}
    {problem || open && !why ? <p className="small" role="status">{problem || 'Write the reason. It stays in the history.'}</p> : null}</Card>;
}

function Next({ x, may, done, again }: { x: Refund; /** this person may approve refunds */ may: boolean; done: () => void; again: () => void }) {
  const { busy, run, said } = useRun(done); const [no, setNo] = useState(''); const word = sendWord(x), text = nextStep(x), at = `/admin/money/refunds/${encodeURIComponent(x.id)}`;
  const send = () => void run(async () => {
    if (x.send === 'gateway' && !await sure(`Send ${money(x.amount)} back to the payer through ${x.provider}? This is real money and can’t be taken back.`)) return;
    const r = await api<Refund>(`${at}/send`, { method: 'POST' }); return r.status === 'processed' ? 'Given back.' : r.status === 'failed' ? 'The payment company refused it. The amount is free again.' : 'Sent to the payment company.';
  });
  const mark = (status: 'processed' | 'failed', mistake = false) => void run(async () => {
    if (mistake && !await sure(`Take back this refund of ${money(x.amount)}? Only if it was written down by mistake and no money was sent. The payer is no longer told that it is coming, and a request it answered opens again.`)) return;
    if (status === 'failed' && !mistake && !await sure(`Mark this refund of ${money(x.amount)} as failed? Only if no money was sent. The payer reads that our team is on it, until it is given back again.`)) return;
    await api(at, { method: 'PUT', body: { status, providerRef: no.trim(), ...(mistake ? { mistake } : {}) } }); return status === 'processed' ? 'Marked as given back.' : mistake ? 'Taken back. Nothing was sent.' : 'Marked as failed.';
  });
  return <>{said}{text ? <p className="small muted">{text}</p> : null}
    {may && x.status === 'requested' ? <div className="row" style={{ flexWrap: 'wrap' }}>{word ? <button className="btn sm prism" disabled={busy} onClick={send}>{word}</button> : null}
      {x.send === 'test' ? null : <><input aria-label={`Number of refund ${x.id}`} placeholder={x.provider === 'upi_direct' ? 'UTR' : 'Refund number'} maxLength={80} value={no} onChange={e => setNo(e.target.value)} /><button className="btn sm" disabled={busy || !no.trim()} onClick={() => mark('processed')}>It was sent</button></>}
      <button className="btn sm ghost" disabled={busy} onClick={() => mark('failed')}>It failed</button><button className="btn sm ghost" disabled={busy} onClick={() => mark('failed', true)}>Written down by mistake</button></div> : null}
    {may && x.status === 'processing' && !x.providerRef ? <button className="btn sm ghost" disabled={busy} onClick={() => mark('failed')}>Ask to mark it failed</button> : null}
    {!may && ['requested', 'processing'].includes(x.status) ? <p className="small muted">Somebody who may approve refunds finishes it.</p> : null}
    {mayRepeat(x) ? <button className="btn sm ghost" onClick={again}>Record it again</button> : null}</>;
}

export function RefundsPage() {
  const { Card, Gate, Pill } = KIT; const urgent = useUrgentFirst('refunds'); const may = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms.includes('refunds.approve') === true; const [status, setStatus] = useState(''); const r = useApi<Refund[]>('/admin/money/refunds?limit=100' + (status ? `&status=${status}` : '')); const [older, setOlder] = useState<Refund[]>([]); const [more, setMore] = useState(''); const all = [...(r.data ?? []), ...older]; const full = all.length > 0 && all.length % 100 === 0;      // a full page: older ones may exist
  const loadOlder = async () => { setMore('…'); try { const x = await api<Refund[]>(`/admin/money/refunds?limit=100${status ? `&status=${status}` : ''}&before=${all[all.length - 1].at}`); setOlder(o => [...o, ...x]); setMore(x.length ? '' : 'No older refunds.'); } catch (e) { setMore(e instanceof Error ? e.message : String(e)); } }; const [draft, setDraft] = useState<Draft>(() => ({ n: 0, orderId: new URLSearchParams(location.hash.split('?')[1] ?? '').get('order') ?? '', amount: '', reason: '' }));      // #/refunds?order=…: from the list of payments
  const again = (x: Refund) => { setDraft(d => ({ n: d.n + 1, orderId: x.orderId, amount: String(x.amount / 100), reason: x.reason, again: x.id })); document.getElementById('new-refund')?.scrollIntoView({ block: 'start' }); };
  return <>
    <div className="banner">Writing a refund down moves no money by itself. A test payment goes back with one button. A real one is sent in the payment company’s own page or from the bank, and its number is written here.</div>
    <RefundRequests changed={r.reload} />
    <DisputeReview />
    <RefundTools reload={r.reload} />
    <div id="new-refund"><NewRefund key={draft.n} first={draft} done={r.reload} /></div>
    <Gate rs={[r]}>{() => <Card title={`${all.length} refunds${full ? ' shown' : ''}`} extra={<div className="row"><select aria-label="Which refunds" value={status} onChange={e => setStatus(e.target.value)}><option value="">All</option>{Object.entries(STATE).map(([k, [n]]) => <option key={k} value={k}>{n}</option>)}</select><button className="btn sm ghost" onClick={r.reload}>Refresh</button></div>}>
      {all.length ? <table><thead><tr><th>Refund</th><th>Payment</th><th className="num">Amount</th><th>State</th><th>Reason</th><th>By</th><th>When</th><th>Next step</th></tr></thead><tbody>
        {urgent(all, x => x.status === 'requested' && x.id).map(x => <tr key={x.id}><td className="mono">{x.id}</td><td>{x.name ?? ''}{x.test ? <> <Pill tone="gray">test</Pill></> : null}<div className="mono small muted">{x.orderId}</div></td><td className="num">{partOf(x)}</td><td><Pill tone={STATE[x.status]?.[1] ?? 'gray'}>{STATE[x.status]?.[0] ?? x.status}</Pill>{x.providerRef ? <div className="small muted">{x.providerRef}</div> : null}</td>
          <td className="muted">{x.reason || '–'}{x.status === 'requested' ? <WorkLine q="refunds" id={x.id} at={x.at} label={`the refund ${x.id}`} /> : null}</td><td>{x.processedBy ?? x.requestedBy}</td><td className="muted">{when(x.processedAt ?? x.at)}</td><td><Next x={x} may={may} done={r.reload} again={() => again(x)} /></td></tr>)}
      </tbody></table> : <p className="empty">{status ? 'None.' : 'No refunds yet.'}</p>}{full ? <p className="row mt"><button className="btn sm ghost" disabled={more === '…'} onClick={() => void loadOlder()}>Older refunds</button>{more && more !== '…' ? <span className="small muted">{more}</span> : null}</p> : null}</Card>}</Gate>
    <Card title="Which payments are open"><p className="small muted">Every kind of payment, its switch, its times and the stop for a problem are on one page.</p><a className="btn sm ghost" href="#/joinfees">Joining and fees</a></Card>
    <MoneyCurrencies />
    <PlacePayoutShares />
  </>;
}
