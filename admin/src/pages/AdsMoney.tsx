// Ads money for staff (release 23; server: ads_money.py): totals per business and campaign, spending that jumped, limits on one advertiser.
// Each part has its own switch and is hidden while it is OFF (the server answers 404).
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { Off, Quiet  } from '../TurnOn';
import { exportLater } from './ExportTray';
import { whole } from '../adView';

type Row = { id: string; name?: string; business: string; status?: string; campaigns?: number; left?: number; free?: boolean; impressions: number; clicks: number; views: number; invalid: number; spent: number; refunds: number; ctr: number | null; cpc: number | null; cpm: number | null };
type Totals = { from: string; to: string; advertisers: Row[]; campaigns: Row[]; how: string };
type Jumps = { rule: { times: number; minPaise: number }; items: { advertiserId: string; business: string; today: number; usual: number; at: number }[]; odd: { userId: string; handle: string; events: number; refused: number }[] };
type Limits = { campaigns: boolean; topups: boolean; wallet: boolean; reason: string | null; by: string | null };
const inr = (p: number | null | undefined) => p == null ? '–' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const IST = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
const said = (e: unknown) => e instanceof ApprovalPending ? e.message : `Not done: ${(e as Error).message}`;

function TotalsCard({ write }: { write: boolean }) {
  const { Card } = KIT; const [days, setDays] = useState(7), [by, setBy] = useState<'advertisers' | 'campaigns'>('advertisers'), [msg, setMsg] = useState('');
  const q = useApi<Totals>(`/admin/ads/totals?days=${days}`); if (q.error || !q.data) return <Quiet r={q} title="Ads totals" />;
  const rows = q.data[by];
  return <Card title="Ads totals">
    <div className="row wrap"><select aria-label="Days" value={days} onChange={e => setDays(+e.target.value)}><option value={1}>Today</option><option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option></select>
      <select aria-label="Compare" value={by} onChange={e => setBy(e.target.value as typeof by)}><option value="advertisers">By business</option><option value="campaigns">By campaign</option></select>
      {write ? <button className="btn sm ghost" onClick={() => void exportLater(`/admin/ads/totals.csv?days=${days}`, `ads-${days}-days.csv`).catch(e => setMsg(said(e)))}>Download</button> : null}</div>
    {msg ? <p role="alert">{msg}</p> : null}<p className="muted small">{q.data.from} to {q.data.to}. {q.data.how}</p>
    {rows.length ? <div className="table-wrap"><table><thead><tr>{['Business', by === 'campaigns' ? 'Campaign' : 'Campaigns', 'Shows', 'Clicks', 'Click rate', 'Refused', 'Spent', 'Refunds', 'Per click', 'Per 1,000 shows', ...(by === 'campaigns' ? ['Budget left'] : [])].map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map(r => <tr key={r.id}><td>{r.business || r.id}</td><td>{by === 'campaigns' ? `${r.name} (${r.free ? 'free ad, ' : ''}${r.status})` : r.campaigns}</td><td>{r.impressions}</td><td>{r.clicks}</td><td>{r.ctr == null ? '–' : `${(r.ctr * 100).toFixed(2)}%`}</td><td>{r.invalid}</td><td>{r.free ? 'Free' : inr(r.spent)}</td><td>{inr(r.refunds)}</td><td>{inr(r.free ? null : r.cpc)}</td><td>{inr(r.free ? null : r.cpm)}</td>{by === 'campaigns' ? <td>{inr(r.left)}</td> : null}</tr>)}</tbody></table></div> : <p className="muted">No ads were shown in these days.</p>}
  </Card>;
}

function JumpsCard({ write }: { write: boolean }) {
  const { Card } = KIT; const q = useApi<Jumps>('/admin/ads/spend-jumps'); const [f, setF] = useState<{ times?: string; min?: string }>({}), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  if (q.error || !q.data) return <Quiet r={q} title="Spending that jumped" />;
  const times = f.times ?? String(q.data.rule.times), min = f.min ?? String(q.data.rule.minPaise / 100); const ok = whole(times, 2, 50) && whole(min, 0, 1_000_000);
  const save = async () => { setBusy(true); try { await api('/admin/ads/spend-jumps', { method: 'PUT', body: { times: +times, minPaise: +min * 100 } }); setMsg('Saved successfully.'); setF({}); q.reload(); } catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  return <Card title="Spending that jumped">
    <p className="muted small">A business gets one notice a day when today's ad spending passes this many times its usual day (the seven days before).</p>
    <div className="row wrap"><label className="small">Times the usual day <input inputMode="numeric" style={{ width: 70 }} value={times} disabled={!write} onChange={e => setF({ ...f, times: e.target.value })} /></label>
      <label className="small">Only from (₹ a day) <input inputMode="numeric" style={{ width: 100 }} value={min} disabled={!write} onChange={e => setF({ ...f, min: e.target.value })} /></label>
      {write ? <button className="btn sm" disabled={busy || !ok} onClick={() => void save()}>Save</button> : null}</div>
    {!ok ? <p className="small" role="alert">Times: 2 to 50. Amount: a whole number of rupees.</p> : null}{msg ? <p role="status">{msg}</p> : null}
    {q.data.items.length ? <ul className="small">{q.data.items.map(i => <li key={`${i.advertiserId}${i.at}`}>{IST(i.at)} · {i.business || i.advertiserId}: {inr(i.today)} today, usual day {inr(i.usual)}</li>)}</ul> : <p className="muted small">No jumps in the last 60 days.</p>}
    {q.data.odd.length ? <><h4>Accounts with unusually many ad taps today</h4><ul className="small">{q.data.odd.map(o => <li key={o.userId}>{o.handle} ({o.userId}): {o.events} taps, {o.refused} refused and not charged</li>)}</ul></> : null}
  </Card>;
}

const PARTS: ['campaigns' | 'topups' | 'wallet', string][] = [['campaigns', 'No new campaigns'], ['topups', 'No top-ups'], ['wallet', 'Wallet on hold (ads stop)']];
function LimitsCard({ write }: { write: boolean }) {
  const { Card } = KIT; const advs = useApi<{ id: string; businessName: string }[]>('/admin/advertisers'); const [id, setId] = useState(''), [v, setV] = useState<Limits | null>(null), [why, setWhy] = useState(''), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  const open = async (x: string) => { setId(x); setV(null); setMsg(''); setWhy(''); if (x) try { setV(await api<Limits>(`/admin/advertisers/${encodeURIComponent(x)}/limits`)); } catch (e) { setMsg(said(e)); } };
  const save = async () => { if (!v) return; setBusy(true); try { setV(await api<Limits>(`/admin/advertisers/${encodeURIComponent(id)}/limits`, { method: 'PUT', body: { campaigns: v.campaigns, topups: v.topups, wallet: v.wallet, reason: why.trim() } })); setMsg('Saved. The business was told.'); setWhy(''); } catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  if (!advs.data) return advs.error ? <Off r={advs} /> : <p className="muted" role="status">Loading…</p>;
  return <Card title="Limits on one advertiser">
    <select aria-label="Business" value={id} onChange={e => void open(e.target.value)}><option value="">Choose a business</option>{advs.data.map(a => <option key={a.id} value={a.id}>{a.businessName}</option>)}</select>
    {v ? <>{PARTS.map(([k, l]) => <label key={k} className="frow"><input type="checkbox" checked={v[k]} disabled={!write} onChange={e => setV({ ...v, [k]: e.target.checked })} /> {l}</label>)}
      {v.reason ? <p className="muted small">Last reason: {v.reason} ({v.by})</p> : null}
      {write ? <div className="row wrap"><input aria-label="Reason" placeholder="Reason (staff only)" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || why.trim().length < 5} onClick={() => void save()}>Save</button></div> : null}</> : null}
    {msg ? <p role="status">{msg}</p> : null}
  </Card>;
}

export function AdsMoney({ write }: { write: boolean }) {
  const lim = useApi<Limits>('/admin/advertisers/none/limits');      // answers only while the switch is on
  return <><TotalsCard write={write} /><JumpsCard write={write} />{lim.data ? <LimitsCard write={write} /> : null}</>;
}
