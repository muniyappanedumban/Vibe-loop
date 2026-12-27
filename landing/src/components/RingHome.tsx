/* The new look's home page (owner 26 Dec, features.landingRing, OFF): the first screen with Glow on one side and Hush on the other, and three demos to touch:
   the day as a ring, a name as a pattern, five feelings. Loaded only while the switch is on. People: our own 3D figures, nobody real. */
import { useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react';
import { CtaLink } from './ui';
import { SiteFestival } from './SiteFestival';
import { SiteTagline } from './SiteTagline';
import { MADE_IN } from '../content/company';
import { storeState } from './StoreBadges';
import { say, type SiteLook } from '../lib/siteLook';
import { clock, FEELINGS, FIRST, HOURS, hourAt, LAST, nearest, place, sky, tiles } from '../lib/ring';
import '../styles/ring.css';

const css = (v: Record<string, string | number>) => v as CSSProperties;
const pic = (who: string) => `/ring/p_${who.toLowerCase()}.webp`;
const Mark = () => <svg width="52" height="52" viewBox="0 0 1024 1024" aria-hidden="true"><rect width="1024" height="1024" rx="236" fill="#2f6bff" /><path d="M431 235A288 288 0 1 0 783 413" fill="none" stroke="#fff" strokeWidth="104" strokeLinecap="round" /><circle cx="512" cy="512" r="120" fill="#ffb21e" /></svg>;

export function RingHero({ look }: { look: SiteLook | null }) {
  const [v, setV] = useState(52);
  return (
    <section className="rhero" aria-labelledby="hero-title" style={css({ '--v': `${v}%` })}>
      <div className="rhero__side rhero__side--glow" aria-hidden="true"><img className="rhero__back" src="/ring/b_neon.webp" alt="" /><img className="rhero__who" src={pic('riya')} alt="" width="450" height="600" /></div>
      <div className="rhero__side rhero__side--hush" aria-hidden="true"><img className="rhero__back" src="/ring/b_night.webp" alt="" /><img className="rhero__who" src={pic('nila')} alt="" width="450" height="600" /></div>
      <span className="rhero__seam" aria-hidden="true"><Mark /></span>
      <div className="rhero__copy">
        <span className="pill"><span className="pill__dot" aria-hidden="true" /> {MADE_IN}</span>
        <SiteFestival />
        <SiteTagline />
        <h1 id="hero-title">{say(look, 'home.heroTitle', 'Loud in Glow. Quiet in Hush.')}</h1>
        <p className="lead">{say(look, 'home.heroLead', 'One app for what you show the world, and for what you tell one person.')}</p>
        <div className="btn-row">
          <CtaLink to="/signup" id="hero_get_started" variant="prism">Join the loop</CtaLink>
          <CtaLink to="/features" id="hero_explore" variant="ghost-night">See what's inside</CtaLink>
          <a className="btn btn--ghost-night" href={storeState(look).play} rel="noopener" target="_blank">Get the Android app</a>
        </div>
      </div>
      <label className="rhero__slide"><span>Glow</span><input type="range" min={12} max={88} value={v} aria-label="Slide between Glow and Hush" aria-valuetext={v > 50 ? 'More Glow' : 'More Hush'} onChange={e => setV(+e.target.value)} /><span>Hush</span></label>
    </section>
  );
}

/** "Not for everyone yet": the same words as the parts list, until the app's own switch is on for everybody. */
export const Soon = ({ on }: { on: boolean }) => (on ? null : <p className="fine">A demo. In the app it is not on for everyone yet.</p>);

export function DayRing() {
  const [h, setH] = useState(HOURS[6].h); const box = useRef<HTMLDivElement>(null); const drag = useRef(false);
  const i = nearest(h), cur = HOURS[i], S = sky(h), [sx, sy] = place(h);
  const move = (e: PointerEvent) => { const r = box.current!.getBoundingClientRect(); setH(hourAt((e.clientX - r.left) / r.width * 100, (e.clientY - r.top) / r.height * 100)); };
  const stop = () => { if (drag.current) { drag.current = false; setH(cur.h); } };
  return (
    <div className={`dring${h >= 18.5 ? ' dring--night' : ''}`} ref={box} role="group" aria-label="A day as a ring" style={css({ '--k1': S[1], '--k2': S[2], '--k3': S[3] })}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M9 69A41 52 0 0 1 91 69" vectorEffect="non-scaling-stroke" /><path className="dring__done" d={`M9 69A41 52 0 0 1 ${sx} ${sy}`} vectorEffect="non-scaling-stroke" /></svg>
      <img className="dring__big" key={cur.who} src={pic(cur.who)} alt="" width="450" height="600" />
      {HOURS.map((x, k) => { const [l, t] = place(x.h); return k === i ? null : <button key={x.who} type="button" className="dring__who" style={{ left: `${l}%`, top: `${t}%` }} aria-label={`${x.who}, ${clock(x.h)}`} onClick={() => setH(x.h)}><img src={pic(x.who)} alt="" loading="lazy" width="450" height="600" /></button>; })}
      <button type="button" className="dring__sun" role="slider" aria-label="Hour of the day" aria-valuemin={FIRST} aria-valuemax={LAST} aria-valuenow={Math.round(h * 10) / 10} aria-valuetext={`${clock(cur.h)}, ${cur.who}`} style={{ left: `${sx}%`, top: `${sy}%` }}
        onPointerDown={e => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); }} onPointerMove={e => { if (drag.current) move(e); }} onPointerUp={stop} onPointerCancel={stop}
        onKeyDown={e => { const d = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0; if (d) { e.preventDefault(); setH(HOURS[Math.max(0, Math.min(HOURS.length - 1, i + d))].h); } }} />
      <div className="dring__say" aria-live="polite"><strong>{cur.who}</strong> <span>{clock(cur.h)}</span><p>{cur.w}</p></div>
    </div>
  );
}

export function NamePattern({ who }: { who: string }) {
  return (
    <svg className="nprint" viewBox="0 0 400 240" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {tiles(who, 10, 6).map(t => <g key={`${t.x}-${t.y}`} transform={`translate(${t.x * 40} ${t.y * 40})`}>
        <rect width="40.5" height="40.5" fill={t.bg} shapeRendering="crispEdges" />
        {t.kind === 'arcs' ? (t.flip ? [[0, 0], [40, 40]] : [[40, 0], [0, 40]]).map(([x, y]) => <path key={x + '-' + y} d={x === 0 && y === 0 ? 'M20 0A20 20 0 0 1 0 20' : x === 40 && y === 40 ? 'M20 40A20 20 0 0 1 40 20' : x === 40 ? 'M20 0A20 20 0 0 0 40 20' : 'M0 20A20 20 0 0 1 20 40'} fill="none" stroke={t.line} strokeWidth="9" />)
          : t.kind === 'logo' ? <g transform={`rotate(${t.turn} 20 20)`}><path d="M16.8 9.2A11.3 11.3 0 1 0 30.6 16.1" fill="none" stroke={t.line} strokeWidth="4.2" strokeLinecap="round" /><circle cx="20" cy="20" r="4.7" fill={t.dot} /></g>
          : <circle cx="20" cy="20" r={t.r} fill={t.line} />}
      </g>)}
    </svg>
  );
}

function Face({ k }: { k: number }) {
  const s = { fill: 'none', stroke: 'var(--f)', strokeWidth: 6.5, strokeLinecap: 'round' as const }, dot = '#ffb21e';
  return <svg viewBox="0 0 48 48" aria-hidden="true">{k === 0 ? <><circle cx="24" cy="24" r="17" {...s} /><circle className="face__beat" cx="24" cy="24" r="8" fill={dot} /></>
    : k === 1 ? <><path d="M24 5 28.5 17.5 42 18 31.5 26.5 35 39.5 24 32 13 39.5 16.5 26.5 6 18 19.5 17.5Z" {...s} strokeWidth={5} strokeLinejoin="round" /><circle cx="24" cy="24" r="4.5" fill={dot} /></>
    : k === 2 ? <><path d="M10 14A17 17 0 1 0 38 14" {...s} /><circle className="face__drop" cx="24" cy="12" r="6" fill={dot} /></>
    : k === 3 ? <><path d="M5 27q9.500-13 19 0t19 0" {...s} /><circle cx="24" cy="13" r="5" fill={dot} /></>
    : <><ellipse cx="24" cy="24" rx="19" ry="8" {...s} strokeWidth={5} /><ellipse cx="24" cy="24" rx="19" ry="8" transform="rotate(62 24 24)" {...s} strokeWidth={5} /><circle cx="24" cy="24" r="5" fill={dot} /></>}</svg>;
}

export function RingDemos({ look }: { look: SiteLook | null }) {
  const [name, setName] = useState(''); const [f, setF] = useState(0); const who = name.trim() || 'Meera';
  return (
    <section className="section rdemo" aria-labelledby="ring-title"><div className="container">
      <div className="rdemo__pair">
        <DayRing />
        <div><h2 id="ring-title">{say(look, "home.ringTitle", "Your day is a ring. Pull the sun.")}</h2>
          <p className="lead">{say(look, "home.ringLead", "Your friends stand at the hour when they posted. Pull the yellow sun, and the light and the person change.")}</p><Soon on={look?.live?.dayArc === true} /></div>
      </div>
      <div className="rdemo__pair rdemo__pair--turn">
        <div><h2>{say(look, "home.printTitle", "Your name is a pattern.")}</h2><p className="lead">{say(look, "home.printLead", "Type it. Every name draws its own, and it is always the same for you.")}</p>
          <label className="rdemo__name">Your name<input value={name} maxLength={18} placeholder="Meera" autoComplete="off" onChange={e => setName(e.target.value)} /></label>
          <p className="fine">What you type stays on this page.</p><Soon on={look?.live?.loopPrint === true} /></div>
        <div className="rdemo__print"><NamePattern who={who} /><strong>{who}</strong></div>
      </div>
      <div className="rdemo__feel"><h2>{say(look, "home.feelTitle", "More than a like.")}</h2><p className="lead">{say(look, "home.feelLead", "Five feelings, each one the ring and the dot in another shape.")}</p>
        <div className="feels">{FEELINGS.map(([n, c], k) => <button key={n} type="button" aria-pressed={f === k} style={css({ '--f': c })} onClick={() => setF(k)}><Face k={k} /><strong>{n}</strong></button>)}</div><Soon on={look?.live?.fiveFeels === true} /></div>
    </div></section>
  );
}

/** The main parts, one at a time. Arrow keys, Home and End move between the names, as in every list of tabs; the closed parts stay in the page for search and "find in page". */
export function RingTabs({ tabs }: { tabs: { key: string; name: string; show: ReactNode }[] }) {
  const [at, setAt] = useState(tabs[0]?.key); const on = tabs.some(x => x.key === at) ? at : tabs[0]?.key;
  const keys = (e: KeyboardEvent, i: number) => {
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key]; if (to === undefined) return;
    e.preventDefault(); const next = tabs[(to + tabs.length) % tabs.length]; setAt(next.key); document.getElementById(`rtab-${next.key}`)?.focus();
  };
  return <div className="rtabs">
    <div role="tablist" aria-label="The main parts" className="rtabs__names">{tabs.map((x, i) => <button key={x.key} type="button" role="tab" id={`rtab-${x.key}`} aria-selected={x.key === on} aria-controls={`rpanel-${x.key}`} tabIndex={x.key === on ? 0 : -1} onClick={() => setAt(x.key)} onKeyDown={e => keys(e, i)}>{x.name}</button>)}</div>
    {tabs.map(x => <div key={x.key} role="tabpanel" id={`rpanel-${x.key}`} aria-labelledby={`rtab-${x.key}`} hidden={x.key !== on}>{x.show}</div>)}
  </div>;
}
