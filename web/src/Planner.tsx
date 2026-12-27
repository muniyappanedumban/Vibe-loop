/* L1044 / L926 Campaign Planner (adworks.planner, OFF): the business's campaigns on a month calendar, India time. It only reads;
   dates are changed in the campaign form. Holidays staff keep (holidayDates) show on their day when that switch is on too. */
import { useMemo, useState } from 'react';
import { api, type Campaign } from './api';
import { ErrorBox, Loading, Status, statusOf, useLoad } from './ui';
import { holidaysOn, type Holiday } from './holidayModel';
import { inMonth, istDay, monthName, monthOf, runningOn, shift, SHOWN, weeks, type Month } from './planModel';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const when = (ms: number) => new Date(ms).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });

export function Planner() {
  const [mo, setMo] = useState<Month>(() => monthOf(Date.now()));
  const [all, setAll] = useState(false);
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const hol = useLoad(async () => { const c = await api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null);
    return holidaysOn(c?.features) ? api<{ items: Holiday[] }>('/holidays').then(r => r.items).catch(() => []) : []; }, []);
  const shown = useMemo(() => (q.data ?? []).filter(c => all || SHOWN.includes(c.status)), [q.data, all]);
  const today = istDay(Date.now());
  if (q.error) return <section className="page"><h1>Planner</h1><ErrorBox error={q.error} retry={q.reload} /></section>;
  if (!q.data) return <section className="page"><h1>Planner</h1><Loading rows={5} label="Loading your campaigns" /></section>;
  const list = inMonth(shown, mo), hs = hol.data ?? [];
  return <section className="page">
    <h1>Planner</h1>
    <p className="muted">Your campaigns by the days they run, in India time. To change dates, open a campaign and edit it.</p>
    <div className="row plan-bar">
      <button className="btn" onClick={() => setMo(shift(mo, -1))} aria-label="Previous month">‹</button>
      <h2 className="plan-month" aria-live="polite">{monthName(mo)}</h2>
      <button className="btn" onClick={() => setMo(shift(mo, 1))} aria-label="Next month">›</button>
      <button className="btn btn--link" onClick={() => setMo(monthOf(Date.now()))}>This month</button>
      <label className="small check-line"><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} /> Show ended and rejected</label>
      <a className="btn" href="#/campaigns/new">New campaign</a>
    </div>
    <div className="plan-grid" aria-hidden="true">
      {DAYS.map(d => <div key={d} className="plan-head">{d}</div>)}
      {weeks(mo).flat().map((d, i) => d === null ? <div key={`x${i}`} className="plan-day plan-day--out" /> :
        <div key={d} className={`plan-day${d === today ? ' plan-day--today' : ''}`}>
          <div className="plan-date">{+d.slice(8)}</div>
          {hs.filter(h => h.date === d).map(h => <div key={h.name} className="plan-hol small">{h.name}</div>)}
          {runningOn(shown, d).slice(0, 3).map(c => <a key={c.id} className="plan-item small" href={`#/campaigns/${c.id}`} title={c.name} tabIndex={-1}>{c.name}</a>)}
          {runningOn(shown, d).length > 3 && <div className="muted small">+{runningOn(shown, d).length - 3} more</div>}
        </div>)}
    </div>
    <h2>In {monthName(mo)}</h2>
    {list.length ? <div className="table-wrap"><table className="tbl"><thead><tr><th>Campaign</th><th>Runs</th><th>Status</th></tr></thead>
      <tbody>{list.map(c => <tr key={c.id}><td><a href={`#/campaigns/${c.id}`}>{c.name}</a></td><td>{when(c.startAt)} – {when(c.endAt)}</td><td><Status s={statusOf(c)} /></td></tr>)}</tbody></table></div>
      : <p className="muted">No campaigns run in this month. <a href="#/campaigns/new">Plan one</a>.</p>}
  </section>;
}
