/* Finance Centre additions (owner "OK all", 15 Dec 2026): one place that leads to every money page, and profit and loss + balance sheet from the books
   (backend statements.py, switch financeStatements OFF: the card says so). GET /admin/journal/profit-and-loss, /admin/journal/balance-sheet, ?format=csv */
import { usePeriod } from '../period';
import { useState } from 'react';
import { KIT } from '../App';
import { downloadCsv, useApi } from '../api';
import { Off, TurnOn } from '../TurnOn';
import { MONEY_PAGES, rupees, todayIST, type Statements } from '../financeHome';

export function MoneyPages() {
  const { Card } = KIT; const [q, setQ] = useState(''); const w = q.trim().toLowerCase();
  const list = MONEY_PAGES.filter(([, l, g]) => !w || l.toLowerCase().includes(w) || g.toLowerCase().includes(w));
  const groups = [...new Set(list.map(x => x[2]))];
  return <Card title="Every money page">
    <label className="small">Find a page <input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="refund, GST, ads…" /></label>
    {groups.length ? groups.map(g => <div key={g} style={{ marginTop: 10 }}><b className="small">{g}</b>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{list.filter(x => x[2] === g).map(([k, l]) => <a key={k} className="btn sm" href={`#/${k}`}>{l}</a>)}</div></div>)
      : <p className="muted small">No page has that name.</p>}</Card>;
}

export function FinanceStatements() {
  const { Card } = KIT; const today = todayIST(); const [{ from, to }, setP] = usePeriod({ from: today.slice(0, 8) + '01', to: today }); const setFrom = (v: string) => setP({ from: v }), setTo = (v: string) => setP({ to: v }); const [asOf, setAsOf] = useState(today);
  const [test, setTest] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const t = test ? '&includeTest=true' : '';
  const p = useApi<Statements['pnl']>(`/admin/journal/profit-and-loss?from=${from}&to=${to}${t}`);
  const b = useApi<Statements['bs']>(`/admin/journal/balance-sheet?asOf=${asOf}${t}`);
  if (p.off || b.off) return <Card title="Profit and loss, and balance sheet"><TurnOn k={(p.off ?? b.off)!} title="Profit and loss, and balance sheet" then={() => { p.reload(); b.reload(); }} /></Card>;
  const csv = async (path: string, name: string) => { setMsg(null); try { await downloadCsv(`${path}&format=${name.split('.').pop()}${t}`, name); } catch (e) { setMsg((e as Error).message); } };
  const rows = (xs: { label: string; amount: number }[]) => xs.map(x => <tr key={x.label}><td>{x.label}</td><td className="r num">{rupees(x.amount)}</td></tr>);
  return <Card title="Profit and loss, and balance sheet (from the books)">
    <p className="muted small">Read from the same journal as the trial balance. Test-mode money is left out unless you tick the box. Each download is recorded.</p>
    <label className="small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Include test-mode money</label>
    {msg ? <p className="small" role="alert">{msg}</p> : null}
    <h4>Profit and loss</h4>
    <div className="row"><label className="small">From <input type="date" max={to} value={from} onChange={e => e.target.value && setFrom(e.target.value)} /></label>
      <label className="small">To <input type="date" min={from} max={today} value={to} onChange={e => e.target.value && setTo(e.target.value)} /></label>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/profit-and-loss?from=${from}&to=${to}`, `profit-and-loss-${from}-to-${to}.csv`)}>Download CSV</button>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/profit-and-loss?from=${from}&to=${to}`, `profit-and-loss-${from}-to-${to}.xlsx`)}>Excel</button>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/profit-and-loss?from=${from}&to=${to}`, `profit-and-loss-${from}-to-${to}.pdf`)}>PDF</button></div>
    {p.error ? <Off r={p} /> : !p.data ? <p className="loading">Loading…</p> : <table><tbody>
      <tr><th colSpan={2}>Income</th></tr>{rows(p.data.income)}<tr><td><b>Total income</b></td><td className="r num"><b>{rupees(p.data.totalIncome)}</b></td></tr>{!!p.data.totalGivenBack && <tr><td className="muted">Refunds, already taken off above</td><td className="r num muted">{rupees(p.data.totalGivenBack)}</td></tr>}
      <tr><th colSpan={2}>Costs</th></tr>{rows(p.data.costs)}<tr><td><b>Total costs</b></td><td className="r num"><b>{rupees(p.data.totalCosts)}</b></td></tr>
      <tr><td><b>Profit</b></td><td className="r num"><b>{rupees(p.data.profit)}</b></td></tr></tbody></table>}
    <h4>Balance sheet</h4>
    <div className="row"><label className="small">On <input type="date" max={today} value={asOf} onChange={e => e.target.value && setAsOf(e.target.value)} /></label>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/balance-sheet?asOf=${asOf}`, `balance-sheet-${asOf}.csv`)}>Download CSV</button>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/balance-sheet?asOf=${asOf}`, `balance-sheet-${asOf}.xlsx`)}>Excel</button>
      <button className="btn sm" onClick={() => void csv(`/admin/journal/balance-sheet?asOf=${asOf}`, `balance-sheet-${asOf}.pdf`)}>PDF</button></div>
    {b.error ? <Off r={b} /> : !b.data ? <p className="loading">Loading…</p> : <table><tbody>
      <tr><th colSpan={2}>What we have</th></tr>{rows(b.data.assets)}<tr><td><b>Total</b></td><td className="r num"><b>{rupees(b.data.totalAssets)}</b></td></tr>
      <tr><th colSpan={2}>What we owe</th></tr>{rows(b.data.liabilities)}<tr><td><b>Total</b></td><td className="r num"><b>{rupees(b.data.totalLiabilities)}</b></td></tr>
      <tr><td><b>Profit kept so far</b></td><td className="r num"><b>{rupees(b.data.profitKept)}</b></td></tr>
      <tr><td colSpan={2} className={b.data.balanced ? 'muted small' : 'note'}>{b.data.balanced ? 'Balanced: what we have = what we owe + profit kept.' : 'Not balanced. Open the trial balance and the journal check.'}</td></tr></tbody></table>}
  </Card>;
}

type Repeat = { month: number; year: number; parts: { key: string; label: string; count: number; month: number }[]; plans: { id: string; name: string; count: number; month: number }[] };
/** GET /admin/finance/repeating (statements.py, switch financeRepeating OFF). */
export function FinanceRepeating() {
  const { Card } = KIT; const d = useApi<Repeat>('/admin/finance/repeating'); const title = 'Income that comes back every month';
  if (d.error) return <Card title={title}>{d.off ? <TurnOn k={d.off} title={title} then={d.reload} /> : <Off r={d} />}</Card>;
  if (!d.data) return <Card title={title}><p className="loading">Loading…</p></Card>;
  return <Card title={title}><p><b>{rupees(d.data.month)}</b> in 30 days, {rupees(d.data.year)} in a year if nothing changes.</p>
    <p className="muted small">Only plans that were really paid for and run today, as paid (tax inside). Longer plans are brought to 30 days. Free and given plans and test money are left out.</p>
    <table><tbody>{d.data.parts.map(x => <tr key={x.key}><td>{x.label}</td><td className="r num">{x.count}</td><td className="r num">{rupees(x.month)}</td></tr>)}
      {d.data.plans.length ? <tr><th colSpan={3}>LoopVib plans, one by one</th></tr> : null}{d.data.plans.map(x => <tr key={x.id}><td>{x.name}</td><td className="r num">{x.count}</td><td className="r num">{rupees(x.month)}</td></tr>)}</tbody></table></Card>;
}
