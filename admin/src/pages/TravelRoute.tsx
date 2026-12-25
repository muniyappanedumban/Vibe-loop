/* Directions and trip cost (switches "Directions inside the map" and "Trip cost"; the switches themselves are in the list on the same page).
   GET /admin/travel/cost · PUT /admin/travel/cost/price, /vehicles · POST /admin/travel/route/test */
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';

const FUEL = { petrol: 'Petrol, ₹ a litre', diesel: 'Diesel, ₹ a litre', cng: 'CNG, ₹ a kg', ev: 'Charging, ₹ a unit' } as const;
type Fuel = keyof typeof FUEL; const FUELS = Object.keys(FUEL) as Fuel[];
const KIND = { two: 'Two-wheeler', auto: 'Auto', car: 'Car', bus: 'Bus' } as const;
type Vehicle = { id: string; kind: keyof typeof KIND; name: string; fuel: Fuel; per: number; tank: number };
type View = { roadServer: boolean; roadServerFixed: boolean; roadServerUrl: string; prices: Record<string, Partial<Record<Fuel, number>> & { at: number }>; vehicles: Vehicle[]; ownVehicles: boolean; states: { code: string; name: string }[] };
const OLD = 30 * 86_400_000;
const day = (n: number) => new Date(n).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

export function TravelRoute() {
  const { Card, Pill } = KIT;
  const r = useApi<View>('/admin/travel/cost'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const [st, setSt] = useState('IN'); const [p, setP] = useState<Partial<Record<Fuel, string>>>({}); const [list, setList] = useState<Vehicle[] | null>(null); const [road, setRoad] = useState<string | null>(null);
  const run = async (go: () => Promise<unknown>, ok: string) => { if (busy) return false; setBusy(true); setMsg(''); try { const said = await go(); setMsg(typeof said === 'string' ? said : ok); r.reload(); return true; } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); return false; } finally { setBusy(false); } };
  if (!r.data) return <Quiet r={r} title="Directions inside the map" />;
  const d = r.data, name = (c: string) => d.states.find(s => s.code === c)?.name ?? c, now = d.prices[st];
  const val = (f: Fuel) => p[f] ?? (now?.[f] != null ? String(now[f]) : '');
  const savePrice = async () => { const price = Object.fromEntries(FUELS.filter(f => val(f).trim()).map(f => [f, Number(val(f))]));
    if (await run(() => api('/admin/travel/cost/price', { method: 'PUT', body: { state: st, price } }), Object.keys(price).length ? `Prices for ${name(st)} saved` : `Prices for ${name(st)} removed`)) setP({}); };
  const cars = list ?? d.vehicles; const edit = (i: number, x: Partial<Vehicle>) => setList(cars.map((v, n) => (n === i ? { ...v, ...x } : v)));
  const saveCars = async (v: Vehicle[], ok: string) => { if (await run(() => api('/admin/travel/cost/vehicles', { method: 'PUT', body: { vehicles: v } }), ok)) setList(null); };
  return <>
    {msg && <p className="note" role="status">{msg}</p>}
    <Card title="Directions inside the map" extra={<Pill tone={d.roadServer ? 'mint' : 'gray'}>{d.roadServer ? 'road server set' : 'no road server yet'}</Pill>}>
      <p className="note">Directions for all of India come from your own road server, on open map data. This is optional: while it is empty, Directions open the phone's own map app. It doesn't know live traffic.</p>
      {d.roadServerFixed ? <p className="note">The address is set on the server itself, so there is no box here.</p> : <div className="row"><label>Address of your road server (optional) <input placeholder="https://" maxLength={200} value={road ?? d.roadServerUrl} disabled={busy} onChange={e => setRoad(e.target.value.trim())} /></label>
        <button className="btn sm prism" disabled={busy || road === null || road === d.roadServerUrl} onClick={() => run(() => api('/admin/travel/route/server', { method: 'PUT', body: { url: road } }), road ? 'Saved successfully.' : 'Address removed').then(ok => { if (ok) setRoad(null); })}>Save</button></div>}
      <p className="note">Use only a server of your own (Valhalla): the start and end of each trip go there.</p>
      <button className="btn sm" disabled={busy} onClick={() => run(async () => { const a = await api<{ ok: boolean; says: string }>('/admin/travel/route/test', { method: 'POST' }); if (!a.ok) throw new Error(a.says); return a.says; }, 'The road server answers')}>Test the road server</button>
    </Card>
    <Card title="Fuel and charging prices">
      <p className="note">Type the prices for a state, or for all of India. People see the day you saved them. Where you type nothing, people type their own price.</p>
      <div className="row"><select aria-label="State" value={st} onChange={e => { setSt(e.target.value); setP({}); }}>{d.states.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></div>
      <div className="grid g2 mt">{FUELS.map(f => <label key={f} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}><span>{FUEL[f]}</span><input type="number" min={0} max={1000} step="0.01" value={val(f)} disabled={busy} onChange={e => setP({ ...p, [f]: e.target.value })} /></label>)}</div>
      <div className="row mt"><button className="btn sm prism" disabled={busy || !Object.keys(p).length} onClick={savePrice}>Save prices</button></div>
      {Object.keys(d.prices).length ? <table className="mt"><thead><tr><th>Where</th><th>Petrol</th><th>Diesel</th><th>CNG</th><th>Charging</th><th>Saved</th></tr></thead><tbody>
        {Object.entries(d.prices).map(([c, x]) => <tr key={c}><td><button className="btn sm ghost" onClick={() => { setSt(c); setP({}); }}>{name(c)}</button></td>{FUELS.map(f => <td key={f}>{x[f] != null ? `₹${x[f]}` : ''}</td>)}<td>{day(x.at)} {Date.now() - x.at > OLD ? <Pill tone="gray">check again</Pill> : null}</td></tr>)}</tbody></table> : null}
    </Card>
    <Card title="Vehicles for trip cost" extra={<Pill tone="gray">{d.ownVehicles ? 'your list' : 'starting list'}</Pill>}>
      <p className="note">Typical mileage to start from. Each person can type their own.</p>
      <table><thead><tr><th>Name</th><th>Type</th><th>Fuel</th><th>Km per litre, kg or unit</th><th>Full tank or battery</th><th></th></tr></thead><tbody>
        {cars.map((v, i) => <tr key={v.id}><td><input aria-label="Vehicle name" maxLength={40} value={v.name} onChange={e => edit(i, { name: e.target.value })} /></td>
          <td><select aria-label={`Type of ${v.name}`} value={v.kind} onChange={e => edit(i, { kind: e.target.value as Vehicle['kind'] })}>{Object.entries(KIND).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></td>
          <td><select aria-label={`Fuel of ${v.name}`} value={v.fuel} onChange={e => edit(i, { fuel: e.target.value as Fuel })}>{FUELS.map(f => <option key={f} value={f}>{FUEL[f].split(',')[0]}</option>)}</select></td>
          <td><input type="number" aria-label={`Mileage of ${v.name}`} min={0.1} max={200} step="0.1" value={v.per} onChange={e => edit(i, { per: Number(e.target.value) })} /></td>
          <td><input type="number" aria-label={`Tank of ${v.name}`} min={0.1} max={1000} step="0.1" value={v.tank} onChange={e => edit(i, { tank: Number(e.target.value) })} /></td>
          <td><button className="btn sm ghost" disabled={busy || cars.length < 2} onClick={() => setList(cars.filter((_, n) => n !== i))}>Remove</button></td></tr>)}</tbody></table>
      <div className="row mt">
        <button className="btn sm" disabled={busy || cars.length >= 100} onClick={() => setList([...cars, { id: `v${Date.now().toString(36)}`, kind: 'car', name: '', fuel: 'petrol', per: 15, tank: 40 }])}>Add a vehicle</button>
        <button className="btn sm prism" disabled={busy || !list || cars.some(v => v.name.trim().length < 2 || !(v.per > 0) || !(v.tank > 0))} onClick={() => saveCars(cars, 'Saved successfully.')}>Save vehicles</button>
        {list ? <button className="btn sm ghost" disabled={busy} onClick={() => setList(null)}>Undo changes</button> : null}
        {d.ownVehicles ? <button className="btn sm ghost" disabled={busy} onClick={() => saveCars([], 'The starting list is back')}>Use the starting list</button> : null}
      </div>
    </Card>
  </>;
}
