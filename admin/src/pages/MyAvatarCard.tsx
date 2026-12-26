/* My own avatar (owner, 26 Dec 2026): on RAJI, Studio. The switch, who may use it, the admin's values, and how many there are. Staff never see a face, a recipe or a name here: the server has no way to give them (my_avatar.py). */
import { KIT } from '../App';
import { useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
type Counts = { total: number; fromPhotos: number; byHand: number; files: boolean };
const LEVELS: [string, string, boolean][] = [['1. Light', 'On the phone, for older phones', true], ['2. Clear', 'On the phone, with a finer head', true], ['3. Fine', 'Needs a graphics server', false], ['4. Film', 'Needs a graphics server', false]];
export function MyAvatarCard() {
  const { Card, Pill } = KIT; const q = useApi<Counts>('/admin/my-avatar');
  return <Card title="My own avatar"><p className="muted">A person makes a drawn avatar and a 3D head from one to five own photos, after a clear yes. Their phone does the work: photos are not sent and not kept. We keep only steps, colours and choices, for that person alone. For people of 18 and over.</p>
    <SwitchHere k={['avatarMoods', 'myAvatar']} />
    {q.error ? <Off r={q} /> : !q.data ? <p className="muted" role="status">Loading…</p> : <p>{q.data.total} kept now: {q.data.fromPhotos} from photos, {q.data.byHand} by hand. {q.data.files ? 'The files for photos are here.' : <b>The files for photos are not fetched yet: people can only choose by hand. <a className="link" href="#/madebypeople">Fetch them under “Files for the camera”</a>.</b>}</p>}
    <table className="tbl"><tbody>{LEVELS.map(([n, w, may]) => <tr key={n}><td><b>{n}</b><div className="small muted">{w}</div></td><td className="r"><Pill tone={may ? 'mint' : 'gray'}>{may ? 'Can be offered' : 'Can’t be switched on'}</Pill></td></tr>)}</tbody></table>
    <div className="row wrap mt" style={{ gap: 8 }}><a className="btn ghost sm" href={`#/userapp?q=${encodeURIComponent('My own avatar')}`}>Photos, styles, levels, festivals, days</a><a className="btn ghost sm" href={`#/switchdesk?q=${encodeURIComponent('My own avatar')}`}>Who may use it</a><button className="btn sm ghost" onClick={q.reload}>Look again</button></div></Card>;
}
