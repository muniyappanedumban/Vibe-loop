/* Zone heat (vibeloop6, 20 Dec; switch zoneHeat OFF): Lift, parcel and delivery counts by zone for the last hour, day or week, and
   suggestions where asks go unmet. Small counts show as "few"; delivery people are counted by their own work place, never where they are.
   GET /admin/heat, /admin/heat/kinds, /admin/heat/balance. Hidden while the switch is off (the server answers 404). */
import { Off } from '../TurnOn';
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { SavedFilterBar } from './SavedFilterBar';

type Cell = { zone: string | null; name: string | null; lat?: number; lng?: number; count?: number; few?: boolean };
type Heat = { name: string; asOf: number; least: number; cells: Cell[]; note: string };
type Tip = { zone: string | null; name: string; unmet: number; line: string; nearby: string[] };

export function ZoneHeat() {
  const { Card, Pill } = KIT;
  const [kind, setKind] = useState('lift_asks'); const [span, setSpan] = useState('day');
  const ks = useApi<{ id: string; name: string }[]>('/admin/heat/kinds');
  const h = useApi<Heat>(ks.data ? `/admin/heat?kind=${kind}&span=${span}` : null);
  const b = useApi<{ suggestions: Tip[]; note: string }>(ks.data ? '/admin/heat/balance' : null);
  if (!ks.data) return ks.error ? <Off r={ks} /> : <p className="muted" role="status">Loading…</p>;
  const top = Math.max(1, ...(h.data?.cells ?? []).map(c => c.count ?? 0));
  return <div className="grid g2-1">
    <Card title="Zone heat" extra={h.data ? <span className="small muted">As of {new Date(h.data.asOf).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' })} IST</span> : null}>
      <div className="row">
        <select aria-label="What to count" value={kind} onChange={e => setKind(e.target.value)}>{ks.data.map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select>
        <select aria-label="Time window" value={span} onChange={e => setSpan(e.target.value)}><option value="live">Last hour</option><option value="day">Last 24 hours</option><option value="week">Last 7 days</option></select>
      </div>
      <SavedFilterBar table="zone-heat" f={{ kind: [kind, setKind, 'lift_asks'], span: [span, setSpan, 'day'] }} />
      {h.data && <p className="muted small">{h.data.note} Under {h.data.least} shows as "few".</p>}
      <table><thead><tr><th>Area</th><th>Count</th><th></th></tr></thead><tbody>
        {(h.data?.cells ?? []).map((c, i) => <tr key={i}><td>{c.name ?? c.zone ?? `Square near ${c.lat}, ${c.lng}`}</td>
          <td className="num">{c.few ? <Pill tone="gray">few</Pill> : c.count}</td>
          <td style={{ width: '40%' }}>{c.count ? <div aria-hidden="true" style={{ height: 8, borderRadius: 4, background: 'var(--accent, #4b6bfb)', opacity: 0.25 + 0.75 * (c.count / top), width: `${Math.round(100 * c.count / top)}%` }} /> : null}</td></tr>)}
        {!(h.data?.cells ?? []).length && <tr><td colSpan={3} className="empty">Nothing in this window.</td></tr>}</tbody></table>
    </Card>
    <Card title="Where help is short">
      <p className="muted small">{b.data?.note}</p>
      {(b.data?.suggestions ?? []).map((t, i) => <p key={i}><b>{t.name}</b>: {t.line}{t.nearby.length ? ` Nearby: ${t.nearby.join(', ')}.` : ''}</p>)}
      {!(b.data?.suggestions ?? []).length && <p className="empty">No unmet lift requests in the last hour.</p>}
    </Card>
  </div>;
}
