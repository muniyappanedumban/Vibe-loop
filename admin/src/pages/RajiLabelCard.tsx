// The assistant's name, version, line and "what is new" (server rji_label.py; owner 14 Dec). GET/PUT /admin/raji/label, POST .../keep, .../back.
// "Next" is seen only by people the release of the rajiLabel feature has reached (Feature registry: staff, a percentage, a state, everyone);
// everyone else sees "Live". These are words only: saving them changes no switch and no model.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Words = { name: string; version: string; line: string; whatsNew: string[] };
type View = { next: Words | null; live: Words; before: Words | null; defaults: Words; switchKey: string; note: string; did?: string };
const show = (w: Words) => `${w.name} ${w.version} · ${w.line}`;

export default function RajiLabelCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<View | null>(null); const [f, setF] = useState<Words | null>(null); const [news, setNews] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const take = (v: View) => { setD(v); const w = v.next ?? v.live; setF(w); setNews((w.whatsNew ?? []).join('\n')); };
  useEffect(() => { api<View>('/admin/raji/label').then(take).catch(e => setMsg((e as Error).message)); }, []);
  const run = async (path: string, method: string, body?: unknown, done = 'Saved successfully.') => {
    setBusy(true); setMsg('');
    try { take(await api<View>(path, { method, ...(body ? { body } : {}) })); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (!d || !f) return <Card title="Name and version">{msg ? <p>{msg}</p> : <p>Loading…</p>}</Card>;
  return <Card title="Name and version" extra={<Pill tone={d.next ? 'coral' : 'mint'}>{d.next ? 'a new label is being released' : 'one label for everyone'}</Pill>}>
    <p>Live now: <b>{show(d.live)}</b></p>
    {d.next ? <p>Next: <b>{show(d.next)}</b>. Seen only by people the release has reached. Release it in Feature registry under <code>{d.switchKey}</code>.</p> : null}
    {d.before ? <p>Before: {show(d.before)}</p> : null}
    <div style={{ display: 'grid', gap: 8, maxWidth: 520 }}>
      <label>Name<input value={f.name} maxLength={20} onChange={e => setF({ ...f, name: e.target.value })} /></label>
      <label>Version<input value={f.version} maxLength={12} onChange={e => setF({ ...f, version: e.target.value })} /></label>
      <label>Line under the name<input value={f.line} maxLength={80} onChange={e => setF({ ...f, line: e.target.value })} /></label>
      <label>What is new (one line each, 8 at most)<textarea rows={4} value={news} onChange={e => setNews(e.target.value)} /></label>
    </div>
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
      <button type="button" className="btn sm" disabled={busy || !f.name.trim() || !f.version.trim()} onClick={() => run('/admin/raji/label', 'PUT', { ...f, whatsNew: news.split('\n').map(x => x.trim()).filter(Boolean) }, 'Saved as "next". Nobody sees it until you release it.')}>Save as next</button>
      <button type="button" className="btn sm" disabled={busy || !d.next} onClick={() => run('/admin/raji/label/keep', 'POST', undefined, 'Kept: everyone sees it now.')}>Keep for everyone</button>
      <button type="button" className="btn sm" disabled={busy || (!d.next && !d.before)} onClick={() => run('/admin/raji/label/back', 'POST', undefined, 'Done.')}>{d.next ? 'Drop the new label' : 'Go back one version'}</button>
    </div>
    <p style={{ opacity: 0.75 }}>{d.note}</p>
    {msg ? <p>{msg}</p> : null}
  </Card>;
}
