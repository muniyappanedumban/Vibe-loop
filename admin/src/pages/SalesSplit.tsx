/* The sales report by time and by place, plan, creator size or price step, and what subscriptions look like ahead and behind (backend sales_split.py, switch salesSplit, OFF). Counted on the server from real payments. */
import { useState } from 'react';
import { KIT } from '../App';
import { downloadCsv, useApi } from '../api';
import { indiaDay } from '../shopDesk';
import { Off } from '../TurnOn';

const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`; const n = (x: number) => x.toLocaleString('en-IN');
const FILES = [['csv', 'CSV'], ['xlsx', 'Excel'], ['pdf', 'PDF']] as const; const EACH = [['day', 'Days'], ['week', 'Weeks'], ['month', 'Months'], ['quarter', 'Quarters'], ['year', 'Years'], ['gstyear', 'Years from April']] as const;
const BY = [['zone', 'Zone'], ['state', 'State'], ['city', 'City'], ['plan', 'Plan'], ['slab', 'Size of the creator'], ['step', 'Price step'], ['kind', 'Kind of payment']] as const;
function useFile(path: string, name: string) {
  const [msg, setMsg] = useState(''); const go = (f: string) => { setMsg(''); downloadCsv(`${path}&format=${f}`, `${name}.${f}`).then(x => setMsg(x === 'saved' ? 'Saved.' : 'It is being made. Look under Files.')).catch(e => setMsg((e as Error).message)); };
  return <>{FILES.map(([f, l]) => <button key={f} className="btn sm ghost" aria-label={`${name}, ${l}`} onClick={() => go(f)}>{l}</button>)}<span className="small" role="status">{msg}</span></>;
}
type Line = { time: string; name: string; orders: number; collected: number; refunded: number; kept: number; price: number; pieces: number; least: number; most: number; listed: number };
export function SalesSplit() {
  const { Card } = KIT; const now = indiaDay(Date.now()); const y = Number(now.slice(0, 4)) - (now.slice(5, 7) < '04' ? 1 : 0);
  const [by, setBy] = useState('zone'); const [each, setEach] = useState('month'); const [from, setFrom] = useState(`${y}-04-01`); const [to, setTo] = useState(now); const [test, setTest] = useState(false); const [all, setAll] = useState(false);
  const ok = !!from && !!to && from <= to; const path = `/admin/finance/sales/split?by=${by}&each=${each}&from=${from}&to=${to}&includeTest=${test}`; const r = useApi<{ rows: Line[]; note: string }>(ok ? path : null); const files = useFile(path, `sales-by-${by}`);
  if (r.error) return <Card title="Sales by time, place and plan"><Off r={r} /></Card>;
  const rows = r.data?.rows ?? []; const step = by === 'step'; const shown = all ? rows : rows.slice(0, 60);
  return <Card title="Sales by time, place and plan"><div className="row wrap" style={{ alignItems: 'end' }}>
    <label className="small">By<br /><select value={by} onChange={e => setBy(e.target.value)}>{BY.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
    <label className="small">In<br /><select value={each} onChange={e => setEach(e.target.value)}>{EACH.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
    <label className="small">From<br /><input type="date" value={from} max={to} onChange={e => setFrom(e.target.value)} /></label><label className="small">To<br /><input type="date" value={to} min={from} onChange={e => setTo(e.target.value)} /></label>
    <label className="row small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test orders too</label>{rows.length ? files : null}</div>
    {!ok ? <p className="empty">Choose both days.</p> : !r.data ? <p className="loading">Loading…</p> : <>{rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Time</th>{step ? <><th>Service</th><th className="num">One piece</th><th className="num">In one order</th><th className="num">Orders</th><th className="num">Pieces</th><th className="num">At list price</th></> : <><th>{BY.find(b => b[0] === by)?.[1]}</th><th className="num">Orders</th><th className="num">Collected</th><th className="num">Given back</th><th className="num">LoopVib’s share</th></>}</tr></thead>
      <tbody>{shown.map((x, i) => <tr key={i}><td>{x.time}</td><td>{x.name}</td>{step ? <><td className="num">{rs(x.price)}</td><td className="num">{x.least === x.most ? n(x.least) : `${n(x.least)} to ${n(x.most)}`}</td><td className="num">{n(x.orders)}</td><td className="num">{n(x.pieces)}</td><td className="num">{rs(x.listed)}</td></> : <><td className="num">{n(x.orders)}</td><td className="num">{rs(x.collected)}</td><td className="num">{rs(x.refunded)}</td><td className="num">{rs(x.kept)}</td></>}</tr>)}</tbody></table></div> : <p className="empty">Nothing was sold in this time.</p>}
      {rows.length > 60 ? <button className="btn sm ghost" onClick={() => setAll(!all)}>{all ? 'Show less' : `Show all ${n(rows.length)}`}</button> : null}<p className="note">{r.data.note}</p></>}</Card>;
}

type Look = { ahead: { time: string; due: number; stopping: number; trials: number; money: number; likely: number | null; likelyMoney: number | null; noPrice: number }[]; behind: { time: string; renewed: number; ended: number; trialsEnded: number; endedBps: number | null }[]; endedBps: number | null; note: string };
export function PlansOutlook() {
  const { Card } = KIT; const [months, setMonths] = useState(6); const path = `/admin/money/plans/outlook?months=${months}`; const r = useApi<Look>(path); const files = useFile(path, 'subscriptions');
  if (r.error) return <Card title="Renewals ahead, and plans that ended"><Off r={r} /></Card>;
  const d = r.data; const pct = (b: number | null) => b === null ? 'None yet' : `${b / 100}%`;
  return <Card title="Renewals ahead, and plans that ended" extra={<div className="row wrap"><select aria-label="Months" value={months} onChange={e => setMonths(Number(e.target.value))}>{[3, 6, 12, 24].map(m => <option key={m} value={m}>{m} months</option>)}</select>{files}</div>}>{!d ? <p className="loading">Loading…</p> : <>
    <h4>Ahead</h4>{d.ahead.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Month</th><th className="num">Comes up</th><th className="num">Will stop</th><th className="num">Free trials</th><th className="num">If all renew</th><th className="num">Likely</th></tr></thead><tbody>{d.ahead.map(x => <tr key={x.time}><td>{x.time}</td><td className="num">{n(x.due)}</td><td className="num">{n(x.stopping)}</td><td className="num">{n(x.trials)}</td><td className="num">{rs(x.money)}{x.noPrice ? <div className="small muted">{n(x.noPrice)} without a price</div> : null}</td><td className="num">{x.likely === null || x.likelyMoney === null ? 'Not known yet' : `${n(x.likely)}, ${rs(x.likelyMoney)}`}</td></tr>)}</tbody></table></div> : <p className="empty">No subscription comes up in this time.</p>}
    <h4>Behind: {pct(d.endedBps)} ended</h4><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Month</th><th className="num">Renewed</th><th className="num">Ended</th><th className="num">Share that ended</th><th className="num">Free trials that ended</th></tr></thead><tbody>{d.behind.map(x => <tr key={x.time}><td>{x.time}</td><td className="num">{n(x.renewed)}</td><td className="num">{n(x.ended)}</td><td className="num">{pct(x.endedBps)}</td><td className="num">{n(x.trialsEnded)}</td></tr>)}</tbody></table></div><p className="note">{d.note}</p></>}</Card>;
}
