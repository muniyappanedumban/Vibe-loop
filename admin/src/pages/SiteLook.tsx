/* C/79 Banner, extra menu and footer links, footer note and search details of each website. Empty = the website as it was built.
   GET /admin/site-look, PUT /admin/site-look/{site}. The menu, the legal links and the credit can't be removed here. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type L = { text: string; link: string };
/** R160: landing pages staff may hide (backend/app/site_look.py Look.hidePages). */
const LANDING_PAGES: [string, string][] = [['features', 'Features'], ['products', 'Our other apps'], ['creators', 'Creators'], ['business', 'Business'], ['advertisers', 'Advertisers'], ['about', 'About']];
type Look = { banner: { text: string; link: string; until: number | null }; header: L[]; footer: L[]; note: string; title: string; description: string; hideFromSearch: boolean; hidePages?: string[] };
const PATH = '/admin/site-look';
const NAMES: Record<string, string> = { pages: 'Public profile, post and help pages', landing: 'Public website', webapp: 'User web app', adsPortal: 'Ads Manager website' };
const day = (t: number | null) => (t ? new Date(t + 19_800_000 - 1).toISOString().slice(0, 10) : '');      // the last day it is shown, India time

function Links({ name, rows, max, set }: { name: string; rows: L[]; max: number; set: (r: L[]) => void }) {
  return <div><b>{name}</b>{rows.map((r, i) => <span key={i} className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
    <input aria-label={`${name} ${i + 1}: words`} placeholder="Words" value={r.text} maxLength={30} onChange={e => set(rows.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
    <input aria-label={`${name} ${i + 1}: link`} placeholder="/help or https://…" value={r.link} maxLength={300} onChange={e => set(rows.map((x, j) => (j === i ? { ...x, link: e.target.value } : x)))} />
    <button className="btn sm ghost" aria-label={`Remove ${name} ${i + 1}`} onClick={() => set(rows.filter((_, j) => j !== i))}>Remove</button></span>)}
    <button className="btn sm ghost" disabled={rows.length >= max} onClick={() => set([...rows, { text: '', link: '' }])}>Add a link</button></div>;
}

export function SiteLook() {
  const { Card } = KIT;
  const [all, setAll] = useState<Record<string, Look> | null>(null); const [site, setSite] = useState('pages'); const [v, setV] = useState<Look | null>(null);
  const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setAll(await api<Record<string, Look>>(PATH)); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]); useEffect(() => { setV(all ? all[site] : null); }, [all, site]);
  if (!all || !v) return <Card title="Header, footer and search details"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const up = (x: Partial<Look>) => setV({ ...v, ...x }); const was = all[site]; const changed = JSON.stringify(v) !== JSON.stringify(was);
  const save = async () => { setBusy(true); setMsg(null);
    try { const now = await api<Look>(`${PATH}/${site}`, { method: 'PUT', body: { ...v, was, reason: reason.trim() } }); setAll({ ...all, [site]: now }); setReason(''); setMsg('Saved. Visitors see it within a minute or so.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Header, footer and search details">
    <p className="muted small">Adds to a website; its own menu, the legal links and the credit always stay. Leave a field empty to keep what the website has.</p>
    <label className="small">Website <select value={site} disabled={busy} onChange={e => { setSite(e.target.value); setMsg(null); }}>{Object.keys(all).map(k => <option key={k} value={k}>{NAMES[k] ?? k}</option>)}</select></label>
    <div className="grid" style={{ gap: 12, marginTop: 12 }}>
      <div><b>Banner</b><span className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input aria-label="Banner words" placeholder="Words" value={v.banner.text} maxLength={160} style={{ width: 320 }} onChange={e => up({ banner: { ...v.banner, text: e.target.value } })} />
        <input aria-label="Banner link" placeholder="Link (optional)" value={v.banner.link} maxLength={300} onChange={e => up({ banner: { ...v.banner, link: e.target.value } })} />
        <label className="small">Last day <input type="date" value={day(v.banner.until)} onChange={e => up({ banner: { ...v.banner, until: e.target.value ? new Date(`${e.target.value}T00:00:00+05:30`).getTime() + 86_400_000 : null } })} /></label></span></div>
      <Links name="Extra menu links" rows={v.header} max={4} set={header => up({ header })} />
      <Links name="Extra footer links" rows={v.footer} max={8} set={footer => up({ footer })} />
      <label className="small">Footer note <input value={v.note} maxLength={200} style={{ width: 320 }} onChange={e => up({ note: e.target.value })} /></label>
      <label className="small">Title in search results <input value={v.title} maxLength={70} style={{ width: 320 }} onChange={e => up({ title: e.target.value })} /></label>
      <label className="small">Description in search results <textarea value={v.description} maxLength={300} rows={2} onChange={e => up({ description: e.target.value })} /></label>
      <label className="small"><input type="checkbox" checked={v.hideFromSearch} onChange={e => up({ hideFromSearch: e.target.checked })} /> Ask search engines not to list this website</label>
      {site === 'landing' ? <div><b>Pages shown</b> <span className="muted small">Legal, safety, help, contact and sign-in pages always stay.</span><span className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
        {LANDING_PAGES.map(([k, name]) => <label key={k} className="small"><input type="checkbox" checked={!(v.hidePages ?? []).includes(k)} onChange={e => up({ hidePages: e.target.checked ? (v.hidePages ?? []).filter(x => x !== k) : [...(v.hidePages ?? []), k] })} /> {name}</label>)}</span></div> : null}
    </div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 10, marginTop: 12 }}>
      <label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <button className="btn sm" disabled={busy || !changed || reason.trim().length < 5} onClick={save}>Save</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => { setMsg(null); load(); }}>Load again</button>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
