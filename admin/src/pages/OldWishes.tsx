/* Two desks for old wishes of 25 Nov (release 23, both switches OFF): ad bundles (backend ad_bundles.py, adBundles) and Hoods with a sponsor (hood_sponsor.py, hoodSponsor). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Bundle = { name: string; line: string; placements: string[]; days: number; price: number | null; on: boolean };
type Row = Omit<Bundle, 'price' | 'days'> & { price: string; days: string };
const PLACE: Record<string, string> = { feed: 'Glow stream', explore: 'Roam', search: 'Search', flicks: 'Between videos', blinks: 'Between stories', hush_inbox: 'Hush chat list', hush_moods: 'Hush Moods', hush_channels: 'Hush Channels', hush_directory: 'Hush business directory' };
export function AdBundles() {
  const { Card } = KIT; const d = useApi<{ items: Bundle[]; seen: number; places: string[] }>('/admin/ads/bundles'); const [rows, setRows] = useState<Row[] | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { if (d.data) setRows(d.data.items.map(b => ({ ...b, price: b.price == null ? '' : String(b.price / 100), days: String(b.days) }))); }, [d.data]);
  if (d.error) return <Card title="Ad bundles"><Off r={d} /></Card>;
  if (!rows || !d.data) return null;
  const put = (i: number, p: Partial<Row>) => setRows(rows.map((r, n) => (n === i ? { ...r, ...p } : r)));
  const bad = rows.find(r => r.name.trim().length < 2 || !r.placements.length || !/^[1-9]\d{0,2}$/.test(r.days) || Number(r.days) > 365 || (r.price !== '' && !/^[1-9]\d{0,6}$/.test(r.price)) || (r.on && !r.price));
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/ads/bundles', { method: 'PUT', body: { seen: d.data!.seen, items: rows.map(r => ({ ...r, name: r.name.trim(), line: r.line.trim(), days: Number(r.days), price: r.price ? Number(r.price) * 100 : null })) } }); setMsg('Saved successfully.'); d.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Ad bundles">
    <p className="muted small">Several places, some days and one price. The business picks one in the campaign form; the price is the whole budget of that campaign. Shown only while the switch “Ad bundles” is on, the price is filled in and all its places are open.</p>
    {rows.map((r, i) => <div key={i} style={{ marginBottom: 14 }}><div className="row wrap"><input aria-label="Name" placeholder="Name" maxLength={60} value={r.name} onChange={e => put(i, { name: e.target.value })} /><input aria-label="One line" placeholder="One line" maxLength={140} value={r.line} onChange={e => put(i, { line: e.target.value })} />
      <input aria-label="Days" placeholder="Days" inputMode="numeric" style={{ width: 80 }} value={r.days} onChange={e => put(i, { days: e.target.value })} /><input aria-label="Price in rupees" placeholder="Price ₹" inputMode="numeric" style={{ width: 110 }} value={r.price} onChange={e => put(i, { price: e.target.value })} />
      <label className="small"><input type="checkbox" checked={r.on} onChange={e => put(i, { on: e.target.checked })} /> On</label><button className="btn sm ghost" onClick={() => setRows(rows.filter((_, n) => n !== i))}>Remove</button></div>
      <div className="row wrap">{d.data!.places.map(p => <label key={p} className="small"><input type="checkbox" checked={r.placements.includes(p)} onChange={e => put(i, { placements: e.target.checked ? [...r.placements, p] : r.placements.filter(x => x !== p) })} /> {PLACE[p] ?? p}</label>)}</div></div>)}
    <div className="row"><button className="btn sm ghost" onClick={() => setRows([...rows, { name: '', line: '', placements: ['feed'], days: '7', price: '', on: false }])}>Add a bundle</button><button className="btn sm" disabled={busy || !!bad} onClick={() => void save()}>Save</button></div>
    {bad ? <p className="small" role="alert">Each bundle needs a name, a place and 1 to 365 days. One that is on needs a price in whole rupees.</p> : null}{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

type Ask = { town: string; hood: string; id: string; name: string; words: string; url: string | null; days: number; at: number; until: number | null; state: 'asked' | 'accepted' | 'live' };
const STATE = { asked: 'Waits for the owner', accepted: 'The owner said yes. Your turn', live: 'Running' };
export function HoodSponsors() {
  const { Card } = KIT; const first = useUrgentFirst('sponsors'); const d = useApi<{ items: Ask[] }>('/admin/hood-sponsors'); const [why, setWhy] = useState<Record<string, string>>({}); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (d.error) return <Card title="Hoods with a sponsor"><Off r={d} /></Card>;
  const act = async (a: Ask, yes: boolean) => { const k = `${a.town}:${a.id}`; setBusy(true); setMsg(''); try { await api(`/admin/hood-sponsors/${encodeURIComponent(a.town)}/${encodeURIComponent(a.id)}`, { method: 'POST', body: { yes, at: a.at, reason: (why[k] ?? '').trim() } }); setMsg('Saved. Both were told.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); d.reload(); } };
  return <Card title="Hoods with a sponsor"><p className="muted small">A checked business asks, the Hood’s owner says yes, then you. Look at the words and open the link before you say yes. Nothing is paid here.</p>
    {!d.data ? <p className="loading">Loading…</p> : !d.data.items.length ? <p className="muted">Nobody is waiting.</p> : first(d.data.items, a => a.state === 'accepted' && `${a.town}:${a.id}`).map(a => { const k = `${a.town}:${a.id}`, short = (why[k] ?? '').trim().length < 5; return <div key={k} style={{ marginBottom: 14 }}>
      <b>{a.name}</b> for <b>{a.hood}</b>, {a.days} days. {STATE[a.state]}{a.until ? ` until ${new Date(a.until).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}` : ''}{a.state === 'accepted' ? <WorkLine q="sponsors" id={k} at={a.at} label={`${a.name} for ${a.hood}`} /> : null}<p>{a.words}{a.url ? <> · <a href={a.url} target="_blank" rel="noopener noreferrer">{a.url}</a></> : null}</p>
      <div className="row wrap"><input aria-label="Reason" placeholder="Reason (they see it when you say no)" maxLength={300} value={why[k] ?? ''} onChange={e => setWhy({ ...why, [k]: e.target.value })} />
        {a.state === 'accepted' ? <button className="btn sm" disabled={busy || short} onClick={() => void act(a, true)}>Yes, start it</button> : null}<button className="btn sm danger" disabled={busy || short} onClick={() => void act(a, false)}>{a.state === 'live' ? 'Stop it' : 'No'}</button></div></div>; })}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
