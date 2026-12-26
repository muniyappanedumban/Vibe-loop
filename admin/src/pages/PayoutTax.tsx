/* Tax held back on creators' payouts: the fields of the rule (inside Tax rules), the amounts beside a payout, and what was paid to the government.
   GET, POST /admin/finance/tax-handed (payout_tax.py). It writes down what finance has paid; it moves no money. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { handedBody, handedProblem, ruleProblem, ruleSays, type Handed, type Owed, type RuleForm } from '../payoutTaxModel';
import { money } from '../refundModel';
import { Off } from '../TurnOn';
import { useRun } from './SmallCards';

/** A payout in a list: what was asked for, and under it what is sent when tax is held back. All in rupees. */
export function PayoutAmount({ p }: { p: { amount: number; tax?: number; net?: number } }) {
  const r = (n: number) => money(Math.round(n * 100));
  return <>{r(p.amount)}{p.tax ? <><br /><small className="muted">{r(p.net ?? p.amount - p.tax)} to them, {r(p.tax)} tax (TDS) held back</small></> : null}</>;
}

export function RuleFields({ f, set, ca }: { f: RuleForm; set: (f: RuleForm) => void; ca: string }) {
  const bad = ruleProblem(f, ca);
  return <><h4>Tax held back on creators’ payouts (TDS)</h4><div className="fgrid">
    <label><small>Rate in %</small><input inputMode="decimal" value={f.rate} placeholder="empty: none" onChange={e => set({ ...f, rate: e.target.value })} /></label>
    <label><small>Rate without a checked PAN, in %</small><input inputMode="decimal" value={f.noPan} placeholder="empty: PAN needed first" onChange={e => set({ ...f, noPan: e.target.value })} /></label>
    <label><small>Payouts of a year that stay free, ₹</small><input inputMode="decimal" value={f.from} placeholder="empty: none" onChange={e => set({ ...f, from: e.target.value })} /></label>
    <label><small>Once over it, tax is taken of</small><select value={f.whole ? 'all' : 'above'} onChange={e => set({ ...f, whole: e.target.value === 'all' })}><option value="above">what is above it</option><option value="all">all payouts of the year</option></select></label>
    <label><small>Section, as the CA names it</small><input maxLength={20} value={f.section} onChange={e => set({ ...f, section: e.target.value })} /></label></div>
    <p className={bad ? 'small error' : 'small'} role={bad ? 'alert' : 'status'}>{bad || ruleSays(f)}</p></>;
}

type Item = { id: string; at: number; kind: 'gst' | 'tds'; amount: number; credit: number; fromBank: number; reference: string; memo: string; by: string; takenBack: boolean };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
const EMPTY: Handed = { kind: 'gst', amount: '', credit: '', day: '', reference: '', reason: '' };
export function TaxHanded() {
  const { Card, Pill } = KIT; const r = useApi<{ owed: Owed; items: Item[] }>('/admin/finance/tax-handed'); const { busy, run, said } = useRun(r.reload); const [f, setF] = useState(EMPTY); const d = r.data;
  const bad = d ? handedProblem(f, d.owed, today()) : '', begun = !!(f.amount || f.reference || f.reason);
  const save = () => void run(async () => { await api('/admin/finance/tax-handed', { method: 'POST', body: handedBody(f) }); setF({ ...EMPTY, kind: f.kind }); return 'Written down in the books.'; });
  return <Card title="Tax paid to the government">
    <p className="small">After a GST or TDS payment at the bank or on the tax portal, write it down here, so that the books don’t show it as still owed. This moves no money.</p>{said}
    {!d ? r.error ? <Off r={r} title="Tax paid to the government" /> : <p className="muted">Loading…</p> : <>
      <p>Still owed: <b>GST {money(Math.max(0, d.owed.gst))}</b>, <b>TDS of creators {money(Math.max(0, d.owed.tds))}</b>. Input tax credit in the books: {money(Math.max(0, d.owed.credit))}.</p>
      <div className="fgrid">
        <label><small>Tax</small><select value={f.kind} onChange={e => setF({ ...f, kind: e.target.value as Handed['kind'], credit: '' })}><option value="gst">GST</option><option value="tds">TDS of creators</option></select></label>
        <label><small>Tax settled, ₹</small><input inputMode="decimal" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} /></label>
        {f.kind === 'gst' ? <label><small>Of it with input tax credit, ₹</small><input inputMode="decimal" value={f.credit} placeholder="empty: none" onChange={e => setF({ ...f, credit: e.target.value })} /></label> : null}
        <label><small>Paid on</small><input type="date" max={today()} value={f.day} onChange={e => setF({ ...f, day: e.target.value })} /></label>
        <label><small>Challan number</small><input maxLength={60} value={f.reference} onChange={e => setF({ ...f, reference: e.target.value })} /></label>
        <label><small>For what</small><input maxLength={80} value={f.reason} placeholder="GSTR-3B of November" onChange={e => setF({ ...f, reason: e.target.value })} /></label></div>
      <div className="row mt"><button className="btn sm" disabled={busy || !!bad} onClick={save}>Write it down</button>{bad && begun ? <span className="small" role="status">{bad}</span> : null}</div>
      {d.items.length ? <div className="tablewrap mt"><table><thead><tr><th>Written down</th><th>Tax</th><th>Amount</th><th>With credit</th><th>From the bank</th><th>Challan</th></tr></thead><tbody>{d.items.map(i => <tr key={i.id}><td>{day(i.at)}<div className="muted small">{i.memo} · {i.by}</div></td>
        <td>{i.kind === 'gst' ? 'GST' : 'TDS'}</td><td className="num">{money(i.amount)}</td><td className="num">{money(i.credit)}</td><td className="num">{money(i.fromBank)}</td><td>{i.reference} {i.takenBack ? <Pill tone="amber">taken back</Pill> : null}</td></tr>)}</tbody></table></div> : <p className="muted">Nothing was written down yet.</p>}
      <p className="muted small">A mistake is taken back with Reverse in Books (journal), on the Finance page. After that the same challan number can be written down again.</p></>}</Card>;
}
