// The new look's feature pages (features.landingRing, OFF): picture tiles for the Features page, a picture beside a feature that has no screen of its own, and something to touch where we have it. Loaded only while the switch is on.
import { useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import { Link } from 'react-router-dom';
import { DayRing, NamePattern, Soon } from './RingHome';
import { Icon } from './Icon';
import FESTS from '../content/festivalStates.json';
import { STATES } from '../content/states';
import type { Feature } from '../content/features';
import type { SiteLook } from '../lib/siteLook';
import { and, DAYS, FLOOR, GROUPS, hear, PINS, walk } from '../lib/ring';

/** Who stands where. People and places are drawn by us in 3D; nobody real. */
export const SCENE: Record<string, [who: string, back: string]> = {
  glow: ['riya', 'neon'], hush: ['nila', 'night'], blinks: ['tara', 'dusk'], loops: ['kabir', 'neon'], raji: ['dev', 'loft'], 'my-day': ['ishaan', 'camp'], travel: ['riya', 'camp'], hoods: ['zoya', 'dusk'], moods: ['ayesha', 'room'], 'vibe-studio': ['ayesha', 'loft'], festcraft: ['tara', 'neon'],
  vault: ['kabir', 'loft'], echo: ['nila', 'room'], 'feed-dial': ['dev', 'room'], personas: ['zoya', 'loft'], wellbeing: ['nila', 'camp'], shop: ['zoya', 'dusk'], 'home-services': ['ayesha', 'room'], lift: ['ishaan', 'dusk'], 'vibe-map': ['riya', 'dusk'], 'watch-together': ['kabir', 'room'],
  games: ['dev', 'neon'], 'shared-board': ['tara', 'loft'], colleges: ['ishaan', 'room'], pets: ['riya', 'room'], 'circuit-mode': ['zoya', 'night'], 'scam-shield': ['kabir', 'night'], 'elder-mode': ['nila', 'dusk'], passport: ['tara', 'camp'], bills: ['ayesha', 'dusk'], 'creator-campaigns': ['zoya', 'neon'],
  'business-api': ['dev', 'dusk'], hangout: ['tara', 'night'], jobs: ['ishaan', 'loft'], deliver: ['kabir', 'dusk'], 'post-planner': ['ayesha', 'neon'],
};
const css = (v: Record<string, string | number>) => v as CSSProperties;
const face = (who: string) => `/ring/p_${who.toLowerCase()}.webp`;

export function Scene({ slug, eager, back: other, who: person }: { slug: string; eager?: boolean; back?: string; who?: string }) {
  const [first, own] = SCENE[slug] ?? SCENE.glow, who = person ?? first, back = other ?? own;
  return <span className="scene" aria-hidden="true"><img src={`/ring/b_${back}.webp`} alt="" loading={eager ? 'eager' : 'lazy'} width="540" height="720" /><img className="scene__who" src={face(who)} alt="" loading={eager ? 'eager' : 'lazy'} width="450" height="600" /></span>;
}
export function RingTiles({ items }: { items: Feature[] }) {
  return <div className="stiles">{items.map(f => <Link key={f.slug} to={`/features/${f.slug}`} className="stile"><Scene slug={f.slug} />
    <span className="stile__say"><strong><Icon name={f.icon} size={18} /> {f.name}</strong><span>{f.tagline}</span>{f.soon ? <em>Not for everyone yet</em> : null}</span></Link>)}</div>;
}

const REPLIES = ['On my way. Keep one for me.', 'Yes. Same place, seven?', 'Ha. Send the photo.'];
function Chat({ on }: { on: boolean }) {
  const [said, setSaid] = useState<{ me: boolean; t: string }[]>([{ me: false, t: 'Hot samosas at the corner. Coming?' }]); const [t, setT] = useState(''); const n = useRef(0);
  const send = () => { const x = t.trim(); if (!x) return; setT(''); const back = REPLIES[n.current++ % REPLIES.length]; setSaid(s => [...s, { me: true, t: x }, { me: false, t: back }].slice(-7)); };
  return <div className="rchat"><p className="rchat__who"><img src={face('nila')} alt="" width="450" height="600" /><strong>Nila</strong><span>An example</span></p>
    <ul aria-live="polite">{said.map((m, i) => <li key={`${i}-${m.t}`} className={m.me ? 'me' : ''}><span className="visually-hidden">{m.me ? 'You: ' : 'Nila: '}</span>{m.t}{m.me ? <svg width="16" height="16" viewBox="0 0 24 24" role="img" aria-label="Seen"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" strokeWidth="3.4" /><circle cx="12" cy="12" r="3.2" fill="#ffb21e" /></svg> : null}</li>)}</ul>
    <form onSubmit={e => { e.preventDefault(); send(); }}><input value={t} maxLength={80} aria-label="Write a message" placeholder="Write something" autoComplete="off" onChange={e => setT(e.target.value)} /><button className="btn btn--prism" disabled={!t.trim()}>Send</button></form>
    <p className="fine">What you type stays on this page. {on ? '' : 'The closing ring is not on for everyone yet.'}</p></div>;
}

function Floor() {
  const [at, setAt] = useState<[number, number]>([50, 60]); const box = useRef<HTMLDivElement>(null); const drag = useRef(false); const heard = hear(at);
  const move = (e: PointerEvent) => { const r = box.current!.getBoundingClientRect(); setAt(walk([(e.clientX - r.left) / r.width * 100, (e.clientY - r.top) / r.height * 100], 0, 0)); };
  const keys = (e: KeyboardEvent) => { const d = ({ ArrowRight: [6, 0], ArrowLeft: [-6, 0], ArrowUp: [0, -6], ArrowDown: [0, 6] } as Record<string, [number, number]>)[e.key]; if (d) { e.preventDefault(); setAt(a => walk(a, d[0], d[1])); } };
  const near = heard.filter(x => x.loud >= 0.55).map(x => x.who), far = heard.filter(x => x.loud > 0.15 && x.loud < 0.55).map(x => x.who);
  return <div><div className="rfloor" ref={box} role="group" aria-label="A room you walk through">
    {FLOOR.map(([who, x, y], i) => <button key={who} type="button" className="rfloor__who" aria-label={`Walk to ${who}`} style={css({ left: `${x}%`, top: `${y}%`, '--loud': heard[i].loud })} onClick={() => setAt(walk([x, y + 13], 0, 0))}><img src={face(who)} alt="" width="450" height="600" /></button>)}
    <button type="button" className="rfloor__me" aria-label="You. Move with the arrow keys" style={{ left: `${at[0]}%`, top: `${at[1]}%` }} onKeyDown={keys}
      onPointerDown={e => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); }} onPointerMove={e => { if (drag.current) move(e); }} onPointerUp={() => { drag.current = false; }} onPointerCancel={() => { drag.current = false; }}>You</button></div>
    <p aria-live="polite" className="rfloor__say">{near.length ? `You hear ${near.join(' and ')} well.` : 'It is quiet here.'}{far.length ? ` A little of ${far.join(' and ')}.` : ''}</p></div>;
}

function Print() {
  const [name, setName] = useState(''); const who = name.trim() || 'Meera';
  return <div><div className="rdemo__print"><NamePattern who={who} /><strong>{who}</strong></div><label className="rdemo__name">Your name<input value={name} maxLength={18} placeholder="Meera" autoComplete="off" onChange={e => setName(e.target.value)} /></label><p className="fine">What you type stays on this page.</p></div>;
}

/** The person and the place are two layers: only the light changes. */
function Light() {
  const [v, setV] = useState(25);
  return <div><div className="rlight" style={css({ '--v': v / 100 })} aria-hidden="true"><Scene slug="vibe-studio" back="camp" /><span className="scene rlight__night"><img src="/ring/b_night.webp" alt="" loading="lazy" width="540" height="720" /><img className="scene__who" src={face('ayesha')} alt="" loading="lazy" width="450" height="600" /></span></div>
    <label className="rdemo__name">Evening to night<input type="range" min={0} max={100} value={v} onChange={e => setV(+e.target.value)} aria-valuetext={v < 35 ? 'Evening' : v < 70 ? 'Late evening' : 'Night'} /></label></div>;
}

function States() {
  const [code, setCode] = useState('TN'), [all, setAll] = useState(false); const L = (FESTS as Record<string, string[]>)[code] ?? [], show = all ? L : L.slice(0, 10);
  return <div className="rstates"><label className="rdemo__name">Your state<select className="select" value={code} onChange={e => { setCode(e.target.value); setAll(false); }}>{STATES.filter(s => s.code in FESTS).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></label>
    <ul aria-live="polite">{show.map(n => <li key={n}>{n}</li>)}</ul>{L.length > show.length ? <button type="button" className="btn" onClick={() => setAll(true)}>{L.length - show.length} more</button> : null}
    <p className="fine">Festivals only few states share come first. Days can differ from place to place.</p></div>;
}

/** Pages of our own app, photographed with nothing filled in: no sample people, no prices. New ones: see landing/scripts/app-pages.md. */
export const PAGES: Record<string, [title: string, lead: string, pages: [file: string, name: string, alt: string][]]> = {
  shop: ['Look inside the shop.', 'Food, print, parcels, a visit: one door for each.', [['shop-home', 'Start', 'The start page of the shop with a search and coloured doors: food near me, collect near me, gift cards, print, parcels and more']]],
  lift: ['Ask for a seat.', 'Where from, where to, how many. Then see who goes your way.', [['lift-find', 'Find a lift', 'The page to find a lift: from, to and the number of seats'], ['lift-go', 'Every way to go', 'The page with every way to go: lifts, stores, my lifts and parcels, drive with LoopVib']]],
  travel: ['Everything around the trip.', 'Pick what you need: a map, petrol, food, a hospital, a place to stay the night.', [['travel-home', 'Start', 'The start page of Travel with a search and doors for map, petrol, hospital and pharmacy, food, tourist spots and more']]],
};
function Phone({ pages }: { pages: [string, string, string][] }) {
  const [at, setAt] = useState(0), [file, , alt] = pages[at];
  return <div className="rphone"><div className="rphone__case"><img src={`/screens/ring/${file}.webp`} alt={alt} loading="lazy" width="390" height="844" /></div>
    {pages.length > 1 ? <div className="rphone__tabs" role="group" aria-label="Choose a page">{pages.map(([f, name], i) => <button key={f} type="button" className={i === at ? 'btn btn--prism' : 'btn'} aria-pressed={i === at} onClick={() => setAt(i)}>{name}</button>)}</div> : null}</div>;
}

const flip = (l: string[], x: string) => (l.includes(x) ? l.filter(y => y !== x) : [...l, x]);
export const Picks = ({ name, all, on, pick }: { name: string; all: readonly string[]; on: readonly string[]; pick: (x: string) => void }) =>
  <div className="rpick" role="group" aria-label={name}>{all.map(x => <button key={x} type="button" aria-pressed={on.includes(x)} onClick={() => pick(x)}>{x}</button>)}</div>;

const Streets = () => <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path className="water" d="M68 100C70 84 74 66 100 62V100Z" /><path d="M0 48H100M50 0V100M0 20L100 34M24 0L30 100M74 0L66 100M0 72L64 88" /></svg>;
function Help() {
  const [who, setWho] = useState('Help at home'), [days, setDays] = useState<string[]>(['Monday']); const l = DAYS.filter(d => days.includes(d));
  return <div className="rcard"><Picks name="Who you need" all={['Help at home', 'A cook', 'A guide']} on={[who]} pick={setWho} /><Picks name="The days" all={DAYS} on={days} pick={d => setDays(x => flip(x, d))} />
    <p aria-live="polite">{l.length ? `${who} on ${and(l)}. It is booked only when the helper says yes. Next week is empty until you choose again.` : 'Choose a day.'}</p></div>;
}

function Places() {
  const [g, setG] = useState('Food'), [me, setMe] = useState(false); const n = PINS.filter(p => p[0] === g).length;
  return <div className="rcard"><Picks name="What you look for" all={GROUPS} on={[g]} pick={setG} /><div className="rmap" aria-hidden="true"><Streets />{PINS.filter(p => p[0] === g).map(([, x, y]) => <span key={`${x}-${y}`} className="rmap__spot" style={{ left: `${x}%`, top: `${y}%` }} />)}{me ? <span className="rmap__me" style={{ left: '50%', top: '52%' }}>You</span> : null}</div>
    <p aria-live="polite">{`${g}: ${n} on this drawn map. ${me ? 'You stand in the middle now.' : 'It does not know where you are.'}`}</p><button type="button" className="btn" aria-pressed={me} onClick={() => setMe(!me)}>{me ? 'Take me off the map' : 'Show me on the map'}</button><p className="fine">A drawn example. This page never asks your phone where you are.</p></div>;
}

export const DEMOS = ['glow', 'hush', 'hangout', 'passport', 'vibe-studio', 'festcraft', ...Object.keys(PAGES), 'home-services', 'vibe-map'];
export function FeatureDemo({ slug, look }: { slug: string; look: SiteLook | null }) {
  if (!DEMOS.includes(slug)) return null; const live = (k: string) => look?.live?.[k] === true;
  const pages = PAGES[slug], sw = ({ shop: 'shop', lift: 'lift', travel: 'travel' } as Record<string, string>)[slug];
  const [title, lead, show] = pages ? [pages[0], pages[1], <><Phone key={slug} pages={pages[2]} /><Soon on={live(sw)} /></>] as const
    : slug === 'glow' ? ['Pull the sun.', 'Your friends stand at the hour when they posted.', <><DayRing /><Soon on={live('dayArc')} /></>] as const
    : slug === 'hush' ? ['Say something.', 'The ring at the end of your line is closed: it was seen.', <Chat key="chat" on={live('msgMarksLoop')} />] as const
    : slug === 'hangout' ? ['Walk through the room.', 'Pull yourself across the floor, or tap a person. Near is loud, far is quiet.', <Floor key="floor" />] as const
    : slug === 'vibe-studio' ? ['Change the light, not the person.', 'Pull from evening to night. The face stays, the night comes.', <><Light /><Soon on={live('studioLight')} /></>] as const
    : slug === 'festcraft' ? ['Every state has its own.', 'Choose yours and see its festivals and days.', <States key="states" />] as const
    : slug === 'home-services' ? ['You choose the days.', 'Tap them on and off. Nothing is booked again by itself.', <><Help /><Soon on={live('shopHome')} /></>] as const
    : slug === 'vibe-map' ? ['Choose what you look for.', 'The map shows only that. You are on it only when you ask.', <><Places /><Soon on={live('travelMap')} /></>] as const
    : ['Your name is a pattern.', 'Type it. Every name draws its own.', <><Print /><Soon on={live('loopPrint')} /></>] as const;
  return <section className="section rdemo" aria-labelledby="touch-title"><div className="container"><div className="rdemo__pair rdemo__pair--turn"><div><h2 id="touch-title">{title}</h2><p className="lead">{lead}</p></div><div>{show}</div></div></div></section>;
}
