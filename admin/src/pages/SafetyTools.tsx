/* Moderators' tools that had a server but no screen: live rooms running now (with an emergency stop), new accounts to look at, and web addresses the app warns about. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { Allowed } from './Allowed';
import { WorkLine, useUrgentFirst } from './WorkMeta';

const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
type Live = { id: string; title: string; hostId: string; audience: string; mode: string; startedAt: number | null; at: number; host?: { handle: string; name: string }; reasons?: string[] };
type Signup = { userId: string; handle: string; name: string; score: number; why: string | string[] | null; at: number; outcome?: string; note?: string };
type Links = { blockedDomains: string[]; version: number };

function LiveRooms() {
  const { Card } = KIT; const r = useApi<Live[]>('/admin/live'); const [why, setWhy] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const stop = async (l: Live) => { setBusy(true); setMsg(''); try { const x = await api<{ roomClosed?: boolean }>(`/admin/live/${encodeURIComponent(l.id)}/stop`, { method: 'POST', body: { reason: why[l.id].trim() } }); setMsg(x.roomClosed === false ? 'Stopped in the app, but the media room could not be closed. Try again or tell the operations team.' : 'Stopped. The host was told why.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  return <Card title="Live now" extra={<button className="btn sm ghost" onClick={r.reload}>Reload</button>}>{msg ? <p className="small" role="status">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data?.length ? <p className="muted">{r.data ? 'Nobody is live.' : 'Loading…'}</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Live</th><th>Host</th><th>Look first because</th><th>Since</th><th>Stop</th></tr></thead><tbody>
      {r.data.map(l => <tr key={l.id}><td>{l.title || 'No title'}<br /><small className="muted">{l.mode}, for {l.audience}</small></td><td>{l.host ? <>{l.host.name} {l.host.handle}<br /></> : null}<code>{l.hostId}</code></td><td className="small">{l.reasons?.join(', ')}</td><td>{when(l.startedAt ?? l.at)}</td>
        <td><div className="row"><input aria-label={`Why ${l.title || l.id} is stopped`} placeholder="Why (the host sees this)" maxLength={300} value={why[l.id] ?? ''} onChange={e => setWhy({ ...why, [l.id]: e.target.value })} /><button className="btn sm danger" disabled={busy || (why[l.id] ?? '').trim().length < 5} onClick={() => stop(l)}>Stop</button></div></td></tr>)}</tbody></table></div>}</Card>;
}

function Signups() {
  const { Card } = KIT; const first = useUrgentFirst('signups'); const [state, setState] = useState<'open' | 'closed'>('open'); const r = useApi<Signup[]>(`/admin/signup/reviews?state=${state}`); const [note, setNote] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const close = async (s: Signup, outcome: string) => { setBusy(true); setMsg(''); try { await api(`/admin/signup/reviews/${encodeURIComponent(s.userId)}`, { method: 'POST', body: { outcome, note: (note[s.userId] ?? '').trim() } }); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); } };
  return <Card title="New accounts to look at" extra={<select aria-label="Which accounts" value={state} onChange={e => setState(e.target.value as 'open')}><option value="open">To decide</option><option value="closed">Decided</option></select>}>
    <p className="note">This only records what you decided. To suspend an account, use the person’s own page first.</p>{msg ? <p className="small" role="alert">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data?.length ? <p className="muted">{r.data ? 'None.' : 'Loading…'}</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Account</th><th>Why</th><th>Decision</th></tr></thead><tbody>{first(r.data, s => state === 'open' && s.userId).map(s => <tr key={s.userId}><td>{s.name} {s.handle}<br /><small className="muted"><code>{s.userId}</code> {when(s.at)}</small>{state === 'open' ? <WorkLine q="signups" id={s.userId} at={s.at} label={s.handle} /> : null}</td>
      <td className="small">{Array.isArray(s.why) ? s.why.join(', ') : s.why}</td><td>{state === 'closed' ? `${s.outcome ?? ''} ${s.note ?? ''}` : <div className="row"><input aria-label={`Note about ${s.handle}`} placeholder="Note" maxLength={300} value={note[s.userId] ?? ''} onChange={e => setNote({ ...note, [s.userId]: e.target.value })} />
        {([['fine', 'Fine'], ['watch', 'Keep watching'], ['suspended', 'Was suspended']] as const).map(([k, l]) => <button key={k} className="btn sm ghost" disabled={busy} onClick={() => close(s, k)}>{l}</button>)}</div>}</td></tr>)}</tbody></table></div>}</Card>;
}

function BadLinks() {
  const { Card } = KIT; const r = useApi<Links>('/admin/safety/link-blocklist'); const [text, setText] = useState<{ v: string; was: number } | null>(null); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const shown = text?.v ?? (r.data?.blockedDomains ?? []).join('\n');
  const save = async () => { setBusy(true); setMsg(''); try { const x = await api<Links>('/admin/safety/link-blocklist', { method: 'PUT', body: { blockedDomains: shown.split(/\s+/).filter(Boolean), reason: why.trim(), was: text?.was } }); setText(null); setWhy(''); setMsg(`Saved: ${x.blockedDomains.length} addresses`); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Dangerous web addresses"><p className="note">The app warns people before they open a link to one of these sites. One per line, e.g. example.com. At most 5,000.</p>
    {r.error ? <Off r={r} /> : r.data ? <><textarea aria-label="Dangerous web addresses" rows={8} style={{ width: '100%' }} value={shown} onChange={e => setText({ v: e.target.value, was: text?.was ?? r.data!.version })} />
      <div className="row"><input aria-label="Reason for the change" placeholder="Reason (needed)" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || !text || why.trim().length < 3} onClick={save}>Save</button>{text ? <button className="btn sm ghost" disabled={busy} onClick={() => { setText(null); r.reload(); }}>Discard and reload</button> : null}</div></> : <p className="muted">Loading…</p>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

function Mark({ title, note, hint, acts }: { title: string; note: string; hint: string; acts: [string, (id: string) => Promise<string>][] }) {
  const { Card } = KIT; const [id, setId] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <Card title={title}><p className="note">{note}</p><div className="row"><input aria-label={hint} placeholder={hint} maxLength={40} value={id} onChange={e => { setId(e.target.value); setMsg(''); }} />
    {acts.map(([l, fn]) => <button key={l} className="btn sm" disabled={busy || !id.trim()} onClick={async () => { setBusy(true); setMsg(''); try { setMsg(await fn(encodeURIComponent(id.trim()))); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } }}>{l}</button>)}</div>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
const sensitive = (kind: string, on: boolean) => async (id: string) => { await api(`/admin/labels/${kind}/${id}`, { method: 'PUT', body: { sensitive: on } }); return on ? 'Marked as sensitive' : 'No longer marked'; };
const ai = (on: boolean) => async (id: string) => { await api(`/admin/posts/${id}/ai-label`, { method: 'POST', body: { on } }); return on ? 'Labelled. The author can’t take it off.' : 'Label taken off'; };
const SensitivePost = () => <Mark title="Sensitive post" note="Safe search leaves it out." hint="Post id" acts={[['Mark', sensitive('post', true)], ['Take the mark off', sensitive('post', false)]]} />;
const SensitivePerson = () => <Mark title="Sensitive profile" note="Safe search leaves the person out." hint="Person’s id" acts={[['Mark', sensitive('user', true)], ['Take the mark off', sensitive('user', false)]]} />;
const AiLabel = () => <Mark title="Made with AI" note="Adds the label to a post whose author left it out." hint="Post id" acts={[['Add the label', ai(true)], ['Take it off', ai(false)]]} />;
const Rescan = () => <Mark title="Check a file again" note="The file is hidden until the check is done." hint="File id" acts={[['Check again', async id => { const x = await api<{ status: string; scanner: boolean }>(`/admin/media/${id}/rescan`, { method: 'POST' }); return x.scanner ? `Result: ${x.status}` : 'No scanner is connected, so the file waits for a person.'; }]]} />;
export const SafetyTools = () => <Allowed cards={[['moderation', LiveRooms], ['moderation', Signups], ['moderation', BadLinks], ['moderation', AiLabel], ['moderation', Rescan], ['content', SensitivePost], ['content', SensitivePerson]]} />;
