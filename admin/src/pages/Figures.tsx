/* Figures that had no page. People and Glow (in Business Intel): GET /admin/pulse/retention, /admin/analytics/feed, /admin/search/top.
   Sales (in the transaction monitor): GET /admin/finance/sales. All are totals: the server leaves out small groups. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { SWITCHED_OFF } from '../api';

const n = (x: number) => x.toLocaleString('en-IN');
export const rupees = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
export const share = (x: number | null) => x === null ? 'Not yet' : `${Math.round(x * 100)}%`;
const SOURCE: Record<string, string> = { feed: 'Home feed', loops: 'Loops', profile: 'Profiles', search: 'Search', share: 'Shared links' };
export const words = (k: string) => SOURCE[k] ?? (k ? k[0].toUpperCase() + k.slice(1).replace(/_/g, ' ') : 'Not known');
type R<T> = { data: T | null; error: string | null; reload: () => void };
/** Loading, switched off (the server answers "Not found") or the figures. */
export function Got<T>({ r, children }: { r: R<T>; children: (d: T) => React.ReactNode }) {
  const { ApiErr } = KIT;
  return r.data ? <>{children(r.data)}</> : r.error === SWITCHED_OFF ? <p className="empty">Switched off. Turn it on in Feature Control to see figures.</p> : r.error ? <ApiErr msg={r.error} retry={r.reload} /> : <p className="muted" role="status">Loading…</p>;
}
const Pick = ({ v, set, opts, unit }: { v: number; set: (x: number) => void; opts: number[]; unit: string }) => <div className="row">{opts.map(x => <button key={x} aria-pressed={v === x} className={'btn sm ' + (v === x ? 'ink' : 'ghost')} onClick={() => set(x)}>{x} {x === 1 ? unit.slice(0, -1) : unit}</button>)}</div>;

type Week = { week: string; size: number | string; d1?: number | null; d7?: number | null; d30?: number | null };
type Feed = { enough: boolean; atLeast: number; views?: number; viewers?: number | string; avgWatchSec?: number; completionPercent?: number; bySource?: Record<string, number | string>; notInterested: Record<string, number | string> };
export function Growth() {
  const { Card, Kpi } = KIT; const [weeks, setWeeks] = useState(8); const [days, setDays] = useState(7);
  const back = useApi<{ cohorts: Week[] }>(`/admin/pulse/retention?weeks=${weeks}`); const feed = useApi<Feed>(`/admin/analytics/feed?days=${days}`); const top = useApi<{ atLeast: number; note: string; items: { q: string; people: number }[] }>(`/admin/search/top?days=${days}`);
  const rows = (x: Record<string, number | string>) => Object.entries(x).map(([k, v]) => <div key={k} className="frow"><span className="grow">{words(k)}</span><b>{typeof v === 'number' ? n(v) : v}</b></div>);
  return <>
    <Card title="Who comes back" extra={<Pick v={weeks} set={setWeeks} opts={[8, 26]} unit="weeks" />}><Got r={back}>{d => !d.cohorts.length ? <p className="empty">No new accounts in this time.</p> : <>
      <p className="note">Of the people who joined in a week, how many used the app 1, 7 and 30 days later.</p>
      <table><thead><tr><th>Joined in week</th><th className="num">People</th><th className="num">1 day later</th><th className="num">7 days later</th><th className="num">30 days later</th></tr></thead><tbody>
        {d.cohorts.map(w => <tr key={w.week}><td>{w.week.replace('-W', ', week ')}</td><td className="num">{typeof w.size === 'number' ? n(w.size) : w.size}</td>{typeof w.size === 'number' ? [w.d1, w.d7, w.d30].map((x, i) => <td key={i} className="num">{share(x ?? null)}</td>) : <td colSpan={3} className="muted small">Not shown, to protect people</td>}</tr>)}</tbody></table></>}</Got></Card>
    <div className="row" style={{ margin: '12px 0' }}><span className="muted">Glow, last</span><Pick v={days} set={setDays} opts={[7, 30]} unit="days" /></div>
    <div className="grid g2">
      <Card title="Glow feed"><Got r={feed}>{d => <>{d.enough ? <><div className="kpis" style={{ gridTemplateColumns: '1fr 1fr' }}><Kpi label="Views" value={n(d.views!)} sub={`${typeof d.viewers === 'number' ? n(d.viewers) : d.viewers} people`} /><Kpi label="Watched to the end" value={`${d.completionPercent}%`} sub={`${d.avgWatchSec} s on average`} /></div><h4>Where views come from</h4>{rows(d.bySource!)}</> : <p className="empty">Too few people watched for figures ({d.atLeast} at least).</p>}
        {Object.keys(d.notInterested).length ? <><h4>Why people said "Not interested"</h4>{rows(d.notInterested)}</> : null}</>}</Got></Card>
      <Card title="What people search for"><Got r={top}>{d => d.items.length ? <>{d.items.slice(0, 25).map(x => <div key={x.q} className="frow"><span className="grow">{x.q}</span><b>{n(x.people)}</b></div>)}<p className="note">{d.note}</p></> : <p className="empty">No word was searched by {d.atLeast} people or more.</p>}</Got></Card>
    </div></>;
}

type Sum = { orders: number; collected: number; refunded: number; kept: number };
type Sold = { from: number; note: string; byKind: (Sum & { kind: string })[]; byPlan: (Sum & { plan: string })[]; byState: (Sum & { state: string })[]; services: { code: string; name: string; sold: number; listed: number }[] };
export function Sales() {
  const { Card } = KIT; const [months, setMonths] = useState(3); const [test, setTest] = useState(false); const r = useApi<Sold>(`/admin/finance/sales?months=${months}&includeTest=${test}`);
  const table = (title: string, xs: (Sum & { name: string })[]) => xs.length ? <><h4>{title}</h4><table><thead><tr><th /><th className="num">Orders</th><th className="num">Collected</th><th className="num">Given back</th><th className="num">VibeLoop's share</th></tr></thead><tbody>
    {xs.map(x => <tr key={x.name}><td>{x.name}</td><td className="num">{n(x.orders)}</td><td className="num">{rupees(x.collected)}</td><td className="num">{rupees(x.refunded)}</td><td className="num">{rupees(x.kept)}</td></tr>)}</tbody></table></> : null;
  return <Card title="What was sold" extra={<div className="row"><Pick v={months} set={setMonths} opts={[1, 3, 12]} unit="months" /><label className="row small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test orders too</label></div>}>
    <Got r={r}>{d => !d.byKind.length ? <p className="empty">Nothing was sold in this time.</p> : <><p className="note">{d.note}</p>
      {table('By kind', d.byKind.map(x => ({ ...x, name: words(x.kind) })))}{table('Plans', d.byPlan.map(x => ({ ...x, name: x.plan })))}{table('By state', d.byState.map(x => ({ ...x, name: x.state })))}
      {d.services.length ? <><h4>Services</h4><table><thead><tr><th /><th className="num">Sold</th><th className="num">At list price</th></tr></thead><tbody>{d.services.map(x => <tr key={x.code}><td>{x.name}</td><td className="num">{n(x.sold)}</td><td className="num">{rupees(x.listed)}</td></tr>)}</tbody></table></> : null}</>}</Got></Card>;
}
