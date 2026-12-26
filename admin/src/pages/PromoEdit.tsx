/* Change a saved promotion: PUT /admin/promotions/{id}. Part of Promotion Centre, Promotions. */
import { useState } from 'react';
import { api, uploadFile } from '../api';
import { sure } from '../Ask';
import { promoBody, promoForm, type PromoFull } from '../promoEdit';
import { ZoneMap } from './ZoneMap';
import { PromoRules } from './PromoRules';
import { extraBody, extraOf } from '../promoRules';
import { codeWord } from '../plainWords';

export function PromoEdit({ p, go, reload }: { p: PromoFull & { id: string; status: string }; go: (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>; reload: () => void }) {
  const [f, setF] = useState(() => promoForm(p)); const [x, setX] = useState(() => extraOf(p)); const [busy, setBusy] = useState(false); const draft = p.status === 'draft' || p.status === 'changes_requested';
  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { setBusy(true); try { await go(fn, ok, after); } finally { setBusy(false); } };
  const pick = (x: File) => run(async () => { const u = await uploadFile(x); setF(v => ({ ...v, media: { url: u.url, kind: x.type.startsWith('video/') ? 'video' : 'image' } })); }, 'Uploaded. Save to use it.');
  const save = async () => { if (draft || await sure('Save? It isn’t shown to anyone until it is approved again.')) void run(() => api(`/admin/promotions/${p.id}`, { method: 'PUT', body: { ...promoBody(p, f), ...extraBody(x) } }), draft ? 'Saved successfully.' : 'Saved. It is in review now.', reload); };
  return <div className="mb"><b className="small">Edit</b><div className="row wrap">
    <input aria-label="Title" placeholder="Title" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
    <input aria-label="Text" placeholder="Text" maxLength={1000} value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
    <input aria-label="Button text" placeholder="Button text" maxLength={30} value={f.label} onChange={e => setF({ ...f, label: e.target.value })} />
    <input aria-label="Button link" placeholder="https:// or vibeloop://open/" maxLength={300} value={f.link} onChange={e => setF({ ...f, link: e.target.value })} />
    <label className="small">Starts (India time) <input type="datetime-local" value={f.start} onChange={e => setF({ ...f, start: e.target.value })} /></label>
    <label className="small">Ends (India time) <input type="datetime-local" value={f.end} onChange={e => setF({ ...f, end: e.target.value })} /></label>
    <label className="small">Order (a higher number comes first) <input type="number" min={-100} max={1000} style={{ width: 80 }} value={f.order} onChange={e => setF({ ...f, order: e.target.value })} /></label>
    {p.cta?.url ? <button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { const r = await api<{ ok: boolean; why: string }>(`/admin/promotions/${p.id}/check-link`, { method: 'POST' }); if (!r.ok) throw new Error(`The link does not open: ${r.why}`); }, 'The link opens', reload)}>Check the saved link</button> : null}
    {p.channel === 'card' && p.format !== 'text' ? <><label className="small">Picture or video <input type="file" accept="image/*,video/*" disabled={busy} onChange={e => { const x = e.target.files?.[0]; if (x) void pick(x); }} /></label>
      {f.media ? <span className="small">{codeWord(f.media.kind)} added <button className="btn sm ghost" onClick={() => setF({ ...f, media: null })}>Remove it</button></span> : null}</> : null}
    <button className="btn sm" disabled={busy || !f.title.trim() || (!!f.link.trim() && !f.label.trim())} onClick={save}>Save changes</button></div>
    <PromoRules p={p} x={x} set={setX} busy={busy} run={run} />
    <details className="mt"><summary className="small">Show only inside a map area{f.shapes.length ? ` (${f.shapes.length})` : ''}</summary>
      <ZoneMap zs={[['promo', { name: p.title, countries: [], shapes: f.shapes }]]} setShapes={(_k, sh) => setF({ ...f, shapes: sh })}
        plain={{ title: 'Where this promotion is shown', note: 'With an area drawn, only people whose profile PIN code lies inside it see this promotion; someone with no PIN code does not. Leave it empty to use the states and PIN codes already set. Then press Save changes.' }} /></details></div>;
}
