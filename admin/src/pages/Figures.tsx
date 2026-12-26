/* Figures that had no page. People and Glow (in Business Intel): GET /admin/pulse/retention, /admin/analytics/feed, /admin/search/top.
   Sales (in the transaction monitor): GET /admin/finance/sales. All are totals: the server leaves out small groups. */
import { useState } from 'react';
import { KIT } from '../App';
import { downloadCsv, useApi } from '../api';
import { Fresh } from '../Fresh';

const n = (x: number) => x.toLocaleString('en-IN');
export const rupees = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
export const share = (x: number | null) => x === null ? 'Not yet' : `${Math.round(x * 100)}%`;
const SOURCE: Record<string, string> = { feed: 'Home feed', loops: 'Loops', profile: 'Profiles', search: 'Search', share: 'Shared links' };
export const words = (k: string) => SOURCE[k] ?? (k ? k[0].toUpperCase() + k.slice(1).replace(/_/g, ' ') : 'Not known');
type R<T> = { data: T | null; error: string | null; off?: string | null; reload: () => void };
/** Loading, switched off (the server answers "Not found") or the figures. */
export function Got<T>({ r, children }: { r: R<T>; children: (d: T) => React.ReactNode }) {
  const { ApiErr } = KIT;
  return r.data ? <>{children(r.data)}</> : r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : <p className="muted" role="status">Loading…</p>;
}
const Pick = ({ v, set, opts, unit }: { v: number; set: (x: number) => void; opts: number[]; unit: string }) => <div className="row">{opts.map(x => <button key={x} aria-pressed={v === x} className={'btn sm ' + (v === x ? 'ink' : 'ghost')} onClick={() => set(x)}>{x} {x === 1 ? unit.slice(0, -1) : unit}</button>)}</div>;

type Week = { week: string; size: number | string; d1?: number | null; d7?: number | null; d30?: number | null };
type Feed = { enough: boolean; atLeast: number; views?: number; viewers?: number | string; avgWatchSec?: number; completionPercent?: number; bySource?: Record<string, number | string>; notInterested: Record<string, number | string> };
export function Growth() {
  const { Card, Kpi } = KIT; const [weeks, setWeeks] = useState(8); const [days, setDays] = useState(7);
  const back = useApi<{ cohorts: Week[] }>(`/admin/pulse/retention?weeks=${weeks}`); const feed = useApi<Feed>(`/admin/analytics/feed?days=${days}`); const top = useApi<{ atLeast: number; note: string; items: { q: string; people: number }[] }>(`/admin/search/top?days=${days}`);
  const rows = (x: Record<string, number | string>) => Object.entries(x).map(([k, v]) => <div key={k} className="frow"><span className="grow">{words(k)}</span><b>{typeof v === 'number' ? n(v) : v}</b></div>);
  return <>
    <Card title="Who comes back" extra={<div className="row"><Fresh r={back} /><Pick v={weeks} set={setWeeks} opts={[8, 26]} unit="weeks" /></div>}><Got r={back}>{d => !d.cohorts.length ? <p className="empty">No new accounts in this time.</p> : <>
      <p className="note">Of the people who joined in a week, how many used the app 1, 7 and 30 days later.</p>
      <table><thead><tr><th>Joined in week</th><th className="num">People</th><th className="num">1 day later</th><th className="num">7 days later</th><th className="num">30 days later</th></tr></thead><tbody>
        {d.cohorts.map(w => <tr key={w.week}><td>{w.week.replace('-W', ', week ')}</td><td className="num">{typeof w.size === 'number' ? n(w.size) : w.size}</td>{typeof w.size === 'number' ? [w.d1, w.d7, w.d30].map((x, i) => <td key={i} className="num">{share(x ?? null)}</td>) : <td colSpan={3} className="muted small">Not shown, to protect people</td>}</tr>)}</tbody></table></>}</Got></Card>
    <div className="row" style={{ margin: '12px 0' }}><span className="muted">Glow, last</span><Pick v={days} set={setDays} opts={[7, 30]} unit="days" /></div>
    <div className="grid g2">
      <Card title="Glow feed" extra={<Fresh r={feed} />}><Got r={feed}>{d => <>{d.enough ? <><div className="kpis" style={{ gridTemplateColumns: '1fr 1fr' }}><Kpi label="Views" value={n(d.views!)} sub={`${typeof d.viewers === 'number' ? n(d.viewers) : d.viewers} people`} /><Kpi label="Watched to the end" value={`${d.completionPercent}%`} sub={`${d.avgWatchSec} s on average`} /></div><h4>Where views come from</h4>{rows(d.bySource!)}</> : <p className="empty">Too few people watched for figures ({d.atLeast} at least).</p>}
        {Object.keys(d.notInterested).length ? <><h4>Why people said "Not interested"</h4>{rows(d.notInterested)}</> : null}</>}</Got></Card>
      <Adoption />
      <Card title="What people search for" extra={<Fresh r={top} />}><Got r={top}>{d => d.items.length ? <>{d.items.slice(0, 25).map(x => <div key={x.q} className="frow"><span className="grow">{x.q}</span><b>{n(x.people)}</b></div>)}<p className="note">{d.note}</p></> : <p className="empty">No word was searched by {d.atLeast} people or more.</p>}</Got></Card>
    </div></>;
}

type Adopt = { minShown: number; note: string; features: { flag: string; on: boolean; people7d: number | null; people30d: number | null; under: number | null }[] };
/** #54: how many people used each switch-gated feature, 7 and 30 days (GET /admin/pulse/adoption). Under minShown people: not shown. */
function Adoption() {
  const { Card } = KIT; const r = useApi<Adopt>('/admin/pulse/adoption'); const [all, setAll] = useState(false);
  const cell = (x: number | null, under: number | null) => x !== null ? n(x) : under ? `under ${under}` : '0';
  return <Card title="Who uses each feature" extra={<div className="row"><Fresh r={r} /><button className="btn sm ghost" onClick={() => setAll(!all)}>{all ? 'Only used ones' : 'All switches'}</button></div>}><Got r={r}>{d => {
    const rows = all ? d.features : d.features.filter(f => f.people30d !== null || f.under);
    return !rows.length ? <p className="empty">No switched feature has been used yet.</p> : <>
      <table><thead><tr><th>Feature</th><th>Switch</th><th className="num">People, 7 days</th><th className="num">People, 30 days</th></tr></thead><tbody>
        {rows.map(f => <tr key={f.flag}><td>{words(f.flag)}</td><td>{f.on ? 'On' : 'Off'}</td><td className="num">{cell(f.people7d, f.under)}</td><td className="num">{cell(f.people30d, f.under)}</td></tr>)}</tbody></table>
      <p className="note">{d.note} Fewer than {d.minShown} people are not counted, to protect them.</p></>; }}</Got></Card>;
}

type Sum = { orders: number; collected: number; refunded: number; kept: number };
type Sold = { from: number; note: string; kinds: { key: string; name: string }[]; byKind: (Sum & { kind: string; name: string })[]; byPlan: (Sum & { plan: string })[]; byState: (Sum & { state: string })[]; services: { code: string; name: string; sold: number; listed: number }[] };
export function Sales() {
  const { Card } = KIT; const [months, setMonths] = useState(3); const [test, setTest] = useState(false); const [kind, setKind] = useState(''); const [msg, setMsg] = useState('');
  const path = `/admin/finance/sales?months=${months}&includeTest=${test}${kind ? `&kind=${kind}` : ''}`; const r = useApi<Sold>(path);
  const file = (f: string) => { setMsg(''); downloadCsv(`${path}&format=${f}`, `sales-${kind || 'all'}.${f}`).catch(e => setMsg((e as Error).message)); };
  const table = (title: string, xs: (Sum & { name: string })[]) => xs.length ? <><h4>{title}</h4><table><thead><tr><th /><th className="num">Orders</th><th className="num">Collected</th><th className="num">Given back</th><th className="num">LoopVib's share</th></tr></thead><tbody>
    {xs.map(x => <tr key={x.name}><td>{x.name}</td><td className="num">{n(x.orders)}</td><td className="num">{rupees(x.collected)}</td><td className="num">{rupees(x.refunded)}</td><td className="num">{rupees(x.kept)}</td></tr>)}</tbody></table></> : null;
  return <Card title="What was sold" extra={<div className="row"><Fresh r={r} /><Pick v={months} set={setMonths} opts={[1, 3, 12]} unit="months" /><label className="row small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test orders too</label></div>}>
    <div className="row"><select aria-label="Kind of payment" value={kind} onChange={e => setKind(e.target.value)}><option value="">Every kind of payment</option>{(r.data?.kinds ?? []).map(k => <option key={k.key} value={k.key}>{k.name}</option>)}</select>
      {[['csv', 'CSV'], ['xlsx', 'Excel'], ['pdf', 'PDF']].map(([f, l]) => <button key={f} className="btn sm ghost" onClick={() => file(f)}>{l}</button>)}</div>{msg ? <p className="small error" role="alert">{msg}</p> : null}
    <Got r={r}>{d => !d.byKind.length ? <p className="empty">Nothing was sold in this time.</p> : <><p className="note">{d.note}</p>
      {table('By kind', d.byKind.map(x => ({ ...x, name: x.name || words(x.kind) })))}{table('Plans', d.byPlan.map(x => ({ ...x, name: x.plan })))}{table('By state', d.byState.map(x => ({ ...x, name: x.state })))}
      {d.services.length ? <><h4>Services</h4><table><thead><tr><th /><th className="num">Sold</th><th className="num">At list price</th></tr></thead><tbody>{d.services.map(x => <tr key={x.code}><td>{x.name}</td><td className="num">{n(x.sold)}</td><td className="num">{rupees(x.listed)}</td></tr>)}</tbody></table></> : null}</>}</Got></Card>;
}
