/* Search on the website (landingSearch, OFF): /find?q=… finds its own pages and answers. People and videos have their search already (/search, the public pages): one line leads there with the same words.
   Before a word is typed it shows the main groups, so a visitor who doesn't know our words can still find a part. */
import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Crumbs } from '../components/ui';
import { find } from '../lib/find';
import { pathHidden, useSiteLook } from '../lib/siteLook';
import { PartPanels } from './Home';
import { NotFound } from './Legal';

const QUICK: [string, string][] = [['/download', 'Get the app'], ['/help', 'Help'], ['/safety', 'Safety and privacy'], ['/advertisers', 'Advertise'], ['/contact', 'Contact'], ['/delete-account', 'Delete your account']];
export function Find() {
  const look = useSiteLook(); const [params, setParams] = useSearchParams(); const [q, setQ] = useState(''); const box = useRef<HTMLInputElement>(null);
  useEffect(() => { setQ((params.get('q') ?? '').slice(0, 80)); box.current?.focus({ preventScroll: true }); }, []);      // after the first drawing: the built page knows no address
  if (look?.live && look.live.landingSearch !== true) return <NotFound />;
  const shown = (to: string) => !pathHidden(look, to) && !look?.hideFeatures?.includes(to.replace('/features/', '')); const list = find(q, shown); const typed = q.trim().length > 0; const people = typed && look?.live?.['publicSite.discover'] === true;
  const type = (v: string) => { setQ(v); setParams(v.trim() ? { q: v.trim() } : {}, { replace: true, preventScrollReset: true }); };
  return <>
    <Crumbs trail={[{ label: 'Search' }]} />
    <section className="container page-hero">
      <h1>Find it on LoopVib</h1>
      <form role="search" className="find-box" onSubmit={e => { e.preventDefault(); if (list[0]) document.querySelector<HTMLAnchorElement>('.find-list a')?.focus(); }}>
        <label htmlFor="find-q" className="visually-hidden">Search this website</label>
        <input ref={box} id="find-q" type="search" className="input" value={q} onChange={e => type(e.target.value)} maxLength={80} placeholder="Try: stories, delete my account, advertise" autoComplete="off" enterKeyHint="search" />
      </form>
      <p className="find-said" role="status">{typed ? (list.length ? `${list.length === 12 ? 'The best 12' : list.length} ${list.length === 1 ? 'answer' : 'answers'}` : 'Nothing found. Try another word, or write to us.') : ''}</p>
      {people ? <p><a href={`/search?q=${encodeURIComponent(q.trim())}`}>Look for “{q.trim()}” among people and videos</a></p> : null}
    </section>
    <section className="section" style={{ paddingTop: 0 }}><div className="container">
      {list.length ? <ul className="find-list">{list.map(r => <li key={(r.ask ? 'q ' : 'p ') + r.title}><Link to={r.to}><b>{r.title}</b><span>{r.text.length > 150 ? r.text.slice(0, 147).trimEnd() + '…' : r.text}</span></Link></li>)}</ul>
        : <><div className="btn-row">{QUICK.filter(([to]) => shown(to)).map(([to, label]) => <Link key={to} to={to} className="btn btn--secondary btn--sm">{label}</Link>)}</div>
          <div style={{ marginTop: 'var(--s-6)' }}><PartPanels look={look} /></div></>}
    </div></section>
  </>;
}
