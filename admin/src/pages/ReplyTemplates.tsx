/* Reply templates for support and grievances: each with its own text per language, ON or OFF, and the last 20 versions to go back to.
   GET/PUT /admin/speakup/canned, GET /admin/speakup/canned/history. A save names the version it began with; somebody else's newer one is never overwritten. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type T = { id: string; title: string; text: string; texts?: Record<string, string>; on?: boolean };
type H = { version: number; current: T[]; earlier: { version: number; by: string; at: number; items: T[] }[] };
const LANGS = ['hi', 'ta', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'or', 'as', 'ur', 'ne', 'sd', 'sa', 'ks', 'kok', 'mai', 'doi', 'brx', 'mni', 'sat'];
const name = (l: string) => { try { return new Intl.DisplayNames(['en'], { type: 'language' }).of(l) ?? l; } catch { return l; } };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const problem = (ts: T[]) => { const x = ts.find(t => !/^[a-z0-9_-]{2,32}$/.test(t.id) || t.title.trim().length < 2 || t.text.trim().length < 2 || Object.values(t.texts ?? {}).some(v => !v.trim()));
  return x ? `“${x.title || x.id || 'New template'}” needs a short name, a title and a text in every language you added.` : new Set(ts.map(t => t.id)).size < ts.length ? 'Two templates have the same short name.' : ''; };

export function ReplyTemplates() {
  const { Card, Gate, Toggle } = KIT; const r = useApi<H>('/admin/speakup/canned/history');
  const [items, setItems] = useState<T[]>([]); const [dirty, setDirty] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  useEffect(() => { if (r.data && !dirty) setItems(r.data.current); }, [r.data]);      // what is being written stays when the list loads again
  const change = (v: T[]) => { setItems(v); setDirty(true); setMsg(''); };
  const set = (i: number, p: Partial<T>) => change(items.map((t, k) => (k === i ? { ...t, ...p } : t)));
  const save = async () => { setBusy(true); try { await api(`/admin/speakup/canned?was=${r.data!.version}`, { method: 'PUT', body: items }); setDirty(false); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const bad = problem(items);
  return <Card title="Reply templates"><Gate rs={[r]}>{() => <>
    <p className="small muted">{'You can write {name}, {ticket}, {agent} and {status}; they are filled in when the reply is sent.'}</p>
    {items.map((t, i) => <fieldset key={i} className="mt"><legend className="small">{t.title || 'New template'}</legend>
      <div className="row"><input aria-label="Short name" placeholder="short-name" value={t.id} maxLength={32} onChange={e => set(i, { id: e.target.value.toLowerCase() })} /><input aria-label="Title" placeholder="Title" value={t.title} maxLength={60} onChange={e => set(i, { title: e.target.value })} />
        <Toggle on={t.on !== false} label={`${t.title || 'Template'} can be used`} onClick={() => set(i, { on: t.on === false })} /><button className="btn sm ghost" onClick={() => change(items.filter((_, k) => k !== i))}>Remove</button></div>
      <textarea aria-label={`${t.title}: English text`} rows={3} style={{ width: '100%' }} maxLength={1000} value={t.text} onChange={e => set(i, { text: e.target.value })} />
      {Object.entries(t.texts ?? {}).map(([l, v]) => <div key={l}><span className="small">{name(l)}</span> <button className="btn sm ghost" onClick={() => { const x = { ...t.texts }; delete x[l]; set(i, { texts: x }); }}>Remove {name(l)}</button>
        <textarea aria-label={`${t.title}: ${name(l)}`} lang={l} rows={2} style={{ width: '100%' }} maxLength={1000} value={v} onChange={e => set(i, { texts: { ...t.texts, [l]: e.target.value } })} /></div>)}
      <select aria-label={`Add a language to ${t.title}`} value="" onChange={e => { if (e.target.value) set(i, { texts: { ...t.texts, [e.target.value]: '' } }); }}><option value="">Add a language…</option>{LANGS.filter(l => !(l in (t.texts ?? {}))).map(l => <option key={l} value={l}>{name(l)}</option>)}</select></fieldset>)}
    <div className="row mt"><button className="btn sm ghost" disabled={items.length >= 50} onClick={() => change([...items, { id: '', title: '', text: '', texts: {}, on: true }])}>Add a template</button>
      <button className="btn sm prism" disabled={busy || !dirty || !!bad} aria-busy={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>{dirty ? <button className="btn sm ghost" disabled={busy} onClick={() => { setDirty(false); setItems(r.data!.current); setMsg(''); }}>Undo my changes</button> : null}</div>
    {(dirty && bad) || msg ? <p className="small" role="status">{(dirty && bad) || msg}</p> : null}
    {r.data!.earlier.length ? <details className="mt"><summary className="small">Earlier versions</summary>{r.data!.earlier.map(h => <div key={h.version} className="row small"><span>{when(h.at)} · replaced by {h.by} · {h.items.map(t => t.title).join(', ') || 'no templates'}</span>
      <button className="btn sm ghost" disabled={busy} onClick={() => change(h.items)}>Open this version</button></div>)}<p className="small muted">An opened version goes live when you save it.</p></details> : null}
  </>}</Gate></Card>;
}
