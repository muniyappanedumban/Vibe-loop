/* People active by state, on the map. Totals only, from GET /admin/pulse/overview (analytics): the server rounds every number
   and folds any state with fewer than 50 people into "other", so no one person can be picked out. No positions, no names. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { TileCredit, TileLayer, useMapTiles } from './MapTiles';
import { bubble, H, INDIA, STATE_AT, toXY, W } from '../mapShapes';

type Ov = { people: { activeToday: number; activeInWindow: number; byState: Record<string, number> } };
export function ActiveMap() {
  const { Card } = KIT; const [days, setDays] = useState(7);
  const tiles = useMapTiles();
  const r = useApi<Ov>(`/admin/pulse/overview?days=${days}`);
  const by = Object.entries(r.data?.people.byState ?? {}); const placed = by.filter(([k]) => STATE_AT[k.toUpperCase()]).sort((a, b) => b[1] - a[1]);
  const rest = by.filter(([k]) => !STATE_AT[k.toUpperCase()]); const max = Math.max(0, ...placed.map(x => x[1]));
  return <Card title="People active by state" extra={<label className="small">Last <select value={days} onChange={e => setDays(Number(e.target.value))} aria-label="Days counted">{[1, 7, 30].map(d => <option key={d} value={d}>{d === 1 ? 'day' : `${d} days`}</option>)}</select></label>}>
    <p className="muted small">Totals only. Each number is rounded, and a state with fewer than 50 active people is counted under “other”. Staff cannot see where any one person is.</p>
    {r.error ? <p className="small" role="status">{r.error}</p> : !r.data ? <p className="muted small" role="status">Loading…</p> : <>
      <p className="small">Active today: <b>{r.data.people.activeToday.toLocaleString('en-IN')}</b> · in the last {days === 1 ? 'day' : `${days} days`}: <b>{r.data.people.activeInWindow.toLocaleString('en-IN')}</b></p>
      {placed.length ? <div className="zmwrap"><svg viewBox={`0 0 ${W} ${H}`} className="zmap" style={{ cursor: 'default' }} role="img" aria-label="Map of India with active people by state">
        <rect width={W} height={H} className="zmbg" /><TileLayer cfg={tiles} v={INDIA} />
        {placed.map(([k, n]) => { const [la, ln] = STATE_AT[k.toUpperCase()]; const [x, y] = toXY(INDIA, la, ln); const rr = bubble(n, max);
          return <g key={k}><circle cx={x} cy={y} r={rr} className="zmmine" /><text x={x} y={y + 4} textAnchor="middle" className="zmhittext">{k.toUpperCase()} {n.toLocaleString('en-IN')}</text></g>; })}
      </svg><TileCredit cfg={tiles} /></div> : null}
      {placed.length ? null : <p className="muted small">No state has 50 or more active people in this period yet, so there is nothing to place on the map.</p>}
      {rest.length ? <p className="small muted">{rest.map(([k, n]) => `${k === 'other' ? 'Other states together' : k}: ${n.toLocaleString('en-IN')}`).join(' · ')}</p> : null}
    </>}
  </Card>;
}
