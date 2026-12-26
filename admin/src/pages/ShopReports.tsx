/* Reports of the shop, bookings, food and rides (shop_pay_desks.report, shop_reports_more.py). Choose a report and a time, look at it here, take the same numbers out as a file.
   The newer reports and the filters by place and service come with the switch bookingReports (OFF). Nothing is worked out here. */
import { useState } from 'react';
import { KIT } from '../App';
import { downloadCsv, useApi } from '../api';
import { FILES, KINDS, reportQuery, type Asked } from '../shopReports';
import { indiaDay } from '../shopDesk';
import { SwitchHere } from '../TurnOn';

type List = { rows: { id: string; cells: string[] }[]; reports: { takeOut: boolean; place: string[]; services: Record<string, [string, string][]> } };
type Table = { title: string; header: string[]; rows: string[][]; total: string[]; above?: string[] };
export function ShopReports() {
  const { Card, Gate } = KIT; const list = useApi<List>('/admin/shop/desks/reports'); const states = useApi<{ code: string; name: string }[]>('/geo/states');
  const [f, setF] = useState<Asked>({ name: '', kind: 'month', day: indiaDay(Date.now()), to: '', state: '', district: '', service: '' }); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState('');
  const l = list.data; const name = f.name || l?.rows[0]?.id || ''; const byPlace = !!l?.reports.place.includes(name); const services = l?.reports.services[name] ?? [];
  const dists = useApi<{ id: string; name: string }[]>(byPlace && f.state ? `/geo/states/${encodeURIComponent(f.state)}/districts` : null);
  const q = reportQuery({ ...f, name }, byPlace, services.map(s => s[0])); const r = useApi<Table>(q ? `/admin/shop/reports/${q}` : null);
  const set = (x: Partial<Asked>) => { setF(o => ({ ...o, ...x })); setMsg(''); };
  const save = async (fmt: string) => { setBusy(fmt); setMsg(''); try { setMsg(await downloadCsv(`/admin/shop/reports/${q}&format=${fmt}`, `shop-${name}-${f.day}.${fmt}`) === 'saved' ? 'Saved.' : 'It is being made. Look under Files.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(''); } };
  return <Gate rs={[list]}>{() => <Card title="Reports">
    <p className="small">Counted from the kept records, without test payments. An empty box means it is not known.</p><SwitchHere k="bookingReports" />
    <div className="row mt" style={{ flexWrap: 'wrap', alignItems: 'end' }}>
      <label className="small">Report<br /><select value={name} onChange={e => set({ name: e.target.value, service: '' })}>{l!.rows.map(x => <option key={x.id} value={x.id}>{x.cells[0]}</option>)}</select></label>
      <label className="small">Time<br /><select value={f.kind} onChange={e => set({ kind: e.target.value })}>{KINDS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label className="small">{f.kind === 'dates' ? 'From' : 'With this day'}<br /><input type="date" value={f.day} onChange={e => set({ day: e.target.value })} /></label>
      {f.kind === 'dates' ? <label className="small">To<br /><input type="date" min={f.day} value={f.to} onChange={e => set({ to: e.target.value })} /></label> : null}
      {byPlace ? <label className="small">State<br /><select value={f.state} onChange={e => set({ state: e.target.value, district: '' })}><option value="">All places</option>{(states.data ?? []).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></label> : null}
      {byPlace && f.state ? <label className="small">District<br /><select value={f.district} onChange={e => set({ district: e.target.value })}><option value="">Whole state</option>{(dists.data ?? []).map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label> : null}
      {services.length ? <label className="small">Service<br /><select value={f.service} onChange={e => set({ service: e.target.value })}><option value="">All</option>{services.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label> : null}
    </div>
    {q ? <Gate rs={[r]}>{() => { const t = r.data!; return <div className="mt"><h3>{t.title}</h3>
      {t.rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr>{t.header.map((h, i) => <th key={i}>{h}</th>)}</tr></thead><tbody>{t.rows.slice(0, 200).map((x, i) => <tr key={i}>{x.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody><tfoot><tr>{t.total.map((c, i) => <td key={i}><b>{c}</b></td>)}</tr></tfoot></table></div> : <p className="muted">Nothing in this time.</p>}
      {t.rows.length > 200 ? <p className="small muted">The first 200 of {t.rows.length.toLocaleString('en-IN')} lines. The file has all of them.</p> : null}
      {l!.reports.takeOut ? <div className="row mt">{FILES.map(([k, n]) => <button key={k} className="btn sm ghost" disabled={!!busy} aria-label={`${t.title}, ${n}`} onClick={() => void save(k)}>{busy === k ? 'Making…' : n}</button>)}</div> : <p className="small muted">Your role can look at reports, not take them out as a file.</p>}
    </div>; }}</Gate> : <p className="muted mt">Choose both days.</p>}
    <p className="small" role="status">{msg}</p>
  </Card>}</Gate>;
}
