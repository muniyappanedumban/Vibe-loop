/* Ways to go (switch "Ways to go" in the list on the same page): the official sites and the usual fare of each way. No key is needed.
   GET, PUT /admin/travel/go */
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';

type Site = { name: string; url: string }; type Fare = { low: number; high: number; at: number };
type View = { modes: { id: string; name: string }[]; fares: Record<string, Fare>; sites: Record<string, Site[]> };
type Edit = { low: string; high: string; sites: Site[] };

export function TravelGo() {
  const { Card, Pill } = KIT; const r = useApi<View>('/admin/travel/go'); const [by, setBy] = useState('train'); const [e, setE] = useState<Edit | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (!r.data) return <Quiet r={r} title="Ways to go" />;
  const d = r.data, f = d.fares[by], x: Edit = e ?? { low: f ? String(f.low) : '', high: f ? String(f.high) : '', sites: d.sites[by] ?? [] }; const stay = by === 'stay';
  const fare = x.low.trim() || x.high.trim() ? { low: Number(x.low), high: Number(x.high) } : null; const bad = (fare && !(fare.low > 0 && fare.high >= fare.low)) || x.sites.some(s => s.name.trim().length < 2 || !s.url.startsWith('https://'));
  const site = (i: number, v: Partial<Site>) => setE({ ...x, sites: x.sites.map((s, n) => (n === i ? { ...s, ...v } : s)) });
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/travel/go', { method: 'PUT', body: { by, fare: stay ? null : fare, sites: x.sites } }); setE(null); setMsg('Saved successfully.'); r.reload(); } catch (err) { setMsg(err instanceof Error ? err.message : 'That did not work'); } finally { setBusy(false); } };
  return <Card title="Ways to go" extra={<Pill tone="gray">no key needed</Pill>}>
    <p className="note">People see about how long each way takes and the nearest station. A fare is shown only if you type one, with the day you saved it. Trains, buses and flights are for looking only: their official sites below stay hidden until the switch “Official booking sites” above is on.</p>
    {msg ? <p className="note" role="status">{msg}</p> : null}
    <div className="row"><select aria-label="Way" value={by} onChange={ev => { setBy(ev.target.value); setE(null); setMsg(''); }}>{d.modes.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}</select></div>
    {stay ? null : <div className="grid g2 mt"><label>Lowest fare, ₹ a km<input type="number" min={0} max={1000} step="0.1" value={x.low} onChange={ev => setE({ ...x, low: ev.target.value })} /></label><label>Highest fare, ₹ a km<input type="number" min={0} max={1000} step="0.1" value={x.high} onChange={ev => setE({ ...x, high: ev.target.value })} /></label></div>}
    {x.sites.map((s, i) => <div key={i} className="row mt"><input aria-label="Site name" placeholder="Site name" maxLength={40} value={s.name} onChange={ev => site(i, { name: ev.target.value })} /><input aria-label="Site address" placeholder="https://" maxLength={200} value={s.url} onChange={ev => site(i, { url: ev.target.value.trim() })} />
      <button className="btn sm ghost" onClick={() => setE({ ...x, sites: x.sites.filter((_, n) => n !== i) })}>Remove</button></div>)}
    <div className="row mt"><button className="btn sm" disabled={busy || x.sites.length >= 8} onClick={() => setE({ ...x, sites: [...x.sites, { name: '', url: 'https://' }] })}>Add an official site</button>
      <button className="btn sm prism" disabled={busy || !e || !!bad} onClick={() => void save()}>Save</button>{e ? <button className="btn sm ghost" onClick={() => setE(null)}>Undo changes</button> : null}</div>
  </Card>;
}
