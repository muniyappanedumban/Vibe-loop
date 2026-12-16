// Three RAJI parts (owner, 16 Dec; all OFF): where a memory came from, sources under an answer, show RAJI my screen. GET/PUT /admin/raji/sources, POST …/read.
// The list here is the only way another website gets under an answer of RAJI. Our server reads each page once a day, if the website allows it.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Page = { url: string; title: string | null; state: 'new' | 'read' | 'refused' | 'empty' | 'failed'; why: string | null; readAt: number | null; parts: number };
type D = { pages: Page[]; most: number; on: Record<string, boolean> };
const NAMES: Record<string, string> = { rajiMemoryFrom: 'Where a memory came from', rajiSources: 'Sources under an answer', rajiScreen: 'Show RAJI my screen' };
const SAYS = { new: 'Not read yet', read: 'Read', refused: 'Not allowed', empty: 'No words', failed: 'Could not read' } as const;

export default function RajiSourcesCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<D | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [url, setUrl] = useState('');
  useEffect(() => { api<D>('/admin/raji/sources').then(setD).catch(e => setMsg((e as Error).message)); }, []);
  const run = async (f: () => Promise<D>, done: string) => { setBusy(true); setMsg(''); try { setD(await f()); setMsg(done); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const save = (pages: string[], done: string) => run(() => api<D>('/admin/raji/sources', { method: 'PUT', body: { pages } }), done);
  const turn = (key: string, on: boolean) => run(async () => { const base = (await api<{ layers: Record<string, Record<string, unknown>> }>('/admin/config/layers')).layers.base ?? {};
    await api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...(base.features as Record<string, unknown> ?? {}), [key]: on } } }); return api<D>('/admin/raji/sources'); }, on ? 'Turned on' : 'Turned off');
  const urls = d?.pages.map(p => p.url) ?? [];
  const add = async () => { if (await save([...urls, url.trim()], 'Added. It is read within a day; tap Read now to do it at once.')) setUrl(''); };
  return <Card title="Memory, sources and shared screen">
    {d ? <><table className="tbl"><tbody>{Object.keys(NAMES).map(k => <tr key={k}><td>{NAMES[k]}</td><td className="row" style={{ gap: 8 }}><Pill tone={d.on[k] ? 'mint' : 'amber'}>{d.on[k] ? 'On' : 'Off'}</Pill><button type="button" className="btn sm" aria-pressed={d.on[k]} disabled={busy} onClick={() => turn(k, !d.on[k])}>{d.on[k] ? 'Turn off' : 'Turn on'}</button></td></tr>)}</tbody></table>
      <p className="muted">RAJI answers from your help pages and from the pages on this list. Each page is read once a day, only if its website allows it. People see the page's name and date.</p>
      <div className="row" style={{ gap: 8 }}><input aria-label="Address of the page" placeholder="https://" value={url} maxLength={500} onChange={e => setUrl(e.target.value)} /><button type="button" className="btn sm" disabled={busy || !url.trim() || urls.length >= d.most} onClick={add}>Add this page</button></div>
      {d.pages.length ? <table className="tbl"><thead><tr><th>Page</th><th>State</th><th></th></tr></thead><tbody>{d.pages.map(p => <tr key={p.url}><td>{p.title ?? p.url}<br /><small className="muted">{p.url}</small></td>
        <td><Pill tone={p.state === 'read' ? 'mint' : 'amber'}>{SAYS[p.state]}</Pill>{p.why ? <small className="muted"> {p.why}</small> : null}{p.readAt ? <small className="muted"> {new Date(p.readAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</small> : null}</td>
        <td className="row" style={{ gap: 8 }}><button type="button" className="btn sm" disabled={busy} onClick={() => run(() => api<D>('/admin/raji/sources/read', { method: 'POST', body: { url: p.url } }), 'Done')}>Read now</button><button type="button" className="btn sm" disabled={busy} onClick={() => save(urls.filter(x => x !== p.url), 'Taken off the list')}>Take off</button></td></tr>)}</tbody></table>
        : <p className="muted">No other website is on the list. RAJI uses only your help pages.</p>}</> : !msg && <p className="muted">Loading…</p>}
    {msg && <p role="status">{msg}</p>}</Card>;
}
