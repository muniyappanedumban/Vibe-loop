/* The credit line of a verified business: ads run first and are paid by invoice. PUT /admin/advertisers/{id}/credit; can need a second person (Approvals). On the Ads desk, Businesses. */
import { useState } from 'react';
import { api } from '../api';
import { lineBody, lineProblem } from '../creditLine';
import { money } from '../refundModel';
import { useRun } from './SmallCards';

/** In the row of a verified business. */
export function CreditLine({ a, done }: { a: { id: string; businessName: string; creditLimit?: number; creditTermsDays?: number }; done: () => void }) {
  const { busy, run, said } = useRun(done); const now = a.creditLimit ?? 0; const [open, setOpen] = useState(false), [amount, setAmount] = useState(''), [days, setDays] = useState('30'), [why, setWhy] = useState('');
  const bad = lineProblem(amount, days, why);
  const save = () => void run(async () => { await api(`/admin/advertisers/${encodeURIComponent(a.id)}/credit`, { method: 'PUT', body: lineBody(amount, days, why) }); setOpen(false); return 'Saved successfully.'; });
  return <div className="small mt">{said}{now ? <>Credit line {money(now)}, invoices due in {a.creditTermsDays ?? 30} days. </> : 'No credit line: ads run while the wallet has money. '}
    {!open ? <button className="btn sm ghost" aria-label={`Change the credit line of ${a.businessName}`} onClick={() => { setAmount(now ? String(now / 100) : ''); setDays(now ? String(a.creditTermsDays ?? 30) : '30'); setWhy(''); setOpen(true); }}>Change</button>
      : <div className="row wrap"><label>Credit line, ₹ <input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} /></label><label>Days to pay <input inputMode="numeric" size={4} value={days} onChange={e => setDays(e.target.value)} /></label>
        <label className="grow">Reason <input maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /></label><button className="btn sm" disabled={busy || !!bad} onClick={save}>Save</button><button className="btn sm ghost" onClick={() => setOpen(false)}>Cancel</button>{bad ? <span role="status">{bad}</span> : null}</div>}</div>;
}
