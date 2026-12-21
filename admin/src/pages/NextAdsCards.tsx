/* Next-phase ads and leads (backend next_ads.py, lead_plus.py). Switches webAds, weatherAds, regionalAdPacks, districtAds, budgetGuard,
   festivalBooster, footfallAds, electionSafe, leadPlus: all OFF, turned on in Feature centre (admin, per person, per state). */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

const SLOTS: [string, string][] = [['web_watch', 'Watch page'], ['web_trending', 'Trending page'], ['web_categories', 'Categories page'], ['web_communities', 'Communities page'], ['web_landing', 'Landing site']];
type Web = { slots: Record<string, boolean>; house: boolean; advertisers: boolean; on: boolean; counts: Record<string, Record<string, { impression?: number; click?: number }>> };

export function WebAdsCard({ can }: { can: boolean }) {
  const { Card, Toggle, Pill } = KIT; const r = useApi<Web>('/admin/ads/web'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const w = r.data; if (!w) return r.error ? <Card title="Ads on the website"><p className="note">{r.error}</p></Card> : null;
  const save = async (next: Partial<Web>, what: string) => { const reason = await noted(`Why: ${what}? (5 letters or more)`); if (reason === null) return; setBusy(true); setMsg(null);
    try { await api('/admin/ads/web', { method: 'PUT', body: { slots: w.slots, house: w.house, advertisers: w.advertisers, ...next, reason } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const sum = (s: string, k: 'impression' | 'click') => Object.values(w.counts).reduce((n, c) => n + (c[s]?.[k] ?? 0), 0);
  return <Card title="Ads on the website" extra={<Pill tone={w.on ? 'amber' : 'gray'}>{w.on ? 'Main switch on' : 'Main switch off (Feature centre: webAds)'}</Pill>}>
    <p className="muted small">Public website pages show house ads and campaigns that chose the website, marked Sponsored. Views and clicks are counted, never charged.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {SLOTS.map(([k, l]) => <div key={k} className="frow"><div className="grow"><b>{l}</b><small>{sum(k, 'impression')} views, {sum(k, 'click')} clicks</small></div>
      <Toggle disabled={busy || !can} label={l} on={!!w.slots[k]} onClick={() => void save({ slots: { ...w.slots, [k]: !w.slots[k] } }, `${l} ${w.slots[k] ? 'off' : 'on'}`)} /></div>)}
    <div className="frow"><div className="grow"><b>House ads</b><small>Staff ads from the Promotion Centre</small></div><Toggle disabled={busy || !can} label="House ads" on={w.house} onClick={() => void save({ house: !w.house }, 'house ads')} /></div>
    <div className="frow"><div className="grow"><b>Advertisers' campaigns</b><small>Only campaigns that chose these places</small></div><Toggle disabled={busy || !can} label="Advertisers" on={w.advertisers} onClick={() => void save({ advertisers: !w.advertisers }, 'advertiser ads')} /></div>
  </Card>;
}

type Next = { festivalFactor: number; weather: Record<string, string>; elections: { state: string; from: string; to: string; source: string }[]; packs: { id: string; name: string; states: string[]; langs: string[] }[] };
export function NextAdsCard({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<Next>('/admin/ads/next'); const [f, setF] = useState<string | null>(null); const [wx, setWx] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const n = r.data; if (!n) return r.error ? <Card title="Weather, festival and election rules"><p className="note">{r.error}</p></Card> : null;
  const wxNow = wx ?? Object.entries(n.weather).map(([s, v]) => `${s}=${v}`).join(', ');
  const save = async () => { const reason = await noted('Why change these ad rules? (5 letters or more)'); if (reason === null) return; setMsg(null);
    const weather = Object.fromEntries(wxNow.split(',').map(x => x.trim()).filter(Boolean).map(x => x.split('=').map(y => y.trim()) as [string, string]));
    try { await api('/admin/ads/next', { method: 'PUT', body: { elections: n.elections.map(e => ({ ...e, from: e.from, to: e.to })), packs: n.packs, weather, festivalFactor: Number(f ?? n.festivalFactor), reason } }); setF(null); setWx(null); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Weather, festival and election rules">
    <p className="muted small">Election quiet days: {n.elections.length ? n.elections.map(e => `${e.state} ${e.from} to ${e.to}`).join('; ') : 'none'}. Audience packs: {n.packs.map(p => p.name).join(', ') || 'none'}.</p>
    <label className="small" style={{ display: 'block' }}>Weather today by state (for example TN=rain, RJ=hot)<input style={{ width: '100%' }} disabled={!can} value={wxNow} onChange={e => setWx(e.target.value)} /></label>
    <label className="small" style={{ display: 'block' }}>Festival boost, 1.0 to 1.5<input type="number" step="0.1" min={1} max={1.5} disabled={!can} value={f ?? n.festivalFactor} onChange={e => setF(e.target.value)} /></label>
    <button className="btn sm" disabled={!can || (f === null && wx === null)} onClick={() => void save()}>Save</button>{msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

export function LeadPlusCard({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<{ exportsPerDay: number }>('/admin/leads/plus'); const d = useApi<{ items: { user: string; form?: string; rows?: number; at: number }[] }>('/admin/leads/downloads');
  const [v, setV] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  if (!r.data) return r.error ? <Card title="Lead downloads"><p className="note">{r.error}</p></Card> : null;
  const save = async () => { const reason = await noted('Why change the download limit? (5 letters or more)'); if (reason === null) return;
    try { await api('/admin/leads/plus', { method: 'PUT', body: { exportsPerDay: Number(v), reason } }); setV(null); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Lead downloads">
    <p className="muted small">Most lead downloads per person per day (0 = no limit). Every download is logged; the leads themselves are not shown here.</p>
    <div className="frow"><input type="number" min={0} max={1000} aria-label="Downloads per day" disabled={!can} value={v ?? r.data.exportsPerDay} onChange={e => setV(e.target.value)} />
      <button className="btn sm" disabled={!can || v === null} onClick={() => void save()}>Save</button></div>{msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><thead><tr><th>Who</th><th>Form</th><th>Rows</th><th>When</th></tr></thead><tbody>
      {(d.data?.items ?? []).slice(0, 50).map((x, i) => <tr key={i}><td>{x.user}</td><td>{x.form ?? ''}</td><td>{x.rows ?? ''}</td><td>{new Date(x.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td></tr>)}
    </tbody></table>{d.data && !d.data.items.length ? <p className="muted small">No downloads yet.</p> : null}
  </Card>;
}
