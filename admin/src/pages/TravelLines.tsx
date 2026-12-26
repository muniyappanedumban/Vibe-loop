/* Metro and bus lines (switches "Metro and bus lines", "Live times" and "Official booking sites" in the list on the same page). For looking only.
   GET, POST /admin/travel/lines · DELETE /admin/travel/lines/{id} · PUT, DELETE /admin/travel/lines/{id}/feed · POST .../feed/test */
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { sure } from '../Ask';
import { api, useApi } from '../api';
import { oneByOne } from '../bulkRun';
import { BulkPanel } from './BulkPanel';

type Mode = 'metro' | 'rail' | 'bus'; const MODE: Record<Mode, string> = { metro: 'Metro', rail: 'Rail', bus: 'Bus' };
type Feed = { url: string; keyIn: 'header' | 'query'; keyName: string; modes: Mode[]; credit: string; on: boolean; keySet: boolean };
type LineSet = { id: string; name: string; credit: string; date: string; count: Partial<Record<Mode, number>>; stops: number; stopNumbers: boolean; feed: Feed | null };
type View = { sets: LineSet[]; flights: string };
type Edit = Omit<Feed, 'keySet'> & { key: string; allowed: boolean };
const EMPTY: Edit = { url: '', keyIn: 'header', keyName: 'x-api-key', modes: ['metro'], credit: '', on: true, key: '', allowed: false };

export function TravelLines() {
  const { Card, Pill, Toggle } = KIT; const r = useApi<View>('/admin/travel/lines'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [open, setOpen] = useState(''); const [e, setE] = useState<Edit>(EMPTY);
  const run = async (go: () => Promise<unknown>, ok: string) => { if (busy) return; setBusy(true); setMsg(''); try { const said = await go(); setMsg(typeof said === 'string' ? said : ok); r.reload(); } catch (x) { setMsg(x instanceof Error ? x.message : 'That did not work'); } finally { setBusy(false); } };
  const [load, setLoad] = useState<File[] | null>(null);      // UX 50: the files first, then which ones could not be read, and why
  if (!r.data) return <Quiet r={r} title="Metro and bus lines" />;
  const sendFiles = (names: string[]) => oneByOne(names, async n => { let body: unknown; try { body = JSON.parse(await load!.find(f => f.name === n)!.text()); } catch { throw new Error('Not a line file'); } await api('/admin/travel/lines', { method: 'POST', body }); });
  const edit = (s: LineSet) => { setOpen(open === s.id ? '' : s.id); setE(s.feed ? { ...s.feed, key: '', allowed: false } : { ...EMPTY, modes: (Object.keys(s.count) as Mode[]) }); };
  const save = (s: LineSet) => run(async () => { const { key, ...b } = e; await api(`/admin/travel/lines/${s.id}/feed`, { method: 'PUT', body: { url: b.url, keyIn: b.keyIn, keyName: b.keyName, modes: b.modes, credit: b.credit, on: b.on, allowed: b.allowed, key: key || (s.feed?.keySet ? null : '') } }); setOpen(''); }, `Live times for ${s.name} saved`);
  return <Card title="Metro and bus lines" extra={<Pill tone="gray">{`${r.data.sets.length} places`}</Pill>}>
    {msg ? <p className="note" role="status">{msg}</p> : null}
    <p className="note">Lines with their stops in order, from open data. People only look: there is no booking. Each file names its source, and people see it. The files are made on the server from open data; the technical team does that.</p>
    <div className="row"><label>Load line files <input type="file" accept="application/json" multiple disabled={busy} onChange={x => { setLoad(x.target.files?.length ? [...x.target.files] : null); x.target.value = ''; }} /></label></div>
    {load ? <BulkPanel verb="Load" rows={load.map(f => ({ id: f.name, label: f.name }))} send={sendFiles} onClose={changed => { setLoad(null); if (changed) r.reload(); }} /> : null}
    {r.data.sets.length ? <Many ids={r.data.sets.map(s => s.id)} name={id => r.data!.sets.find(s => s.id === id)?.name ?? id} done={r.reload} acts={[{ key: 'del', name: 'Remove', danger: true, plain: true, note: 'You can load the files again.', each: id => api(`/admin/travel/lines/${id}`, { method: 'DELETE' }) }]}>{pk => <table className="mt"><thead><tr><PickAll p={pk} /><th>Place</th><th>Lines</th><th>Stops</th><th>Data of</th><th>Live times</th><th></th></tr></thead><tbody>
      {r.data!.sets.map(s => <tr key={s.id}><Pick p={pk} id={s.id} name={s.name} /><td><b>{s.name}</b><br /><span className="note">{s.credit}</span></td><td>{(Object.keys(s.count) as Mode[]).map(m => `${MODE[m]} ${s.count[m]}`).join(', ')}</td><td>{s.stops}</td><td>{s.date}</td>
        <td>{s.feed ? <Pill tone={s.feed.on ? 'mint' : 'gray'}>{s.feed.on ? 'feed set' : 'feed off'}</Pill> : 'None'}</td>
        <td><button className="btn sm ghost" disabled={busy} onClick={() => edit(s)}>Live feed</button> <button className="btn sm ghost" disabled={busy} onClick={async () => { if (await sure(`Remove the lines of ${s.name}? You can load the file again.`)) void run(() => api(`/admin/travel/lines/${s.id}`, { method: 'DELETE' }), `${s.name} removed`); }}>Remove</button></td></tr>)}</tbody></table>}</Many> : <p className="note">No line file is loaded yet.</p>}
    {r.data.sets.filter(s => s.id === open).map(s => <div key={s.id} className="mt"><h4>{`Live times for ${s.name} (optional)`}</h4>
      {!s.stopNumbers ? <p className="note">The stops of this file have no numbers, so no live feed can be matched to them. Load the transport company's own timetable file first.</p> : <>
        <p className="note">A GTFS Realtime address (trip updates) of the transport company. Without one, people read “No live times here”. The key is stored encrypted and never shown again.</p>
        <div className="grid g2"><label>Address<input placeholder="https://" maxLength={300} value={e.url} onChange={x => setE({ ...e, url: x.target.value.trim() })} /></label>
          <label>{s.feed?.keySet ? 'Key (set; type to change it)' : 'Key (empty if none is needed)'}<input type="password" autoComplete="off" maxLength={300} value={e.key} onChange={x => setE({ ...e, key: x.target.value.trim() })} /></label>
          <label>The key goes in<select value={e.keyIn} onChange={x => setE({ ...e, keyIn: x.target.value as Edit['keyIn'] })}><option value="header">a header</option><option value="query">the address</option></select></label>
          <label>Its name there<input maxLength={40} value={e.keyName} onChange={x => setE({ ...e, keyName: x.target.value.trim() })} /></label>
          <label>Source line people see<input maxLength={160} value={e.credit} onChange={x => setE({ ...e, credit: x.target.value })} /></label></div>
        <div className="row mt">{(Object.keys(s.count) as Mode[]).map(m => <label key={m}><input type="checkbox" checked={e.modes.includes(m)} onChange={x => setE({ ...e, modes: x.target.checked ? [...e.modes, m] : e.modes.filter(y => y !== m) })} /> {MODE[m]}</label>)}
          <Toggle label="Use this feed" on={e.on} onClick={() => setE({ ...e, on: !e.on })} /><span>Use this feed</span></div>
        <label className="row mt"><input type="checkbox" checked={e.allowed} onChange={x => setE({ ...e, allowed: x.target.checked })} /> I read its terms: they allow use in an app like ours</label>
        <div className="row mt"><button className="btn sm prism" disabled={busy || !e.allowed || !e.url.startsWith('https://') || !e.modes.length || e.credit.trim().length < 5} onClick={() => void save(s)}>Save</button>
          {s.feed ? <><button className="btn sm" disabled={busy} onClick={() => run(async () => { const a = await api<{ ok: boolean; says: string }>(`/admin/travel/lines/${s.id}/feed/test`, { method: 'POST' }); return a.says; }, '')}>Test</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/travel/lines/${s.id}/feed`, { method: 'DELETE' }), 'Feed removed')}>Remove the feed</button></> : null}</div></>}</div>)}
    <p className="note mt"><b>Flights.</b> {r.data.flights}</p>
  </Card>;
}
