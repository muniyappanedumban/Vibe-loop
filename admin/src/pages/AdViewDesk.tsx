// "Ad view limits" (owner 15 Dec, ads-for-people preview): how often one person sees an ad (once, per day, per week, for good), a pause
// after someone closes it, real counts per ad (shows, people, people who saw it more than once a day, clicks, closes, not interested,
// reports by reason, installs) and one person's seen history for support. Server: ad_view_rules.py, switch adViewRules (OFF: 404 here).
import { PersonBox } from './PersonBox';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { Off } from '../TurnOn';
import { whole } from '../adView';

type Rules = { settings: { weekCap: number; lifetimeCap: number; closeCoolH: number; formatDay?: Record<string, number> }; formats?: string[]; campaigns: Record<string, { mode: string; perDay?: number; perWeek?: number; lifetime?: number }> };
type Day = { day: string; shows: number; people: number; repeatPeople: number; clicks: number; closes: number; notInterested: number };
type Views = { name: string; people: number; reports: number; reportReasons: Record<string, number>; outcomes: { installs: number; leads: number }; days: Day[] };
type Seen = { events: { campaign: string; name: string | null; kind: string; at: number }[] };
const IST = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });

export function AdViewDesk() {
  const { Card, Pill } = KIT; const v = useApi<Rules>('/admin/ads/view-rules');
  const [msg, setMsg] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const [f, setF] = useState<Record<string, string>>({}), [cid, setCid] = useState(''), [mode, setMode] = useState('repeat');
  const [views, setViews] = useState<Views | null>(null), [uid, setUid] = useState(''), [seen, setSeen] = useState<Seen | null>(null);
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await fn(); setMsg('Done.'); v.reload(); } catch (e) { setMsg(e instanceof ApprovalPending ? e.message : `Not done: ${(e as Error).message}`); } finally { setBusy(false); } };
  if (v.error) return <Card title="Ad view limits"><Off r={v} title="Ad view limits" /></Card>;
  if (!v.data) return <Card title="Ad view limits"><p className="muted">Loading…</p></Card>;
  const s = v.data.settings, val = (k: 'weekCap' | 'lifetimeCap' | 'closeCoolH') => f[k] ?? String(s[k]);
  const field = (k: 'weekCap' | 'lifetimeCap' | 'closeCoolH', label: string, hint: string, max: number) => <div className="frow"><div className="grow"><b>{label}</b><small>{hint}</small></div>
    <input aria-label={label} inputMode="numeric" maxLength={5} style={{ width: 90 }} value={val(k)} onChange={e => setF(x => ({ ...x, [k]: e.target.value }))} data-max={max} /></div>;
  const bad = (['weekCap', 'lifetimeCap', 'closeCoolH'] as const).find(k => !whole(val(k), 0, k === 'closeCoolH' ? 2160 : k === 'weekCap' ? 1000 : 10000));
  const kindVal = (k: string) => f[`kind.${k}`] ?? String(s.formatDay?.[k] ?? 0), badKind = (v.data.formats ?? []).some(k => !whole(kindVal(k), 0, 1000));
  return <Card title="Ad view limits" extra={<Pill tone="gray">staff only · audited</Pill>}>
    {msg ? <p className="note" role="status"><b>{msg}</b></p> : null}
    <h4>For every ad</h4>
    <p className="muted small">The daily limit per ad stays in Ads controls. 0 = no limit.</p>
    {field('weekCap', 'Times one person sees an ad in 7 days', 'Counted over India days.', 1000)}
    {field('lifetimeCap', 'Times one person sees an ad, ever', 'For the whole campaign.', 10000)}
    {field('closeCoolH', 'Hours away after "Close for now"', 'Hide stays for good, as before.', 2160)}
    <button className="btn sm" disabled={busy || !!bad} onClick={() => void run(() => api('/admin/ads/view-rules', { method: 'PUT', body: { weekCap: Number(val('weekCap')), lifetimeCap: Number(val('lifetimeCap')), closeCoolH: Number(val('closeCoolH')) } }))}>Save</button>
    {bad ? <p className="muted small" role="alert">Whole numbers only.</p> : null}
    {v.data.formats?.length ? <details><summary>Ads of one kind a person sees in a day</summary>
      <p className="muted small">Counts every campaign of that kind. 0 = no limit.</p>
      {v.data.formats.map(k => <div key={k} className="frow"><div className="grow"><b>{k.replace(/_/g, ' ')}</b></div>
        <input aria-label={`${k.replace(/_/g, ' ')} ads a day`} inputMode="numeric" maxLength={4} style={{ width: 90 }} value={kindVal(k)} onChange={e => setF(x => ({ ...x, [`kind.${k}`]: e.target.value }))} /></div>)}
      <button className="btn sm" disabled={busy || badKind} onClick={() => void run(() => api('/admin/ads/view-rules', { method: 'PUT', body: { formatDay: Object.fromEntries((v.data!.formats ?? []).map(k => [k, Number(kindVal(k))])) } }))}>Save kinds</button>
      {badKind ? <p className="muted small" role="alert">Whole numbers only.</p> : null}</details> : null}
    <h4>One ad</h4>
    <div className="frow"><input aria-label="Campaign id" placeholder="Campaign id" value={cid} onChange={e => setCid(e.target.value.trim())} />
      <select aria-label="How often" value={mode} onChange={e => setMode(e.target.value)}><option value="repeat">Can repeat</option><option value="once">Once per person</option></select>
      <input aria-label="Per day" placeholder="Per day" inputMode="numeric" style={{ width: 80 }} value={f.perDay ?? ''} onChange={e => setF(x => ({ ...x, perDay: e.target.value }))} />
      <input aria-label="Per week" placeholder="Per week" inputMode="numeric" style={{ width: 80 }} value={f.perWeek ?? ''} onChange={e => setF(x => ({ ...x, perWeek: e.target.value }))} />
      <button className="btn sm" disabled={busy || !cid} onClick={() => void run(() => api(`/admin/ads/view-rules/${encodeURIComponent(cid)}`, { method: 'PUT', body: { mode, ...(f.perDay ? { perDay: Number(f.perDay) } : {}), ...(f.perWeek ? { perWeek: Number(f.perWeek) } : {}) } }))}>Set rule</button>
      <button className="btn sm ghost" disabled={busy || !cid} onClick={() => void run(async () => setViews(await api<Views>(`/admin/ads/views/${encodeURIComponent(cid)}?days=14`)))}>Show counts</button></div>
    {views ? <><p className="small"><b>{views.name}</b>: {views.people} people saw it · {views.outcomes.installs} installs · {views.outcomes.leads} leads · {views.reports} reports{Object.keys(views.reportReasons).length ? ` (${Object.entries(views.reportReasons).map(([k, n]) => `${k === 'null' ? 'no reason' : k} ${n}`).join(', ')})` : ''}</p>
      <div className="table-wrap"><table><thead><tr><th scope="col">Day</th><th scope="col">Shows</th><th scope="col">People</th><th scope="col">Saw it again</th><th scope="col">Clicks</th><th scope="col">Closed</th><th scope="col">Not interested</th></tr></thead>
        <tbody>{views.days.map(d => <tr key={d.day}><td>{d.day}</td><td>{d.shows}</td><td>{d.people}</td><td>{d.repeatPeople}</td><td>{d.clicks}</td><td>{d.closes}</td><td>{d.notInterested}</td></tr>)}</tbody></table></div></> : null}
    {Object.keys(v.data.campaigns).length ? <p className="muted small">Ads with their own rule: {Object.entries(v.data.campaigns).map(([k, r]) => `${k} (${r.mode === 'once' ? 'once' : [r.perDay && `${r.perDay}/day`, r.perWeek && `${r.perWeek}/week`].filter(Boolean).join(', ') || 'repeat'})`).join(' · ')}</p> : null}
    <h4>One person's seen history</h4>
    <div className="frow"><PersonBox aria-label="Person id" placeholder="Name, @name or ID" value={uid} onChange={e => setUid(e.target.value)} />
      <button className="btn sm ghost" disabled={busy || !uid} onClick={() => void run(async () => setSeen(await api<Seen>(`/admin/ads/seen/${encodeURIComponent(uid)}`)))}>Show</button></div>
    {seen ? (seen.events.length ? <ul className="small">{seen.events.map((e, i) => <li key={i}>{IST(e.at)} · {e.kind} · {e.name ?? e.campaign}</li>)}</ul> : <p className="muted small">No ad events for this person.</p>) : null}
  </Card>;
}
