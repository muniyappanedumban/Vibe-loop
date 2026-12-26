/* Each payout of a payment company to our bank, month by month: its UTR, the fees, and what is not in the books yet. Under Ledger, below the sums. GET /admin/finance/settlements/each, POST …/settlements (by hand), …/sync. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { todayIST } from '../financeHome';
import { GATEWAYS } from '../payReady';
import { money } from '../refundModel';
import { blank, body, doneSay, problem, toBank, whyWaiting, type Month } from '../settleModel';
import { Off } from '../TurnOn';
import { useRun } from './SmallCards';

const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: '2-digit' });
const company = (k: string) => GATEWAYS[k]?.label ?? (k === 'sandbox' ? 'Test gateway' : k);

export function SettlementList({ test }: { test: boolean }) {
  const { Card } = KIT; const today = todayIST(); const [month, setMonth] = useState(today.slice(0, 7)); const r = useApi<Month>(`/admin/finance/settlements/each?month=${month}${test ? '&includeTest=true' : ''}`); const { busy, run, said } = useRun(r.reload);
  const [f, setF] = useState(blank(today)), [open, setOpen] = useState(false); const set = (x: Partial<typeof f>) => setF({ ...f, ...x }); const bad = problem(f, today), d = r.data;
  const save = () => void run(async () => { const x = await api<{ duplicate?: boolean; toBank?: number }>('/admin/finance/settlements', { method: 'POST', body: body(f) }); setOpen(false); setF(blank(today)); return doneSay(x); });
  const again = () => void run(async () => { const x = await api<{ booked: unknown[]; skipped: unknown[] }>('/admin/finance/settlements/sync?days=60', { method: 'POST' }); return `${x.booked.length} written down now, ${x.skipped.length} still waiting.`; });
  return <Card title="Each payout to our bank" extra={<label className="inline small">Month <input type="month" max={today.slice(0, 7)} value={month} onChange={e => e.target.value && setMonth(e.target.value)} /></label>}>{said}
    {!d ? r.error ? <Off r={r} title="Each payout to our bank" /> : <p className="muted">Loading…</p> : <>
      {d.notBooked.length ? <div role="status"><p><b>Not in the books yet</b></p>{d.notBooked.map(w => <p key={`${w.provider}:${w.reference}`} className="small">{company(w.provider)}, {w.reference}: {money(w.gross)}. {whyWaiting(w)}</p>)}<button className="btn sm ghost" disabled={busy} onClick={again}>Check them again</button></div> : null}
      {d.items.length ? <table className="mt"><thead><tr><th>Paid out</th><th>Company</th><th>Its number</th><th>UTR</th><th className="num">Amount</th><th className="num">Fees</th><th className="num">GST on fees</th><th className="num">To our bank</th></tr></thead>
        <tbody>{d.items.map(x => <tr key={x.id} className={x.takenBack ? 'muted' : ''}><td>{day(x.paidAt)}</td><td>{company(x.company)}{x.test ? ' (test)' : ''}</td><td><code>{x.reference}</code>{x.takenBack ? <div className="small">Taken back by a correction</div> : null}</td><td>{x.utr || '—'}</td><td className="num">{money(x.amount)}</td><td className="num">{money(x.fees)}</td><td className="num">{money(x.feeTax)}</td><td className="num">{money(x.toBank)}</td></tr>)}
          <tr><td colSpan={4}><b>Together</b></td><td className="num"><b>{money(d.total.amount)}</b></td><td className="num"><b>{money(d.total.fees)}</b></td><td className="num"><b>{money(d.total.feeTax)}</b></td><td className="num"><b>{money(d.total.toBank)}</b></td></tr></tbody></table> : <p className="muted">No payout in this month. Money paid to our own UPI ID is in our bank at once and has no payout.</p>}
      {d.more ? <p className="small">Only the newest 500 are shown. “Money files” above has a file with all of them.</p> : null}
      {d.last ? <p className="muted small">Last asked on {day(d.last.at)}.{d.last.unreachable.length ? ` ${d.last.unreachable.map(company).join(' and ')} did not answer.` : ''}</p> : null}
      {!open ? <button className="btn sm ghost" onClick={() => setOpen(true)}>Write one down by hand</button> : <div className="row wrap mt">
        <label>Company <select value={f.company} onChange={e => set({ company: e.target.value })}>{Object.keys(GATEWAYS).map(k => <option key={k} value={k}>{company(k)}</option>)}</select></label>
        <label>Its number <input maxLength={60} value={f.reference} onChange={e => set({ reference: e.target.value })} /></label><label>UTR in our bank <input maxLength={40} value={f.utr} onChange={e => set({ utr: e.target.value })} /></label>
        <label>Amount before fees, ₹ <input inputMode="decimal" value={f.amount} onChange={e => set({ amount: e.target.value })} /></label><label>Fees, ₹ <input inputMode="decimal" value={f.fees} onChange={e => set({ fees: e.target.value })} /></label>
        <label>GST on fees, ₹ <input inputMode="decimal" value={f.feeTax} onChange={e => set({ feeTax: e.target.value })} /></label><label>Day <input type="date" max={today} value={f.day} onChange={e => set({ day: e.target.value })} /></label>
        <button className="btn sm" disabled={busy || !!bad} onClick={save}>Write it down</button><button className="btn sm ghost" onClick={() => setOpen(false)}>Cancel</button><p className="small" role="status">{bad || `${money(toBank(f))} came to our bank.`}</p></div>}
    </>}</Card>;
}
