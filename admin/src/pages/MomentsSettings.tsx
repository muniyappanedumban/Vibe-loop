/* Moments / Sparks (vlq #335): what the disappearing photo messages are called in Hush and Glow, the longest show time,
   and which replay options senders may pick. GET/PUT /admin/moments (config permission). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type C = { labelHush: string; labelGlow: string; maxShowSec: number; defaultShowSec: number; replays: string[]; manyMax: number };
export function MomentsSettingsPage() {
  const { Gate, Card } = KIT; const r = useApi<C>('/admin/moments'); const [c, setC] = useState<C | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setC(r.data); }, [r.data]);
  const save = async () => { setMsg(null); try { setC(await api('/admin/moments', { method: 'PUT', body: c })); setMsg('Saved successfully.'); } catch (e: any) { setMsg(e?.message ?? 'Save failed'); } };
  const tog = (k: string) => c && setC({ ...c, replays: c.replays.includes(k) ? c.replays.filter(x => x !== k) : [...c.replays, k] });
  return <Card title="Zaps / Sparks"><Gate rs={[r]}>{() => !c ? null : <div className="stack" style={{ gap: 10 }}>
    <label>Name in Hush <input value={c.labelHush} maxLength={24} onChange={e => setC({ ...c, labelHush: e.target.value })} /></label>
    <label>Name in Glow <input value={c.labelGlow} maxLength={24} onChange={e => setC({ ...c, labelGlow: e.target.value })} /></label>
    <label>Longest show time (seconds, 1–3600 = 1 h) <input type="number" min={1} max={3600} value={c.maxShowSec} onChange={e => setC({ ...c, maxShowSec: Number(e.target.value) })} /></label>
    <label>Default show time (seconds) <input type="number" min={1} max={3600} value={c.defaultShowSec} onChange={e => setC({ ...c, defaultShowSec: Number(e.target.value) })} /></label>
    <div>Replay options: {['once', 'one', 'many'].map(k => <label key={k} style={{ marginRight: 12 }}><input type="checkbox" checked={c.replays.includes(k)} disabled={k === 'once'} onChange={() => tog(k)} /> {k === 'once' ? 'View once (always on)' : k === 'one' ? 'One replay' : 'Several replays'}</label>)}</div>
    <label>"Several replays" = this many views in total (2–10) <input type="number" min={2} max={10} value={c.manyMax} onChange={e => setC({ ...c, manyMax: Number(e.target.value) })} /></label>
    <div><button className="btn ink" onClick={save}>Save</button> {msg && <span className="note">{msg}</span>}</div>
  </div>}</Gate></Card>;
}
