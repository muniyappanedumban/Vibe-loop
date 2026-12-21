/* Five more website pages (vl9, 21 Dec; owner "OK all" on the landing ideas). Each page exists only while its admin switch is on
   (landingCompare, landingPress, landingStatus, landingA11y, landingPartners: all OFF); off, it answers as not found.
   No prices, dates, user numbers, ratings or other companies' names: plain facts about LoopVib only. */
import { useEffect, useState } from 'react';
import { Crumbs, CtaLink } from '../components/ui';
import { COMPANY, MISSION } from '../content/company';
import { config } from '../config';
import { useSiteLook } from '../lib/siteLook';
import { NotFound } from './Legal';

const on = (look: ReturnType<typeof useSiteLook>, key: string) => look?.live?.[key] === true;

function Page({ label, title, lead, children }: { label: string; title: string; lead: string; children: React.ReactNode }) {
  return <>
    <Crumbs trail={[{ label }]} />
    <section className="container page-hero"><span className="eyebrow">{label}</span><h1>{title}</h1><p className="lead">{lead}</p></section>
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
  return <Page label="Why LoopVib" title="What makes LoopVib different" lead="The ways LoopVib works differently from a typical social or chat app.">
    <table><thead><tr><th>LoopVib</th><th>What it means for you</th></tr></thead>
      <tbody>{ROWS.map(([a, b]) => <tr key={a}><td><b>{a}</b></td><td>{b}</td></tr>)}</tbody></table>
    <p><CtaLink to="/features" id="compare_features">See every feature</CtaLink></p>
  </Page>;
}

export function Press() {
  const look = useSiteLook();
  if (!on(look, 'landingPress')) return <NotFound />;
  return <Page label="Press" title="Press kit" lead="Our logo, a short description and how to reach us.">
    <h2>About LoopVib</h2><p>{MISSION}</p>
    <p>LoopVib is made by a small team in {COMPANY.home}.</p>
    <h2>Logo</h2>
    <p><img src="/loopvib-mark.svg" alt="LoopVib logo" width={96} height={96} /></p>
    <ul><li><a href="/loopvib-mark.svg" download>Logo (SVG)</a></li><li><a href="/loopvib-icon.png" download>App icon (PNG)</a></li></ul>
    <p>Please keep the logo's colours and space around it, and don't change its shape.</p>
    <h2>Contact</h2><p><CtaLink to="/contact?topic=press" id="press_contact">Write to us</CtaLink></p>
  </Page>;
}

export function Status() {
  const look = useSiteLook(); const [s, setS] = useState<'checking' | 'up' | 'down'>('checking');
  useEffect(() => {
    if (!on(look, 'landingStatus')) return;
    const c = new AbortController(); const t = setTimeout(() => c.abort(), 8000);
    fetch(`${config.apiBaseUrl}/health/ready`, { signal: c.signal }).then(r => setS(r.ok ? 'up' : 'down')).catch(() => setS('down')).finally(() => clearTimeout(t));
    return () => { c.abort(); clearTimeout(t); };
  }, [look]);
  if (!on(look, 'landingStatus')) return <NotFound />;
  return <Page label="Status" title="Is LoopVib working?" lead="This page asks the LoopVib service right now, from your browser.">
    <p role="status" style={{ fontSize: 22, fontWeight: 700 }}>{s === 'checking' ? 'Checking…' : s === 'up' ? 'LoopVib is working.' : 'LoopVib could not be reached from here.'}</p>
    {s === 'down' ? <p>It may be your connection. If it stays like this, please <a href="/contact?topic=support">tell us</a>.</p> : null}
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
  return <Page label="Partners" title="Work with LoopVib" lead="Colleges, shops, creators' groups, NGOs and local businesses: tell us what you would like to do together.">
    <ul><li>Colleges: clubs, events and notices for students.</li><li>Shops and services: a page, orders and offers inside LoopVib.</li><li>Groups and NGOs: safety talks, local drives and community pages.</li></ul>
    <p><CtaLink to="/contact?topic=partners" id="partners_contact">Send us a message</CtaLink></p>
  </Page>;
}

/** landingStories (OFF, owner 22 Dec): real creator stories staff typed in (texts "stories": "Name | story" per line). Empty = not found. */
export function Stories() {
  const look = useSiteLook();
  const rows = (look?.texts?.stories || '').split('\n').map(l => l.split('|').map(x => x.trim())).filter(([n, t]) => n && t);
  if (!on(look, 'landingStories') || !rows.length) return <NotFound />;
  return <Page label="Stories" title="Creators on LoopVib" lead="In their own words.">
    {rows.map(([n, t], i) => <blockquote key={i}><p>{t}</p><footer>{n}</footer></blockquote>)}
  </Page>;
}
