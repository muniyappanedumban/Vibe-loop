/* Vibe Reach (EM-16-001/049/054/061): one read-only view over Adworks paid campaigns, Promotion Centre items and
   notification campaigns — status, reach, clicks, CTR and ad revenue per campaign. Actions stay in Ads Desk,
   Promotion Centre and Campaigns; emergency stop is the Promotion Centre kill switch / Reach stop. Data: /admin/reach/overview. */
import { useState } from 'react';
import { KIT } from '../App';
import { keyInWords } from '../plainWords';
import { useApi } from '../api';
import { Off } from '../TurnOn';
import { SavedFilterBar } from './SavedFilterBar';
import { Fresh } from '../Fresh';
import { PageActions } from '../PageHead';

/** What each number means, in words (the server's own notes are for developers: routes_reach_overview.py DEFINITIONS). */
const DEF: Record<string, [string, string]> = { impressions: ['Times shown', 'How often an ad was seen. The same person counts once an hour for one ad.'], uniqueReach: ['People reached', 'How many different people saw it at least once.'], clicks: ['Clicks', 'The same person counts once a day for one ad.'], ctr: ['Click rate', 'Of 100 times shown, how often somebody clicked.'],
  revenue: ['Earned', 'What businesses paid for ads that were really shown, GST included, before refunds. Our own promotions earn nothing.'], watchSec: ['Time watched', 'How long people watched a promotion video.'], window: ['Days', 'Only what happened in the days chosen above. The state shown is the one of today.'] };
type Row = { system: 'adworks' | 'promotion' | 'notify'; id: string; name: string; brand: string; status: string; impressions?: number; uniqueReach?: number;
  clicks?: number; ctr?: number | null; revenue: number | null; dismissals?: number; skips?: number; watchSec?: number; targeted?: number; label?: string; channel?: string };
type Overview = { days: number; definitions: Record<string, string>; totals: { adRevenue: number; adImpressions: number; adClicks: number; adCtr: number | null;
  promoImpressions: number; promoClicks: number; running: number; awaitingReview: number }; adworks: Row[]; promotions: Row[]; notifications: Row[] };
const inr = (p?: number | null) => p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const n = (x?: number | null) => x == null ? '—' : x.toLocaleString('en-IN');
const pct = (x?: number | null) => x == null ? '—' : `${(x * 100).toFixed(2)}%`;
const toCsv = (rows: Row[]) => {
  const cols = ['system', 'id', 'name', 'brand', 'status', 'impressions', 'uniqueReach', 'clicks', 'ctr', 'revenue_paise', 'dismissals', 'skips', 'watch_sec', 'targeted'];
  const esc = (v: unknown) => { const s = v == null ? '' : String(v); return /[",\n]|^[=+\-@]/.test(s) ? `"${s.replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"` : s; };
  return [cols.join(','), ...rows.map(r => [r.system, r.id, r.name, r.brand, r.status, r.impressions, r.uniqueReach, r.clicks, r.ctr, r.revenue, r.dismissals, r.skips, r.watchSec, r.targeted].map(esc).join(','))].join('\n');
};

export function ReachOverview() {
  const { Card, Kpi, Pill } = KIT;
  const [days, setDays] = useState(30); const [sys, setSys] = useState<'all' | Row['system']>('all'); const [q, setQ] = useState('');
  const d = useApi<Overview>(`/admin/reach/overview?days=${days}`);
  if (d.error) return <Card title="Vibe Reach"><Off r={d} /><button className="btn sm" onClick={d.reload}>Try again</button></Card>;
  if (!d.data) return <Card title="Vibe Reach"><p className="muted small" role="status">Loading…</p></Card>;
  const o = d.data; const all = [...o.adworks, ...o.promotions, ...o.notifications];
  const rows = all.filter(r => (sys === 'all' || r.system === sys) && (!q || `${r.name} ${r.brand}`.toLowerCase().includes(q.toLowerCase())));
  const download = () => { const u = URL.createObjectURL(new Blob([toCsv(rows)], { type: 'text/csv' })); const a = document.createElement('a'); a.href = u; a.download = `vibe-reach-${days}d.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); };
  return (
    <div className="grid">
      <Card title="Vibe Reach" extra={<div className="row"><Fresh r={d} /><select aria-label="Window" value={days} onChange={e => setDays(Number(e.target.value))}>{[7, 30, 90, 365].map(x => <option key={x} value={x}>Last {x} days</option>)}</select></div>}>
        <div className="kpis">
          <Kpi label="Ad revenue (delivered)" value={inr(o.totals.adRevenue)} sub="GST-inclusive, before refunds" />
          <Kpi label="Ad impressions" value={n(o.totals.adImpressions)} sub={`CTR ${pct(o.totals.adCtr)}`} />
          <Kpi label="Promotion impressions" value={n(o.totals.promoImpressions)} sub={`${n(o.totals.promoClicks)} clicks`} />
          <Kpi label="Running / in review" value={`${o.totals.running} / ${o.totals.awaitingReview}`} />
        </div>
        <p className="muted small">Read-only. Approve, pause or stop in Ads Desk, Promotion Centre or Campaigns. Hush never carries ads.</p>
      </Card>
      <Card title="All campaigns" extra={<div className="row">
        {(['all', 'adworks', 'promotion', 'notify'] as const).map(s => <button key={s} className={'btn sm ' + (sys === s ? 'prism' : 'ghost')} aria-pressed={sys === s} onClick={() => setSys(s)}>{s === 'all' ? 'All' : s === 'adworks' ? 'Paid ads' : s === 'promotion' ? 'Promotions' : 'Notifications'}</button>)}
        <input aria-label="Search campaigns" placeholder="Search name or brand" value={q} onChange={e => setQ(e.target.value)} />
        <PageActions><button className="btn sm ghost" onClick={download}>Export CSV</button></PageActions></div>}>
        <SavedFilterBar table="reach" f={{ kind: [sys, v => setSys(v as typeof sys), 'all'], days: [String(days), v => setDays(Number(v)), '30'] }} />
        {rows.length ? <div className="table-wrap"><table>
          <thead><tr><th scope="col">Campaign</th><th scope="col">Type</th><th scope="col">Status</th><th scope="col">Impr.</th><th scope="col">Unique reach</th><th scope="col">Clicks</th><th scope="col">CTR</th><th scope="col">Dismiss / skip</th><th scope="col">Watch time</th><th scope="col">Revenue</th></tr></thead>
          <tbody>{rows.map(r => <tr key={r.system + r.id}>
            <td><b>{r.name}</b><div className="muted small">{r.brand}{r.label ? ` · ${r.label}` : ''}</div></td>
            <td>{r.system === 'adworks' ? 'Paid ad' : r.system === 'promotion' ? `Promotion${r.channel === 'inapp' ? ' (in-app)' : ''}` : 'Notification'}</td>
            <td><Pill tone={["active", "approved", "live", "sent", "sending"].includes(r.status) ? "green" : ["pending", "in_review", "paused", "on_hold", "scheduled"].includes(r.status) ? "amber" : "gray"}>{r.status}</Pill></td>
            <td>{r.system === 'notify' ? `${n(r.targeted)} targeted` : n(r.impressions)}</td><td>{n(r.uniqueReach)}</td><td>{n(r.clicks)}</td><td>{pct(r.ctr)}</td>
            <td>{r.system === 'promotion' ? `${n(r.dismissals)} / ${n(r.skips)}` : '—'}</td><td>{r.watchSec ? `${Math.floor(r.watchSec / 60)}m ${r.watchSec % 60}s` : '—'}</td><td>{inr(r.revenue)}</td></tr>)}</tbody>
        </table></div> : <p className="muted small">No campaigns match.</p>}
      </Card>
      <Card title="How these numbers are counted">
        <ul className="small">{Object.entries(o.definitions).map(([k, v]) => <li key={k}><b>{DEF[k]?.[0] ?? keyInWords(k)}</b>: {DEF[k]?.[1] ?? v}</li>)}</ul>
      </Card>
    </div>
  );
}
