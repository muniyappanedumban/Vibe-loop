/* ADMIN-4 Payment methods (INR): UPI (intent / collect / QR, per-transaction cap), cards, netbanking, wallets, minimum.
   GET/PUT /admin/money/methods (finance perm; audited). New orders only; the app reads payments.methods from /app-config. */
import { type ReactNode, useEffect, useState } from 'react';
import { KIT } from '../App';
import { StoreRules } from './CareCards';
import { api, useApi } from '../api';

type Methods = { upi: { enabled: boolean; intent: boolean; collect: boolean; qr: boolean; maxPerTxn: number }; card: boolean; netbanking: boolean; wallet: boolean; minOrder: number; maxOf: Record<'card' | 'netbanking' | 'wallet', number>; unreadable?: boolean };

/** Times and limits of payments (backend money_limits.py): rupees are kept in paise. [setting, name, what it does, lowest, highest, rupees?] */
type Time = [string, string, string, number, number, boolean];
const TIMES: Time[] = [['payLinkHours', 'Payment page stays open (hours)', 'After this the person has to start the payment again.', 1, 168, false], ['pendingHours', 'Unfinished payment stays “open” (hours)', 'Then it is shown as not paid.', 1, 168, false],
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

export function PayMethods() {
  const { Card, ApiErr, Toggle } = KIT;
  const cur = useApi<Methods>('/admin/money/methods');
  const [m, setM] = useState<Methods | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (cur.data) setM(cur.data); }, [cur.data]);
  if (!m) return cur.error ? <ApiErr msg={cur.error} off={cur.off} retry={cur.reload} /> : <Card title="Payment methods"><p className="muted">Loading…</p></Card>;
  const tog = (label: string, why: string, on: boolean, set: (v: boolean) => void, disabled = false) => <Line key={label} name={label} why={why}><Toggle label={label} on={on} disabled={disabled} onClick={() => set(!on)} /></Line>;
  const save = async () => { if (busy) return; setBusy(true); try { const r = await api<Methods & { approvalRequired?: boolean; message?: string }>('/admin/money/methods', { method: 'PUT', body: m }); if (r.approvalRequired) { setMsg(r.message ?? 'Sent for approval. Nothing has changed yet'); cur.reload(); } else { setM(r); setMsg('Saved successfully. New payments use it.'); } } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const saveBar = <div className="row mt"><button className="btn sm prism" disabled={busy || JSON.stringify(m) === JSON.stringify(cur.data)} aria-busy={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>;
  return (
    <div className="grid">
      <Card title="UPI">
        {m.unreadable ? <p className="small" role="alert">The saved settings can't be read, so no payment is taken. Choose them anew and save. Nothing below is saved yet.</p> : null}
        {tog('Pay with UPI', 'Google Pay, PhonePe, Paytm and every other UPI app.', m.upi.enabled, v => setM({ ...m, upi: { ...m.upi, enabled: v } }))}
        {tog('Open the UPI app', 'One tap opens the UPI app on the phone with the amount filled in.', m.upi.intent, v => setM({ ...m, upi: { ...m.upi, intent: v } }), !m.upi.enabled)}
        {tog('Type a UPI ID', 'The person types their UPI ID and says yes in their UPI app.', m.upi.collect, v => setM({ ...m, upi: { ...m.upi, collect: v } }), !m.upi.enabled)}
        {tog('Scan a QR code', 'Shows a code to scan with another phone.', m.upi.qr, v => setM({ ...m, upi: { ...m.upi, qr: v } }), !m.upi.enabled)}
        <Line name="Most in one UPI payment (₹)" why="A larger order asks for another way to pay."><input aria-label="Most in one UPI payment in rupees" type="number" min={1} max={500000} value={m.upi.maxPerTxn / 100} onChange={e => setM({ ...m, upi: { ...m.upi, maxPerTxn: Math.round(Number(e.target.value) * 100) } })} /></Line>
        <p className="muted small mt">The three choices in the middle are for the payment screen inside the app. The payment company’s own page chooses by itself.</p>
        {saveBar}
      </Card>
      <Card title="Cards, bank and wallets">
        {tog('Cards', 'Debit and credit cards.', m.card, v => setM({ ...m, card: v }))}
        {tog('Netbanking', 'The person signs in to their bank and pays there.', m.netbanking, v => setM({ ...m, netbanking: v }))}
        {tog('Wallets', 'Money kept in a wallet app, such as Paytm Wallet.', m.wallet, v => setM({ ...m, wallet: v }))}
        <Line name="Smallest payment (₹)" why="For every way to pay."><input aria-label="Smallest payment in rupees" type="number" min={1} max={10000} value={m.minOrder / 100} onChange={e => setM({ ...m, minOrder: Math.round(Number(e.target.value) * 100) })} /></Line>
        {([['card', 'cards'], ['netbanking', 'netbanking'], ['wallet', 'wallets']] as const).map(([k, l]) => <Line key={k} name={`Largest payment with ${l} (₹)`} why="0 = no limit."><input aria-label={`Largest payment with ${l} in rupees`} type="number" min={0} max={1000000} value={m.maxOf[k] / 100} onChange={e => setM({ ...m, maxOf: { ...m.maxOf, [k]: Math.round(Number(e.target.value) * 100) } })} /></Line>)}
        {saveBar}
      </Card>
      <MoneyTimes />
      <StoreRules />
    </div>
  );
}
