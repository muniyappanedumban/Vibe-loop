/* Finance: what each payment gateway last sent (backend pay_more.py; never the contents of a message), and money files for a time. Staff only. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi, useShows } from '../api';
import { Off } from '../TurnOn';
import { bankRows } from '../bankRows';
import { rupees, todayIST } from '../financeHome';
import { usePeriod } from '../period';

type Row = { gateway: string; at: number; result: string; why: string; order: string | null; n: number };
type Events = { gateways: { name: string; lastPaid: number | null; lastMessage: number | null; lastRefused: number | null; count: Record<string, number> }[]; rows: Row[] };
const NAME: Record<string, string> = { razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU' };
export const RESULT: Record<string, string> = { received: 'Received', repeat: 'Sent again', later: 'Asked to send later', refused: 'Refused', failed: 'Failed here' };
const when = (t: number | null) => t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : 'none yet';
/** Rupee files for a period: what the server calls it, and what people call it. */
export const FILES: [string, string][] = [['settlements', 'Payouts of the payment companies to our bank'], ['refunds', 'Refunds'], ['disputes', 'Disputes'], ['journal', 'Every entry in the books'], ['trial-balance', 'Trial balance'], ['ad-wallet', 'Advertisers’ wallets'], ['service-credits', 'Service credits'], ['credits', 'Points'],
  ['payouts', 'Payouts to creators'], ['gstr3b', 'GSTR-3B summary'], ['tcs-tds', 'TCS and TDS of stores'], ['payout-tax', 'TDS of creators’ payouts'], ['utr-checks', 'UTRs sent for our own UPI ID'], ['coupons', 'Coupon codes and offers']];
export const spanOf = (from: string, to: string) => ({ from: Date.parse(`${from}T00:00:00+05:30`), to: Date.parse(`${to}T00:00:00+05:30`) + 86_400_000 });

export function PayEvents() {
  const { Card, Pill } = KIT; const [res, setRes] = useState(''); const e = useApi<Events>(`/admin/money/events${res ? `?result=${res}` : ''}`); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const check = async (id: string) => { setBusy(true); setMsg(''); try { const o = await api<{ status: string }>(`/admin/money/orders/${encodeURIComponent(id)}/recheck`, { method: 'POST' }); setMsg(`${id}: ${o.status}`); e.reload(); } catch (x) { setMsg(`${id}: ${(x as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Messages from the payment gateways">
    <p className="muted small">The payment company tells us when somebody has paid. We always ask it again before an order counts as paid.</p>
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    {e.error ? <Off r={e} /> : !e.data ? <p className="loading">Loading…</p> : <>
      <table className="tbl"><thead><tr><th>Gateway</th><th>Last payment</th><th>Last message</th><th>Last refused</th><th className="num">Refused in all</th></tr></thead><tbody>
        {e.data.gateways.map(g => <tr key={g.name}><td><b>{NAME[g.name] ?? g.name}</b></td><td>{when(g.lastPaid)}</td><td>{when(g.lastMessage)}</td><td>{when(g.lastRefused)}</td><td className="num">{g.count.refused ?? 0}</td></tr>)}</tbody></table>
      <p><label className="small">Show <select value={res} onChange={x => setRes(x.target.value)}><option value="">all messages</option>{Object.entries(RESULT).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label></p>
      {!e.data.rows.length ? <p className="empty">No messages here yet.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>When</th><th>Gateway</th><th>Result</th><th>Order</th><th /></tr></thead><tbody>
        {e.data.rows.slice(0, 100).map((r, i) => <tr key={i}><td>{when(r.at)}</td><td>{NAME[r.gateway] ?? r.gateway}</td><td><Pill tone={r.result === 'refused' || r.result === 'failed' ? 'coral' : 'gray'}>{RESULT[r.result] ?? r.result}{r.n > 1 ? ` × ${r.n}` : ''}</Pill><div className="muted small">{r.why}</div></td>
          <td className="mono">{r.order ?? '—'}</td><td>{r.order ? <button className="btn sm ghost" disabled={busy} onClick={() => void check(r.order!)}>Ask the gateway again</button> : null}</td></tr>)}</tbody></table>{e.data.rows.length > 100 ? <p className="small muted">The first 100 of {e.data.rows.length} are shown; the download has all of them.</p> : null}</div>}</>}</Card>;
}

export function MoneyFiles() {
  const { Card } = KIT; const today = todayIST(); const [p, setP] = usePeriod({ from: today.slice(0, 8) + '01', to: today }); const [msg, setMsg] = useState('');
  const get = async (k: string, f: 'csv' | 'xlsx') => { const s = spanOf(p.from, p.to); setMsg(''); try { await downloadCsv(`/admin/money/files/${k}?from=${s.from}&to=${s.to}&format=${f}`, `${k}-${p.from}-to-${p.to}.${f}`); } catch (x) { setMsg((x as Error).message); } };
  const span = spanOf(p.from, p.to); useShows(`/admin/money/files?from=${span.from}&to=${span.to}`);
  return <Card title="Money files"><p className="muted small">At most one year in a file. Each download is recorded. The trial balance is up to the last day you pick.</p>
    <div className="row"><label className="small">From <input type="date" max={p.to} value={p.from} onChange={x => x.target.value && setP({ from: x.target.value })} /></label><label className="small">To <input type="date" min={p.from} max={today} value={p.to} onChange={x => x.target.value && setP({ to: x.target.value })} /></label></div>
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    <table className="tbl"><tbody>{FILES.map(([k, n]) => <tr key={k}><td>{n}</td><td className="r"><button className="btn sm" aria-label={`${n}, CSV`} onClick={() => void get(k, 'csv')}>CSV</button> <button className="btn sm" aria-label={`${n}, Excel`} onClick={() => void get(k, 'xlsx')}>Excel</button></td></tr>)}</tbody></table></Card>;
}

type Match = { rows: { kind: string; name: string; at: number | null; by: string | null; problems: number | null; checked: Record<string, number | string> }[]; days: number; asked: boolean };
const CHECKED: Record<string, string> = { payments: 'payments asked for', refunds: 'refunds asked for', noAnswer: 'without a clear answer', notAllowed: 'not asked: asking about real payments is not allowed yet', left: 'not reached, too many', agree: 'agree', matched: 'agree', provider: '' };
/** payMatch: what was compared with whom, when, and how much differs (backend money_match.py). */
export function CompareState() {
  const { Card } = KIT; const r = useApi<Match>('/admin/money/match'); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const go = async () => { setBusy(true); try { await api('/admin/money/match/run', { method: 'POST' }); setMsg('It starts within ten minutes. The result stands here.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="What was compared" extra={r.data ? <button className="btn sm" disabled={busy || r.data.asked} onClick={() => void go()}>{r.data.asked ? 'Asked, starts soon' : 'Ask the payment companies now'}</button> : undefined}>{r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : <>
    <p className="muted small">Each day every payment and refund of the last {r.data.days} days is asked for at its payment company. Disputes come by the company’s own messages.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><thead><tr><th>With</th><th>Last time</th><th>Checked</th><th>Problems</th></tr></thead><tbody>{r.data.rows.map(x => <tr key={x.kind}><td>{x.name}</td><td>{x.at ? `${when(x.at)}, ${x.by}` : 'Not yet'}</td>
      <td className="small">{Object.entries(x.checked).filter(([, n]) => n !== 0).map(([k, n]) => k === 'provider' ? NAME[String(n)] ?? n : `${n} ${CHECKED[k]}`).join(', ')}</td><td className="num">{x.problems ?? ''}</td></tr>)}</tbody></table>
    <p className="small"><a href="#/openwork">Payments that do not match</a></p></>}</Card>;
}

export function BankCheck() {
  const { Card } = KIT; const [raw, setRaw] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const both = useApi<Match>('/admin/money/match'); const p = bankRows(raw, !!both.data);
  const [r, setR] = useState<{ agree: number; notAtBank: { ref: string; amount: number; day: string; memo: string }[]; notInBooks: { day: string; amount: number; text: string }[]; from: string; to: string; utrSeen?: { orderId: string; utr: string; amount: number; state: string }[] } | null>(null);
  const go = async () => { setBusy(true); setMsg(''); try { setR(await api('/admin/money/bank-check', { method: 'POST', body: { rows: p.rows } })); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Compare with the bank"><p className="muted small">{both.data ? 'Paste the bank’s lines, one each: date, text, amount in rupees. Money out has a minus or the word Dr. Lines nobody can explain stay in “Payments that do not match” until a later file explains them. Only their date, amount and reference are kept, no names.' : 'Paste only the payments that came in, one line each: date, text, amount in rupees. They are compared with the settlements in our books. The lines are not kept.'}</p>
    <label className="small">Lines from the bank’s file<textarea rows={5} style={{ width: '100%' }} value={raw} onChange={e => { setRaw(e.target.value); setR(null); }} placeholder="15/12/2026, NEFT settlement setl_123, 12,500.00" /></label>
    {raw.trim() ? <p className="small">{p.rows.length} payment(s) read{p.left ? `, ${p.left} line(s) left out because they have no date or no amount` : ''}.</p> : null}
    <button className="btn sm" disabled={busy || !p.rows.length} onClick={() => void go()}>Compare</button>{msg ? <p className="note" role="alert">{msg}</p> : null}
    {r ? <><p><b>{r.agree} agree.</b> {r.from} to {r.to}</p>{r.utrSeen?.length ? <><h4>Payments to our own UPI ID that are in this file</h4><p className="small">Nothing is marked paid from here. Open <a href="#/paymethods?tab=check">Payments to check</a> and mark each one.</p><table className="tbl"><tbody>{r.utrSeen.map(x => <tr key={x.orderId}><td className="mono">{x.orderId}</td><td>UTR <span className="mono">{x.utr}</span>{x.state === 'refused' ? <div className="small">Not found before</div> : null}</td><td className="num">{rupees(x.amount)}</td></tr>)}</tbody></table></> : null}{r.notAtBank.length ? <><h4>In our books, not at the bank</h4><table className="tbl"><tbody>{r.notAtBank.map((x, i) => <tr key={i}><td>{x.day}</td><td>{x.memo} <span className="mono">{x.ref}</span></td><td className="num">{rupees(x.amount)}</td></tr>)}</tbody></table></> : null}
      {r.notInBooks.length ? <><h4>At the bank, not in our books</h4><table className="tbl"><tbody>{r.notInBooks.map((x, i) => <tr key={i}><td>{x.day}</td><td>{x.text}</td><td className="num">{rupees(x.amount)}</td></tr>)}</tbody></table></> : null}</> : null}</Card>;
}

/** The day each gateway should pay out (pay_more.py). The number of days is set under Payment methods; nothing is guessed. */
export function ExpectedPayouts() {
  const { Card, ApiErr } = KIT; const r = useApi<{ rows: { day: string; gateway: string; amount: number; payments: number }[]; late?: number | null; notSet: { gateway: string; amount: number }[] }>('/admin/money/expected');
  return <Card title="Money on its way to the bank">{r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : !r.data ? <p className="muted">Loading…</p> : <>
    <p className="muted small">What people paid, by the day the payment company should send us the money, before its fee and refunds. Weekends are left out. Bank holidays are not known here.</p>
    {r.data.rows.length ? <table className="tbl"><thead><tr><th>Expected day</th><th>Gateway</th><th>Payments</th><th>Amount</th></tr></thead><tbody>{r.data.rows.map(x => <tr key={x.day + x.gateway}><td>{x.day}</td><td>{x.gateway}</td><td className="num">{x.payments}</td><td className="num">{rupees(x.amount)}</td></tr>)}</tbody></table> : <p>Nothing is on its way.</p>}
    {(r.data.late ?? 0) >= 100 ? <p className="small error" role="alert">{rupees(r.data.late!)} should have reached our bank before today. Look under “Each payout to our bank” below: write down a payout that is missing there, or ask the payment company.</p> : null}
    {r.data.notSet.map(x => <p key={x.gateway} className="small">{x.gateway}: {rupees(x.amount)} in 60 days, but its payout days are not set. Set them under Payment methods, Times and limits.</p>)}</>}</Card>;
}
