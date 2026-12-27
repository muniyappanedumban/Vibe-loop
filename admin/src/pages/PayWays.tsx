/* Parts of the Payments page (owner 21 Dec; backend/app/pay_direct.py): per kind of payment, the gateway, the company's own UPI ID or the seller's own UPI ID;
   the UTRs payers sent for company UPI payments, and problems payers told us about. Switches payDirectUpi and paySellerUpi stay OFF until turned on. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, Quiet } from '../TurnOn';
import { ask, sure } from '../Ask';
import { paiseOf } from '../refundModel';
import { firstPick, importedSay, numbers, type Imported, type Utr } from '../utrModel';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { Columns } from './AnyTable';

type Kind = { kind: string; name: string; mode: string };
type Modes = { kinds: Kind[]; modes: string[]; direct: { upiId: string; payee: string; needs: string | null; qr?: string; bank?: string; accountSet?: boolean; accountEnd?: string; ifsc?: string } };
type Problem = { owner?: string; escalated?: boolean; orderId: string; way: string; amount: number; whatName: string; utr: string | null; text: string; at: number };
const WAY: Record<string, string> = { gateway: 'Payment gateway', direct: 'Company UPI ID', seller: "Seller's UPI ID" };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

/** Bank account for transfers, and the kinds a seller is paid for directly. */
export function SellerWays({ write }: { write: boolean }) {
  const { Card } = KIT; const m = useApi<Modes>('/admin/money/pay-modes'); const [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [open, setOpen] = useState(false), [f, setF] = useState({ accountNo: '', ifsc: '', bank: '' });
  if (!m.data) return m.error ? <Off r={m} /> : <p className="muted" role="status">Loading…</p>; const d = m.data, sellers = d.kinds.filter(k => ['shop', 'shop_order'].includes(k.kind) || k.mode === 'seller');
  const save = async (body: Record<string, unknown>) => { setBusy(true); setMsg(''); try { await api('/admin/money/pay-modes', { method: 'PUT', body: { ...body, reason: 'Changed on the Payments page' } }); m.reload(); setMsg('Saved.'); setOpen(false); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="By hand"><ul className="payways">
    <li><div className="grow"><b>Bank transfer</b><small>{d.direct.accountSet ? `Account ending ${d.direct.accountEnd}, ${d.direct.ifsc}${d.direct.bank ? `, ${d.direct.bank}` : ''}` : 'No bank account is set.'} Shown only to people who may pay by bank transfer.</small></div>{write ? <button className="btn sm ghost" aria-expanded={open} onClick={() => { setOpen(!open); setF({ accountNo: '', ifsc: d.direct.ifsc || '', bank: d.direct.bank || '' }); }}>{d.direct.accountSet ? 'Change' : 'Add account'}</button> : null}</li>
    {open ? <li><form className="row wrap" onSubmit={e => { e.preventDefault(); void save({ accountNo: f.accountNo.trim(), ifsc: f.ifsc.trim().toUpperCase(), bank: f.bank.trim() }); }}><label>Account number<input inputMode="numeric" autoComplete="off" value={f.accountNo} onChange={e => setF({ ...f, accountNo: e.target.value.replace(/\D/g, '') })} /></label><label>IFSC<input value={f.ifsc} maxLength={11} onChange={e => setF({ ...f, ifsc: e.target.value })} /></label><label>Bank name<input value={f.bank} maxLength={60} onChange={e => setF({ ...f, bank: e.target.value })} /></label><button className="btn sm" disabled={busy || f.accountNo.length < 9 || f.ifsc.trim().length !== 11}>Save</button></form></li> : null}
    {sellers.map(k => <li key={k.kind}><div className="grow"><b>{k.name}</b><small>Who gets the money.</small></div>{write ? <select aria-label={`How ${k.name} is paid`} value={k.mode} disabled={busy} onChange={e => void save({ modes: { [k.kind]: e.target.value } })}>{d.modes.map(w => <option key={w} value={w}>{WAY[w] ?? w}</option>)}</select> : <span>{WAY[k.mode] ?? k.mode}</span>}</li>)}
    <li><div className="grow"><b>Cash</b><small>At the door, to the driver or to the helper.</small></div><a className="btn sm ghost" href="#/joinfees">Set cash limits</a></li></ul>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

function UtrRow({ u, later, write, decide, other }: { u: Utr; /** staff had not found it before */ later?: boolean; write: boolean; decide: (u: Utr, ok: boolean, utr?: string) => void; other: (u: Utr, utr: string) => void }) {
  const all = numbers(u), [no, setNo] = useState(firstPick(u));
  return <tr><td>{when(u.at)}</td><td>{u.payerHandle ? <><b>{u.payerName}</b><div className="small muted">@{u.payerHandle.replace(/^@/, '')}</div></> : '—'}</td><td>{u.orderId}{u.kind === 'upi_test' ? <div className="small muted">Test of your UPI ID</div> : null}{later ? null : <WorkLine q="upi" id={u.orderId} at={u.at} label={`the payment ${u.orderId}`} />}</td><td>{rs(u.amount)}</td>
    <td>{all.length > 1 ? <select aria-label={`Which number did you find for ${u.orderId}?`} value={no} disabled={!write} onChange={e => setNo(e.target.value)}>{all.map((n, i) => <option key={n} value={n}>{n}{i ? ' (sent before)' : ''}</option>)}</select> : u.utr}{u.inBank ? <div className="small">The bank statement shows {all.length > 1 ? u.inBank : 'it'}</div> : null}</td><td>{u.to ?? '—'}</td>
    <td>{write ? <span className="row"><button className="btn sm" onClick={() => decide(u, true, no)}>{later ? 'Found now' : 'Paid'}</button>{later ? null : <button className="btn sm ghost" onClick={() => decide(u, false)}>Not found</button>}<button className="btn sm ghost" onClick={() => other(u, no)}>Another amount</button></span> : null}</td></tr>;
}
const UTR_HEAD = <thead><tr><th>Sent</th><th>Who paid</th><th>Order</th><th>Amount</th><th>UTR</th><th>Paid to</th><th /></tr></thead>;

export function UtrChecks({ write }: { write: boolean }) {
  const { Card } = KIT; const first = useUrgentFirst('upi'); const l = useApi<{ items: Utr[]; total: number }>('/admin/money/utr-checks'), old = useApi<{ items: Utr[]; total: number }>('/admin/money/utr-checks?state=refused'), odd = useApi<{ items: { kind: string; utr: string; detail: string; at: number }[] }>('/admin/money/utr-statement/alerts'); const [msg, setMsg] = useState('');
  const again = () => { l.reload(); old.reload(); odd.reload(); };
  const decide = async (u: Utr, ok: boolean, utr?: string) => {
    setMsg(''); const past = ok && old.data?.items.some(x => x.orderId === u.orderId); if (past && !await sure(`Is ${rs(u.amount)} with the number ${utr} in the bank now? What the person bought opens at once.`)) return;
    if (!ok && !await sure(`${rs(u.amount)} is not in the bank? The person is told now.`)) return;
    const note = ok ? 'Seen in the bank by the person who pressed Paid' : 'Not found in the bank';
    try { await api(`/admin/money/utr-checks/${encodeURIComponent(u.orderId)}`, { method: 'POST', body: { ok, note, ...(utr ? { utr } : {}) } }); again(); setMsg(ok ? `${rs(u.amount)} is marked paid. ${u.kind === 'upi_test' ? 'Your UPI ID works. Give the money back on the Refunds page.' : 'What they bought is open now.'}` : 'Not found. The person was told, and can send the number again.'); } catch (e) { setMsg((e as Error).message); }
  };
  const other = async (u: Utr, utr: string) => {
    setMsg(''); const said = await ask(`How much came with the number ${utr}, in rupees? The price is ${rs(u.amount)}. This payment is then cancelled, the money can go back on the Refunds page, and the person is asked to pay the exact amount.`); if (said === null) return;
    const came = paiseOf(said); if (!came) { setMsg('Type the amount in rupees, for example 99 or 99.50.'); return; }
    try { await api(`/admin/money/utr-checks/${encodeURIComponent(u.orderId)}`, { method: 'POST', body: { ok: false, came, utr, note: 'Seen in the bank with another amount' } }); again(); setMsg(`${rs(came)} is written down. Give it back on the Refunds page: ${u.orderId}`); } catch (e) { setMsg((e as Error).message); }
  };
  const statement = async (f?: File) => { if (!f) return; try { const r = await api<Imported>('/admin/money/utr-statement', { method: 'POST', body: { csv: await f.text() } }); again(); setMsg(importedSay(r)); } catch (x) { setMsg((x as Error).message); } };
  return <Card title="Payments to your UPI ID">
    <p className="small muted">Look in your bank or UPI app for the same amount and the same 12-digit number (UTR). Found: press Paid. What the person bought opens at that moment.</p>
    {write ? <div className="row wrap"><label className="btn sm">Import bank statement (CSV)<input type="file" accept=".csv,text/csv" hidden onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; void statement(f); }} /></label>
      <span className="muted small">When the bank statement shows the same payment reference (UTR) and amount, the order is marked paid.</span></div> : null}
    {l.error ? <Off r={l} /> : !l.data ? <p className="loading">Loading…</p> : !l.data.items.length ? <p className="muted">Nothing waiting.</p>
      : <><table>{UTR_HEAD}<tbody>{first(l.data.items, u => u.orderId).map(u => <UtrRow key={u.orderId + u.utr} u={u} write={write} decide={(...x) => void decide(...x)} other={(...x) => void other(...x)} />)}</tbody></table>{l.data.total > l.data.items.length ? <p className="small muted" role="status">The oldest {l.data.items.length} of {l.data.total} are shown. The rest come as these are done.</p> : null}</>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {old.data?.items.length ? <details open={old.data.items.some(u => u.inBank)}><summary>Not found before, and still not paid ({old.data.total})</summary><p className="small muted">The money can come later, or somebody overlooked it. If you find it now, the payment is completed as usual.</p>
      <table>{UTR_HEAD}<tbody>{old.data.items.map(u => <UtrRow key={u.orderId + u.utr} later u={u} write={write} decide={(...x) => void decide(...x)} other={(...x) => void other(...x)} />)}</tbody></table></details> : null}
    {odd.data?.items.length ? <details><summary>What needs a look in the bank statements ({odd.data.items.length})</summary><ul className="small">{odd.data.items.slice(0, 30).map((x, i) => <li key={i}>{when(x.at)}: {x.utr}, {x.detail}</li>)}</ul></details> : null}
  </Card>;
}

export function PayProblems({ write }: { write: boolean }) {
  const { Card } = KIT; const first = useUrgentFirst('payproblems'); const l = useApi<{ items: Problem[] }>('/admin/money/pay-problems'); const [msg, setMsg] = useState('');
  const answer = async (p: Problem, state: 'solved' | 'turned_down') => {
    const note = await ask('Your answer to the payer'); if (!note || note.trim().length < 3) return;
    try { await api(`/admin/money/pay-problems/${encodeURIComponent(p.orderId)}`, { method: 'POST', body: { state, note } }); l.reload(); setMsg('Answered'); } catch (e) { setMsg((e as Error).message); }
  };
  const twice = async (p: Problem) => {
    setMsg(''); const utr = await ask('The 12-digit number (UTR) of the second payment, as the bank shows it', p.utr ?? ''); if (utr === null) return; const said = await ask('How much came the second time, in rupees?', String(p.amount / 100)); if (said === null) return;
    const amount = paiseOf(said); if (!/^\d{12}$/.test(utr.trim()) || !amount) { setMsg('Type a UTR of 12 digits and the amount in rupees.'); return; }
    try { const r = await api<{ orderId: string }>(`/admin/money/orders/${encodeURIComponent(p.orderId)}/extra`, { method: 'POST', body: { utr: utr.trim(), amount, note: 'Seen in the bank a second time' } }); setMsg(`${rs(amount)} is written down. Give it back on the Refunds page: ${r.orderId}. Then answer the payer here.`); } catch (e) { setMsg((e as Error).message); }
  };
  return <Card title="Problems with UPI payments">
    <p className="small muted">Payments to the company or to a store, with no gateway to ask. Answering moves no money: a payment found is marked under UTRs to check, money a store owes back under its refunds by hand.</p>
    {l.error ? <Off r={l} /> : !l.data ? <p className="loading">Loading…</p> : !l.data.items.length ? <p className="muted">No open problems.</p>
      : <table><thead><tr><th>Told</th><th>Order</th><th>Paid to</th><th>Amount</th><th>Problem</th><th /></tr></thead><tbody>{first(l.data.items, p => p.orderId).map(p => <tr key={p.orderId}><td>{when(p.at)}</td><td>{p.orderId}<WorkLine q="payproblems" taken id={p.orderId} at={p.at} label={`the problem of ${p.orderId}`} /></td><td>{p.way === 'seller' ? 'Store' : 'Company'}</td><td>{rs(p.amount)}</td>
        <td>{p.whatName}{p.utr ? `, UTR ${p.utr}` : ''}<div className="small muted">{p.text}</div></td>
        <td>{write ? <span className="row">{p.way === 'direct' ? <button className="btn sm ghost" onClick={() => void twice(p)}>Paid twice</button> : null}<button className="btn sm ghost" onClick={async () => { const note = await ask('Note for taking or escalating'); if (!note || note.trim().length < 3) return; const a = await ask('Escalate to a senior? Type yes', ''); if (a === null) return; const esc = a.trim().toLowerCase() === 'yes'; try { await api(`/admin/money/pay-problems/${encodeURIComponent(p.orderId)}/take`, { method: 'POST', body: { note, escalate: esc } }); l.reload(); setMsg(esc ? 'Escalated' : 'Taken'); } catch (e) { setMsg((e as Error).message); } }}>{p.escalated ? 'Escalated' : p.owner ? `With ${p.owner}` : 'Take'}</button><button className="btn sm" onClick={() => void answer(p, 'solved')}>Solved</button><button className="btn sm ghost" onClick={() => void answer(p, 'turned_down')}>Turn down</button></span> : null}</td></tr>)}</tbody></table>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

type Cfg = { on: boolean; now: Record<string, string | null>; pending: { values: Record<string, string | null>; from: number; approvedBy: string } | null; history: { values: Record<string, string | null>; asked: string; approvedBy: string; from: number; reason: string; at: number }[] };
/** Business payment details under control (payConfigGuard): a second finance person approves, then a waiting time; the account number is always masked. */
export function PayConfig({ write }: { write: boolean }) {
  const { Card } = KIT; const c = useApi<Cfg>('/admin/money/pay-config'); const [msg, setMsg] = useState('');
  const change = async () => {
    const upiId = await ask('New business UPI ID (blank: keep)'); if (upiId === null) return;
    const accountNo = await ask('New account number (blank: keep)'); if (accountNo === null) return;
    const ifsc = accountNo ? await ask('IFSC') : ''; const hours = await ask('Waiting time before it is used (hours, 0–168)', '24'); const reason = await ask('Why? (kept in the action log)');
    if (!reason || reason.trim().length < 5) return;
    const body: Record<string, unknown> = { reason, coolHours: Number(hours || 24) }; if (upiId) body.upiId = upiId.trim(); if (accountNo) { body.accountNo = accountNo.trim(); body.ifsc = (ifsc || '').trim(); }
    try { const r = await api<{ approvalRequired?: boolean }>('/admin/money/pay-config', { method: 'PUT', body }); setMsg(r.approvalRequired ? 'Sent: a different finance person must approve it' : 'Saved'); c.reload(); } catch (e) { setMsg((e as Error).message); }
  };
  if (c.error) return <Card title="Business payment details"><Off r={c} /></Card>;
  if (!c.data) return <p className="loading">Loading…</p>;
  const d = c.data; const show = (v: Record<string, string | null>) => [v.upiId, v.payee, v.accountNo, v.ifsc, v.bank].filter(Boolean).join(' · ') || 'not set';
  return <Card title="Business payment details">
    <p className="small muted">{d.on ? 'Changes need a second finance person, then wait before use.' : 'Change the UPI ID above.'} The account number is kept encrypted and shown masked.</p>
    <p>In use: <b>{show(d.now)}</b></p>
    {d.pending ? <p>Waiting until {when(d.pending.from)}: <b>{show(d.pending.values)}</b> (approved by {d.pending.approvedBy})</p> : null}
    {write && d.on ? <button className="btn sm" onClick={() => void change()}>Ask for a change</button> : null}
    {d.history.length ? <table className="mt"><thead><tr><th>When</th><th>Asked</th><th>Approved</th><th>Values</th><th>Why</th></tr></thead><tbody>{d.history.map((h, i) => <tr key={i}><td>{when(h.at)}</td><td>{h.asked}</td><td>{h.approvedBy}</td><td>{show(h.values)}</td><td>{h.reason}</td></tr>)}</tbody></table> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

/** Daily money checks (payDailyChecks): what needs a person today; each row says where it is worked. */
export function DailyChecks() {
  const { Card } = KIT; const c = useApi<{ items: { check: string; count: number; ok: boolean; where: string }[]; allOk: boolean }>('/admin/money/daily-checks');
  if (c.error) return <Quiet r={c} title="Daily money checks" />;      // switch off: nothing shown
  if (!c.data) return <p className="loading">Loading…</p>;
  return <Card title={c.data.allOk ? 'Daily money checks: all clear' : 'Daily money checks'}>
    <table><thead><tr><th>Check</th><th>Count</th><th>Where</th></tr></thead><tbody>{c.data.items.map(x => <tr key={x.check}><td>{x.check.replace(/_/g, ' ')}</td><td className={x.ok ? '' : 'neg'}>{x.count}</td><td>{x.where}</td></tr>)}</tbody></table>
    <StatementFiles />
  </Card>;
}
function StatementFiles() {
  const f = useApi<{ items: { hash: string; rows: number; paid: number; by: string; at: number }[] }>('/admin/money/utr-statement/files');
  if (!f.data?.items.length) return null;
  return <><h4 className="mt">Bank statements imported</h4><Columns><table><thead><tr><th>When</th><th>By</th><th>Credits</th><th>Paid</th><th>File</th></tr></thead><tbody>
    {f.data.items.map(x => <tr key={x.hash}><td>{when(x.at)}</td><td>{x.by}</td><td>{x.rows}</td><td>{x.paid}</td><td className="muted small">{x.hash.slice(0, 12)}</td></tr>)}</tbody></table></Columns></>;
}
