// Highway Dash, Signal Express and Akhada Bout: minutes a day for the three together, and "18 and over" for each (backend arcade.py). Their switches are in the list below, like every game's.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type Rules = { minutesADay: number | null; adultsOnly: string[] };
const GAMES: [string, string][] = [['roadrace', 'Highway Dash'], ['railyard', 'Signal Express'], ['akhada', 'Akhada Bout']];
export const minutesOk = (v: string) => v === '' || (/^\d+$/.test(v) && +v >= 5 && +v <= 240);

export function ArcadeRules() {
  const { Card } = KIT; const q = useApi<Rules>('/admin/games/arcade'); const [min, setMin] = useState(''); const [adult, setAdult] = useState<string[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) { setMin(q.data.minutesADay == null ? '' : String(q.data.minutesADay)); setAdult(q.data.adultsOnly); } }, [q.data]);
  const save = async () => { setBusy(true); setMsg(null); try { await api('/admin/games/arcade', { method: 'PUT', body: { minutesADay: min === '' ? null : +min, adultsOnly: adult, reason: 'Changed in the admin, no reason typed: time and age of the three games' } }); setMsg('Saved successfully.'); q.reload(); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Racing, railway and wrestling: time and age">
    <p className="muted">Three small games for one person. No money, no prizes, nobody is hurt. Each has its own switch in the list below and starts OFF.</p>
    {q.error ? <Off r={q} /> : !q.data ? <p className="muted">Loading…</p> : <>
      <label>Minutes a day for the three together <input type="number" min={5} max={240} value={min} placeholder="no limit" disabled={busy} onChange={e => setMin(e.target.value)} /></label>
      {minutesOk(min) ? null : <p role="alert">A whole number from 5 to 240, or empty for no limit.</p>}
      <p className="muted small">The phone counts the minutes. Somebody with two phones has the time on each.</p>
      {GAMES.map(([id, name]) => <label key={id} style={{ display: 'block', marginTop: 6 }}><input type="checkbox" checked={adult.includes(id)} disabled={busy} onChange={e => setAdult(e.target.checked ? [...adult, id] : adult.filter(x => x !== id))} /> {name}: only for 18 and over</label>)}
      <p className="muted small">A person whose date of birth we don't know counts as under 18.</p>
      <div className="row"><button className="btn" disabled={busy || !minutesOk(min)} onClick={save}>Save</button></div></>}
    {msg ? <p role="status" className="small">{msg}</p> : null}
  </Card>;
}
