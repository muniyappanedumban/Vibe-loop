/* Pay ways (owner 21 Dec; backend/app/pay_direct.py): per kind of payment, the gateway, the company's own UPI ID or the seller's own UPI ID;
   the UTRs payers sent for company UPI payments, and problems payers told us about. Switches payDirectUpi and paySellerUpi stay OFF until turned on. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';

type Kind = { kind: string; name: string; mode: string };
type Modes = { kinds: Kind[]; modes: string[]; direct: { upiId: string; payee: string; needs: string | null } };
type Utr = { orderId: string; utr: string; amount: number; kind: string; at: number };
type Problem = { orderId: string; way: string; amount: number; whatName: string; utr: string | null; text: string; at: number };
const WAY: Record<string, string> = { gateway: 'Payment gateway', direct: 'Company UPI ID', seller: "Seller's UPI ID" };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function PayWays({ write }: { write: boolean }) {
  const { Card } = KIT; const m = useApi<Modes>('/admin/money/pay-modes'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const save = async (body: Record<string, unknown>) => {
    const reason = await ask('Why this change? (kept in the action log)'); if (!reason || reason.trim().length < 5) return;
    setBusy(true); setMsg('');
    try { await api('/admin/money/pay-modes', { method: 'PUT', body: { ...body, reason } }); m.reload(); setMsg('Saved'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (m.error) return <Card title="How each payment is paid"><p className="muted">{m.error}</p><button className="btn sm ghost" onClick={m.reload}>Try again</button></Card>;
  if (!m.data) return <p className="loading">Loading…</p>;
  const d = m.data;
  return <Card title="How each payment is paid">
    <p className="small muted">The gateway, the company's UPI ID (the payer types the UTR and finance checks it) or the seller's own UPI ID. A way stays the gateway until its switch is on: payDirectUpi, paySellerUpi.</p>
    <div className="row wrap"><span>Company UPI ID: <b>{d.direct.upiId || 'not set'}</b>{d.direct.payee ? ` (${d.direct.payee})` : ''}</span>
      {write ? <button className="btn sm ghost" disabled={busy} onClick={async () => { const v = await ask('Company UPI ID (name@bank)', d.direct.upiId); if (v === null) return; const p = await ask('Name the payer sees', d.direct.payee || 'LoopVib'); if (p === null) return; void save({ upiId: v.trim(), payee: p.trim() }); }}>Change</button> : null}
      {d.direct.needs ? <span className="muted small">{d.direct.needs}</span> : null}</div>
    <table className="mt"><thead><tr><th>Payment</th><th>Paid through</th></tr></thead><tbody>
      {d.kinds.map(k => <tr key={k.kind}><td>{k.name}</td><td>{write
        ? <select aria-label={`How ${k.name} is paid`} value={k.mode} disabled={busy} onChange={e => void save({ modes: { [k.kind]: e.target.value } })}>{d.modes.map(w => <option key={w} value={w}>{WAY[w] ?? w}</option>)}</select>
        : WAY[k.mode] ?? k.mode}</td></tr>)}
    </tbody></table>{msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

export function UtrChecks({ write }: { write: boolean }) {
  const { Card } = KIT; const l = useApi<{ items: Utr[] }>('/admin/money/utr-checks'); const [msg, setMsg] = useState('');
  const decide = async (u: Utr, ok: boolean) => {
    const note = await ask(ok ? 'Where did you see it? (bank statement line)' : 'Why is it turned down?'); if (!note || note.trim().length < 3) return;
    try { await api(`/admin/money/utr-checks/${encodeURIComponent(u.orderId)}`, { method: 'POST', body: { ok, note } }); l.reload(); setMsg(ok ? 'Marked paid' : 'Turned down'); } catch (e) { setMsg((e as Error).message); }
  };
  return <Card title="UTRs to check">
    <p className="small muted">Payments to the company UPI ID. Mark one paid only when the bank statement shows the same amount and UTR. "Compare with the bank" lists the ones it finds.</p>
    {l.error ? <p className="muted">{l.error}</p> : !l.data ? <p className="loading">Loading…</p> : !l.data.items.length ? <p className="muted">Nothing waiting.</p>
      : <table><thead><tr><th>Sent</th><th>Order</th><th>Amount</th><th>UTR</th><th /></tr></thead><tbody>{l.data.items.map(u => <tr key={u.orderId}><td>{when(u.at)}</td><td>{u.orderId}</td><td>{rs(u.amount)}</td><td>{u.utr}</td>
        <td>{write ? <span className="row"><button className="btn sm" onClick={() => void decide(u, true)}>Paid</button><button className="btn sm ghost" onClick={() => void decide(u, false)}>Not found</button></span> : null}</td></tr>)}</tbody></table>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

export function PayProblems({ write }: { write: boolean }) {
  const { Card } = KIT; const l = useApi<{ items: Problem[] }>('/admin/money/pay-problems'); const [msg, setMsg] = useState('');
  const answer = async (p: Problem, state: 'solved' | 'turned_down') => {
    const note = await ask('Your answer to the payer'); if (!note || note.trim().length < 3) return;
    try { await api(`/admin/money/pay-problems/${encodeURIComponent(p.orderId)}`, { method: 'POST', body: { state, note } }); l.reload(); setMsg('Answered'); } catch (e) { setMsg((e as Error).message); }
  };
  return <Card title="Problems with UPI payments">
    <p className="small muted">Payments to the company or to a store, with no gateway to ask. Answering moves no money: a payment found is marked under UTRs to check, money a store owes back under its refunds by hand.</p>
    {l.error ? <p className="muted">{l.error}</p> : !l.data ? <p className="loading">Loading…</p> : !l.data.items.length ? <p className="muted">No open problems.</p>
      : <table><thead><tr><th>Told</th><th>Order</th><th>Paid to</th><th>Amount</th><th>Problem</th><th /></tr></thead><tbody>{l.data.items.map(p => <tr key={p.orderId}><td>{when(p.at)}</td><td>{p.orderId}</td><td>{p.way === 'seller' ? 'Store' : 'Company'}</td><td>{rs(p.amount)}</td>
        <td>{p.whatName}{p.utr ? `, UTR ${p.utr}` : ''}<div className="small muted">{p.text}</div></td>
        <td>{write ? <span className="row"><button className="btn sm" onClick={() => void answer(p, 'solved')}>Solved</button><button className="btn sm ghost" onClick={() => void answer(p, 'turned_down')}>Turn down</button></span> : null}</td></tr>)}</tbody></table>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
