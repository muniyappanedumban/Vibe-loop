/* Finance: what each payment gateway last sent (backend pay_more.py; never the contents of a message), and money files for a time. Staff only. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { todayIST } from '../financeHome';
import { usePeriod } from '../period';

type Row = { gateway: string; at: number; result: string; why: string; order: string | null; n: number };
type Events = { gateways: { name: string; lastPaid: number | null; lastMessage: number | null; lastRefused: number | null; count: Record<string, number> }[]; rows: Row[] };
const NAME: Record<string, string> = { razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU' };
export const RESULT: Record<string, string> = { received: 'Received', repeat: 'Sent again', later: 'Asked to send later', refused: 'Refused', failed: 'Failed here' };
const when = (t: number | null) => t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : 'none yet';
/** Rupee files for a period: what the server calls it, and what people call it. */
export const FILES: [string, string][] = [['refunds', 'Refunds'], ['disputes', 'Disputes'], ['journal', 'Every entry in the books'], ['trial-balance', 'Trial balance'], ['ad-wallet', 'Advertisers’ wallets'], ['service-credits', 'Service credits'], ['credits', 'Points']];
export const spanOf = (from: string, to: string) => ({ from: Date.parse(`${from}T00:00:00+05:30`), to: Date.parse(`${to}T00:00:00+05:30`) + 86_400_000 });

export function PayEvents() {
  const { Card, Pill } = KIT; const [res, setRes] = useState(''); const e = useApi<Events>(`/admin/money/events${res ? `?result=${res}` : ''}`); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const check = async (id: string) => { setBusy(true); setMsg(''); try { const o = await api<{ status: string }>(`/admin/money/orders/${encodeURIComponent(id)}/recheck`, { method: 'POST' }); setMsg(`${id}: ${o.status}`); e.reload(); } catch (x) { setMsg(`${id}: ${(x as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Messages from the payment gateways">
    <p className="muted small">A message is never believed by itself: the gateway is asked before an order counts as paid. Message contents are not kept.</p>
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    {e.error ? <p className="note">{e.error}</p> : !e.data ? <p className="loading">Loading…</p> : <>
      <table className="tbl"><thead><tr><th>Gateway</th><th>Last payment</th><th>Last message</th><th>Last refused</th><th className="num">Refused in all</th></tr></thead><tbody>
        {e.data.gateways.map(g => <tr key={g.name}><td><b>{NAME[g.name] ?? g.name}</b></td><td>{when(g.lastPaid)}</td><td>{when(g.lastMessage)}</td><td>{when(g.lastRefused)}</td><td className="num">{g.count.refused ?? 0}</td></tr>)}</tbody></table>
      <p><label className="small">Show <select value={res} onChange={x => setRes(x.target.value)}><option value="">all messages</option>{Object.entries(RESULT).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label></p>
      {!e.data.rows.length ? <p className="empty">No messages here yet.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>When</th><th>Gateway</th><th>Result</th><th>Order</th><th /></tr></thead><tbody>
        {e.data.rows.slice(0, 100).map((r, i) => <tr key={i}><td>{when(r.at)}</td><td>{NAME[r.gateway] ?? r.gateway}</td><td><Pill tone={r.result === 'refused' || r.result === 'failed' ? 'coral' : 'gray'}>{RESULT[r.result] ?? r.result}{r.n > 1 ? ` × ${r.n}` : ''}</Pill><div className="muted small">{r.why}</div></td>
          <td className="mono">{r.order ?? '—'}</td><td>{r.order ? <button className="btn sm ghost" disabled={busy} onClick={() => void check(r.order!)}>Ask the gateway again</button> : null}</td></tr>)}</tbody></table></div>}</>}</Card>;
}

export function MoneyFiles() {
  const { Card } = KIT; const today = todayIST(); const [p, setP] = usePeriod({ from: today.slice(0, 8) + '01', to: today }); const [msg, setMsg] = useState('');
  const get = async (k: string, f: 'csv' | 'xlsx') => { const s = spanOf(p.from, p.to); setMsg(''); try { await downloadCsv(`/admin/money/files/${k}?from=${s.from}&to=${s.to}&format=${f}`, `${k}-${p.from}-to-${p.to}.${f}`); } catch (x) { setMsg((x as Error).message); } };
  return <Card title="Money files"><p className="muted small">At most one year in a file. Each download is recorded. The trial balance is up to the last day you pick.</p>
    <div className="row"><label className="small">From <input type="date" max={p.to} value={p.from} onChange={x => x.target.value && setP({ from: x.target.value })} /></label><label className="small">To <input type="date" min={p.from} max={today} value={p.to} onChange={x => x.target.value && setP({ to: x.target.value })} /></label></div>
    {msg ? <p className="note" role="alert">{msg}</p> : null}
    <table className="tbl"><tbody>{FILES.map(([k, n]) => <tr key={k}><td>{n}</td><td className="r"><button className="btn sm" aria-label={`${n}, CSV`} onClick={() => void get(k, 'csv')}>CSV</button> <button className="btn sm" aria-label={`${n}, Excel`} onClick={() => void get(k, 'xlsx')}>Excel</button></td></tr>)}</tbody></table></Card>;
}
