/* The sky desk (new engines, owner's yes, 26 Dec 2026): the weather of each state and the warnings people see behind Home, My Day, trips and chats. No weather company is asked: staff type what the weather office says. Server: live_sky.py. */
import { Many, Pick } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';

type State = { code: string; name: string; weather: string | null; high: number | null; air: number | null; until: number | null; ads: string | null };
type Warn = { id: string; states: string[]; kind: string; words: string; until: number; at: number };
type Desk = { weathers: { id: string; name: string }[]; kinds: { id: string; name: string }[]; heatFrom: number; airFrom: number; states: State[]; warnings: Warn[] };
const till = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const num = (s: string) => s.trim() === '' || !Number.isFinite(Number(s)) ? null : Math.round(Number(s));

export function SkyDesk() {
  const { Card } = KIT; const q = useApi<Desk>('/admin/sky'); const [open, setOpen] = useState(''), [find, setFind] = useState(''); const { busy, save, say } = useSave(() => { q.reload(); setOpen(''); }); const d = q.data;
  if (q.error) return <Off r={q} />; if (!d) return <p className="muted" role="status">Loading…</p>;
  const kind = (k: string) => d.kinds.find(x => x.id === k)?.name ?? k, name = (c: string) => d.states.find(x => x.code === c)?.name ?? c, seen = d.states.filter(s => s.name.toLowerCase().includes(find.trim().toLowerCase()));
  return <><Card title="The sky as it is now"><p className="muted">The sun, moon and stars are reckoned on each phone. Only the weather comes from here. Without an entry people see a clear sky of the right hour, never a guess. An entry goes away by itself when its hours are over.</p><SwitchHere k="liveSky" />
      <p className="small">Heat is shown from {d.heatFrom} °C, bad air from {d.airFrom}. <a href="#/userapp?q=sky">Change the numbers and the places</a></p></Card>
    <NewWarning d={d} done={q.reload} />
    <Card title="Warnings people see now">{say}{d.warnings.length ? <Many ids={d.warnings.map(w => w.id)} name={id => { const w = d.warnings.find(x => x.id === id); return w ? `${kind(w.kind)}, ${w.states.length ? w.states.map(name).join(', ') : 'all of India'}` : id; }} done={q.reload} acts={[{ key: 'end', name: 'End now', danger: true, note: 'People no longer see them. To show one again, make it anew.', each: (id, reason) => api(`/admin/sky/warnings/${id}?reason=${encodeURIComponent(reason)}`, { method: 'DELETE' }) }]}>{pk => <table className="tbl"><tbody>{d.warnings.map(w => <tr key={w.id}><Pick p={pk} id={w.id} name={kind(w.kind)} /><td><b>{kind(w.kind)}</b>{w.words ? `: ${w.words}` : ''}<div className="small muted">{w.states.length ? w.states.map(name).join(', ') : 'All of India'}. Until {till(w.until)}.</div></td>
      <td className="r"><button className="btn sm ghost" disabled={busy} onClick={async () => { if (await sure('End this warning now?')) void save(`End the warning: ${kind(w.kind)}.`, reason => api(`/admin/sky/warnings/${w.id}?reason=${encodeURIComponent(reason)}`, { method: 'DELETE' })); }}>End it</button></td></tr>)}</tbody></table>}</Many> : <p className="muted">No warning now.</p>}</Card>
    <Card title="Weather of each state"><input value={find} placeholder="Find a state" aria-label="Find a state" onChange={e => setFind(e.target.value)} />
      <table className="tbl mt"><thead><tr><th>State</th><th>Sky</th><th className="r">Highest °C</th><th className="r">Air</th><th>Until</th><th /></tr></thead><tbody>{seen.map(s => open === s.code ? <Edit key={s.code} s={s} d={d} busy={busy} close={() => setOpen('')} put={body => void save(`Weather of ${s.name}.`, reason => api(`/admin/sky/${s.code}`, { method: 'PUT', body: { ...body, reason } }))} />
        : <tr key={s.code}><td>{s.name}</td><td>{d.weathers.find(w => w.id === s.weather)?.name ?? <span className="muted">Not set</span>}{!s.weather && s.ads ? <div className="small muted">The ads page says: {s.ads}</div> : null}</td><td className="r">{s.high ?? ''}</td><td className="r">{s.air ?? ''}</td><td>{s.until ? till(s.until) : ''}</td><td className="r"><button className="btn sm ghost" onClick={() => setOpen(s.code)}>Change</button></td></tr>)}</tbody></table></Card></>;
}
type Put = { weather: string | null; high: number | null; air: number | null; hours: number };
function Edit({ s, d, busy, close, put }: { s: State; d: Desk; busy: boolean; close: () => void; put: (b: Put) => void }) {
  const [f, setF] = useState({ weather: s.weather ?? '', high: s.high === null ? '' : String(s.high), air: s.air === null ? '' : String(s.air), hours: 24 }); const body = { weather: f.weather || null, high: num(f.high), air: num(f.air), hours: f.hours };
  return <tr><td><b>{s.name}</b></td><td><select value={f.weather} disabled={busy} aria-label={`Sky over ${s.name}`} onChange={e => setF({ ...f, weather: e.target.value })}><option value="">Not set</option>{d.weathers.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}</select></td>
    <td className="r"><input type="number" min={-40} max={60} value={f.high} disabled={busy} style={{ width: 80 }} aria-label="Highest temperature" onChange={e => setF({ ...f, high: e.target.value })} /></td><td className="r"><input type="number" min={0} max={999} value={f.air} disabled={busy} style={{ width: 80 }} aria-label="Air number" onChange={e => setF({ ...f, air: e.target.value })} /></td>
    <td><select value={f.hours} disabled={busy} aria-label="For how long" onChange={e => setF({ ...f, hours: Number(e.target.value) })}>{[6, 12, 24, 48, 72].map(h => <option key={h} value={h}>{h} hours</option>)}</select></td>
    <td className="r"><button className="btn sm" disabled={busy} onClick={() => put(body)}>Save</button> <button className="btn sm ghost" disabled={busy} onClick={close}>Close</button></td></tr>;
}
function NewWarning({ d, done }: { d: Desk; done: () => void }) {
  const { Card } = KIT; const empty = { kind: 'heat', words: '', states: [] as string[], hours: 24 }; const [f, setF] = useState(empty); const { busy, save, say } = useSave(() => { setF(empty); done(); });
  const send = async () => { const where = f.states.length ? `${f.states.length} states` : 'all of India'; if (await sure(`People in ${where} see this warning now. Is it from the weather office?`)) void save('Tell people about the weather.', reason => api('/admin/sky/warnings', { method: 'POST', body: { ...f, words: f.words.trim(), reason } })); };
  return <Card title="Write a warning"><p className="muted">Write only what the weather office has said. It stands in the app, it is not sent as a notification.</p>
    <div className="row wrap"><label>What<select value={f.kind} disabled={busy} onChange={e => setF({ ...f, kind: e.target.value })}>{d.kinds.map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select></label>
      <label>For how long<select value={f.hours} disabled={busy} onChange={e => setF({ ...f, hours: Number(e.target.value) })}>{[6, 12, 24, 48, 72, 168].map(h => <option key={h} value={h}>{h === 168 ? '7 days' : `${h} hours`}</option>)}</select></label></div>
    <label className="mt">Your words (may be empty)<input value={f.words} maxLength={200} disabled={busy} placeholder="Stay inside between 12 and 4" onChange={e => setF({ ...f, words: e.target.value })} /></label>
    <details className="mt"><summary>{f.states.length ? f.states.map(c => d.states.find(s => s.code === c)?.name ?? c).join(', ') : 'All of India'}</summary><div className="row wrap" role="group" aria-label="States">{d.states.map(s => <label key={s.code}><input type="checkbox" checked={f.states.includes(s.code)} disabled={busy} onChange={e => setF({ ...f, states: e.target.checked ? [...f.states, s.code] : f.states.filter(x => x !== s.code) })} /> {s.name}</label>)}</div></details>
    {say}<button className="btn mt" disabled={busy || (f.kind === 'other' && f.words.trim().length < 5)} onClick={() => void send()}>Show this warning</button></Card>;
}
