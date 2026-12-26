/* Moods (owner, 3 Dec 2026): what people may do with them, reported Moods, and stopping one account. GET/PUT /admin/moods (config; a reason is required and audited);
   reports and limits need moderation. Staff only set what is possible: a person's own audience, city and Glow choices are never widened. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { API_URL, api, useApi } from '../api';
import { Calm, CalmSwitch } from '../calmView';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type V = boolean | number; type Cfg = { values: Record<string, V>; ranges: Record<string, { min: number; max: number }> };
type Rep = { id: string; reason: string; status: string; at: number; state: 'here' | 'held' | 'gone'; kind: string | null; owner: { id: string; name: string; handle: string } | null };
type Full = Rep & { text: string; moji: number | null; media: { url: string; kind: string; mime?: string } | null };
type Who = { id: string; name: string; handle: string };
const H = 'defaults.hush.moods.', F = 'features.';
const GROUPS: [string, [string, string, string?][]][] = [
  ['Where Moods work', [[F + 'statuses', 'Moods in Hush'], [F + 'moodGlow', 'Moods in Glow', 'Only Moods their owner made for everyone and chose to show there'], [H + 'post', 'People can post new Moods', 'Off: existing Moods stay until they end']]],
  ['Photos, videos and voice', [[F + 'moodMedia', 'Photos, videos and voice', 'Off: only text and VibeMoji'], [H + 'photo', 'Photos'], [H + 'video', 'Videos'], [H + 'voice', 'Voice'], ['limits.moodVideoSec', 'Longest video', 'seconds'], ['limits.moodFileMB', 'Largest file', 'MB']]],
  ['Time and privacy', [['limits.statusHours', 'Moods end after', 'hours; people can choose a shorter time'], [F + 'moodCity', 'City on Moods', 'Each person must also switch it on'], [H + 'viewers', 'Owners see who viewed'], [F + 'moodCircle', 'Choose who can see a Mood', 'Selected people, hide from, and mute']]],
  ['Private archive of old Moods', [[F + 'moodArchive', 'Offer it to people', 'Off: nobody sees it, nothing new is kept, and old ones stay closed but are not deleted. On: each person still chooses for themselves. It also needs the Archive feature.'], ['limits.moodKeepMax', 'Most Moods one person can keep', 'When full, the app asks them to delete some. Nothing is deleted by itself.']]],
  ['Reactions and replies', [[H + 'reactions', 'Reactions'], [H + 'replies', 'Private replies']]],
];

type Old = { people: number; moods: number; bytes: number; off: Who[] };
const space = (b: number) => b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : `${(b / 1e6).toFixed(1)} MB`;
/** Old Moods: numbers, and off for one person (mood_archive.py). Nothing here opens anybody's kept Moods. */
function OldMoods() {
  const { Card } = KIT; const q = useApi<Old>('/admin/moods/archive'); const [name, setName] = useState(''); const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const put = async (user: string, on: boolean) => { setBusy(true); try { await api('/admin/moods/archive/person', { method: 'PUT', body: { user, on, reason: why.trim() } }); setName(''); setWhy(''); setMsg(on ? 'Allowed again. They choose for themselves.' : 'Off for this person. Their old Moods are closed, not deleted.'); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const d = q.data; const line = (l: string, v: string) => <div className="frow"><div className="grow"><b>{l}</b></div><b>{v}</b></div>;
  return <Card title="Old Moods: numbers, and one person">{!d ? <p className="muted">{q.error ?? 'Loading…'}</p> : <>
    {line('People who turned it on', d.people.toLocaleString('en-IN'))}{line('Moods kept', d.moods.toLocaleString('en-IN'))}{line('Space used', space(d.bytes))}
    <p className="muted small">Nobody here can open a person’s kept Moods. A reported Mood shows under Reported Moods, as before.</p>
    <div className="row"><input aria-label="Person to switch Old Moods off for" placeholder="@ID" value={name} onChange={e => setName(e.target.value)} /><input style={{ flex: 1, minWidth: 220 }} maxLength={300} aria-label="Reason for Old Moods change" placeholder="Reason (saved in the audit log)" value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm danger" disabled={busy || name.trim().length < 2 || why.trim().length < 5} onClick={() => put(name.trim(), false)}>Turn off for them</button></div>
    {d.off.map(u => <div key={u.id} className="frow"><div className="grow"><b>{u.name}</b><small className="muted">{u.handle}</small></div><button className="btn sm ghost" title="Write a reason first" disabled={busy || why.trim().length < 5} onClick={() => put(u.id, true)}>Allow again</button></div>)}</>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

export function Moods() {
  const { Card, Toggle, useSettings } = KIT; const st = useSettings();
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const has = (p: string) => !!me.data?.perms.includes(p), cfg = has('config.read'), mod = has('moderation.read');      // a person sees the cards they can use
  const [c, setC] = useState<Cfg | null>(null); const [d, setD] = useState<Record<string, V>>({}); const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const first = useUrgentFirst('reports'); const [reps, setReps] = useState<Rep[] | null>(null); const [open, setOpen] = useState<Full | null>(null); const [code, setCode] = useState(''); const [rmsg, setRmsg] = useState<string | null>(null);
  const [who, setWho] = useState<Who[] | null>(null); const [name, setName] = useState(''); const [lwhy, setLwhy] = useState(''); const [lmsg, setLmsg] = useState<string | null>(null);
  const load = useCallback(() => {
    if (cfg) api<Cfg>('/admin/moods').then(setC).catch(e => setMsg((e as Error).message));
    if (!mod) return;
    api<Rep[]>('/admin/moods/reports').then(setReps).catch(e => setRmsg((e as Error).message));
    api<Who[]>('/admin/moods/limited').then(setWho).catch(e => setLmsg((e as Error).message));
  }, [cfg, mod]);
  useEffect(load, [load]);
  const go = async (f: () => Promise<void>, say: (m: string) => void) => { setBusy(true); try { await f(); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  const val = (k: string) => d[k] ?? c?.values[k]; const changed = c ? Object.keys(d).filter(k => d[k] !== c.values[k]) : [];
  const wrong = changed.some(k => c!.ranges[k] && (!Number.isInteger(d[k]) || +d[k]! < c!.ranges[k]!.min || +d[k]! > c!.ranges[k]!.max));
  const save = () => go(async () => { setC(await api<Cfg>('/admin/moods', { method: 'PUT', body: { reason: why.trim(), values: Object.fromEntries(changed.map(k => [k, d[k]])) } })); setD({}); setWhy(''); setMsg('Saved, with your reason in the audit log.'); }, setMsg);
  const decide = (status: 'approved' | 'removed') => go(async () => { await api(`/admin/reports/${open!.id}`, { method: 'PATCH', body: { status, reasonCode: code } }); setOpen(null); setCode(''); setRmsg(status === 'removed' ? 'Mood removed for everyone.' : 'Report closed. The Mood stays.'); setReps(await api<Rep[]>('/admin/moods/reports')); }, setRmsg);
  const limit = (user: string, on: boolean) => go(async () => { setWho(await api<Who[]>('/admin/moods/limited', { method: 'PUT', body: { user, on, reason: lwhy.trim() } })); setName(''); setLwhy(''); setLmsg(on ? 'They can’t post Moods now, and were told.' : 'They can post Moods again.'); }, setLmsg);
  return <div className="grid">
    {cfg ? <p className="muted">These set what is possible. They never make someone’s private Mood more public. For one plan, group, city or person, use <a href="#/userapp">User App Settings</a> and <a href="#/limits">Limits and groups</a>.</p> : null}
    {!cfg ? null : !c ? <Card title="Settings"><p className="muted">{msg ?? 'Loading…'}</p></Card> : <>
      {GROUPS.map(([title, rows]) => <Card key={title} title={title}>{rows.map(([k, l, sub]) => <div key={k} className="frow"><div className="grow"><b>{l}</b>{sub ? <small className="muted">{sub}</small> : null}</div>
        {c.ranges[k] ? <input type="number" aria-label={l} min={c.ranges[k]!.min} max={c.ranges[k]!.max} value={Number.isNaN(val(k)) ? '' : Number(val(k))} onChange={e => setD({ ...d, [k]: e.target.valueAsNumber })} style={{ width: 100 }} />
          : <Toggle label={l} on={val(k) === true} disabled={busy} onClick={() => setD({ ...d, [k]: val(k) !== true })} />}</div>)}</Card>)}
      <Card title="Save changes"><div className="row"><input className="wide" style={{ flex: 1, minWidth: 220 }} maxLength={300} aria-label="Reason for the change" placeholder="Reason for the change (saved in the audit log)" value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm" disabled={busy || wrong || !changed.length || why.trim().length < 5} onClick={save}>Save changes</button></div>{wrong ? <p className="small" role="status">A number is outside its range.</p> : msg ? <p className="small" role="status">{msg}</p> : null}</Card><OldMoods /></>}
    {mod ? <><Card title={`Reported Moods${reps ? ` · ${reps.length}` : ''}`}>
      {reps && !reps.length ? <p className="muted small">No reports waiting.</p> : null}
      {first(reps ?? [], r => r.id).map(r => <div key={r.id} className="frow"><div className="grow"><b>{r.reason}</b><small className="muted">{r.owner ? `${r.owner.name} ${r.owner.handle}` : 'Account not found'} · {r.kind ?? 'Mood'} · {r.state === 'here' ? 'still showing' : r.state === 'held' ? 'ended or deleted; kept for this decision' : 'gone'}</small><WorkLine q="reports" id={r.id} at={r.at} label={`the report ${r.id}`} /></div>
        <button className="btn sm ghost" disabled={busy} onClick={() => go(async () => { setCode(''); setOpen(await api<Full>(`/admin/moods/reports/${r.id}`)); }, setRmsg)}>Open</button></div>)}
      {open ? <div className="mt"><p className="small muted">Opening it was written to the audit log.</p><CalmSwitch />
        {open.media ? open.media.kind === 'image' ? <Calm label="reported picture"><img alt="Reported Mood" src={API_URL + open.media.url} style={{ maxWidth: '100%', maxHeight: 420 }} /></Calm> : open.media.kind === 'video' ? <Calm label="reported video"><video controls src={API_URL + open.media.url} style={{ maxWidth: '100%', maxHeight: 420 }} /></Calm> : <audio controls src={API_URL + open.media.url} /> : null}
        {open.text ? <p>{open.text}</p> : null}{open.moji != null ? <p>VibeMoji {open.moji}</p> : null}
        <div className="row">{!st.settings ? <input aria-label="Reason code" placeholder="Reason code" maxLength={20} value={code} onChange={e => setCode(e.target.value)} /> : <select aria-label="Reason code" value={code} onChange={e => setCode(e.target.value)}><option value="">Reason code…</option>{st.settings.moderation.reasons.map(x => <option key={x.code} value={x.code}>{x.code} · {x.label}</option>)}</select>}
          <button className="btn sm ghost" disabled={busy || !code} onClick={() => decide('approved')}>Keep the Mood</button><button className="btn sm danger" disabled={busy || !code} onClick={() => decide('removed')}>Remove for everyone</button><button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button></div></div> : null}
      {rmsg ? <p className="small" role="status">{rmsg}</p> : null}
    </Card>
    <Card title="Limit an account"><p className="muted small">Stops one person from posting Moods. They are told. Everything else keeps working.</p>
      <div className="row"><input aria-label="Account" placeholder="@ID" value={name} onChange={e => setName(e.target.value)} /><input style={{ flex: 1, minWidth: 220 }} maxLength={300} aria-label="Reason" placeholder="Reason (saved in the audit log)" value={lwhy} onChange={e => setLwhy(e.target.value)} />
        <button className="btn sm danger" disabled={busy || name.trim().length < 2 || lwhy.trim().length < 5} onClick={() => limit(name.trim(), true)}>Stop posting</button></div>
      {who?.map(u => <div key={u.id} className="frow"><div className="grow"><b>{u.name}</b><small className="muted">{u.handle}</small></div><button className="btn sm ghost" title="Write a reason first" disabled={busy || lwhy.trim().length < 5} onClick={() => limit(u.id, false)}>Allow again</button></div>)}
      {lmsg ? <p className="small" role="status">{lmsg}</p> : null}</Card></> : null}
  </div>;
}
