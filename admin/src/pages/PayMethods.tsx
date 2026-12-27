/* ADMIN-4 Payment methods (INR): UPI (intent / collect / QR, per-transaction cap), cards, netbanking, wallets, minimum.
   GET/PUT /admin/money/methods (finance perm; audited). New orders only; the app reads payments.methods from /app-config. */
import { type ReactNode, useEffect, useState } from 'react';
import { KIT } from '../App';
import { StoreRules } from './CareCards';
import { api, useApi } from '../api';
import type { Methods } from '../myUpi';


/** Times and limits of payments (backend money_limits.py): rupees are kept in paise. [setting, name, what it does, lowest, highest, rupees?] */
type Time = [string, string, string, number, number, boolean];
const TIMES: Time[] = [['payLinkHours', 'Payment page stays open (hours)', 'After this the person has to start the payment again.', 1, 168, false], ['pendingHours', 'Unfinished payment stays “open” (hours)', 'Then it is shown as not paid.', 1, 168, false],
  ['ownUpiHours', 'Your own UPI ID: an unpaid payment ends after (hours)', 'Then it is closed and what it kept is free again. If the money comes later, the person can still send the number (UTR) and you can still press Paid. One that waits for your check never ends by itself.', 1, 720, false],
  ['recheckTimes', 'Unclear payment: how often we ask by ourselves', 'The payment company is asked again with longer and longer waits. After the last time finance gets an alert.', 1, 13, false],
  ['quoteMinutes', 'Price we showed stays the same (minutes)', 'Somebody who is about to pay keeps that price, even if you change it.', 5, 1440, false], ['briefFeeMin', 'Creator work: smallest fee (₹)', 'The least a business may offer a creator for a job.', 0, 10_000_000, true], ['briefFeeMax', 'Creator work: largest fee (₹)', 'The most a business may offer a creator for a job.', 1, 10_000_000, true],
  ['b2clLimit', 'GST report: large invoice (₹)', 'An invoice to another state above this is listed on its own line, as the GST rules ask.', 1, 10_000_000, true], ['lowCredits', 'Warn at this many service credits', 'The person is told when fewer are left. 0 = never.', 0, 1000, false], ['packBonusPct', 'Bonus on a credit pack (%)', 'Extra credits people get free when they buy a pack. 0 = none.', 0, 50, false],
  ...([['razorpay', 'Razorpay'], ['cashfree', 'Cashfree'], ['phonepe', 'PhonePe'], ['paytm', 'Paytm'], ['payu', 'PayU']] as const).map(([k, n]): Time => [`settleDays_${k}`, `${n}: days until we get the money`, 'Bank days between a payment and the money in our bank. 0 = not set.', 0, 30, false])];
function MoneyTimes() {
  const { Card, ApiErr } = KIT; const r = useApi<Record<string, number>>('/admin/money/settings'); const [e, setE] = useState<Record<string, string>>({}); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const bad = TIMES.find(([k, , , lo, hi]) => k in e && !(e[k]!.trim() && Number(e[k]) >= lo && Number(e[k]) <= hi));
  const save = async () => { setBusy(true); setMsg(''); try { const x = await api<{ approvalRequired?: boolean; message?: string }>('/admin/money/settings', { method: 'PUT', body: Object.fromEntries(TIMES.filter(([k]) => k in e).map(([k, , , , , rs]) => [k, Math.round(Number(e[k]) * (rs ? 100 : 1))])) }); setMsg(x.approvalRequired ? x.message ?? 'Sent for approval. Nothing has changed yet.' : 'Saved successfully.'); setE({}); r.reload(); } catch (x) { setMsg((x as Error).message); } finally { setBusy(false); } };
  return <Card title="Times and limits"><p className="muted small">How long a payment may take, how much a fee may be, and how fast each payment company pays us.</p>{r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : !r.data ? <p className="muted">Loading…</p> : <>
    <div className="mt">{TIMES.filter(([k]) => typeof r.data![k] === 'number').map(([k, l, why, lo, hi, rs]) => <Line key={k} name={l} why={why}><input aria-label={l} type="number" min={lo} max={hi} value={e[k] ?? String(r.data![k]! / (rs ? 100 : 1))} onChange={x => setE({ ...e, [k]: x.target.value })} /></Line>)}</div>
    <button className="btn sm mt" disabled={busy || !Object.keys(e).length || !!bad} onClick={() => void save()}>Save</button>{bad ? <p className="small error">{bad[1]}: {bad[3]} to {bad[4].toLocaleString('en-IN')}</p> : null}{msg ? <p className="small" role="status">{msg}</p> : null}</>}</Card>;
}

/** One choice: its name, what it does, and the box or switch on the right, always in the same column. */
const Line = ({ name, why, children }: { name: string; why?: string; children: ReactNode }) => <div className="frow"><div className="grow"><b>{name}</b>{why ? <small>{why}</small> : null}</div>{children}</div>;

/** The numbers behind the ways to pay; which ways are on is chosen above (Payments.tsx). */
export function PayLimits() {
  const { ApiErr } = KIT; const cur = useApi<Methods>('/admin/money/methods');
  const [m, setM] = useState<Methods | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (cur.data) setM(cur.data); }, [cur.data]);
  if (!m) return cur.error ? <ApiErr msg={cur.error} off={cur.off} retry={cur.reload} /> : <p className="muted">Loading…</p>;
  const save = async () => { if (busy) return; setBusy(true); try { const { upi, minOrder, maxOf } = m; setM(await api<Methods>('/admin/money/methods', { method: 'PUT', body: { upi: { maxPerTxn: upi.maxPerTxn }, minOrder, maxOf } })); cur.reload(); setMsg('Saved. New payments use it.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const num = (name: string, why: string, v: number, lo: number, hi: number, set: (p: number) => void) => <Line key={name} name={name} why={why}><input aria-label={name} type="number" min={lo} max={hi} value={v / 100} onChange={e => set(Math.round(Number(e.target.value) * 100))} /></Line>;
  return <div className="grid mt">
    <div>{num('Smallest payment (₹)', 'For every way to pay.', m.minOrder, 1, 10000, v => setM({ ...m, minOrder: v }))}
      {num('Most in one UPI payment (₹)', 'A larger payment asks for another way to pay.', m.upi.maxPerTxn, 1, 500000, v => setM({ ...m, upi: { ...m.upi, maxPerTxn: v } }))}
      {([['card', 'cards'], ['netbanking', 'net banking'], ['wallet', 'wallets']] as const).map(([k, l]) => num(`Largest payment with ${l} (₹)`, '0 = no limit.', m.maxOf[k], 0, 1000000, v => setM({ ...m, maxOf: { ...m.maxOf, [k]: v } })))}
      <div className="row mt"><button className="btn sm" disabled={busy || JSON.stringify(m) === JSON.stringify(cur.data)} onClick={() => void save()}>{busy ? 'Saving…' : 'Save'}</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div></div>
    <MoneyTimes /><StoreRules />
  </div>;
}
