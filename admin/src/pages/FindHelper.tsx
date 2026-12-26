/* The Find helper: a small chat on every page. Staff say what they want in their own words; it answers with the real page, switch or setting.
   A switch can be pressed right here (the same one-press switch as on the pages). Finding is done by the server (admin_helper.py). */
import { useEffect, useRef, useState } from 'react';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { Icon } from '../icons';
import { codeWord, plainHelp, plainLabel } from '../plainWords';
import { EXAMPLES, FIRST, isHello, linkOf, say, valueNow, type Found, type Item } from '../helperTalk';
import './FindHelper.css';

type Line = { id: number; q: string; hello?: boolean; found?: Found; error?: string; more?: boolean; taught?: string };
export type PageAbout = { name: string; place: string; locked: boolean };

export function FindHelper({ page, canTeach }: { page: (key: string) => PageAbout | null; canTeach: boolean }) {
  const [open, setOpen] = useState(false); const [q, setQ] = useState(''); const [lines, setLines] = useState<Line[]>([]); const [busy, setBusy] = useState(false);
  const box = useRef<HTMLInputElement>(null); const btn = useRef<HTMLButtonElement>(null); const log = useRef<HTMLDivElement>(null); const n = useRef(0);
  useEffect(() => { if (open) box.current?.focus(); }, [open]);
  useEffect(() => { const el = log.current?.querySelector('.fh-line:last-of-type'); el?.scrollIntoView({ block: 'start' }); }, [lines.length, busy]);
  const close = () => { setOpen(false); btn.current?.focus(); };
  const put = (id: number, d: Partial<Line>) => setLines(ls => ls.map(l => l.id === id ? { ...l, ...d } : l));
  const ask = async (text: string) => {
    const t = text.trim(); if (!t || busy) return;
    const id = ++n.current; setQ(''); setLines(ls => [...ls.slice(-19), { id, q: t, hello: isHello(t) }]);
    if (isHello(t)) return;
    setBusy(true);
    try { put(id, { found: await api<Found>('/admin/helper/find', { method: 'POST', body: { q: t.slice(0, 300) } }) }); }
    catch (e) { put(id, { error: (e as Error).message }); }
    finally { setBusy(false); box.current?.focus(); }
  };
  const teach = (l: Line, x: Item | null) => { put(l.id, { taught: x ? x.kind + x.id : 'none' }); api('/admin/helper/right', { method: 'POST', body: x ? { q: l.q, kind: x.kind, id: x.id } : { q: l.q, kind: 'none' } }).catch(() => put(l.id, { taught: undefined })); };
  return <>
    <button ref={btn} type="button" className="fh-open" aria-expanded={open} aria-controls="fh" onClick={() => setOpen(o => !o)}><Icon name="search" size={18} /><span>Find a setting</span></button>
    {open ? <section id="fh" className="fh" role="dialog" aria-label="Find a setting" onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } }}>
      <header><div><h2>Find a setting</h2><p>Say what you want to do. You do not need the exact name.</p></div>
        <button type="button" className="iconbtn" aria-label="Close" onClick={close}><Icon name="x" size={18} /></button></header>
      <div ref={log} className="fh-log" role="log" aria-live="polite">
        {!lines.length ? <div className="fh-start"><p>For example:</p>{EXAMPLES.map(x => <button key={x} type="button" onClick={() => void ask(x)}>{x}</button>)}</div> : null}
        {lines.map(l => <div key={l.id} className="fh-line"><p className="fh-q">{l.q}</p>
          {l.hello ? <p className="fh-a">Hello. Tell me what you want to change or see, and I will bring you the page or the switch.</p>
            : l.error ? <p className="fh-a" role="alert">I could not look that up. {l.error}</p>
              : !l.found ? <p className="fh-a fh-wait">Looking…</p>
                : <Answers l={l} f={l.found} page={page} more={() => put(l.id, { more: true })} teach={canTeach ? x => teach(l, x) : null} />}</div>)}
      </div>
      <form onSubmit={e => { e.preventDefault(); void ask(q); }}><input ref={box} value={q} maxLength={300} onChange={e => setQ(e.target.value)} placeholder="What do you want to do?" aria-label="What do you want to do?" autoComplete="off" />
        <button type="submit" className="btn prism" disabled={busy || !q.trim()}>Find</button></form>
    </section> : null}
  </>;
}

function Answers({ l, f, page, more, teach }: { l: Line; f: Found; page: (k: string) => PageAbout | null; more: () => void; teach: ((x: Item | null) => void) | null }) {
  const items = f.items.filter(x => x.kind !== 'page' || page(x.id)); const show = l.more ? items : items.slice(0, FIRST);
  return <><p className="fh-a">{say({ ...f, items })}</p>
    {show.length ? <ul>{show.map(x => <li key={x.kind + x.id}><One x={x} page={page} /><div className="fh-do">
      <a className="btn sm ghost" href={linkOf(x)}>{x.kind === 'page' ? 'Open the page' : x.kind === 'setting' ? 'Open this setting' : 'More about this switch'}</a>
      {l.taught === x.kind + x.id ? <span role="status">Thanks. I will remember that.</span> : teach && !l.taught ? <button type="button" className="linkbtn" onClick={() => teach(x)}>This is the one</button> : null}</div></li>)}</ul> : null}
    {items.length > show.length ? <button type="button" className="btn sm ghost" onClick={more}>Show {items.length - show.length} more</button> : null}
    {l.taught === 'none' ? <p className="fh-a" role="status">Noted. It is on the list of things nobody could find.</p> : teach && !l.taught ? <button type="button" className="linkbtn" onClick={() => teach(null)}>None of these</button> : null}</>;
}

function One({ x, page }: { x: Item; page: (k: string) => PageAbout | null }) {
  if (x.kind === 'switch') return x.ready === false ? <div className="fh-one"><b>{x.name}</b><small>{codeWord(x.purpose)}</small><small>This part is not built yet, so its switch does nothing.</small></div> : <SwitchHere k={x.id} />;
  if (x.kind === 'setting') return <div className="fh-one"><b>{plainLabel(x.name, x.id)}</b>{x.purpose ? <small>{plainHelp(x.purpose, x.id)}</small> : null}<small>Now: <strong>{valueNow(x.value)}</strong>. It is in User App Settings.</small></div>;
  const p = page(x.id)!;
  return <div className="fh-one"><b>{p.name}</b><small>{codeWord(x.purpose)}</small><small>{p.place}{p.locked ? '. Your role cannot open it; ask the owner.' : ''}</small></div>;
}
