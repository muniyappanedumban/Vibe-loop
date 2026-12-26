/* Five more website pages (vl9, 21 Dec; owner "OK all" on the landing ideas). Each page exists only while its admin switch is on
   (landingCompare, landingPress, landingStatus, landingA11y, landingPartners: all OFF); off, it answers as not found.
   No prices, dates, user numbers, ratings or other companies' names: plain facts about LoopVib only. */
import { useEffect, useState } from 'react';
import { Crumbs, CtaLink } from '../components/ui';
import { SiteFestival } from '../components/SiteFestival';
import { COMPANY, MISSION } from '../content/company';
import { config } from '../config';
import { useSiteLook } from '../lib/siteLook';
import { NotFound } from './Legal';

/** Is this page on? A page that is off is answered with "not found" by the website's server. Here it shows as built until the switches are known, and also when
 *  they can't be had: before 26 Dec the status page said "We couldn't find that page" exactly while the service was down. */
const on = (look: ReturnType<typeof useSiteLook>, key: string) => !look?.live || look.live[key] === true;

/** fest: the festival line may stand here. Never on the pages somebody opens for help (Status, Accessibility). */
function Page({ label, title, lead, fest, children }: { label: string; title: string; lead: string; fest?: boolean; children: React.ReactNode }) {
  return <>
    <Crumbs trail={[{ label }]} />
    <section className="container page-hero"><span className="eyebrow">{label}</span>{fest ? <SiteFestival /> : null}<h1>{title}</h1><p className="lead">{lead}</p></section>
    <section className="section"><div className="container prose">{children}</div></section>
  </>;
}

const ROWS: [string, string][] = [
  ['Chats and posts in one app', 'Hush for private chats and calls, Glow for posts and videos, with one sign-in and separate privacy for each side.'],
  ['You choose what you see', 'Feed Dial and Moods let you decide what fills your feed; nothing is pushed by a hidden score you cannot change.'],
  ['Made for India', 'Indian states, festivals, UPI-first payments and offline maps of India, built in Dharmapuri, Tamil Nadu.'],
  ['Safety you can see', 'Scam Shield, Elder Mode, blocking and reporting from every screen, and the numbers to call in danger.'],
  ['Your data stays yours', 'Download or delete your account from the app; private chats are end-to-end encrypted.'],
  ['Every part has a switch', 'Each feature can be turned off by you; the team turns new parts on only when they are ready.'],
];

export function Compare() {
  const look = useSiteLook();
  if (!on(look, 'landingCompare')) return <NotFound />;
  return <Page fest label="Why LoopVib" title="What makes LoopVib different" lead="The ways LoopVib works differently from a typical social or chat app.">
    <table><thead><tr><th>LoopVib</th><th>What it means for you</th></tr></thead>
      <tbody>{ROWS.map(([a, b]) => <tr key={a}><td><b>{a}</b></td><td>{b}</td></tr>)}</tbody></table>
    <p><CtaLink to="/features" id="compare_features">See every feature</CtaLink></p>
  </Page>;
}

export function Press() {
  const look = useSiteLook();
  if (!on(look, 'landingPress')) return <NotFound />;
  return <Page fest label="Press" title="Press kit" lead="Our logo, a short description and how to reach us.">
    <h2>About LoopVib</h2><p>{MISSION}</p>
    <p>LoopVib is made by a small team in {COMPANY.home}.</p>
    <h2>Logo</h2>
    <p><img src="/loopvib-mark.svg" alt="LoopVib logo" width={96} height={96} /></p>
    <ul><li><a href="/loopvib-mark.svg" download>Logo (SVG)</a></li><li><a href="/loopvib-icon.png" download>App icon (PNG)</a></li></ul>
    <p>Please keep the logo's colours and space around it, and don't change its shape.</p>
    <h2>Contact</h2><p><CtaLink to="/contact?topic=press" id="press_contact">Write to us</CtaLink></p>
  </Page>;
}

/** statusPage (OFF, UX gap 37): the parts and staff notices of GET /status/public, the same page the apps open when the service is busy. */
type Pub = { overall: string; parts: Record<string, string>; checked?: string[]; notices: { title: string; body?: string; until?: number | null }[]; checkedAt: number };
const OVERALL: Record<string, string> = { operational: 'No problems reported.', degraded: 'Some parts are slow.', outage: 'Some parts are not working.', maintenance: 'LoopVib is being looked after. Back soon.' };
const LEVEL: Record<string, string> = { operational: 'Working', info: 'Working', degraded: 'Slow', outage: 'Not working' };
const PART: Record<string, string> = { api: 'Service', database: 'Saving and reading', realtime: 'Live updates', media: 'Photos and videos', payments: 'Payments', notifications: 'Notifications', calls: 'Calls' };
export function Status() {
  const look = useSiteLook(); const [s, setS] = useState<'checking' | 'up' | 'down'>('checking'); const [pub, setPub] = useState<Pub | null>(null); const [n, setN] = useState(0);
  const parts = look?.live?.statusPage === true;      // the parts have a switch of their own: asked for only when it is known to be on
  useEffect(() => {
    if (!on(look, 'landingStatus')) return;
    if (!config.apiBaseUrl) { setS('down'); return; }      // a copy of the website without the app
    const c = new AbortController(); const t = setTimeout(() => c.abort(), 8000); setS('checking'); setPub(null);
    const ask = parts ? fetch(`${config.apiBaseUrl}/status/public`, { signal: c.signal, credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then((j: Pub | null) => { if (j && j.overall in OVERALL) { setPub(j); return j.overall !== 'outage'; } return false; })
      : fetch(`${config.apiBaseUrl}/health/ready`, { signal: c.signal }).then(r => r.ok);
    ask.then(ok => setS(ok ? 'up' : 'down')).catch(() => setS('down')).finally(() => clearTimeout(t));
    return () => { c.abort(); clearTimeout(t); };
  }, [look, parts, n]);
  if (!on(look, 'landingStatus')) return <NotFound />;
  const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  return <Page label="Status" title="Is LoopVib working?" lead="This page asks the LoopVib service right now, from your browser.">
    <p role="status" style={{ fontSize: 22, fontWeight: 700 }}>{s === 'checking' ? 'Checking…' : pub ? OVERALL[pub.overall] : s === 'up' ? 'LoopVib is working.' : 'LoopVib could not be reached from here.'}</p>
    {pub ? <>{pub.notices.filter(x => x && typeof x.title === 'string').map((x, i) => <div key={i} role="note"><p><b>{x.title}</b>{x.body ? <><br />{x.body}</> : null}{x.until ? <><br /><small>Until {when(x.until)}</small></> : null}</p></div>)}
      <ul>{Object.entries(pub.parts).filter(([k, v]) => k in PART && v in LEVEL).map(([k, v]) => <li key={k}>{PART[k]}: {LEVEL[v] === 'Working' && !pub.checked?.includes(k) ? 'No problem reported' : LEVEL[v]}</li>)}</ul>
      <p><small>Checked {when(pub.checkedAt)}.</small> <button type="button" onClick={() => setN(x => x + 1)}>Check again</button></p></> : null}
    {s === 'down' && !pub ? <p>It may be your connection. If it stays like this, please <a href="/contact?topic=support">tell us</a>.</p> : null}
  </Page>;
}

export function Accessibility() {
  const look = useSiteLook();
  if (!on(look, 'landingA11y')) return <NotFound />;
  return <Page label="Accessibility" title="LoopVib for everyone" lead="What we do so that LoopVib can be read, heard and used by everybody, and how to tell us when something is hard.">
    <ul>
      <li>Plain Mode: bigger, simpler screens with fewer buttons.</li>
      <li>Text size and font choice, and light, dark and glass looks.</li>
      <li>Read aloud, captions for videos, voice notes and calls, and search by voice.</li>
      <li>Every button has a name a screen reader can say; vibration can be turned off.</li>
      <li>Calmer motion for people who are sensitive to movement.</li>
    </ul>
    <p>Something hard to use? <a href="/contact?topic=support">Tell us</a> and say what screen it was.</p>
  </Page>;
}

export function Partners() {
  const look = useSiteLook();
  if (!on(look, 'landingPartners')) return <NotFound />;
  return <Page fest label="Partners" title="Work with LoopVib" lead="Colleges, shops, creators' groups, NGOs and local businesses: tell us what you would like to do together.">
    <ul><li>Colleges: clubs, events and notices for students.</li><li>Shops and services: a page, orders and offers inside LoopVib.</li><li>Groups and NGOs: safety talks, local drives and community pages.</li></ul>
    <p><CtaLink to="/contact?topic=partners" id="partners_contact">Send us a message</CtaLink></p>
  </Page>;
}

/** landingStories (OFF, owner 22 Dec): real creator stories staff typed in (texts "stories": "Name | story" per line). Empty = not found. */
export function Stories() {
  const look = useSiteLook();
  const rows = (look?.texts?.stories || '').split('\n').map(l => l.split('|').map(x => x.trim())).filter(([n, t]) => n && t);
  if (!on(look, 'landingStories') || (look?.live && !rows.length)) return <NotFound />;
  return <Page fest label="Stories" title="Creators on LoopVib" lead="In their own words.">
    {rows.map(([n, t], i) => <blockquote key={i}><p>{t}</p><footer>{n}</footer></blockquote>)}
    <p><CtaLink to="/creators" id="stories_creators">Tools for creators</CtaLink></p>
  </Page>;
}
