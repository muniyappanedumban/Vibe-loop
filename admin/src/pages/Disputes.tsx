/* Payment disputes (chargebacks): list, link to the order, decide. Money moves in the books only after the confirm step.
   GET /admin/money/disputes, /{id}; POST /{id}/link, /{id}/resolve; GET /admin/money/orders?q= (exact id, provider reference, payer or creator).
   Ending the payout hold by hand (POST /admin/ledger/holds) always needs a second person: `ApprovalPending` from api() says it was sent to them. */
import { useState } from 'react';
import { KIT, Who } from '../App';
import { ApiError, ApprovalPending, api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Order = { id: string; userId: string; creatorId: string | null; kind: string; amount: number; currency: string; provider: string; providerRef: string | null; status: string; at: number };
type Dispute = { id: string; provider: string; providerRef: string; orderId: string | null; amount: number; takenBack?: number | null; status: 'open' | 'unmatched' | 'won' | 'lost'; outcome?: 'won' | 'lost' | null; reason: string; at: number; history: { at: number; by: string; what: string }[]; dueAt?: number | null; proof?: { at: number; by: string; note: string }[] | null };
type Detail = Dispute & { order: Order | null; creator: { id: string; handle: string } | null; hold: { reason: string; by: string; at: number } | null; holdsToo?: string[]; holdEnded?: { by: string; reason: string; at: number } | null };
type Step = { what: 'link' | 'won' | 'lost' | 'unhold'; text: string; red?: boolean; send: () => Promise<unknown> };

const rs = (p: number, cur = 'INR') => new Intl.NumberFormat('en-IN', { style: 'currency', currency: /^[A-Z]{3}$/.test(cur) ? cur : 'INR' }).format(p / 100);
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const age = (t: number) => { const h = Math.floor((Date.now() - t) / 3_600_000); return h < 1 ? 'under 1 h' : h < 48 ? `${h} h` : `${Math.floor(h / 24)} days`; };
/** Rupees as typed → whole paise, or null when it isn't an amount. Never a float product: "0.29" must be 29. */
export const toPaise = (s: string): number | null => { const m = /^(\d{1,8})(?:\.(\d{1,2}))?$/.exec(s.trim()); if (!m) return null; const n = Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0')); return n > 0 ? n : null; };
const FILTERS = ['open', 'unmatched', 'lost', 'won', 'all'] as const;
const NAME: Record<string, string> = { open: 'Open', unmatched: 'No order yet', lost: 'Lost', won: 'Won', all: 'All' };
const waits = (d: Dispute) => d.outcome && (d.status === 'open' || d.status === 'unmatched');

export function DisputesPage() {
  const { Card, Pill, ApiErr } = KIT; const first = useUrgentFirst('disputes'), open = (d: Dispute) => d.status === 'open' || d.status === 'unmatched';
  const [f, setF] = useState<(typeof FILTERS)[number]>('open'); const [sel, setSel] = useState<string | null>(null);
  const list = useApi<Dispute[]>(`/admin/money/disputes?status=${f}`); const me = useApi<{ perms: string[]; role: string }>('/admin/me/permissions');
  const canWrite = !!me.data && (me.data.role === 'owner' || me.data.perms.includes('finance.write'));
  const rows = [...(list.data ?? [])].sort((a, b) => Number(!!waits(b)) - Number(!!waits(a)) || a.at - b.at);
  return <div className="grid">
    <Card title="Payment disputes" extra={<div className="row">{FILTERS.map(x => <button key={x} className={'btn sm ' + (f === x ? 'prism' : 'ghost')} aria-pressed={f === x} onClick={() => setF(x)}>{NAME[x]}</button>)}</div>}>
      <p className="note">While a dispute is open the creator can't ask for new payouts; nothing already approved is sent, and nothing is approved. It waits until the dispute is closed. Won: nothing is taken back. Lost: the amount is taken back in the books, like a refund. Nothing here sends money.</p>
      {me.data && !canWrite ? <p className="note">You can read this page. Linking and deciding need the finance write permission.</p> : null}
      {me.error ? <ApiErr msg={me.error} off={me.off} retry={me.reload} /> : null}
      {list.error ? <ApiErr msg={list.error} off={list.off} retry={list.reload} /> : !list.data ? <p className="muted">Loading…</p> : !rows.length ? <p className="empty">{f === 'all' ? 'No disputes.' : `No disputes here: ${NAME[f].toLowerCase()}.`}</p> :
        <table><thead><tr><th>Dispute</th><th>Order</th><th className="num">Amount</th><th>Age</th><th>Status</th><th /></tr></thead><tbody>
          {first(rows, d => open(d) && d.id).map(d => <tr key={d.id}><td><span className="mono">{d.id}</span><br /><small className="muted">{d.reason}</small>{open(d) ? <WorkLine q="disputes" id={d.id} at={d.at} label={`dispute ${d.id}`} /> : null}</td><td className="mono">{d.orderId ?? '—'}</td><td className="num">{d.amount ? rs(d.amount) : 'not given'}</td><td>{age(d.at)}</td>
            <td><Pill tone={d.status === 'won' ? 'green' : d.status === 'lost' ? 'gray' : waits(d) ? 'red' : 'amber'}>{NAME[d.status]}</Pill>{waits(d) ? <><br /><small>The bank decided: {d.outcome}. It waits for {d.status === 'unmatched' ? 'its order' : d.amount ? 'the order’s payment to be confirmed' : 'an amount'}.</small></> : null}</td>
            <td><button className="btn sm ghost" aria-label={`Open dispute ${d.id}`} onClick={() => setSel(d.id)}>Open</button></td></tr>)}
        </tbody></table>}
    </Card>
    {sel ? <DisputeDetail key={sel} id={sel} canWrite={canWrite} close={() => setSel(null)} changed={list.reload} /> : null}
  </div>;
}

function DisputeDetail({ id, canWrite, close, changed }: { id: string; canWrite: boolean; close: () => void; changed: () => void }) {
  const { Card, Pill, ApiErr } = KIT; const url = `/admin/money/disputes/${encodeURIComponent(id)}`;
  const q = useApi<Detail>(url); const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null); const [busy, setBusy] = useState(false); const [step, setStep] = useState<Step | null>(null);
  const [amount, setAmount] = useState(''); const [note, setNote] = useState(''); const [why, setWhy] = useState(''); const [find, setFind] = useState(''); const [found, setFound] = useState<Order[] | null>(null);
  const d = q.data; const money = (n: number) => rs(n, d?.order?.currency); const live = d && (d.status === 'open' || d.status === 'unmatched'); const needs = !!d && !d.amount;
  const typed = toPaise(amount); const badAmount = !!amount.trim() && typed === null;
  const run = async (s: Step) => { setBusy(true); setMsg(null);
    try { const r = await s.send() as Dispute; setMsg({ ok: true, text: s.what === 'unhold' ? 'The hold was ended.' : r.status === 'lost' ? `Lost: ${money(r.takenBack ?? r.amount)} was taken back in the books.${r.takenBack != null && r.takenBack < r.amount ? ` Together with what had gone back before, that is the whole sale; ${money(r.amount - r.takenBack)} went back beyond it and is not in the books: decide with the accountant.` : ''}` : r.status === 'won' ? 'Won: nothing was taken back.' : 'Linked. The creator can’t ask for new payouts while it is open.' }); setAmount(''); setNote(''); setFound(null); setFind(''); }
    catch (e) { setMsg({ ok: false, text: e instanceof ApprovalPending ? `${e.message} Nothing has changed yet.` : e instanceof ApiError && [400, 401, 403, 404, 409, 422, 429].includes(e.status) ? `Not done: ${e.message}` : `No clear answer: ${e instanceof Error ? e.message : String(e)} It may or may not have been booked. Look at the status and history below before you try again.` }); }
    finally { setBusy(false); setStep(null); q.reload(); changed(); } };
  const search = async () => { setBusy(true); setMsg(null); try { setFound((await api<{ orders: Order[] }>(`/admin/money/orders?limit=20&q=${encodeURIComponent(find.trim())}`)).orders); } catch (e) { setFound(null); setMsg({ ok: false, text: `Search failed: ${(e as Error).message}` }); } finally { setBusy(false); } };
  if (q.error && !d) return <Card title={id}><ApiErr msg={q.error} off={q.off} retry={q.reload} /><button className="btn sm ghost" onClick={close}>Close</button></Card>;
  if (!d) return <Card title={id}><p className="muted">Loading…</p></Card>;
  const who = d.creator ? d.creator.handle : 'no creator'; const ask = (s: Step) => { setMsg(null); setStep(s); };
  const limit = d.order ? d.order.amount : null; const tooMuch = typed !== null && limit !== null && typed > limit;
  const lostAmount = needs ? typed : d.amount;
  const amountField = <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>What the bank took, in {d.order?.currency && d.order.currency !== 'INR' ? d.order.currency : '₹'} (type it)<input inputMode="decimal" value={amount} placeholder="" aria-invalid={badAmount || tooMuch} onChange={e => { setAmount(e.target.value); setStep(null); }} />
    <small className="muted">{limit !== null ? `The order was ${money(limit)}. ` : ''}The gateway gave no amount; take it from the bank's letter.{badAmount ? ' That isn’t an amount like 1234.50.' : tooMuch ? ' That is more than the order.' : ''}</small></label>;
  return <Card title={d.id} extra={<div className="row"><Pill tone={live ? 'amber' : 'gray'}>{NAME[d.status]}</Pill><button className="btn sm ghost" onClick={close}>Close</button></div>}>
    {msg ? <p className={msg.ok ? 'small' : 'small error'} role={msg.ok ? 'status' : 'alert'}>{msg.text}</p> : null}
    {q.error ? <ApiErr msg={q.error} off={q.off} retry={q.reload} /> : null}
    <table><tbody>
      <tr><td>Amount</td><td>{d.amount ? money(d.amount) : 'The gateway gave none'}</td></tr>
      <tr><td>Opened</td><td>{when(d.at)} IST · {age(d.at)} ago</td></tr>
      {waits(d) ? <tr><td>The bank decided</td><td><b>{d.outcome}</b>, waits for {d.status === 'unmatched' ? 'its order' : d.amount ? 'the order’s payment to be confirmed' : 'an amount'}</td></tr> : null}
      <tr><td>Order</td><td>{d.order ? <><span className="mono">{d.order.id}</span> · <Who id={d.order.userId}>buyer</Who> · {money(d.order.amount)} · {codeWord(d.order.kind)} · {codeWord(d.order.status)} · {when(d.order.at)} IST<br /><small className="muted">payer {d.order.userId} · {codeWord(d.order.provider)} {d.order.providerRef ?? ''}</small></> : 'Not linked'}</td></tr>
      <tr><td>Creator</td><td>{d.creator ? `${d.creator.handle}${d.hold ? ` · payouts held: ${d.hold.reason} (${d.hold.by})` : ' · payouts not held'}` : '—'}</td></tr>
    </tbody></table>
    {live && !canWrite ? <p className="note">Read only for you.</p> : null}
    {live && canWrite && d.status === 'unmatched' ? <div className="mt"><h4>Find its order</h4>
      <div className="row" style={{ flexWrap: 'wrap' }}><input className="grow" aria-label="Order id, provider reference, payer or creator id" placeholder="Order id, provider reference, payer or creator id (exact)" value={find} onChange={e => setFind(e.target.value)} />
        <button className="btn sm" disabled={busy || !find.trim()} onClick={search}>Search</button></div>
      {needs && d.outcome === 'lost' ? amountField : null}
      {found ? !found.length ? <p className="empty">No order found. The text must match exactly.</p> : <table><tbody>{found.map(o => { const other = o.provider !== d.provider; const unpaid = o.status !== 'paid' && o.status !== 'refunded'; const over = typed !== null && typed > o.amount; const use = needs && d.outcome === 'lost' ? typed : null;
        return <tr key={o.id}><td className="mono">{o.id}</td><td>{rs(o.amount, o.currency)}</td><td>{codeWord(o.kind)} · {codeWord(o.status)}</td><td>{when(o.at)} IST</td><td>payer {o.userId}<br />creator {o.creatorId ?? '—'}</td>
          <td>{other ? <small className="muted">Paid with {codeWord(o.provider)}, the dispute is from {codeWord(d.provider)}</small> : unpaid ? <small className="muted">This order is {codeWord(o.status)}; only a paid or refunded one can be disputed</small> : over ? <small className="muted">The amount you typed is more than this order</small> :
            <button className="btn sm" disabled={busy || badAmount} onClick={() => ask({ what: 'link', text: `Link ${d.id} to order ${o.id} (${rs(o.amount, o.currency)}, creator ${o.creatorId ?? 'none'}).` + (d.outcome === 'won' ? ' The bank decided won: it closes at once and nothing is taken back.' : d.outcome === 'lost' ? (d.amount || use) ? ` The bank decided lost: ${rs(Math.min(d.amount || use!, o.amount), o.currency)} is taken back from creator ${o.creatorId ?? 'none'} and the platform at once.` : ' The bank decided lost, but there is no amount: nothing is taken back until you enter one.' : ' The creator can’t ask for new payouts until it is decided.'),
              send: () => api(`${url}/link`, { method: 'POST', body: { orderId: o.id, seenOutcome: d.outcome ?? null, ...(use ? { amount: use } : {}) } }) })}>Link this order</button>}</td></tr>; })}</tbody></table> : null}</div> : null}
    {d.holdEnded ? <p className="note">The hold for this dispute was ended by hand by {d.holdEnded.by}, {when(d.holdEnded.at)} IST: {d.holdEnded.reason}</p> : null}
    {live && canWrite && d.creator && d.hold?.reason.startsWith('chargeback ') ? <div className="mt"><h4>End the payout hold before the dispute ends</h4>
      <p className="note">This needs a second finance person, always: you give the reason, they approve it under Approvals. With one finance person it can’t be ended by hand; it ends when the dispute does.{d.holdsToo && d.holdsToo.length > 1 ? ` It also ends the hold of the other open disputes of this creator: ${d.holdsToo.filter(x => x !== d.id).join(', ')}.` : ''}</p>
      <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Why the hold may end (required)<input value={why} maxLength={200} onChange={e => { setWhy(e.target.value); setStep(null); }} /></label>
      <button className="btn sm" disabled={busy || why.trim().length < 3} onClick={() => ask({ what: 'unhold', red: true, text: `Ask a second person to end the payout hold of ${who}. Once approved, ${who} can be paid while the dispute is open. If it is lost later, the money may already be gone.`, send: () => api('/admin/ledger/holds', { method: 'POST', body: { creatorId: d.creator!.id, hold: false, reason: why.trim() } }) })}>Ask to end the hold</button></div> : null}
    {live && canWrite && d.status === 'open' ? <div className="mt"><h4>Decide</h4>{needs ? amountField : null}
      <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Why (required)<input value={note} maxLength={200} onChange={e => { setNote(e.target.value); setStep(null); }} /></label>
      <div className="row"><button className="btn sm" disabled={busy || note.trim().length < 3} onClick={() => ask({ what: 'won', red: d.outcome === 'lost', text: (d.outcome === 'lost' ? 'THE BANK DECIDED THIS ONE AS LOST. If you close it as won, its decision is dropped and the books will not match the bank. ' : '') + `Close as WON. Nothing is taken back from ${who}; the hold for this dispute ends, unless another one or a person holds the payouts.`, send: () => api(`${url}/resolve`, { method: 'POST', body: { outcome: 'won', note: note.trim(), ...(d.outcome === 'lost' ? { bankSaidLost: true } : {}) } }) })}>Won</button>
        <button className="btn sm" disabled={busy || note.trim().length < 3 || !lostAmount || tooMuch || badAmount} onClick={() => ask({ what: 'lost', text: `Close as LOST. ${money(lostAmount!)} of order ${d.orderId} is taken back in the books from creator ${who} and the platform (never more than is left of the sale after refunds), and the order becomes a chargeback. This can’t be undone here.`, send: () => api(`${url}/resolve`, { method: 'POST', body: { outcome: 'lost', note: note.trim(), ...(needs ? { amount: typed } : {}) } }) })}>Lost</button></div></div> : null}
    {step ? <div className={step.red ? 'banner bad mt' : 'banner mt'} role="alertdialog" aria-label="Confirm"><p>{step.text}</p><div className="row"><button className="btn sm prism" disabled={busy} aria-busy={busy} onClick={() => run(step)}>{busy ? 'Working…' : step.what === 'unhold' ? 'Yes, ask for it' : step.what === 'link' ? 'Yes, link it' : `Yes, close as ${step.what}`}</button><button className="btn sm ghost" disabled={busy} onClick={() => setStep(null)}>Back</button></div></div> : null}
    <h4 className="mt">History</h4>
    <Proof d={d} canWrite={canWrite && !!live} saved={() => { q.reload(); changed(); }} />
    {d.history?.length ? <table><tbody>{[...d.history].reverse().map((h, i) => <tr key={i}><td className="muted">{when(h.at)} IST</td><td>{h.by}</td><td>{h.what}</td></tr>)}</tbody></table> : <p className="empty">Nothing recorded.</p>}
  </Card>;
}

/** The last day the bank takes an answer, and what we have: kept with the dispute. Files go up in the gateway's own dashboard. */
function Proof({ d, canWrite, saved }: { d: Dispute; canWrite: boolean; saved: () => void }) {
  const [day, setDay] = useState(''); const [note, setNote] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const save = async () => { setBusy(true); setMsg(''); try { await api(`/admin/money/disputes/${encodeURIComponent(d.id)}/proof`, { method: 'POST', body: { note, ...(day ? { dueAt: Date.parse(`${day}T23:59:00+05:30`) } : {}) } }); setDay(''); setNote(''); saved(); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <div className="mt"><h4>Answer to the bank</h4>
    <p className={d.dueAt && d.dueAt < Date.now() + 2 * 86_400_000 && canWrite ? 'error' : 'small'}>{d.dueAt ? `Last day to answer: ${when(d.dueAt)} IST` : 'No last day written yet. It is in the gateway’s dashboard or the bank’s letter.'}</p>
    {d.proof?.length ? <ul className="small">{d.proof.map((p, i) => <li key={i}>{p.note} <span className="muted">({p.by}, {when(p.at)})</span></li>)}</ul> : null}
    {canWrite ? <><div className="row" style={{ flexWrap: 'wrap' }}><label className="small">Last day <input type="date" value={day} onChange={e => setDay(e.target.value)} /></label>
      <label className="small grow">What we have or sent (it can’t be changed later) <input value={note} maxLength={1000} onChange={e => setNote(e.target.value)} /></label><button className="btn sm" disabled={busy || (!day && !note.trim())} onClick={() => void save()}>Save</button></div>
      <p className="muted small">Nothing is sent from here. Put the files in the gateway’s own dashboard.</p></> : null}
    {msg ? <p className="small error" role="alert">{msg}</p> : null}</div>;
}
