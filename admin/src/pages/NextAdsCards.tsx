/* Next-phase ads and leads (backend next_ads.py, lead_plus.py). Switches webAds, weatherAds, regionalAdPacks, districtAds, budgetGuard,
   festivalBooster, footfallAds, electionSafe, leadPlus: all OFF, turned on in Feature centre (admin, per person, per state). */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { codeWord } from '../plainWords';

const SLOTS: [string, string][] = [['web_watch', 'Watch page'], ['web_trending', 'Trending page'], ['web_categories', 'Categories page'], ['web_communities', 'Communities page'], ['web_landing', 'Landing site']];
type Web = { slots: Record<string, boolean>; house: boolean; advertisers: boolean; on: boolean; counts: Record<string, Record<string, { impression?: number; click?: number }>> };

export function WebAdsCard({ can }: { can: boolean }) {
  const { Card, Toggle, Pill } = KIT; const r = useApi<Web>('/admin/ads/web'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const w = r.data; if (!w) return r.error ? <Card title="Ads on the website"><Off r={r} /></Card> : null;
  const save = async (next: Partial<Web>, what: string) => { const reason = await noted(`Why: ${what}? (5 letters or more)`); if (reason === null) return; setBusy(true); setMsg(null);
    try { await api('/admin/ads/web', { method: 'PUT', body: { slots: w.slots, house: w.house, advertisers: w.advertisers, ...next, reason } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const sum = (s: string, k: 'impression' | 'click') => Object.values(w.counts).reduce((n, c) => n + (c[s]?.[k] ?? 0), 0);
  return <Card title="Ads on the website" extra={<Pill tone={w.on ? 'amber' : 'gray'}>{w.on ? 'Main switch on' : 'Main switch off'}</Pill>}>{w.on ? null : <SwitchHere k="webAds" />}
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
  const n = r.data; if (!n) return r.error ? <Card title="Weather, festival and election rules"><Off r={r} /></Card> : null;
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
  if (!r.data) return r.error ? <Card title="Lead downloads"><Off r={r} /></Card> : null;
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

type Plus = { matches: { name: string; from: number; to: number }[]; matchFactor: number; salaryFactor: number; webPrices: Record<string, number> };
type Gift = { id: string; from: string; to: string; amount: number; note: string; status: string; at: number };
const ist = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
/** ads_plus.py: big-match times, match and salary-week factors, website slot prices (stored only), and gifts of ad balance waiting for finance. */
export function AdsPlusCard({ can, money }: { can: boolean; money: boolean }) {
  const { Card } = KIT; const r = useApi<Plus>('/admin/ads/plus'); const g = useApi<{ items: Gift[] }>(money ? '/admin/ads/gifts' : null);
  const [name, setName] = useState(''); const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const p = r.data; if (!p) return r.error ? <Card title="Matches, salary week, website prices, gifts"><Off r={r} /></Card> : null;
  const put = async (next: Partial<Plus>, what: string) => { const reason = await noted(`Why: ${what}? (5 letters or more)`); if (reason === null) return;
    try { await api('/admin/ads/plus', { method: 'PUT', body: { ...p, ...next, reason } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  const decide = async (id: string, yes: boolean) => { const reason = await noted(yes ? 'Why approve this gift?' : 'Why refuse this gift?'); if (reason === null) return;
    try { await api(`/admin/ads/gifts/${encodeURIComponent(id)}`, { method: 'POST', body: { yes, reason } }); g.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Matches, salary week, website prices, gifts">
    <p className="muted small">Each part has its own switch, and all of them start off.</p>
    <h4>Big matches (India time)</h4>
    {p.matches.map((m, i) => <div key={i} className="frow"><div className="grow"><b>{m.name}</b><small>{ist(m.from)} to {ist(m.to)}</small></div>
      <button className="btn sm ghost" disabled={!can} onClick={() => void put({ matches: p.matches.filter((_, j) => j !== i) }, `remove ${m.name}`)}>Remove</button></div>)}
    <div className="frow"><input aria-label="Match name" placeholder="Match name" value={name} onChange={e => setName(e.target.value)} /><input type="datetime-local" aria-label="Starts" value={from} onChange={e => setFrom(e.target.value)} /><input type="datetime-local" aria-label="Ends" value={to} onChange={e => setTo(e.target.value)} />
      <button className="btn sm" disabled={!can || name.trim().length < 2 || !from || !to} onClick={() => void put({ matches: [...p.matches, { name: name.trim(), from: Date.parse(from + ':00+05:30'), to: Date.parse(to + ':00+05:30') }] }, `add ${name}`).then(() => { setName(''); setFrom(''); setTo(''); })}>Add</button></div>
    <div className="frow"><div className="grow"><b>Show more during a match</b><small>1.0 to 1.5</small></div><input type="number" step="0.1" min={1} max={1.5} disabled={!can} aria-label="Show more during a match" defaultValue={p.matchFactor} onBlur={e => Number(e.target.value) !== p.matchFactor && void put({ matchFactor: Number(e.target.value) }, 'match factor')} /></div>
    <div className="frow"><div className="grow"><b>Show more in salary week</b><small>1.0 to 1.5</small></div><input type="number" step="0.1" min={1} max={1.5} disabled={!can} aria-label="Show more in salary week" defaultValue={p.salaryFactor} onBlur={e => Number(e.target.value) !== p.salaryFactor && void put({ salaryFactor: Number(e.target.value) }, 'salary factor')} /></div>
    <h4 className="mt">Website slot prices, rupees per 1000 views (kept for later; website ads are not charged now)</h4>
    {SLOTS.map(([k, l]) => <div key={k} className="frow"><div className="grow"><b>{l}</b></div><input type="number" min={0} disabled={!can} aria-label={l} defaultValue={(p.webPrices[k] ?? 0) / 100} onBlur={e => { const v = Math.round(Number(e.target.value) * 100); if (v !== (p.webPrices[k] ?? 0)) void put({ webPrices: { ...p.webPrices, [k]: v } }, `${l} price`); }} /></div>)}
    {money ? <><h4 className="mt">Gifts of ad balance</h4>
      {(g.data?.items ?? []).map(x => <div key={x.id} className="frow"><div className="grow"><b>₹{(x.amount / 100).toLocaleString('en-IN')}</b><small>{x.from} to {x.to} · {ist(x.at)} · {codeWord(x.status)}</small></div>
        {x.status === 'waiting' ? <><button className="btn sm" onClick={() => void decide(x.id, true)}>Approve</button><button className="btn sm ghost" onClick={() => void decide(x.id, false)}>Refuse</button></> : null}</div>)}
      {g.data && !g.data.items.length ? <p className="muted small">No gifts asked.</p> : null}</> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

/** leads_next.py: after how many hours a new lead counts as waiting (leadWaiting, OFF). */
export function LeadsNextCard({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<{ waitHours: number }>('/admin/leads/next'); const [msg, setMsg] = useState<string | null>(null);
  if (!r.data) return r.error ? <Card title="Leads waiting"><Off r={r} /></Card> : null;
  return <Card title="Leads waiting"><p className="muted small">A lead still new after this many hours shows as waiting to the business (1 to 72).</p> <SwitchHere k={['leadCallback', 'leadWaiting', 'leadQuote', 'leadBoard', 'leadLeague', 'leadConsent', 'leadFestival', 'leadCostAlert']} />
    <input type="number" min={1} max={72} aria-label="Hours" disabled={!can} defaultValue={r.data.waitHours} onBlur={async e => { const v = Number(e.target.value); if (v === r.data!.waitHours) return; const reason = await noted('Why change the waiting hours? (5 letters or more)'); if (reason === null) return;
      try { await api('/admin/leads/next', { method: 'PUT', body: { waitHours: v, reason } }); setMsg('Saved successfully.'); r.reload(); } catch (x) { setMsg((x as Error).message); } }} />
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

type Mk = { keys: string[]; names?: Record<string, string>; limitKeys?: string[]; on: Record<string, boolean>; matrix: Record<string, { cities: string[]; plans: string[]; placements: string[] }>; caps: Record<string, number>; fees: Record<string, number> };
/** marketing_plus.py: each part's switch state (turned on in Feature centre, per person and state there), and here its cities, plans,
    placements (empty = all), a budget cap and a fee. The ads emergency stop still stops all of it. */
export function MarketingCard({ can }: { can: boolean }) {
  const { Card, Pill } = KIT; const r = useApi<Mk>('/admin/marketing'); const [msg, setMsg] = useState<string | null>(null);
  const m = r.data; if (!m) return r.error ? <Card title="Performance marketing"><Off r={r} /></Card> : null;
  const nm = (k: string) => m.names?.[k] ?? codeWord(k); const list = (s: string) => s.split(',').map(x => x.trim()).filter(Boolean);
  const save = async (k: string, field: 'cities' | 'plans' | 'placements' | 'cap' | 'fee', v: string) => {
    const reason = await noted(`Why change ${field} of “${nm(k)}”? (5 letters or more)`); if (reason === null) return;
    const matrix = { ...m.matrix }, caps = { ...m.caps }, fees = { ...m.fees };
    if (field === 'cap') caps[k] = Math.round(Number(v) * 100); else if (field === 'fee') fees[k] = Math.round(Number(v)); else matrix[k] = Object.assign({ cities: [], plans: [], placements: [] }, matrix[k], { [field]: list(v) });
    try { await api('/admin/marketing', { method: 'PUT', body: { matrix, caps, fees, reason } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Performance marketing"><p className="muted small">Empty = everywhere. Caps in rupees; fees in basis points (100 = 1%). Numbers shown to businesses come from stored events only.</p>
    <div className="scroll"><table className="tbl"><thead><tr><th>Part</th><th>Switch</th><th>Cities (districts)</th><th>Plans</th><th>Placements</th><th>Cap ₹</th><th>Fee bps</th></tr></thead><tbody>
      {m.keys.map(k => { const x = m.matrix[k] ?? { cities: [], plans: [], placements: [] }; const cell = (f: 'cities' | 'plans' | 'placements') => <input aria-label={`${nm(k)} ${f}`} disabled={!can} defaultValue={x[f].join(', ')} onBlur={e => e.target.value !== x[f].join(', ') && void save(k, f, e.target.value)} />;
        return <tr key={k}><td>{nm(k)}</td><td><Pill tone={m.on[k] ? 'amber' : 'gray'}>{m.on[k] ? 'on' : 'off'}</Pill></td><td>{cell('cities')}</td><td>{cell('plans')}</td><td>{cell('placements')}</td>
          {m.limitKeys && !m.limitKeys.includes(k) ? <td colSpan={2} className="muted small">Spends nothing</td> : <><td><input type="number" min={0} aria-label={`${nm(k)} cap`} disabled={!can} defaultValue={(m.caps[k] ?? 0) / 100} onBlur={e => Number(e.target.value) * 100 !== (m.caps[k] ?? 0) && void save(k, 'cap', e.target.value)} /></td>
          <td><input type="number" min={0} max={10000} aria-label={`${nm(k)} fee`} disabled={!can} defaultValue={m.fees[k] ?? 0} onBlur={e => Number(e.target.value) !== (m.fees[k] ?? 0) && void save(k, 'fee', e.target.value)} /></td></>}</tr>; })}
    </tbody></table></div>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

/** Business tips for each month (backend biz_kit.py, switch bizSeasonTips OFF). One tip per line. */
export function SeasonTipsCard({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<{ months: Record<string, string[]> }>('/admin/biz/season-tips'); const [edit, setEdit] = useState<Record<string, string> | null>(null); const [msg, setMsg] = useState<string | null>(null);
  if (!r.data) return r.error ? <Card title="Business tips by month"><Off r={r} /></Card> : null;
  const v = edit ?? Object.fromEntries(Array.from({ length: 12 }, (_, i) => [String(i + 1), (r.data!.months[String(i + 1)] ?? []).join('\n')]));
  const save = async () => { setMsg(null); try { await api('/admin/biz/season-tips', { method: 'PUT', body: { months: Object.fromEntries(Object.entries(v).map(([k, s]) => [k, s.split('\n').map(x => x.trim()).filter(Boolean)])) } }); setMsg('Saved successfully.'); setEdit(null); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  const names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return <Card title="Business tips by month"><p className="muted small">Shown to businesses in that month. One tip per line, up to 20.</p><SwitchHere k="bizSeasonTips" />
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 8 }}>{names.map((n, i) => <label key={n} className="small">{n}<textarea rows={3} disabled={!can} value={v[String(i + 1)]} onChange={e => setEdit({ ...v, [String(i + 1)]: e.target.value })} style={{ width: '100%' }} /></label>)}</div>
    {can ? <button className="btn" disabled={!edit} onClick={save}>Save</button> : null}{msg ? <p className="note">{msg}</p> : null}</Card>;
}
