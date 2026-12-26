/* Files for the camera (new engines, owner's yes, 26 Dec 2026), on the page "What people make": free vision files the server fetches once from fixed addresses, checks, and gives to the phones itself.
   Server: engine_packs.py. The switch is on the Switch desk, the signs and times on App settings. */
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';
import { Wait, when } from './MadeByPeople';

type Pack = { key: string; name: string; on: boolean; here: boolean; bytes: number; files: { name: string; from: string; bytes: number; mark: string }[]; switched: string[]; server?: boolean; licence?: string[] | null; note?: string; noteAt?: number };
const mb = (n: number) => `${(n / 1_000_000).toFixed(1)} MB`;
const state = (p: Pack, busy: boolean) => p.on && p.here ? p.server ? 'Here, our server uses it' : 'Here, phones can load it' : p.note && p.on ? `It did not work: ${p.note}${p.noteAt ? ` (${when(p.noteAt)})` : ''}` : p.on ? busy ? 'On its way' : 'Asked for, not here yet' : 'Not fetched';
const SERVER = ['cleanCut', 'thingPlaces', 'farBlur', 'noteFiner'], PLAIN = ['newBackground', 'enlargePhoto', 'pictureCheck', 'brandCheck', 'soundCheck', 'openingGuess', 'voiceTurns'];
export function CameraFiles() {
  const { Card } = KIT; const q = useApi<{ packs: Pack[]; busy: boolean }>('/admin/engine-packs'); const { busy, save, say } = useSave(q.reload);
  const set = (p: Pack, on: boolean) => void save(`${on ? 'Fetch' : 'Do not give out any more'}: ${p.name}.`, reason => api(`/admin/engine-packs/${p.key}`, { method: 'POST', body: { on, reason } }));
  return <Card title="Files for the camera and for photos"><p className="muted">Hand signs, the pose coach, Know it and My own avatar need free files that know a hand, a body, a bird, or the shape of a face. Fetch them once: our server takes them from fixed addresses, checks that nothing in them was changed, and gives them to the phones. No picture of a person is ever sent.</p><SwitchHere k="handSigns" /><SwitchHere k="myAvatar" /><SwitchHere k="poseCoach" /><SwitchHere k="knowIt" />
    <p className="muted mt">Files that only our server uses, for photos and voice notes people work on. They are never given to a phone.</p>{SERVER.map(k => <SwitchHere key={k} k={k} />)}
    <p className="muted mt">These need no file.</p>{PLAIN.map(k => <SwitchHere key={k} k={k} />)}{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : <><table className="tbl mt"><tbody>{q.data.packs.map(p => <tr key={p.key}><td><b>{p.name}</b><div className="small muted">{mb(p.bytes)}, from {[...new Set(p.files.map(f => f.from))].join(', ')}</div>{p.licence ? <div className="small muted">{p.licence[0]}. Code: {p.licence[1]}. File: {p.licence[2]}.</div> : null}</td>
      <td>{state(p, q.data!.busy)}{p.switched.length && !(p.on && p.here) ? <div className="small"><b>{p.server && p.key !== 'places' ? 'The switch is on. Until the file is here it works in the usual way.' : 'The switch is on, but people cannot use it before the files are here.'}</b></div> : null}</td>
      <td className="r">{p.on && p.here ? <button className="btn sm ghost" disabled={busy} onClick={() => set(p, false)}>Stop giving it out</button> : <button className="btn sm" disabled={busy || q.data!.busy} onClick={() => set(p, true)}>Fetch</button>}</td></tr>)}</tbody></table>
      <button className="btn sm ghost mt" onClick={q.reload}>Look again</button> <a className="btn ghost sm" href={`#/userapp?q=${encodeURIComponent('hand signs')}`}>Numbers and choices</a></>}</Card>;
}
