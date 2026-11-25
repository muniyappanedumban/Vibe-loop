/* Business intelligence (Mission Control): acquisition, engagement, creators, monetisation and the activation funnel
   from GET /admin/bi/overview. Read-only; needs analytics.read. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Day = { day: string; users?: number; posts?: number };
type Bi = { days: number; from: string; to: string; notes: string[];
  acquisition: { newUsers: number; totalUsers: number; perDay: Day[]; byCountry: { country: string; users: number }[] };
  engagement: { dau: number; wau: number; mau: number; stickiness: number };
  creators: { total: number; active: number; posts: number; postsPerDay: Day[]; top: { id: string; handle: string; name: string; posts: number }[] };
  monetisation: { payingUsers: number; gross: number; arppu: number; conversion: number; byProduct: Record<string, { orders: number; gross: number; payers: number }> };
  funnel: { step: string; users: number; pct: number }[] };

const n0 = (x: number) => x.toLocaleString();
const inr = (p: number) => '₹' + (p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const STEP: Record<string, string> = { new: 'New accounts', returned: 'Came back another day', posted: 'Posted a Drop', paid: 'Paid (tip, store or plan)' };
const PRODUCT: Record<string, string> = { tip: 'Props (tips)', product: 'Stash (store)', subscription: 'Backstage Pass / plans' };

function Bars({ pts, k }: { pts: Day[]; k: 'users' | 'posts' }) {
  const max = Math.max(1, ...pts.map(p => p[k] ?? 0)); const every = Math.max(1, Math.ceil(pts.length / 6)); const lbl = (d: string) => `${+d.slice(8)}/${+d.slice(5, 7)}`;
  return <div className="vbars" style={{ gap: pts.length > 14 ? 3 : 10 }}>{pts.map((p, i) => <div key={p.day} title={`${p.day}: ${p[k] ?? 0}`} style={{ minWidth: 0 }}><span className="num" style={{ fontSize: 10 }}>{pts.length > 14 ? '' : p[k] || ''}</span><i style={{ height: Math.max(2, ((p[k] ?? 0) / max) * 120) }} /><small style={{ whiteSpace: 'nowrap', fontSize: 10 }}>{i % every === 0 ? lbl(p.day) : ''}</small></div>)}</div>;
}

export function BiPage() {
  const { Gate, Card, Kpi, Bar } = KIT;
  const [days, setDays] = useState(30);
  const r = useApi<Bi>(`/admin/bi/overview?days=${days}`);
  return <>
    <div className="row" style={{ marginBottom: 12 }}><span className="muted">Window</span>{[7, 30, 90].map(d => <button key={d} className={'btn sm ' + (days === d ? 'ink' : 'ghost')} onClick={() => setDays(d)}>{d} days</button>)}</div>
    <Gate rs={[r]}>{() => { const d = r.data!; const top = Math.max(1, d.funnel[0]?.users ?? 1); const cmax = Math.max(1, ...d.acquisition.byCountry.map(c => c.users));
      return <>
        <div className="kpis">
          <Kpi label="New accounts" value={n0(d.acquisition.newUsers)} sub={`${n0(d.acquisition.totalUsers)} total`} />
          <Kpi label="Monthly active" value={n0(d.engagement.mau)} sub={`DAU ${n0(d.engagement.dau)} · stickiness ${Math.round(d.engagement.stickiness * 100)}%`} />
          <Kpi label="Active creators" value={n0(d.creators.active)} sub={`${n0(d.creators.posts)} Drops · ${n0(d.creators.total)} creator accounts`} />
          <Kpi label="Paying users" value={n0(d.monetisation.payingUsers)} sub={`ARPPU ${inr(d.monetisation.arppu)} · ${(d.monetisation.conversion * 100).toFixed(1)}% of new paid`} tone={d.monetisation.payingUsers ? 'good' : ''} />
        </div>
        <div className="grid g2">
          <Card title="New accounts per day"><Bars pts={d.acquisition.perDay} k="users" /></Card>
          <Card title="Drops posted per day"><Bars pts={d.creators.postsPerDay} k="posts" /></Card>
        </div>
        <div className="grid g2">
          <Card title={`Activation funnel · ${d.days} days`}>{d.funnel.map(s => <div key={s.step} className="frow"><span className="grow">{STEP[s.step] ?? s.step}</span><div style={{ width: 150 }}><Bar v={s.users} max={top} /></div><b>{n0(s.users)}</b><small className="muted"> {s.pct}%</small></div>)}</Card>
          <Card title="Where new accounts come from">{d.acquisition.byCountry.length ? d.acquisition.byCountry.slice(0, 10).map(c => <div key={c.country} className="frow"><span className="grow">{c.country === '—' ? 'Not set' : c.country}</span><div style={{ width: 150 }}><Bar v={c.users} max={cmax} /></div><b>{n0(c.users)}</b></div>) : <p className="empty">No new accounts in this window.</p>}</Card>
        </div>
        <div className="grid g2">
          <Card title="Revenue by product">{Object.keys(d.monetisation.byProduct).length ? <table><thead><tr><th>Product</th><th className="num">Orders</th><th className="num">Payers</th><th className="num">Gross</th></tr></thead><tbody>
            {Object.entries(d.monetisation.byProduct).map(([k, v]) => <tr key={k}><td>{PRODUCT[k] ?? k}</td><td className="num">{n0(v.orders)}</td><td className="num">{n0(v.payers)}</td><td className="num">{inr(v.gross)}</td></tr>)}</tbody></table> : <p className="empty">No live payments in this window.</p>}</Card>
          <Card title="Most active creators">{d.creators.top.length ? d.creators.top.map(c => <div key={c.id} className="frow"><span className="grow"><b>{c.name}</b> <small className="muted">{c.handle}</small></span><b>{n0(c.posts)}</b><small className="muted"> Drops</small></div>) : <p className="empty">No Drops in this window.</p>}</Card>
        </div>
        <ul className="note">{d.notes.map((n, i) => <li key={i}>{n}</li>)}<li>Window {d.from} → {d.to} (UTC).</li></ul>
      </>; }}</Gate>
  </>;
}
