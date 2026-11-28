/* Motion & Graphics Manager (website). 100 places, each its own switch, grouped by section, plus group switches and a
   master. Graphic slots take an image uploaded here through the existing POST /media (scanned, EXIF-stripped).
   /admin/motion (GET config.read, PUT config.write), /admin/motion/rollback. Everything starts OFF; every change is audited. */
import { useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi, API_URL, getToken } from '../api';

type Place = { key: string; group: string; where: string; what: string; motion: boolean };
type S = { enabled: boolean; items: Record<string, boolean>; graphics: Record<string, string | null>; places: Place[]; groups: string[];
  slots: { key: string; where: string }[]; history: { at: number; by: string; on: number }[] };
const when = (t: number) => new Date(t).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function MotionManager() {
  const { Card, Gate, Toggle, Pill } = KIT;
  const s = useApi<S>('/admin/motion');
  const [msg, setMsg] = useState<string | null>(null); const [q, setQ] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, ok: string) => { try { await fn(); setMsg(ok); s.reload(); } catch (e) { setMsg((e as Error).message); } };
  const put = (b: object, ok = 'Saved — live on the website within 5 minutes') => run(() => api('/admin/motion', { method: 'PUT', body: b }), ok);
  const upload = async (slot: string, f: File) => {
    setBusy(slot);
    try {
      const fd = new FormData(); fd.append('file', f);
      const r = await fetch(API_URL + '/media', { method: 'POST', body: fd, headers: { Authorization: 'Bearer ' + getToken() } });
      const j = await r.json(); if (!r.ok) throw new Error(j.detail || 'Upload failed');
      if (j.kind !== 'image') throw new Error('Graphic slots take images only');
      await put({ graphics: { [slot]: j.url } }, 'Graphic uploaded and placed');
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(null); }
  };
  return <Gate rs={[s]}>{() => { const d = s.data!; const on = Object.values(d.items).filter(Boolean).length;
    const list = d.places.filter(p => (p.where + p.what + p.group + p.key).toLowerCase().includes(q.toLowerCase()));
    return <div className="grid">
      <Card title="Motion & Graphics Manager" extra={d.enabled ? <Pill tone="mint">On · {on}/100 places</Pill> : <Pill tone="gray">Off</Pill>}>
        <p className="note">Animations and graphics for the public website, placed one by one. Each place is its own switch and starts off. People who set “reduce motion” on their device never see movement. Nothing plays sound. Hush places stay slow and quiet.</p>
        {msg && <div className="note" role="status">{msg}</div>}
        <div className="row"><Toggle on={d.enabled} label="Motion & graphics on" onClick={() => put({ enabled: !d.enabled })} /><span><b>Master switch</b> — off removes every animation and graphic at once</span></div>
        <div className="row"><input placeholder="Search places…" value={q} onChange={e => setQ(e.target.value)} style={{ flex: 1 }} /></div>
      </Card>
      {d.groups.map(g => { const ps = list.filter(p => p.group === g); if (!ps.length) return null; const n = ps.filter(p => d.items[p.key]).length;
        return <Card key={g} title={`${g} · ${n}/${ps.length}`} extra={<div className="row">
          <button className="btn sm" onClick={() => put({ groups: { [g]: true } })}>All on</button><button className="btn sm ghost" onClick={() => put({ groups: { [g]: false } })}>All off</button></div>}>
          {ps.map(p => <div key={p.key} className="row"><Toggle on={d.items[p.key]} label={p.what} onClick={() => put({ items: { [p.key]: !d.items[p.key] } })} />
            <span><b>{p.where}</b> — {p.what} <span className="small">{p.motion ? '· motion' : '· design'}</span></span></div>)}
        </Card>; })}
      <Card title="Graphics (your uploads)">
        <p className="note">JPEG, PNG, WebP or GIF up to 5 MB. Uploads are safety-scanned and location data is removed. An empty slot shows nothing.</p>
        {d.slots.map(sl => <div key={sl.key} className="row wrap">
          <b style={{ minWidth: 220 }}>{sl.where}</b>
          {d.graphics[sl.key] ? <img src={API_URL + d.graphics[sl.key]} alt="" style={{ height: 40, borderRadius: 6 }} /> : <span className="small">Empty</span>}
          <label className="btn sm">{busy === sl.key ? 'Uploading…' : 'Upload'}<input type="file" accept="image/jpeg,image/png,image/webp,image/gif" style={{ display: "none" }} onChange={e => e.target.files?.[0] && upload(sl.key, e.target.files[0])} /></label>
          {d.graphics[sl.key] && <button className="btn sm ghost" onClick={() => put({ graphics: { [sl.key]: null } }, 'Graphic removed')}>Remove</button>}
        </div>)}
      </Card>
      <Card title="History" extra={d.history.length > 0 && <button className="btn sm" onClick={() => confirm('Restore the previous version?') && run(() => api('/admin/motion/rollback', { method: 'POST' }), 'Rolled back')}>Roll back last change</button>}>
        {d.history.length ? <ul className="small">{d.history.map((h, i) => <li key={i}>{when(h.at)} · before a change by {h.by} · {h.on} places were on</li>)}</ul> : <p className="note">No changes yet.</p>}
      </Card>
    </div>; }}</Gate>;
}
