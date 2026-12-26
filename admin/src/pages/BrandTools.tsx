/* One brand: which staff may post for it, and its drops (short announcements with a start time). Part of Promotion Centre, Brands. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, uploadFile } from '../api';
import { Off } from '../TurnOn';
import { msToIst, istToMs } from '../schedules';

type Drop = { id: string; title: string; body: string; mediaUrl: string | null; link: string | null; launchAt: number; state: 'live' | 'scheduled' | 'archived' };
const NEW = { id: '', title: '', body: '', mediaUrl: '', link: '', at: '', was: '' };

export function BrandTools({ id, name, admins, active, reload }: { id: string; name: string; admins: string[]; active: boolean; reload: () => void }) {
  const { Card, Pill } = KIT; const b = `/admin/brands/${encodeURIComponent(id)}`; const r = useApi<Drop[]>(`${b}/drops`);
  const [staff, setStaff] = useState(admins.join(' ')); const [f, setF] = useState(NEW); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const save = async () => { const body = { title: f.title.trim(), body: f.body.trim(), mediaUrl: f.mediaUrl || null, link: f.link.trim() || null, launchAt: f.id && f.at === f.was ? null : istToMs(f.at) ?? (f.id ? Date.now() : null) };      // null keeps the start of a drop being edited
    if (await go(() => api(f.id ? `${b}/drops/${encodeURIComponent(f.id)}` : `${b}/drops`, { method: f.id ? 'PUT' : 'POST', body }), 'Saved successfully.')) { setF(NEW); r.reload(); } };
  const saveStaff = async () => { if (await go(() => api(`${b}/admins`, { method: 'PUT', body: { userIds: staff.split(/[\s,]+/).filter(Boolean) } }), 'Saved successfully.')) reload(); };
  return <Card title={`${name}: staff and drops`}>
    <p className="note">Ids of the staff who may post for this brand. Empty: all marketing staff.</p>
    <div className="row"><input aria-label="Staff ids" style={{ minWidth: 260 }} value={staff} onChange={e => setStaff(e.target.value)} /><button className="btn sm" disabled={busy || staff.trim() === admins.join(' ')} onClick={saveStaff}>Save staff</button></div>
    {r.error ? <Off r={r} /> : !r.data?.length ? <p className="muted mt">{r.data ? 'No drops yet.' : 'Loading…'}</p> : <table className="tbl mt"><thead><tr><th>Drop</th><th>Starts (India time)</th><th /></tr></thead><tbody>{r.data.map(d => <tr key={d.id}><td>{d.title} <Pill tone={d.state === 'live' ? 'green' : 'amber'}>{d.state}</Pill><div className="small muted">{d.body}</div></td><td>{msToIst(d.launchAt).replace('T', ' ')}</td>
      <td>{d.state === 'archived' || !active ? null : <div className="row"><button className="btn sm ghost" disabled={busy} onClick={() => setF({ id: d.id, title: d.title, body: d.body ?? '', mediaUrl: d.mediaUrl ?? '', link: d.link ?? '', at: msToIst(d.launchAt), was: msToIst(d.launchAt) })}>Edit</button>
        <button className="btn sm ghost" disabled={busy} onClick={async () => { if (await go(() => api(`${b}/drops/${encodeURIComponent(d.id)}/archive`, { method: 'POST' }), 'Taken down')) { if (f.id === d.id) setF(NEW); r.reload(); } }}>Take down</button></div>}</td></tr>)}</tbody></table>}
    {active ? <><p className="mt"><b>{f.id ? 'Edit drop' : 'New drop'}</b></p><div className="row" style={{ flexWrap: 'wrap' }}>
      <input aria-label="Title" placeholder="Title" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /><input aria-label="Text" placeholder="Text" maxLength={1000} value={f.body} onChange={e => setF({ ...f, body: e.target.value })} />
      <input aria-label="Link" placeholder="https://" maxLength={300} value={f.link} onChange={e => setF({ ...f, link: e.target.value })} /><label className="small">Starts (India time; empty: now) <input type="datetime-local" value={f.at} onChange={e => setF({ ...f, at: e.target.value })} /></label>
      <label className="small">Picture or video <input type="file" accept="image/*,video/*" disabled={busy} onChange={e => { const x = e.target.files?.[0]; if (x) go(async () => { const u = await uploadFile(x); setF(v => ({ ...v, mediaUrl: u.url })); }, 'Uploaded'); }} /></label>{f.mediaUrl ? <button className="btn sm ghost" onClick={() => setF({ ...f, mediaUrl: '' })}>Without the picture</button> : null}
      <button className="btn sm" disabled={busy || f.title.trim().length < 3 || (!!f.link.trim() && !/^https:\/\/\S+$/.test(f.link.trim()))} onClick={save}>Save drop</button>{f.id ? <button className="btn sm ghost" onClick={() => setF(NEW)}>Cancel</button> : null}</div></> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
