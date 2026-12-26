// The same video posted twice (features.sameVideo, OFF): public videos that look like an earlier one, for staff to look at. Nothing is removed here. GET /admin/same-videos.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Side = { id: string; by: string; at: number; text: string; url: string };
type Pair = { id: string; exact: boolean; sameAuthor: boolean; new: Side; old: Side; seen: { by: string; at: number } | null };
const day = (ms: number) => new Date(ms).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });

export default function SameVideosCard() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('samevideos'); const [d, setD] = useState<{ on: boolean; since: number | null; items: Pair[] } | null>(null); const [seen, setSeen] = useState(false); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => api<{ on: boolean; since: number | null; items: Pair[] }>(`/admin/same-videos?seen=${seen}`).then(x => { setD(x); setMsg(''); }).catch(e => setMsg((e as Error).message)), [seen]);
  useEffect(() => { void load(); }, [load]);
  const looked = async (id: string) => { setBusy(true); try { await api(`/admin/same-videos/${id}/seen`, { method: 'POST' }); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const side = (title: string, s: Side) => <td><b>{title}</b><br />{s.by} <span className="muted">{day(s.at)}</span><br />{s.text ? <>{s.text}<br /></> : null}<span className="mono muted">{s.id}</span></td>;
  return <Card title="Same video posted twice" extra={<label><input type="checkbox" checked={seen} onChange={e => setSeen(e.target.checked)} /> Already looked at</label>}>
    <p className="muted">Only public videos are compared, once an hour. Nothing is removed or held by this list. {d?.since ? `Videos posted since ${day(d.since)} are compared.` : null} {d && !d.on ? <Pill tone="gray">switch is off</Pill> : null}</p>
    {msg ? <p role="status">{msg}</p> : null}
    {!d ? (msg ? null : <p>Loading…</p>) : d.items.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>New</th><th>Earlier</th><th>What was found</th><th /></tr></thead><tbody>{first(d.items, p => !p.seen && p.id).map(p => <tr key={p.id}>{side('New', p.new)}{side('Earlier', p.old)}
      <td>{p.exact ? 'The same file' : 'Looks the same'}{p.sameAuthor ? <><br /><span className="muted">Both by the same person</span></> : null}{p.seen ? null : <WorkLine q="samevideos" id={p.id} at={p.new.at} label={`the video ${p.id}`} />}</td>
      <td>{p.seen ? <span className="muted">{p.seen.by}, {day(p.seen.at)}</span> : <button type="button" className="btn sm ghost" disabled={busy} onClick={() => looked(p.id)}>Looked at</button>}</td></tr>)}</tbody></table></div> : <p>Nothing to look at.</p>}
  </Card>;
}
