/* Item 34: how much each part of the app is used, per day and by state. GET /admin/analytics/modules (analytics.read). Numbers only, counted once a night. */
import { KIT } from '../App';
import { useApi } from '../api';
import { Off } from '../TurnOn';

type Item = { key: string; part: string; name: string; total: number; before: number | null; peoplePerDay: number | null; series: { day: string; n: number; people: number }[]; states: Record<string, number> };
type Stats = { days: number; counted: number; lastDay: string | null; items: Item[]; note: string };
const n0 = (n: number) => n.toLocaleString('en-IN');
const change = (x: Item) => x.before == null ? 'Nothing to compare with yet' : x.before === 0 ? (x.total ? 'New' : 'No change') : `${x.total >= x.before ? '+' : ''}${Math.round(100 * (x.total - x.before) / x.before)}%`;

export function ModuleStats({ days }: { days: number }) {
  const { Card } = KIT; const r = useApi<Stats>(`/admin/analytics/modules?days=${days}`); const d = r.data;
  if (!d) return <Card title="Use of each part of the app">{r.error ? <Off r={r} /> : <p className="muted">{'Loading…'}</p>}</Card>;
  return (
    <Card title="Use of each part of the app">
      {!d.counted ? <p className="muted">Nothing counted yet. Each day is counted the day after.</p> : <>
        <div style={{ overflowX: 'auto' }}><table>
          <thead><tr><th>Part</th><th>What</th><th className="num">Last {d.days} days</th><th className="num">Against the {d.days} days before</th><th className="num">People per day</th><th>Most people, by state ({d.lastDay})</th></tr></thead>
          <tbody>{d.items.map(x => <tr key={x.key}><td>{x.part}</td><td>{x.name}</td><td className="num">{n0(x.total)}</td><td className="num">{change(x)}</td><td className="num">{x.peoplePerDay == null ? '–' : n0(x.peoplePerDay)}</td>
            <td>{Object.entries(x.states).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([s, n]) => `${s === 'other' ? 'Other' : s} ${n0(n)}`).join(' · ') || <span className="muted">Too few people to show</span>}</td></tr>)}</tbody>
        </table></div>
        {d.counted < d.days ? <p className="small muted">{d.counted} of {d.days} days are counted so far.</p> : null}
        <p className="small muted">{d.note}</p></>}
    </Card>
  );
}
