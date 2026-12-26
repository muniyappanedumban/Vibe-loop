/* Local guide and road reports (the switches are in the list on the same page). A line is shown to people only after somebody opened its source and pressed "Checked today".
   GET /admin/travel/local, /local/area · PUT /admin/travel/local · POST /admin/travel/local/do, /starter · GET /admin/travel/road · PUT /admin/travel/road/{id} */
import { useState } from 'react';
import { sure as areYouSure } from '../Ask';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';

type Fact = { id: string; group: string; title: string; text: string; town: string; low: number | null; high: number | null; unit: string; opens: string | null; closes: string | null; gate: boolean; months: number[]; url: string; source: string; lat: number | null; lng: number | null; live: boolean; checked: number | null; old: boolean };
type All = { areas: { key: string; state: string; district: string; name: string; live: number; drafts: number; old: number }[]; groups: Record<string, string>; freshDays: number; states: { code: string; name: string }[] };
type Area = { name: string; items: Fact[]; districts: { id: string; name: string }[] };
const day = (n: number) => new Date(n).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const EMPTY = { id: '', group: 'see', title: '', text: '', town: '', low: '', high: '', unit: '', opens: '', closes: '', gate: false, months: '', url: '', source: '', lat: '', lng: '' };
const num = (s: string) => (s.trim() ? Number(s) : null);

export function TravelLocal() {
  const { Card, Pill } = KIT; const r = useApi<All>('/admin/travel/local'); const [st, setSt] = useState(''); const [ds, setDs] = useState('');
  const q = ds ? `district=${encodeURIComponent(ds)}` : st ? `state=${st}` : ''; const [area, setArea] = useState<Area | null>(null);
  const [f, setF] = useState(EMPTY); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (go: () => Promise<unknown>, ok: string) => { if (busy) return false; setBusy(true); setMsg(''); try { await go(); setMsg(ok); r.reload(); return true; } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); return false; } finally { setBusy(false); } };
  const open = (state: string, district: string) => { setSt(state); setDs(district); setF(EMPTY); setArea(null); if (state) void api<Area>(`/admin/travel/local/area?${district ? `district=${encodeURIComponent(district)}` : `state=${state}`}`).then(setArea).catch(e => setMsg(e instanceof Error ? e.message : 'Could not load')); };
  const where = ds ? { district: ds } : { state: st };
  const keep = (a: Area) => setArea(x => ({ ...a, districts: a.districts ?? x?.districts ?? [] }));
  const act = (x: Fact, what: 'checked' | 'hide' | 'remove', ok: string) => run(async () => keep(await api<Area>('/admin/travel/local/do', { method: 'POST', body: { ...where, id: x.id, do: what } })), ok);
  const save = async (live: boolean) => { if (await run(async () => keep(await api<Area>('/admin/travel/local', { method: 'PUT', body: { ...where, id: f.id, live, fact: { group: f.group, title: f.title, text: f.text, town: f.town, low: num(f.low), high: num(f.high), unit: f.unit, opens: f.opens || null, closes: f.closes || null, gate: f.gate, months: f.months.split(/[ ,]+/).filter(Boolean).map(Number), url: f.url, source: f.source, lat: num(f.lat), lng: num(f.lng) } } })), live ? 'Saved and shown' : 'Draft saved')) setF(EMPTY); };
  const edit = (x: Fact) => setF({ id: x.id, group: x.group, title: x.title, text: x.text, town: x.town, low: x.low == null ? '' : String(x.low), high: x.high == null ? '' : String(x.high), unit: x.unit, opens: x.opens ?? '', closes: x.closes ?? '', gate: x.gate, months: x.months.join(', '), url: x.url, source: x.source, lat: x.lat == null ? '' : String(x.lat), lng: x.lng == null ? '' : String(x.lng) });
  if (!r.data) return <Quiet r={r} title="Local guide" />; const d = r.data;
  const box = (k: 'title' | 'town' | 'low' | 'high' | 'unit' | 'opens' | 'closes' | 'months' | 'url' | 'source' | 'lat' | 'lng', name: string, type = 'text', max = 80) => <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}><span>{name}</span><input type={type} maxLength={max} value={f[k]} disabled={busy} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>;
  const ready = !!q && f.title.trim().length > 1 && f.url.startsWith('https://') && f.source.trim().length > 1;
  return <>
    <Card title="Local guide" extra={<Pill tone={d.areas.some(a => a.old || a.drafts) ? 'mint' : 'gray'}>{d.areas.reduce((n, a) => n + a.old + a.drafts, 0)} to check</Pill>}>
      {msg && <p className="note" role="status">{msg}</p>}
      <p className="note">Any state or district of India. Open the source, see that it still says this, then press “Checked today”. A draft is shown to nobody. After {d.freshDays} days a price, timing or gate hour is hidden until somebody checks it again.</p>
      {d.areas.length ? <table><thead><tr><th>Area</th><th>Shown</th><th>Drafts</th><th>Check again</th></tr></thead><tbody>{d.areas.map(a => <tr key={a.key}><td><button className="btn sm ghost" onClick={() => open(a.state, a.district)}>{a.name}</button></td><td>{a.live}</td><td>{a.drafts}</td><td>{a.old}</td></tr>)}</tbody></table> : null}
      <div className="row mt">
        <select aria-label="State of the guide" value={st} onChange={e => open(e.target.value, '')}><option value="">Choose a state</option>{d.states.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select>
        {area ? <select aria-label="District of the guide" value={ds} onChange={e => open(st, e.target.value)}><option value="">The whole state</option>{area.districts.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select> : null}
        <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api('/admin/travel/local/starter', { method: 'POST' }), 'First drafts added')}>Add our first drafts</button></div>
      {area ? <>
        {area.items.length ? <table className="mt"><thead><tr><th>Line</th><th>Price and time</th><th>Source</th><th>State</th><th></th></tr></thead><tbody>{area.items.map(x => <tr key={x.id}><td><b>{x.title}</b>{x.town ? ` (${x.town})` : ''}<div className="muted">{d.groups[x.group]}. {x.text}</div></td>
          <td>{[x.low == null ? '' : `₹${x.low}${x.high ? ` to ₹${x.high}` : ''} ${x.unit}`, x.opens ? `${x.opens} to ${x.closes}` : ''].filter(Boolean).join(', ')}</td><td><a className="link" href={x.url} target="_blank" rel="noreferrer">{x.source}</a></td>
          <td><Pill tone={x.live && !x.old ? 'mint' : 'gray'}>{!x.live ? 'draft' : x.old ? 'check again' : `checked ${day(x.checked!)}`}</Pill></td>
          <td><div className="row"><button className="btn sm" disabled={busy} onClick={() => act(x, 'checked', `${x.title}: checked today`)}>Checked today</button><button className="btn sm ghost" disabled={busy} onClick={() => edit(x)}>Edit</button>{x.live ? <button className="btn sm ghost" disabled={busy} onClick={() => act(x, 'hide', `${x.title}: hidden`)}>Hide</button> : null}
            <button className="btn sm danger" disabled={busy} onClick={async () => { if (await areYouSure(`Remove “${x.title}”?`)) void act(x, 'remove', 'Removed'); }}>Remove</button></div></td></tr>)}</tbody></table> : <p className="note">Nothing here yet.</p>}
        <h3 className="mt">{f.id ? 'Edit the line' : `New line for ${area.name}`}</h3>
        <div className="grid g3"><label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}><span>Where it shows</span><select value={f.group} onChange={e => setF({ ...f, group: e.target.value })}>{Object.entries(d.groups).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
          {box('title', 'Title')}{box('town', 'Town (optional)', 'text', 60)}{box('low', 'Price from, ₹ (optional)', 'number')}{box('high', 'Price to, ₹ (optional)', 'number')}{box('unit', 'Price for, like “each person”', 'text', 30)}
          {box('opens', 'Opens', 'time')}{box('closes', 'Closes', 'time')}{box('months', 'Best months, like 6, 7, 8')}{box('url', 'Source page (https)', 'text', 300)}{box('source', 'Source name', 'text', 60)}{box('lat', 'Map latitude (optional)', 'number')}{box('lng', 'Map longitude (optional)', 'number')}</div>
        <textarea className="mt" aria-label="Text of the line" placeholder="One or two short sentences" maxLength={400} value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
        <label className="row mt"><input type="checkbox" checked={f.gate} onChange={e => setF({ ...f, gate: e.target.checked })} /> This road is shut outside these hours</label>
        <div className="row mt"><button className="btn sm prism" disabled={busy || !ready} onClick={() => save(true)}>I checked the source: show it</button><button className="btn sm" disabled={busy || !ready} onClick={() => save(false)}>Keep as a draft</button>{f.id ? <button className="btn sm ghost" onClick={() => setF(EMPTY)}>Cancel</button> : null}</div>
      </> : null}
    </Card>
    <Roads />
  </>;
}
type Road = { id: string; name: string; lat: number; lng: number; at: number; confirmed: boolean };
function Roads() {
  const { Card, Pill } = KIT; const r = useApi<{ items: Road[] }>('/admin/travel/road'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const act = async (x: Road, what: 'confirm' | 'remove') => { setBusy(true); try { await api(`/admin/travel/road/${x.id}`, { method: 'PUT', body: { do: what } }); setMsg(what === 'confirm' ? `${x.name}: shown` : `${x.name}: removed`); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } r.reload(); setBusy(false); };
  if (!r.data) return <Quiet r={r} title="Road reports" />;
  return <Card title="Road reports" extra={<Pill tone={r.data.items.length ? 'mint' : 'gray'}>{r.data.items.length}</Pill>}>
    {msg && <p className="note" role="status">{msg}</p>}<p className="note">People see a report when two persons say the same, or when you confirm it. It goes by itself after some hours. The sender is not named.</p>
    {r.data.items.length ? <table><thead><tr><th>What</th><th>When</th><th>Where</th><th></th></tr></thead><tbody>{r.data.items.map(x => <tr key={x.id}><td><b>{x.name}</b> {x.confirmed ? <Pill tone="mint">confirmed</Pill> : null}</td><td>{new Date(x.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</td>
      <td><a className="link" href={`https://www.openstreetmap.org/?mlat=${x.lat}&mlon=${x.lng}#map=15/${x.lat}/${x.lng}`} target="_blank" rel="noreferrer">See on a map</a></td>
      <td>{!x.confirmed ? <button className="btn sm" disabled={busy} onClick={() => act(x, 'confirm')}>Confirm</button> : null} <button className="btn sm danger" disabled={busy} onClick={() => act(x, 'remove')}>Remove</button></td></tr>)}</tbody></table> : <p className="note">No reports right now.</p>}</Card>;
}
