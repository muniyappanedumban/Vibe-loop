/* Debit notes (backend debit_notes.py, switch debitNotes OFF): more is owed on an earlier tax invoice. A second person approves each; nobody is charged from here. */
import { useState } from 'react';
import { KIT } from '../App';
import { ask } from '../Ask';
import { api, ApprovalPending, downloadCsv, useApi } from '../api';
import { rupees } from '../financeHome';
import { offWords } from './DailyChecks';
import { toPaise } from './Disputes';

type Note = { id: string; number: string | null; ref: string; amount: number; taxable: number; cgst: number; sgst: number; igst: number; reason: string; at: number; by: string; receivedAt: number | null; bankRef?: string };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
export function DebitNotes() {
  const { Card, Pill } = KIT; const r = useApi<{ items: Note[]; toCome: number }>('/admin/finance/debit-notes'); const [f, setF] = useState({ ref: '', amount: '', reason: '' }); const [key, setKey] = useState(() => crypto.randomUUID()); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (go: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(''); try { await go(); setMsg(done); r.reload(); return true; } catch (e) { setMsg((e as Error).message); if (e instanceof ApprovalPending) return true; return false; } finally { setBusy(false); } };
  const paise = toPaise(f.amount);
  if (r.error) return <Card title="Debit notes"><p className="note">{offWords(r.error, 'Debit notes')}</p></Card>;
  return <Card title="Debit notes" extra={r.data?.toCome ? <Pill tone="amber">{rupees(r.data.toCome)} still to come in</Pill> : undefined}>
    <p className="muted small">For a tax invoice that was too low. It keeps the invoice’s GST rate and place of supply. A second person approves it. Nobody is charged from here: send the PDF and write down the payment when it arrives.</p>
    <form className="row" style={{ flexWrap: 'wrap' }} onSubmit={e => { e.preventDefault(); void run(() => api('/admin/finance/debit-notes', { method: 'POST', body: { ref: f.ref.trim(), amount: paise, reason: f.reason.trim(), idemKey: key } }), 'Sent for approval.').then(ok => { if (ok) { setF({ ref: '', amount: '', reason: '' }); setKey(crypto.randomUUID()); } }); }}>
      <label className="small">Order number of the invoice <input value={f.ref} maxLength={80} onChange={e => setF({ ...f, ref: e.target.value })} /></label>
      <label className="small">More to pay, with GST (₹) <input inputMode="decimal" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} /></label>
      <label className="small grow">Why (printed on the note) <input value={f.reason} maxLength={300} onChange={e => setF({ ...f, reason: e.target.value })} /></label>
      <button className="btn sm" disabled={busy || f.ref.trim().length < 4 || !paise || paise < 100 || f.reason.trim().length < 5}>Ask for approval</button></form>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {!r.data ? <p className="loading">Loading…</p> : !r.data.items.length ? <p className="empty">No debit notes.</p> : <table className="tbl"><thead><tr><th>Number</th><th>On</th><th>Why</th><th className="num">Amount</th><th>Paid</th><th /></tr></thead><tbody>
      {r.data.items.map(n => <tr key={n.id}><td>{n.number ?? <span className="muted">no number yet</span>}<div className="muted small">{day(n.at)}</div></td><td className="mono">{n.ref}</td><td>{n.reason}</td><td className="num">{rupees(n.amount)}<div className="muted small">GST {rupees(n.cgst + n.sgst + n.igst)}</div></td>
        <td>{n.receivedAt ? <>{day(n.receivedAt)}<div className="muted small">{n.bankRef}</div></> : <button className="btn sm" disabled={busy} onClick={async () => { const ref = await ask('The money is in the bank. Write the bank’s reference (4 letters or more).'); if (ref !== null) void run(() => api(`/admin/finance/debit-notes/${n.id}/received`, { method: 'POST', body: { reference: ref } }), 'Written down.'); }}>It arrived</button>}</td>
        <td><button className="btn sm ghost" onClick={() => void downloadCsv(`/admin/finance/debit-notes/${n.id}/pdf`, `debit-note-${n.id}.pdf`).catch(e => setMsg((e as Error).message))}>PDF</button></td></tr>)}</tbody></table>}</Card>;
}
