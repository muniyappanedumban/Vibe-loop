/* Learn Route: how to get to any page of this panel. The left half is the real menu drawn again, and it works: opening a section or
   pressing a page there changes the route. Pages the person may not open stay in the list, with the permission to ask for. */
import { Fragment, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { Icon } from '../icons';
import { SHOW_IN_MENU, POPULAR, TASKS, asText, find, pageLink, readPlace, readTicks, saveTicks, taskLink, type Hit, type Task, type WfPage } from '../wayfinder';
import './Wayfinder.css';

type Props = { pages: WfPage[]; sections: { name: string; subs: string[] }[]; say: (m: string) => void };
// Read from the address itself on every draw, never from a copy: a copy could stay on the page before when someone moves fast.
const onHash = (f: () => void) => { addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); };
const usePlace = () => readPlace(useSyncExternalStore(onHash, () => location.hash));
const go = (h: string) => { location.hash = h; };
const noun = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`;

export function Wayfinder({ pages, sections, say }: Props) {
  const at = usePlace(); const by = (k: string | null) => pages.find(p => p.key === k);
  const task = TASKS.find(t => t.id === at.task) ?? null; const page = by(at.page) ?? (at.page ? null : by('users') ?? pages[0]);
  const box = useRef<HTMLElement>(null);
  const pick = (h: string) => { go(h); requestAnimationFrame(() => box.current?.scrollIntoView({ block: 'nearest' })); };
  const locked = pages.filter(p => p.needs).length;
  const tab = (v: typeof at.view, label: string, href: string) => <a href={href} aria-current={at.view === v ? 'page' : undefined} className={at.view === v ? 'on' : ''}>{label}</a>;
  return <div className="wf">
    <section className="card wf-ask">
      <h2>Where do you want to go?</h2>
      <Finder pages={pages} pick={pick} />
      <div className="wf-pop"><span>Often used</span>{POPULAR.map(by).map(p => p && <a key={p.key} href={pageLink(p.key)}>{p.name}</a>)}</div>
    </section>
    <nav className="wf-tabs" aria-label="Learn Route views">
      {tab('route', 'Route', page ? pageLink(page.key) : '#/wayfinder')}{tab('pages', `All pages (${pages.length})`, '#/wayfinder?view=pages')}
      {tab('tasks', `Tasks (${TASKS.length})`, '#/wayfinder?view=tasks')}{tab('basics', 'Panel basics', '#/wayfinder?view=basics')}
    </nav>
    <section ref={box}>
      {at.view === 'pages' ? <AllPages pages={pages} sections={sections} locked={locked} /> : at.view === 'tasks' ? <Tasks by={by} /> : at.view === 'basics' ? <Basics />
        : <>{task ? <TaskBar task={task} step={at.step} by={by} /> : null}
          {page ? <RouteBoard key={page.key} page={page} pages={pages} sections={sections} say={say} does={task ? task.steps[at.step - 1][1] : null} />
            : <div className="card"><h3>That page is not in the menu</h3><p className="muted">It may have been switched off or renamed. Search for it above, or look through all pages.</p><a className="btn sm ghost" href="#/wayfinder?view=pages">See all pages</a></div>}</>}
    </section>
  </div>;
}

function Finder({ pages, pick }: { pages: WfPage[]; pick: (h: string) => void }) {
  const [q, setQ] = useState(''); const [i, setI] = useState(0); const [open, setOpen] = useState(false); const input = useRef<HTMLInputElement>(null);
  const hits = find(q, pages); const showing = open && !!q.trim();
  useEffect(() => { const f = (e: KeyboardEvent) => { const t = e.target as HTMLElement; if (e.key === '/' && !e.metaKey && !e.ctrlKey && !/INPUT|TEXTAREA|SELECT/.test(t.tagName) && !t.isContentEditable) { e.preventDefault(); input.current?.focus(); } }; addEventListener('keydown', f); return () => removeEventListener('keydown', f); }, []);
  const choose = (h: Hit | undefined) => { if (!h) return; setOpen(false); setQ(''); pick(h.kind === 'task' ? taskLink(h.task.id) : pageLink(h.page.key)); };
  return <div className="wf-find" onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setOpen(false); }}>
    <Icon name="search" size={20} />
    <input ref={input} value={q} placeholder="Say it your way: refund, ban someone, cannot sign in" aria-label="Where do you want to go?" role="combobox" aria-expanded={showing} aria-controls="wf-hits" aria-autocomplete="list"
      aria-activedescendant={showing && hits.length ? 'wf-hit-' + i : undefined} autoComplete="off" onFocus={() => setOpen(true)} onChange={e => { setQ(e.target.value); setI(0); setOpen(true); }}
      onKeyDown={e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setOpen(true); if (hits.length) setI((i + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length); } else if (e.key === 'Enter') { e.preventDefault(); choose(hits[i]); } else if (e.key === 'Escape') setOpen(false); }} />
    <kbd aria-hidden="true">/</kbd>
    {showing ? <div id="wf-hits" role="listbox" aria-label="Pages and tasks" className="wf-hits">
      {hits.map((h, n) => <div key={h.kind + (h.kind === 'task' ? h.task.id : h.page.key)} id={'wf-hit-' + n} role="option" aria-selected={n === i} className={n === i ? 'on' : ''} onMouseEnter={() => setI(n)} onMouseDown={e => e.preventDefault()} onClick={() => choose(h)}>
        <Icon name={h.kind === 'task' ? 'check' : h.page.key} size={18} />
        <span><b>{h.kind === 'task' ? h.task.title : h.page.name}</b><small>{h.kind === 'task' ? `Task with ${h.task.steps.length} pages` : [h.page.section, h.page.sub].filter(Boolean).join(' › ')}</small></span>
        {h.kind === 'page' && h.page.needs ? <Icon name="key" size={16} /> : null}</div>)}
      {!hits.length ? <p>Nothing matches “{q.trim()}”. Try one word, such as payment, report or language.</p> : null}
    </div> : null}
  </div>;
}

/** The menu drawn again on the left, the directions on the right; the marked line joins the section to the page. */
function RouteBoard({ page, pages, sections, say, does }: { page: WfPage; pages: WfPage[]; sections: Props['sections']; say: Props['say']; does: string | null }) {
  const [open, setOpen] = useState(page.section); const [cat, setCat] = useState(page.sub); const url = `${location.origin}${location.pathname}#/${page.key}`;
  const copy = async () => { try { await navigator.clipboard.writeText(asText(page, url)); say('Directions copied'); } catch { say('Error: the browser blocked copying'); } };
  const row = useRef<HTMLAnchorElement>(null); const menu = useRef<HTMLDivElement>(null);
  useEffect(() => { const m = menu.current, r = row.current; if (m && r) m.scrollTop += r.getBoundingClientRect().top - m.getBoundingClientRect().top - m.clientHeight * .6; }, []);   // only the drawn menu scrolls, never the page
  return <div className="card wf-board">
    <div className="wf-menu" ref={menu} role="group" aria-label="The menu, with the way marked">
      {sections.map(s => { const its = pages.filter(p => p.section === s.name); if (!its.length) return null; const isOpen = open === s.name, way = page.section === s.name;
        return <Fragment key={s.name}><button className={'wf-sec' + (way ? ' way' : '')} aria-expanded={isOpen} onClick={() => { setOpen(isOpen ? '' : s.name); setCat(way ? page.sub : ''); }}><span>{s.name}</span>{way ? <i className="wf-n">1</i> : <em>{its.length}</em>}</button>
          {isOpen ? <div className={'wf-in' + (way ? ' way' : '')}>{s.subs.map(sb => { const xs = its.filter(p => p.sub === sb); if (!xs.length) return null; const here = way && page.sub === sb;
            return <Fragment key={sb}>{sb ? <button className={'wf-sub' + (here ? ' way' : '')} aria-expanded={cat === sb} onClick={() => setCat(cat === sb ? '' : sb)}><span>{sb}</span>{here ? <i className="wf-n">2</i> : <em>{xs.length}</em>}</button> : null}
              {sb && cat !== sb ? null : xs.map(p => <a key={p.key} ref={p.key === page.key ? row : undefined} href={pageLink(p.key)} aria-current={p.key === page.key ? 'true' : undefined} className={p.key === page.key ? 'on' : ''}><Icon name={p.key} size={17} /><span>{p.name}</span>{p.key === page.key ? <i className="wf-n">{page.sub ? 3 : 2}</i> : p.needs ? <Icon name="key" size={14} /> : null}</a>)}</Fragment>; })}</div> : null}</Fragment>; })}
    </div>
    <div className="wf-dir" aria-live="polite">
      <h2>{page.name}</h2>
      <p className="wf-help">{page.help}</p>
      {does ? <p className="wf-does"><b>In this step:</b> {does}</p> : null}
      <ol>
        <li><span>Open <b>{page.section}</b> in the menu.</span></li>
        {page.sub ? <li><span>Below it, open <b>{page.sub}</b>.</span></li> : null}
        <li><span>Press <b>{page.name}</b>.</span></li>
      </ol>
      {page.needs ? <p className="wf-lock"><Icon name="key" size={18} /><span>Your role cannot open this page. Ask the owner for <code>{page.needs.split('|').join(' or ')}</code> in Roles and permissions.</span></p> : null}
      <div className="wf-act">
        {page.needs ? null : <><a className="btn" href={'#/' + page.key}>Take me there</a>
          <button className="btn ghost" onClick={() => dispatchEvent(new CustomEvent(SHOW_IN_MENU, { detail: page.key }))}>Show me in the menu</button></>}
        <button className="btn ghost" onClick={copy}>Copy directions</button>
      </div>
      <p className="wf-tip">Shortcut: press <kbd>Ctrl</kbd> <kbd>K</kbd> on any page and type “{page.name}”.</p>
    </div>
  </div>;
}

function TaskBar({ task, step, by }: { task: Task; step: number; by: (k: string) => WfPage | undefined }) {
  return <div className="card wf-taskbar"><div className="wf-tb-h"><div><h3>{task.title}</h3><p className="muted">{task.why}</p></div><a className="btn sm ghost" href={pageLink(task.steps[step - 1][0])}>End task</a></div>
    <ol>{task.steps.map(([k], n) => <li key={k} className={n + 1 === step ? 'on' : n + 1 < step ? 'past' : ''}><a href={taskLink(task.id, n + 1)} aria-current={n + 1 === step ? 'step' : undefined}><i className="wf-n">{n + 1}</i>{by(k)?.name ?? 'Page switched off'}</a></li>)}</ol>
    <div className="row">{step > 1 ? <a className="btn sm ghost" href={taskLink(task.id, step - 1)}>Previous page</a> : null}{step < task.steps.length ? <a className="btn sm" href={taskLink(task.id, step + 1)}>Next page</a> : <span className="muted">This is the last page of the task.</span>}</div>
  </div>;
}

function Tasks({ by }: { by: (k: string) => WfPage | undefined }) {
  return <div className="wf-tasks">{TASKS.map(t => t.daily ? <Daily key={t.id} task={t} by={by} /> : <article key={t.id} className="card"><h3>{t.title}</h3><p className="muted">{t.why}</p>
    <ol>{t.steps.map(([k, does], n) => <li key={k}><a href={taskLink(t.id, n + 1)}>{by(k)?.name ?? 'Page switched off'}</a><small>{does}</small></li>)}</ol><a className="btn sm ghost" href={taskLink(t.id)}>Start this task</a></article>)}</div>;
}
function Daily({ task, by }: { task: Task; by: (k: string) => WfPage | undefined }) {
  const [done, setDone] = useState(() => readTicks(localStorage, task.id)); const n = task.steps.filter(([k]) => done.includes(k)).length;
  const flip = (k: string) => { const d = done.includes(k) ? done.filter(x => x !== k) : [...done, k]; setDone(d); saveTicks(localStorage, task.id, d); };
  return <article className="card wf-daily"><h3>{task.title}</h3><p className="muted">{task.why}</p>
    <ul>{task.steps.map(([k, does]) => <li key={k}><input type="checkbox" id={`wf-${task.id}-${k}`} checked={done.includes(k)} onChange={() => flip(k)} aria-label={`Done: ${by(k)?.name ?? k}`} /><div>{by(k) ? <a href={'#/' + k}>{by(k)!.name}</a> : <span>Page switched off</span>}<small>{does}</small></div></li>)}</ul>
    <p className="wf-count" role="status">{n === task.steps.length ? 'All done for today.' : `${n} of ${task.steps.length} done today.`} Ticks stay in this browser and clear at midnight.</p></article>;
}

function AllPages({ pages, sections, locked }: { pages: WfPage[]; sections: Props['sections']; locked: number }) {
  return <>{locked ? <p className="muted wf-note"><Icon name="key" size={15} /> {noun(locked, 'page')} with a key {locked === 1 ? 'needs' : 'need'} a permission your role does not have.</p> : null}
    <div className="wf-all">{sections.map(s => { const its = pages.filter(p => p.section === s.name); return its.length ? <section key={s.name} className="card"><h3>{s.name}</h3>
      {s.subs.map(sb => { const xs = its.filter(p => p.sub === sb); return xs.length ? <div key={sb}>{sb ? <h4>{sb}</h4> : null}<ul>{xs.map(p => <li key={p.key}><a href={pageLink(p.key)} title={p.help}><Icon name={p.key} size={16} /><span>{p.name}</span>{p.needs ? <Icon name="key" size={14} /> : null}</a></li>)}</ul></div> : null; })}</section> : null; })}</div></>;
}

const BASICS: [string, string][] = [
  ['The menu', 'Pages are kept in numbered sections. Press a section to see its categories, then a category to see its pages. One of each is open at a time.'],
  ['Favourites', 'Press the star beside a page in the menu. It then stays at the top of the menu on this browser.'],
  ['Search', 'Press Ctrl and K together, or use the box at the top. It finds pages, settings, people and ads.'],
  ['Help for one page', 'Press “? Help” beside a page’s title to read what the page is for.'],
  ['Numbers beside a page', 'They count what is waiting there, such as open reports or payout requests. A closed section shows the total of its pages.'],
  ['Reasons', 'Many changes ask for a reason. Write what happened and why: it is kept in Change history with your name.'],
  ['A second person', 'Some changes, such as money and publishing, need another staff member to approve them. That is a safety rule, not an error.'],
  ['The look', 'Choose light, dark or glass with the list at the top right. It changes only your own screen.'],
];
const Basics = () => <div className="card"><dl className="wf-basics">{BASICS.map(([t, d]) => <div key={t}><dt>{t}</dt><dd>{d}</dd></div>)}</dl></div>;
