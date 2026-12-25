/* 3D map and map videos (owner 16 Dec 2026). The two switches are with the other map switches above; here: which cities are open in 3D, cars and
   trains, and the limits of the map video maker. Old phones always keep the flat map. GET/PUT /admin/travel/city3d */
import { useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';

export type City3dRules = { cities: string[]; moving: boolean; perDay: number; maxSec: number };
type View = City3dRules & { have: { name: string; box: number[] }[]; date: string };
const num = (v: string, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.floor(Number(v) || 0)));

export function City3dCard() {
  const { Card, Toggle, Gate } = KIT; const d = useApi<View>('/admin/travel/city3d');
  const [e, setE] = useState<City3dRules | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <Card title="3D map and map videos"><Gate rs={[d]}>{() => {
    const v = d.data!; const c: City3dRules = e ?? { cities: v.cities, moving: v.moving, perDay: v.perDay, maxSec: v.maxSec }; const set = (p: Partial<City3dRules>) => setE({ ...c, ...p });
    const save = async () => { if (busy || !e) return; setBusy(true); setMsg(''); try { await api('/admin/travel/city3d', { method: 'PUT', body: e }); setE(null); setMsg('Saved successfully.'); d.reload(); } catch (x) { setMsg(x instanceof Error ? x.message : 'Not saved'); } setBusy(false); };
    return <>
      {msg ? <p className="note" role="status">{msg}</p> : null}
      <p className="note">Cities in 3D{v.date ? `, from the open map of ${v.date}` : ''}. Only the ones you tick are open.</p>
      {v.have.length ? v.have.map(h => <label key={h.name} className="row" style={{ gap: 8 }}><input type="checkbox" disabled={busy} checked={c.cities.includes(h.name)} onChange={x => set({ cities: x.target.checked ? [...c.cities, h.name] : c.cities.filter(n => n !== h.name) })} />{h.name}</label>)
        : <p className="note">No city has been cut yet. On the server run scripts/osm_city3d.py with the India map file and put the result in the folder CITY3D_DIR.</p>}
      <div className="row mt"><Toggle on={c.moving} disabled={busy} label="Moving cars and trains" onClick={() => set({ moving: !c.moving })} /><span>Moving cars and trains. For looks, not live traffic. Each person can turn them on.</span></div>
      <div className="row mt"><label>Free map videos a day for each person <input type="number" min={0} max={100} style={{ width: 80 }} value={c.perDay} disabled={busy} onChange={x => set({ perDay: num(x.target.value, 0, 100) })} /></label>
        <label>Longest video, seconds <input type="number" min={10} max={60} style={{ width: 80 }} value={c.maxSec} disabled={busy} onChange={x => set({ maxSec: Number(x.target.value) || 0 })} onBlur={x => set({ maxSec: num(x.target.value, 10, 60) })} /></label></div>
      <button className="btn mt" disabled={busy || !e} onClick={save}>Save</button>
      <p className="note mt">Old phones keep the flat map. “Computer-made” and the map credit are on every video and can’t be turned off.</p> <SwitchHere k={'rajiMapWords'} /></>; }}</Gate></Card>;
}
