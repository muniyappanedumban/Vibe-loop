/* Refunds: what people asked for in the app (approve or refuse), and the small money stops. Finance only; everything is audited.
   GET /admin/money/refund-requests, POST …/{id}/approve and /reject, GET/PUT /admin/money/pauses. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi, useSettingsChanged } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';
import { pageWords, rupee, seenBy, toPaise, WAY, type Cash, type PayKind } from '../joinModel';
import { LinePicker, type MediaLine } from './MoneyReview';
import { WorkLine, useUrgentFirst } from './WorkMeta';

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
  const { Card, Gate, Pill } = KIT; const first = useUrgentFirst('refundasks'); const [status, setStatus] = useState('open'); const [open, setOpen] = useState(''); const [msg, setMsg] = useState('');
  const r = useApi<Req[]>(`/admin/money/refund-requests?status=${status}`);
  return <Card title="Refund requests" extra={<select aria-label="Which requests" value={status} onChange={e => { setStatus(e.target.value); setOpen(''); }}><option value="open">Waiting</option><option value="actioned">Approved</option><option value="closed">Refused</option><option value="all">All</option></select>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => r.data!.length ? <>{first(r.data!, x => x.status === 'requested' && x.id).map(x => <div key={x.id} className="mt">
      <div className="row"><b>{x.ticket}</b><span>{words(x.reason)}</span><span className="muted small">{x.orderAmount === null ? 'order not found' : rs(x.orderAmount)} · {words(x.orderKind ?? '')} · {when(x.at)}</span><Pill tone={x.status === 'failed' ? 'coral' : x.status === 'refunded' ? 'mint' : 'amber'}>{x.waiting ? 'waiting for a second person' : x.status === 'approved' ? 'approved, not paid back yet' : x.status}</Pill>
        {x.status === 'requested' ? <button className="btn sm ghost" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? '' : x.id)}>{open === x.id ? 'Close' : 'Decide'}</button> : null}</div>{x.status === 'requested' ? <WorkLine q="refundasks" id={x.id} at={x.at} label={x.ticket} /> : null}
      {open === x.id ? <Decide x={x} done={m => { setMsg(m); setOpen(''); r.reload(); changed(); }} /> : null}</div>)}</> : <p className="empty">{status === 'open' ? 'Nobody is waiting for a refund decision.' : 'None.'}</p>}</Gate>
  </Card>;
}

const NAMES: Record<string, [string, string]> = { purchases: ['New purchases', 'Nothing new can be ordered, and advertisers can’t top up their wallets. Renewals go on.'], renewals: ['Renewals', 'Plans can’t be renewed. People keep what they paid for until it ends.'],
  refundRequests: ['Refund requests in the app', 'People are sent to support. You can still refund here.'], receipts: ['Opening receipts and invoices', 'The list stays, but none can be opened.'],
  // R193: one stop per kind of payment. Only new payments stop; paid ones keep their receipts and tax invoices.
  ...Object.fromEntries(([['subscription', 'Backstage Pass'], ['membership', 'Memberships'], ['product', 'Kiosk purchases'], ['shop', 'Shop orders'], ['tip', 'Props (tips)'], ['gift', 'Gifts'], ['ad_topup', 'Ad wallet top-ups'], ['coaching', 'Coaching sessions'], ['service', 'LoopVib services'], ['ticket', 'Live tickets'], ['booking', 'Booked services']] as const)
    .map(([k, n]) => [`buy.${k}`, [`New payments: ${n}`, 'Only new payments of this kind stop. Paid ones keep their receipts and invoices.']])) };
type Base = { features?: Record<string, boolean> } & Record<string, unknown>;
/** One card for all kinds of payment (owner, 17 Dec, Z2): shown or not, stopped for a problem or not, its times. The four general stops stand below. */
export function MoneyPauses({ more = false }: { /** the times, the ways to pay and the stops for a problem; without it: one switch for each kind */ more?: boolean }) {
  const { Card, Gate, Toggle, Pill } = KIT; const r = useApi<Pause[]>('/admin/money/pauses'); const kinds = useApi<{ main: boolean; kinds: PayKind[]; cash?: Cash[]; see?: { what: string; name: string; visible: boolean }[] }>('/admin/money/pay-kinds'); const layers = useApi<{ layers: Record<string, Base> }>('/admin/config/layers'); useSettingsChanged(layers.reload);
  const [open, setOpen] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const base = layers.data?.layers.base; const d = kinds.data;
  const why = async (q: string) => { const t = (await ask(q))?.trim(); if (t && t.length < 5) { setMsg('Please write a few words'); return null; } return t ? t.slice(0, 300) : null; };
  const run = async (f: () => Promise<{ approvalRequired?: boolean; requestId?: string } | unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { const x = await f() as { approvalRequired?: boolean; requestId?: string } | undefined; setMsg(x?.approvalRequired || x?.requestId ? 'Sent for a second person to approve. Nothing changed yet' : done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); kinds.reload(); layers.reload(); } };
  const stop = async (what: string, paused: boolean, name: string) => { const reason = await why(paused ? `Let “${name}” go on? Why?` : `Stop “${name}” because of a problem? A payment somebody already started can still be finished. Why?`); if (reason) await run(() => api('/admin/money/pauses', { method: 'PUT', body: { what, paused: !paused, reason } }), 'Saved successfully.'); };
  const flip = async (key: string, on: boolean, name: string) => { if (!base) return; const reason = await why(on ? `Hide “${name}” from everybody? Receipts, refunds and what people already paid for stay. Why?` : `Show “${name}” to everybody? Why?`); if (reason) await run(() => api(`/admin/config/base?why=${encodeURIComponent(reason)}`, { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), [key]: !on } } }), `${name}: ${on ? 'hidden' : 'shown'}`); };
  if (!more) return <Card title="What people can pay for" extra={d ? <Pill tone={d.main ? 'mint' : 'gray'}>{d.main ? 'payments on' : 'payments off'}</Pill> : null}>
    <p className="small muted">Off: no price, no button and no page for it anywhere. Receipts, refunds and what somebody already paid for stay.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    {kinds.error ? <Off r={kinds} /> : !d ? <p className="muted">Loading…</p> : <><div className="frow"><div className="grow"><b>All payments</b><div className="small muted">Off: nothing below can be paid.</div></div><Toggle label="All payments" on={d.main} disabled={busy || !base} onClick={() => void flip('payments', d.main, 'All payments')} /></div>
      {d.kinds.map(k => <div key={k.kind} className="frow"><div className="grow"><b>{k.name}</b>{k.amount === false || k.paused || k.some && !k.on ? <div className="small muted">{[k.paused && 'stopped for a problem', k.some && !k.on && 'open for some people or places', k.amount === false && 'no amount yet: free'].filter(Boolean).join(' · ')}</div> : null}</div><Toggle label={k.name} on={k.on} disabled={busy || !base} onClick={() => void flip(k.switch, k.on, k.name)} /></div>)}</>}</Card>;
  return <Card title="Times, ways to pay and stops" extra={d ? <Pill tone={d.main ? 'mint' : 'gray'}>{d.main ? 'payments on' : 'payments off'}</Pill> : null}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {kinds.error ? <Off r={kinds} /> : !d ? <p className="muted">Loading…</p> : <><table className="tbl stack"><thead><tr><th>Kind</th><th>Who sees it</th><th>Ways open now</th><th>Page stays open</th><th /></tr></thead><tbody>{d.kinds.map(k => <tr key={k.kind}><td><b>{k.name}</b>{k.amount === false ? <div className="small muted">No amount yet</div> : null}</td>
        <td className="small">{seenBy(d.main, k)}{k.people != null ? <div className="muted">{k.people.toLocaleString('en-IN')} people</div> : null}</td>
        <td className="small">{k.ways ? [...k.ways.map(w => WAY[w] ?? w), ...(d.cash?.some(c => c.what === (k as { cash?: string }).cash && c.on && c.most > 0) ? ['Cash'] : [])].join(', ') || <b>None: nobody can pay</b> : '–'}</td><td className="small">{pageWords(k.page)}</td>
        <td><button className="btn sm ghost" aria-expanded={open === k.kind} onClick={() => setOpen(open === k.kind ? '' : k.kind)}>{open === k.kind ? 'Close' : 'Change'}</button></td></tr>)}</tbody></table>
      {d.kinds.filter(k => k.kind === open).map(k => <KindTimes key={k.kind} k={k} busy={busy} stop={() => void stop(`buy.${k.kind}`, k.paused, k.name)} save={async body => { const reason = await why(`Why new times for “${k.name}”?`); if (reason) await run(() => api(`/admin/money/pay-times/${k.kind}`, { method: 'PUT', body: { ...body, reason } }), 'Saved successfully.'); }}
        ways={async w => { const reason = await why(w === null ? `Open every way to pay for “${k.name}” again? Why?` : w.length ? `Only ${w.map(x => WAY[x] ?? x).join(', ')} for “${k.name}”? Why?` : `No way to pay for “${k.name}”? Then people don’t see it at all. Why?`); if (reason) await run(() => api('/admin/money/methods', { method: 'PUT', body: { kinds: { [k.kind]: w } } }), 'Saved successfully.'); }} />)}</>}
    {d?.cash ? <><h4>Cash</h4><p className="small muted">Off at the start: people pay online. An order that was already made with cash is finished as agreed.</p>{d.cash.map(c => <CashRow key={`${c.what}${c.most}`} c={c} busy={busy || !base} flip={() => void flip(c.switch, c.on, c.name)} save={async most => { const reason = await why(most > c.most ? `“${c.name}” up to ${rupee(most)}? A second person has to say yes. Why?` : `Lower the highest amount of “${c.name}”${most ? ` to ${rupee(most)}` : ' to nothing: no cash'}? Why?`); if (reason) await run(() => api(`/admin/money/cash/${c.what}`, { method: 'PUT', body: { most, reason } }), 'Saved successfully.'); }} />)}</> : null}
    {d?.see ? <><h4>Still visible while payments are off</h4>{d.see.map(s => <div key={s.what} className="frow"><div className="grow"><b>{s.name}</b><div className="small muted">{s.visible ? 'People can open it.' : 'Hidden. Nothing was deleted: Help, the person’s own data and the staff pages still give it.'}</div></div>
      <Toggle label={s.name} on={s.visible} disabled={busy} onClick={() => void (async () => { const reason = await why(s.visible ? `Hide “${s.name}” while payments are off? People then can’t look up what they paid or what they get back, and have to write to Help. A second person has to say yes. Why?` : `Show “${s.name}” again? Why?`); if (reason) await run(() => api(`/admin/money/see/${s.what}`, { method: 'PUT', body: { visible: !s.visible, reason } }), 'Saved successfully.'); })()} /></div>)}</> : null}
    <h4>Stops for a problem</h4><Gate rs={[r]}>{() => <>{r.data!.filter(x => !d || !x.what.startsWith('buy.')).map(x => <div key={x.what} className="row mt"><Toggle on={!x.paused} disabled={busy} label={NAMES[x.what]?.[0] ?? x.what} onClick={() => void stop(x.what, x.paused, NAMES[x.what]?.[0] ?? x.what)} />
      <span><b>{NAMES[x.what]?.[0] ?? x.what}</b> <span className="small muted">{x.paused ? `Stopped by ${x.by}, ${when(x.at!)}: ${x.reason}. ${NAMES[x.what]?.[1] ?? ''}` : 'Working'}</span></span></div>)}</>}</Gate></Card>;
}
function CashRow({ c, busy, flip, save }: { c: Cash; busy: boolean; flip: () => void; save: (paise: number) => Promise<void> }) {
  const { Toggle } = KIT; const [v, setV] = useState(c.most ? String(c.most / 100) : ''); const p = v.trim() === '' || Number(v) === 0 ? 0 : toPaise(v);
  return <div className="frow wrap"><div className="grow"><b>{c.name}</b><div className="small muted">{c.most ? `Up to ${rupee(c.most)}` : 'No highest amount yet: no cash is taken'}{c.some && !c.on ? ' · open for some people or places' : ''}</div></div>
    <label className="small">Highest amount, ₹ <input inputMode="decimal" style={{ width: 90 }} value={v} onChange={e => setV(e.target.value)} /></label><button className="btn sm ghost" disabled={busy || p === null || p === c.most} onClick={() => void save(p!)}>Save</button>
    <Toggle label={c.name} on={c.on} disabled={busy || !c.on && !c.most} onClick={flip} /></div>;
}
function KindTimes({ k, busy, stop, save, ways }: { k: PayKind; busy: boolean; stop: () => void; save: (b: object) => Promise<void>; ways: (w: string[] | null) => Promise<void> }) {
  const [own, setOwn] = useState<string[]>(k.ways ?? []); const order = Object.keys(WAY).filter(w => w !== 'cash');
  const [page, setPage] = useState(String(k.page)), [notice, setNotice] = useState(String(k.notice)), [grace, setGrace] = useState(String(k.grace)), [tries, setTries] = useState(String(k.tries ?? 0)); const n = (s: string, lo: number, hi: number) => { const x = Number(s); return s.trim() !== '' && Number.isInteger(x) && x >= lo && x <= hi ? x : null; };
  const a = n(page, 10, 10_080), b = n(notice, 0, 60), c = n(grace, 0, 60), t = n(tries, 0, 20); const ok = a !== null && b !== null && c !== null && t !== null;
  return <div className="mt"><b>{k.name}</b><div className="row wrap"><label className="small">Payment page open, in minutes <input type="number" min={10} max={10080} value={page} onChange={e => setPage(e.target.value)} style={{ width: 90 }} /></label>
    <label className="small">Tell people before the end, in days <input type="number" min={0} max={60} value={notice} onChange={e => setNotice(e.target.value)} style={{ width: 70 }} /></label><label className="small">Days of grace after the end <input type="number" min={0} max={60} value={grace} onChange={e => setGrace(e.target.value)} style={{ width: 70 }} /></label>
    <label className="small">The same payment may be opened again, times (0 = no limit) <input type="number" min={0} max={20} value={tries} onChange={e => setTries(e.target.value)} style={{ width: 70 }} /></label>
    <button className="btn sm" disabled={busy || !ok} onClick={() => void save({ page: a, notice: b, grace: c, tries: t })}>Ask for the second yes</button></div>
    {ok ? null : <p className="small" role="status">The page: 10 to 10,080 minutes. The days: 0 to 60. Opened again: 0 to 20.</p>}
    {k.ways ? <div className="row wrap">{order.map(w => <label key={w} className="small"><input type="checkbox" checked={own.includes(w)} disabled={busy} onChange={() => setOwn(own.includes(w) ? own.filter(x => x !== w) : order.filter(x => x === w || own.includes(x)))} /> {WAY[w]}</label>)}
      <button className="btn sm" disabled={busy || order.filter(x => own.includes(x)).join() === order.filter(x => k.ways!.includes(x)).join()} onClick={() => void ways(own.length === order.length ? null : own)}>Save the ways to pay</button></div> : null}
    <div className="row wrap"><a className="btn sm ghost" href="#/accessdesk">Open it only for some people or places</a><a className="btn sm ghost" href="#/paymethods">Ways to pay</a><button className="btn sm ghost" disabled={busy} onClick={stop}>{k.paused ? 'Let it go on' : 'Stop it: there is a problem'}</button></div></div>;
}

/* Owner row 557 and 12 Dec (#3): India only, rupees only. GET /admin/money/currencies. Nothing to switch: the card states the rule. */
export function MoneyCurrencies() {
  const { Card, Gate } = KIT; const r = useApi<{ indiaOnly: boolean; taken: string[] }>('/admin/money/currencies');
  return <Card title="Currency"><Gate rs={[r]}>{() => <p className="small muted">India only: every payment, payout and invoice is in Indian Rupees ({r.data!.taken.join(', ')}). No other currency can be turned on.</p>}</Gate></Card>;
}
