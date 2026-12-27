/* R166 VibeMarks (Design System -> VibeMarks): one library of LoopVib's own marks, VL_* ids. Each mark shows our built-in icon
   until staff publish art for it. Draft -> a SECOND staff member publishes -> live; older versions roll back; "Art off" goes back to
   the built-in icon. The app uses published art only while features.vibeMarks is on (Switches page). A mark never turns a feature off.
   API: /admin/vibemarks, PUT /admin/vibemarks/{id}, POST .../publish, .../rollback {version}, .../off. Images are uploaded first via /uploads. */
import { useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { SavedFilterBar } from './SavedFilterBar';

type Art = { light: string; dark?: string | null; active?: string | null; disabled?: string | null; alt: string; version?: number; by?: string; publishedBy?: string; publishedAt?: number };
type Row = { id: string; category: string; name: string; icon: string | null; draft: Art | null; live: Art | null; history: Art[] };

export function VibeMarks() {
  const { Card, ApiErr } = KIT;
  const lib = useApi<{ categories: string[]; marks: Row[] }>('/admin/vibemarks');
  const [cat, setCat] = useState('all'); const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const [form, setForm] = useState<Art>({ light: '', dark: '', alt: '' }); const [msg, setMsg] = useState<string | null>(null);
  const rows = useMemo(() => (lib.data?.marks ?? []).filter(r => (cat === 'all' || r.category === cat) && (!q || (r.id + r.name).toLowerCase().includes(q.toLowerCase()))), [lib.data, cat, q]);
  if (lib.error) return <ApiErr msg={lib.error} off={lib.off} retry={lib.reload} />;
  if (!lib.data) return <p>Loading…</p>;
  const act = (path: string, body?: unknown, method = 'POST') => { setMsg(null); api(path, { method, body }).then(() => { setMsg('Saved successfully.'); lib.reload(); }).catch((e: any) => setMsg(e?.message ?? 'Not saved')); };
  const counts = { live: lib.data.marks.filter(r => r.live).length, draft: lib.data.marks.filter(r => r.draft).length, text: lib.data.marks.filter(r => !r.icon).length };
  return <>
    <Card title={`VibeMarks · ${lib.data.marks.length} marks`}>
      <p>{counts.live} with published art · {counts.draft} drafts waiting for a second person · {counts.text} show a text label (no built-in icon yet). People see published icons only while Vibe Marks is switched on.</p>
      <div className="row">
        <select aria-label="Category" value={cat} onChange={e => setCat(e.target.value)}><option value="all">All categories</option>{lib.data.categories.map(c => <option key={c} value={c}>{codeWord(c)}</option>)}</select>
        <input aria-label="Search id or name" placeholder="Search id or name" value={q} onChange={e => setQ(e.target.value)} />
      </div>
      <SavedFilterBar table="vibe-marks" f={{ cat: [cat, setCat, 'all'], q: [q, setQ] }} />
      {msg ? <p role="status">{msg}</p> : null}
    </Card>
    <Card title={`${rows.length} shown`}>
      <table><thead><tr><th>Id</th><th>Name</th><th>Built-in</th><th>Live</th><th>Draft</th><th /></tr></thead><tbody>
        {rows.map(r => <tr key={r.id}>
          <td><code>{r.id}</code></td><td>{r.name}</td><td>{r.icon ?? <i>text label</i>}</td>
          <td>{r.live ? `v${r.live.version}` : '—'}</td><td>{r.draft ? 'waiting' : '—'}</td>
          <td><button className="btn sm ghost" onClick={() => { setOpen(open === r.id ? null : r.id); setForm({ light: r.draft?.light ?? r.live?.light ?? '', dark: r.draft?.dark ?? r.live?.dark ?? '', alt: r.draft?.alt ?? r.live?.alt ?? r.name }); }}>{open === r.id ? 'Close' : 'Edit'}</button></td>
        </tr>)}
      </tbody></table>
    </Card>
    {open ? (() => { const r = lib.data!.marks.find(x => x.id === open)!; return <Card title={`${r.id} · ${r.name}`}>
      <div className="row"><label>Light image <input value={form.light} onChange={e => setForm({ ...form, light: e.target.value })} placeholder="/media/… (upload first)" /></label>
        <label>Dark image <input value={form.dark ?? ''} onChange={e => setForm({ ...form, dark: e.target.value })} placeholder="optional" /></label>
        <label>Spoken label <input value={form.alt} onChange={e => setForm({ ...form, alt: e.target.value })} /></label></div>
      <div className="row">
        <button className="btn sm" onClick={() => act(`/admin/vibemarks/${r.id}`, { light: form.light, dark: form.dark || null, alt: form.alt }, 'PUT')} disabled={!form.light || !form.alt}>Save draft</button>
        <button className="btn sm ghost" onClick={() => act(`/admin/vibemarks/${r.id}/publish`)} disabled={!r.draft}>Publish draft (second person)</button>
        <button className="btn sm ghost" onClick={() => act(`/admin/vibemarks/${r.id}/off`)} disabled={!r.live}>Art off (built-in icon)</button>
      </div>
      {r.history.length ? <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}><span>History:</span>{r.history.map(h => <button className="btn sm ghost" key={h.version} onClick={() => act(`/admin/vibemarks/${r.id}/rollback`, { version: h.version })}>Put v{h.version} back</button>)}</div> : null}
    </Card>; })() : null}
  </>;
}
