/* S9.41, S9.43, S9.46 (26 Dec): the public website's home page, questions and search words. Part of the card "Header, footer and search details" (SiteLook.tsx), which saves
   everything together. Grey text is what the website was built with (siteBuilt.json, written by npm run site:built); an empty box keeps it. */
import { useState } from 'react';
import { KIT } from '../App';
import built from '../siteBuilt.json';
import { asSeen, HOME_PARTS, inOrder, moved, NEW_LOOK_ORDER, TEXT_SEEN, TITLE_SEEN, type OwnQuestion, type PageWords, type SiteFields } from '../siteParts';

type P = { v: SiteFields; up: (x: SiteFields) => void };
const toggled = (list: string[], key: string, on: boolean) => (on ? list.filter(x => x !== key) : [...list, key]);

export function HomeParts({ v, up }: P) {
  const { Pill } = KIT; const hide = v.homeHide ?? []; const order = inOrder(v.homeOrder);
  return <details><summary><b>Parts of the home page</b> <span className="muted small">{order.length - hide.length} of {order.length} shown{v.homeOrder?.length ? ', in your order' : ''}. The first screen always stays on top.</span></summary>
    <ol style={{ margin: '8px 0', paddingLeft: 22 }}>{order.map((k, i) => { const p = HOME_PARTS.find(x => x[0] === k)!; const on = !hide.includes(k);
      return <li key={k} style={{ marginBottom: 6 }}><span className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <label className="small"><input type="checkbox" checked={on} onChange={e => up({ homeHide: toggled(hide, k, e.target.checked) })} /> <b>{p[1]}</b></label>
        <span className="muted small grow">{p[2]}</span>{on ? null : <Pill tone="gray">Not shown</Pill>}
        <button className="btn sm ghost" disabled={!i} aria-label={`Move ${p[1]} up`} onClick={() => up({ homeOrder: moved(v.homeOrder, k, -1) })}>Up</button>
        <button className="btn sm ghost" disabled={i === order.length - 1} aria-label={`Move ${p[1]} down`} onClick={() => up({ homeOrder: moved(v.homeOrder, k, 1) })}>Down</button></span></li>; })}</ol>
    {order.join() === NEW_LOOK_ORDER.join() ? null : <button className="btn sm ghost" onClick={() => up({ homeOrder: [...NEW_LOOK_ORDER] })}>Use the order of the new look</button>} {v.homeOrder?.length || hide.length ? <button className="btn sm ghost" onClick={() => up({ homeOrder: [], homeHide: [] })}>Show all in the built order</button> : null}
  </details>;
}

export function SiteQuestions({ v, up }: P) {
  const { Pill } = KIT; const words = v.faqWords ?? {}, hide = v.hideFaq ?? [], own = v.questions ?? [];
  const set = (id: string, x: Partial<{ q: string; a: string }>) => { const n = { ...words, [id]: { ...(words[id] ?? { q: '', a: '' }), ...x } }; if (!n[id].q && !n[id].a) delete n[id]; up({ faqWords: n }); };
  const mine = (i: number, x: Partial<OwnQuestion>) => up({ questions: own.map((o, j) => (j === i ? { ...o, ...x } : o)) });
  const swap = (i: number, j: number) => { const n = [...own]; [n[i], n[j]] = [n[j], n[i]]; up({ questions: n }); };
  const all = built.home.length + built.help.length;
  return <details><summary><b>Questions and answers</b> <span className="muted small">{all - hide.length} of {all} built-in ones shown, {own.length} of your own. Search engines and AI assistants read them too.</span></summary>
    {(['home', 'help'] as const).map(page => <div key={page} style={{ marginTop: 8 }}><b>{page === 'home' ? 'On the home page and the help page' : 'On the help page only'}</b>
      {built[page].map(b => { const on = !hide.includes(b.id), changed = !!words[b.id];
        return <div key={b.id} className="row" style={{ gap: 8, alignItems: 'flex-start' }}>
          <input type="checkbox" aria-label={`Show “${b.q}”`} checked={on} onChange={e => up({ hideFaq: toggled(hide, b.id, e.target.checked) })} />
          <details className="grow"><summary>{words[b.id]?.q || b.q} {on ? null : <Pill tone="gray">Not shown</Pill>} {changed ? <Pill tone="amber">Your words</Pill> : null}</summary>
            <label className="small">Question <input value={words[b.id]?.q ?? ''} placeholder={b.q} maxLength={160} style={{ width: '100%' }} onChange={e => set(b.id, { q: e.target.value })} /></label>
            <label className="small">Answer <textarea value={words[b.id]?.a ?? ''} placeholder={b.a} maxLength={900} rows={3} style={{ width: '100%' }} onChange={e => set(b.id, { a: e.target.value })} /></label>
            {words[b.id]?.a ? null : <button className="btn sm ghost" onClick={() => set(b.id, { a: b.a })}>Start from today's answer</button>}</details></div>; })}</div>)}
    <div style={{ marginTop: 12 }}><b>Your own questions</b> <span className="muted small">They stand after the built-in ones, in this order.</span>
      {own.map((o, i) => <div key={i} className="note" style={{ marginTop: 8 }}>
        <label className="small">Question {i + 1} <input value={o.q} maxLength={160} style={{ width: '100%' }} onChange={e => mine(i, { q: e.target.value })} /></label>
        <label className="small">Answer <textarea value={o.a} maxLength={900} rows={3} style={{ width: '100%' }} onChange={e => mine(i, { a: e.target.value })} /></label>
        <span className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
          <label className="small">Shown on <select value={o.page} onChange={e => mine(i, { page: e.target.value as OwnQuestion['page'] })}><option value="home">Home page and help page</option><option value="help">Help page only</option></select></label>
          <label className="small">Link (optional) <input value={o.link} placeholder="/help or https://…" maxLength={300} onChange={e => mine(i, { link: e.target.value })} /></label>
          <label className="small">Words of the link <input value={o.linkText} placeholder="Read more" maxLength={40} onChange={e => mine(i, { linkText: e.target.value })} /></label>
          <button className="btn sm ghost" disabled={!i} aria-label={`Move question ${i + 1} up`} onClick={() => swap(i, i - 1)}>Up</button>
          <button className="btn sm ghost" disabled={i === own.length - 1} aria-label={`Move question ${i + 1} down`} onClick={() => swap(i, i + 1)}>Down</button>
          <button className="btn sm ghost" aria-label={`Remove question ${i + 1}`} onClick={() => up({ questions: own.filter((_, j) => j !== i) })}>Remove</button></span></div>)}
      <div style={{ marginTop: 8 }}><button className="btn sm ghost" disabled={own.length >= 30} onClick={() => up({ questions: [...own, { q: '', a: '', link: '', linkText: '', page: 'home' }] })}>Add a question</button></div></div>
  </details>;
}

const NONE: PageWords = { title: '', description: '', hide: false };
export function PagesInSearch({ v, up }: P) {
  const { Pill } = KIT; const pages = v.pages ?? {}; const [path, setPath] = useState(''); const b = built.pages.find(p => p.path === path); const w = pages[path] ?? NONE;
  const set = (x: Partial<PageWords>) => { const n = { ...pages, [path]: { ...w, ...x } }; if (!n[path].title && !n[path].description && !n[path].hide) delete n[path]; up({ pages: n }); };
  const changed = Object.keys(pages);
  return <details><summary><b>Search results, page by page</b> <span className="muted small">{changed.length ? `${changed.length} ${changed.length === 1 ? 'page has' : 'pages have'} your words.` : 'Every page has the words it was built with.'} The home page's are above.</span></summary>
    <span className="row" style={{ gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
      <label className="small">Page <select value={path} onChange={e => setPath(e.target.value)}><option value="">Choose a page</option>{built.pages.map(p => <option key={p.path} value={p.path}>{p.path}{pages[p.path] ? ' (your words)' : ''}</option>)}</select></label>
      {changed.map(k => <button key={k} className="btn sm ghost" onClick={() => setPath(k)}>{k} {pages[k].hide ? <Pill tone="gray">Left out</Pill> : null}</button>)}</span>
    {b ? <div className="grid" style={{ gap: 8, marginTop: 8 }}>
      <label className="small">Title <input value={w.title} placeholder={b.title} maxLength={70} style={{ width: '100%' }} onChange={e => set({ title: e.target.value })} /></label>
      <label className="small">Description <textarea value={w.description} placeholder={b.description} maxLength={300} rows={2} style={{ width: '100%' }} onChange={e => set({ description: e.target.value })} /></label>
      <label className="small"><input type="checkbox" checked={w.hide} onChange={e => set({ hide: e.target.checked })} /> Ask search engines to leave this page out</label>
      {w.hide ? null : <div className="note" aria-label="How a search result may look"><small className="muted">How a search result may look</small><br /><b>{asSeen(w.title || b.title, TITLE_SEEN)}</b><br /><small className="muted">{path}</small><br />{asSeen(w.description || b.description, TEXT_SEEN)}</div>}
      {pages[path] ? <span><button className="btn sm ghost" onClick={() => { const n = { ...pages }; delete n[path]; up({ pages: n }); }}>Back to the built words</button></span> : null}
    </div> : null}
  </details>;
}
/** The built words of one text of the website, for the grey text of its box. */
export const builtText = (key: string): string => (built.texts as Record<string, string>)[key] ?? '';
