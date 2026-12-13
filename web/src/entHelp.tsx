import { useState } from 'react';
import { api } from './api';
import { Empty, useLoad } from './ui';
import { blocks, find, shotOf, type HelpPage } from './entHelpRules';

/** The company panel's "help" section (LoopVib for Enterprise). Mount it only when helpShown(me.sections) is true; the server answers 404
 *  while enterprise or entHelp is off, and then this shows nothing. Pictures are of the real panel pages (web/public/help/ent). */
export function EntHelp() {
  const q = useLoad(() => api<{ items: HelpPage[] }>('/ent/help'), []);
  const [text, setText] = useState(''); const [open, setOpen] = useState<string | null>(null);
  if (q.loading) return <p className="muted">Loading…</p>;
  if (!q.data) return null;
  const pages = find(q.data.items, text); const page = open ? q.data.items.find(p => p.slug === open) : null;
  if (page) { const shot = shotOf(page.slug, import.meta.env.BASE_URL); return (
    <section data-mscreen="EntHelp" aria-labelledby="enthelp-h">
      <p><button type="button" className="btn btn--ghost" onClick={() => setOpen(null)}>All help pages</button></p>
      <article className="card">
        <h2 id="enthelp-h">{page.title}</h2>
        <p className="muted">{page.summary}</p>
        {blocks(page.body).map((b, i) => b.kind === 'steps' ? <ol key={i} className="ent-help__steps">{b.items.map((s, j) => <li key={j}>{s}</li>)}</ol> : <p key={i}>{b.text}</p>)}
        {shot ? <figure className="ent-help__shot"><img src={shot.src} alt={shot.alt} loading="lazy" onError={e => { (e.currentTarget.parentElement as HTMLElement).hidden = true; }} /><figcaption className="muted small">{shot.alt}</figcaption></figure> : null}
      </article>
    </section>); }
  return (
    <section data-mscreen="EntHelp" aria-labelledby="enthelp-h">
      <div className="card">
        <h2 id="enthelp-h">Help</h2>
        <label htmlFor="enthelp-q">Search the help pages</label>
        <input id="enthelp-q" type="search" value={text} maxLength={80} onChange={e => setText(e.target.value)} placeholder="branches, budget, payment…" />
        <p className="muted small" role="status">{pages.length} of {q.data.items.length} {q.data.items.length === 1 ? 'page' : 'pages'}</p>
      </div>
      {!q.data.items.length ? <Empty title="No help pages yet">LoopVib staff have not published any. Contact LoopVib support from Help.</Empty>
        : !pages.length ? <Empty title="No page matches">Try another word, or clear the search to see every page.</Empty>
        : <ul className="ent-help__list">{pages.map(p => <li key={p.slug}><button type="button" className="card ent-help__item" onClick={() => setOpen(p.slug)}><b>{p.title}</b><span className="muted small">{p.summary}</span></button></li>)}</ul>}
    </section>);
}
