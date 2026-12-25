/* Money next phase, staff side (owner yes 21 Dec; backend/app/money_next.py). Each card reads one switch; while it is off
   the card says so. Changes ask for a reason (action log). Nothing here moves money; tax figures are for the CA to confirm. */
import { useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi, loadError, downloadCsv } from '../api';
import { ask, tell } from '../Ask';

const rs = (p: number) => `₹${((p || 0) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
const month = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
type Col<T> = [string, (x: T) => React.ReactNode];

function Table<T>({ rows, cols, empty }: { rows: T[]; cols: Col<T>[]; empty: string }) {
  if (!rows.length) return <p className="muted small">{empty}</p>;
  return <div className="table-wrap"><table><thead><tr>{cols.map(([h]) => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{cols.map(([h, f]) => <td key={h}>{f(r)}</td>)}</tr>)}</tbody></table></div>;
}
function Read<T>({ title, path, note, children }: { title: string; path: string; note?: string; children: (d: T, reload: () => void) => React.ReactNode }) {
  const { Card } = KIT; const q = useApi<T>(path);
  return <Card title={title}>{note ? <p className="small muted">{note}</p> : null}
    {q.error ? <><p className="muted">{loadError(q.error as unknown as Error)}</p><button className="btn sm ghost" onClick={q.reload}>Try again</button></>
      : !q.data ? <p className="loading">Loading…</p> : children(q.data, q.reload)}</Card>;
}
async function send(path: string, method: string, body: Record<string, unknown>, done: () => void, setMsg: (m: string) => void) {
  const reason = await ask('Why? (kept in the action log)'); if (!reason || reason.trim().length < 3) return;
  try { await api(path, { method, body: { ...body, reason } }); setMsg('Saved'); done(); } catch (e) { setMsg((e as Error).message); }
}
const json = async (q: string, now: unknown) => { const v = await ask(q, JSON.stringify(now)); if (v === null) return null; try { return JSON.parse(v); } catch { tell('That is not valid JSON'); return null; } };

export function FinanceNext({ write }: { write: boolean }) {
  const [msg, setMsg] = useState(''); const m = month();
  return <>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Read<{ score: number; fixes: { what: string; count: number }[] }> title="Finance health" path="/admin/finance/health">{d => <>
      <p><b style={{ fontSize: 28 }}>{d.score}</b> / 100</p>
      <Table rows={d.fixes} empty="Nothing open." cols={[['To fix', x => x.what], ['Count', x => x.count]]} /></>}</Read>
    <Read<{ bank: number; comingIn: number; goingOut: number; after: number; low: boolean; note: string }> title="Next 30 days" path="/admin/finance/forecast">{d => <>
      <p className="small muted">{d.note}</p>
      <Table rows={[d]} empty="" cols={[['In the bank', x => rs(x.bank)], ['Gateways still hold', x => rs(x.comingIn)], ['Payouts asked', x => rs(x.goingOut)], ['After', x => <b className={x.low ? 'neg' : ''}>{rs(x.after)}</b>]]} /></>}</Read>
    <Read<{ items: { gateway: string; taken: number; settled: number; fees: number; waiting: number; settleDays: number }[] }> title="Money the payment companies sent us (30 days)" path="/admin/finance/settlements">{d =>
      <Table rows={d.items} empty="No gateway payments in 30 days." cols={[['Gateway', x => x.gateway], ['Taken', x => rs(x.taken)], ['Paid to bank', x => rs(x.settled)], ['Waiting', x => rs(x.waiting)], ['Fees', x => rs(x.fees)], ['Days set', x => x.settleDays || '—']]} />}</Read>
    <Read<{ items: { gateway: string; fees: number; settled: number; pct: number | null }[] }> title={`Gateway fees, ${m}`} path={`/admin/finance/fees?month=${m}`}>{d =>
      <Table rows={d.items} empty="No settlements this month." cols={[['Gateway', x => x.gateway], ['Fees', x => rs(x.fees)], ['Settled', x => rs(x.settled)], ['%', x => x.pct ?? '—']]} />}</Read>
    <Read<{ items: { reason: string; kind: string; count: number; amount: number }[] }> title="What refunds cost (90 days)" path="/admin/finance/refund-cost">{d =>
      <Table rows={d.items} empty="No refunds." cols={[['Reason', x => x.reason || '—'], ['Kind', x => x.kind], ['Count', x => x.count], ['Amount', x => rs(x.amount)]]} />}</Read>
    <Read<{ month: string; items: { account: string; budget: number; actual: number; over90: boolean }[] }> title={`Budget and actual, ${m}`} path={`/admin/finance/budgets?month=${m}`}>{(d, reload) => <>
      <Table rows={d.items} empty="No budgets set." cols={[['Head', x => x.account], ['Budget', x => rs(x.budget)], ['Actual', x => <span className={x.over90 ? 'neg' : ''}>{rs(x.actual)}</span>]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const v = await json('Budgets as {"account": paise}', Object.fromEntries(d.items.map(x => [x.account, x.budget]))); if (v) send('/admin/finance/budgets', 'PUT', { budgets: v }, reload, setMsg); }}>Edit budgets</button> : null}</>}</Read>
    <Read<{ items: { id: string; supplier: string; amount: number; billNo: string; status: string }[]; band: { secondAbove: number } }> title="Supplier bills" path="/admin/finance/vendor-bills"
      note="Someone else approves a bill you add; above the band two people approve.">{(d, reload) => <>
      <Table rows={d.items} empty="No supplier bills." cols={[['Supplier', x => x.supplier], ['Bill', x => x.billNo], ['Amount', x => rs(x.amount)], ['Status', x => x.status.replace('_', ' ')],
        ['', x => write && x.status !== 'approved' ? <button className="btn sm ghost" onClick={() => api(`/admin/finance/vendor-bills/${x.id}/approve`, { method: 'POST', body: {} }).then(reload, e => setMsg((e as Error).message))}>Approve</button> : null]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const s = await ask('Supplier'); const a = await ask('Amount (₹)'); const n = await ask('Bill number'); if (s && a) api('/admin/finance/vendor-bills', { method: 'POST', body: { supplier: s, amount: Math.round(Number(a) * 100), billNo: n ?? '' } }).then(reload, e => setMsg((e as Error).message)); }}>Add bill</button> : null}</>}</Read>
    <Read<{ items: { month: string; sales: number; books: number; gap: number }[]; note: string }> title="GST: sales and books" path="/admin/gst/mismatch">{d => <>
      <p className="small muted">{d.note}</p>
      <Table rows={d.items} empty="" cols={[['Month', x => x.month], ['At sale', x => rs(x.sales)], ['In books', x => rs(x.books)], ['Gap', x => <span className={x.gap ? 'neg' : ''}>{rs(x.gap)}</span>]]} /></>}</Read>
    <Read<{ items: { supplier: string; amount: number; gst: number; at: number }[]; gstDue: number }> title="Reverse charge book" path="/admin/gst/rcm">{(d, reload) => <>
      <p>GST LoopVib pays itself: <b>{rs(d.gstDue)}</b></p>
      <Table rows={d.items} empty="No reverse-charge purchases." cols={[['Supplier', x => x.supplier], ['Amount', x => rs(x.amount)], ['GST', x => rs(x.gst)]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const s = await ask('Supplier'); const a = await ask('Amount (₹)'); if (s && a) send('/admin/gst/rcm', 'POST', { supplier: s, amount: Math.round(Number(a) * 100) }, reload, setMsg); }}>Add purchase</button> : null}</>}</Read>
    <Read<{ items: { category: string; rateBps: number; from: number }[] }> title="GST rate changes ahead" path="/admin/gst/schedule">{(d, reload) => <>
      <Table rows={d.items} empty="No dated changes." cols={[['Kind', x => x.category], ['Rate %', x => x.rateBps / 100], ['From', x => new Date(x.from).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const v = await json('List of {"category","rateBps","from": ms}', d.items); if (v) send('/admin/gst/schedule', 'PUT', { items: v }, reload, setMsg); }}>Edit</button> : null}</>}</Read>
    <Read<{ days: { day: string; kinds: string[]; note: string }[] }> title="Pay pause days" path="/admin/money/pause-days" note="On these days the chosen kinds (none = all) can't start a payment.">{(d, reload) => <>
      <Table rows={d.days} empty="No pause days." cols={[['Day', x => x.day], ['Kinds', x => x.kinds.join(', ') || 'all'], ['Note', x => x.note]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const v = await json('List of {"day":"YYYY-MM-DD","kinds":[],"note":""}', d.days); if (v) send('/admin/money/pause-days', 'PUT', { days: v }, reload, setMsg); }}>Edit</button> : null}</>}</Read>
    <Read<{ items: { code: string; words: string; rateBps: number }[] }> title="HSN / SAC codes" path="/gst/codes">{(d, reload) => <>
      <Table rows={d.items} empty="No codes yet." cols={[['Code', x => x.code], ['Words', x => x.words], ['Rate %', x => x.rateBps / 100]]} />
      {write ? <button className="btn sm ghost" onClick={async () => { const v = await json('List of {"code","words","rateBps"}', d.items); if (v) send('/admin/gst/codes', 'PUT', { codes: v }, reload, setMsg); }}>Edit</button> : null}</>}</Read>
    <Read<{ on: boolean; rules: { id: string; match: Record<string, string>; pricePaise: number; discountBps: number; validFrom: number | null; validTo: number | null; active: boolean }[]; gstNote: string }> title="Lead prices" path="/admin/leads/price-rules"
      note="Most specific rule wins (business > group > state > category > type). A lead keeps the price it was charged.">{(d, reload) => <>
      <p className="muted small">While this is off, every lead uses the one lead price.</p> <SwitchHere k={'leadPriceRules'} />
      <Table rows={d.rules} empty="No rules: the one lead price applies." cols={[['For', x => Object.entries(x.match).map(([k, v]) => `${k} ${v}`).join(', ') || 'everyone'], ['Price', x => rs(x.pricePaise)],
        ['Discount', x => x.discountBps ? `${x.discountBps / 100}%` : '—'], ['Dates', x => `${x.validFrom ? new Date(x.validFrom).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }) : '…'} – ${x.validTo ? new Date(x.validTo).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }) : '…'}`], ['On', x => x.active ? 'yes' : 'no']]} />
      <p className="small muted">{d.gstNote}</p>
      {write ? <button className="btn sm ghost" onClick={async () => { const v = await json('Rules: list of {"match":{"template"|"category"|"groupId"|"state"|"ownerId": "…"},"pricePaise","discountBps","validFrom","validTo","active"}', d.rules); if (v) send('/admin/leads/price-rules', 'PUT', { rules: v }, reload, setMsg); }}>Edit rules</button> : null}</>}</Read>
    <Read<{ bySource: Record<string, { leads: number; paise: number; refunded: number }>; total: { leads: number; paise: number; refunded: number } }> title="Lead revenue (30 days)" path="/admin/leads/revenue?days=30">{d => <>
      <Table rows={Object.entries(d.bySource)} empty="No paid leads in 30 days." cols={[['Source', ([k]) => k], ['Leads', ([, v]) => v.leads], ['Taken', ([, v]) => rs(v.paise)], ['Refunded', ([, v]) => rs(v.refunded)]]} />
      <p className="small">Total {rs(d.total.paise)} from {d.total.leads} leads.</p>
      <div className="row wrap">{(['csv', 'xlsx', 'pdf'] as const).map(f => <button key={f} className="btn sm ghost" onClick={() => downloadCsv(`/admin/leads/revenue?days=30&fmt=${f}`, `lead-revenue.${f}`).catch(e => setMsg((e as Error).message))}>{f.toUpperCase()}</button>)}</div></>}</Read>
    <KIT.Card title="Files for the CA">
      <p className="small muted">E-invoice pack (B2B, upload through the IRP yourself) and the whole financial year in one zip. Each download is in the action log.</p>
      <div className="row wrap">
        <button className="btn sm ghost" onClick={() => api<unknown>(`/admin/gst/einvoice-pack?month=${m}`).then(j => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(j, null, 1)], { type: 'application/json' })); a.download = `einvoice-${m}.json`; a.click(); }, e => setMsg((e as Error).message))}>E-invoice pack {m}</button>
        <button className="btn sm ghost" onClick={async () => { const y = await ask('Financial year starting (e.g. 2026)'); if (y) downloadCsv(`/admin/money/year-pack?fy=${y}`, `loopvib-fy${y}.zip`).catch(e => setMsg((e as Error).message)); }}>Year pack</button>
      </div></KIT.Card>
    <Read<{ on: boolean; categories: Record<string, number>; returnDays: number; holdNew: boolean }> title="Affiliate commission payouts" path="/admin/affiliate/payout/settings"
      note="Commission goes to the creator's LoopVib Earn only after delivery and the return window, and is taken back on refund. A rate change needs a second finance person.">{(d, reload) => <>
      <p className="small">A buyer can return within {d.returnDays} days. New credits {d.holdNew ? 'wait until that time is over' : 'are given at once'}.</p> <SwitchHere k={'affiliatePayout'} />
      <Table rows={Object.entries(d.categories)} empty="No category rates: the affiliate % applies to all." cols={[['Category', x => x[0]], ['%', x => x[1]]]} />
      {write ? <div className="row" style={{ gap: 8 }}>
        <button className="btn sm ghost" onClick={async () => { const v = await json('Rates as {"category id": percent}', d.categories); if (v) api('/admin/affiliate/payout/settings', { method: 'PUT', body: { categories: v } }).then(() => { setMsg('Sent for a second person'); reload(); }, e => setMsg((e as Error).message)); }}>Change rates</button>
        <button className="btn sm ghost" onClick={() => api('/admin/affiliate/payout/settings', { method: 'PUT', body: { holdNew: !d.holdNew } }).then(() => { setMsg('Sent for a second person'); reload(); }, e => setMsg((e as Error).message))}>{d.holdNew ? 'Release new credits by themselves' : 'Hold new credits'}</button>
        {d.on ? <button className="btn sm" onClick={() => api<{ credited: number; reversed: number; waiting: number }>('/admin/affiliate/payout/settle', { method: 'POST', body: {} }).then(r => setMsg(`Credited ${r.credited}, taken back ${r.reversed}, waiting ${r.waiting}`), e => setMsg((e as Error).message))}>Settle now</button> : null}
      </div> : null}</>}</Read>
    <Read<{ items: { id: string; creatorId: string; kind: string; sale: number; commission: number; status: string }[]; earned: number; reversed: number; held: number }> title={`Affiliate statement, ${m}`} path={`/admin/affiliate/payout/statement?month=${m}`}>{(d, reload) => <>
      <p className="small">Earned {rs(d.earned)} · taken back {rs(d.reversed)} · on hold {rs(d.held)}</p>
      <Table rows={d.items} empty="No affiliate credits this month." cols={[['Creator', x => x.creatorId], ['Sale', x => rs(x.sale)], ['Commission', x => rs(x.commission)], ['Status', x => x.status],
        ['', x => write && x.kind === 'affiliate' && (x.status === 'held' || x.status === 'available') ? <button className="btn sm ghost" onClick={() => send(`/admin/affiliate/payout/credits/${x.id}/${x.status === 'held' ? 'release' : 'hold'}`, 'POST', {}, reload, setMsg)}>{x.status === 'held' ? 'Release' : 'Hold'}</button> : null]]} /></>}</Read>
  </>;
}
