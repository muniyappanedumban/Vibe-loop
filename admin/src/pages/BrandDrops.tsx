/* SOC-122 Brand drops: what a brand launches, shown in Glow's Explore while features.brandDrops is on (OFF). Never in Hush.
   /admin/brands/{id}/drops (marketing perm; the server checks the brand's own admins). Opened from Promotion Centre, Brands. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, uploadFile, useApi } from '../api';
import { istToMs, msToIst } from '../schedules';

type Drop = { id: string; title: string; body: string; mediaUrl: string | null; link: string | null; launchAt: number; state: 'live' | 'scheduled' | 'archived' };
const EMPTY = { id: '', title: '', body: '', mediaUrl: '', link: '', at: '' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
/** What the form sends. An empty time keeps the old one, or publishes a new drop now. */
export const dropBody = (f: typeof EMPTY) => ({ title: f.title.trim(), body: f.body.trim(), mediaUrl: f.mediaUrl || null, link: f.link.trim() || null, launchAt: istToMs(f.at) });

export function BrandDrops({ brand, go, close }: { brand: { id: string; name: string }; go: (fn: () => Promise<unknown>, ok: string, after?: () => void) => void; close: () => void }) {
  const { Card, Gate, Pill } = KIT;
  const q = useApi<Drop[]>(`/admin/brands/${brand.id}/drops`); const [f, setF] = useState(EMPTY); const [busy, setBusy] = useState(false); const [sure, setSure] = useState('');
  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { if (busy) return; setBusy(true); try { await go(fn, ok, after); } finally { setBusy(false); } };
  const done = () => { setF(EMPTY); q.reload(); };
  const save = () => f.id ? run(() => api(`/admin/brands/${brand.id}/drops/${f.id}`, { method: 'PUT', body: dropBody(f) }), 'Drop saved', done)
    : run(() => api(`/admin/brands/${brand.id}/drops`, { method: 'POST', body: dropBody(f) }), 'Drop added', done);
  const file = (x?: File) => { if (x) run(async () => { const u = await uploadFile(x); setF(o => ({ ...o, mediaUrl: u.url })); }, 'File uploaded'); };
  return <Card title={`Drops: ${brand.name}`} extra={<button className="btn sm ghost" onClick={close}>Close</button>}>
    <p className="muted small">New products from this brand, shown in Glow’s Explore with the brand’s name. People see them only while the brandDrops switch is on.</p>
    <div className="row wrap">
      <input aria-label="Title" placeholder="Title" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
      <input aria-label="Link" placeholder="https://link (optional)" maxLength={300} value={f.link} onChange={e => setF({ ...f, link: e.target.value })} />
      <label>Show from (India time) <input type="datetime-local" value={f.at} onChange={e => setF({ ...f, at: e.target.value })} /></label>
      <label>Photo or video <input type="file" accept="image/*,video/*" disabled={busy} onChange={e => file(e.target.files?.[0])} /></label>
      {f.mediaUrl && <button className="btn sm ghost" onClick={() => setF({ ...f, mediaUrl: '' })}>Remove file</button>}
    </div>
    <textarea aria-label="Text" placeholder="Text (optional)" rows={2} maxLength={1000} value={f.body} onChange={e => setF({ ...f, body: e.target.value })} />
    <div className="row"><button className="btn prism" disabled={busy || f.title.trim().length < 3} onClick={save}>{f.id ? 'Save drop' : 'Add drop'}</button>{f.id && <button className="btn ghost" disabled={busy} onClick={() => setF(EMPTY)}>Cancel</button>}</div>
    <Gate rs={[q]}>{() => !q.data!.length ? <p className="muted">No drops yet.</p> : <table className="tbl"><thead><tr><th>Drop</th><th>Shown from</th><th>State</th><th /></tr></thead><tbody>
      {q.data!.map(d => <tr key={d.id}><td>{d.title}<div className="muted small">{d.body}</div></td><td>{when(d.launchAt)}</td><td><Pill tone={d.state === 'live' ? 'mint' : d.state === 'scheduled' ? 'blue' : 'gray'}>{d.state}</Pill></td>
        <td>{d.state !== 'archived' && <><button className="btn sm ghost" disabled={busy} onClick={() => setF({ id: d.id, title: d.title, body: d.body, mediaUrl: d.mediaUrl ?? '', link: d.link ?? '', at: d.state === 'scheduled' ? msToIst(d.launchAt) : '' })}>Edit</button>
          {sure === d.id ? <><span className="small">Archive for good? </span><button className="btn sm danger" disabled={busy} onClick={() => run(() => api(`/admin/brands/${brand.id}/drops/${d.id}/archive`, { method: 'POST' }), 'Drop archived', () => { setSure(''); if (f.id === d.id) setF(EMPTY); q.reload(); })}>Archive</button>
            <button className="btn sm ghost" onClick={() => setSure('')}>Keep</button></> : <button className="btn sm ghost" disabled={busy} onClick={() => setSure(d.id)}>Archive</button>}</>}</td></tr>)}
    </tbody></table>}</Gate>
  </Card>;
}
