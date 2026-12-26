// The new look's frame (features.landingRing, OFF): the header's menus, the phone menu and the footer's columns, all from one list. Loaded only while the switch is on; Layout.tsx keeps everything else.
import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { Icon } from './Icon';
import { FEATURES } from '../content/features';
import { pathHidden, withText, type SiteLook } from '../lib/siteLook';

export type Entry = { to: string; name: string; icon: string; line: string; soon?: boolean };
export type Group = { title: string; links: Entry[] };
/** "/features/<slug>" takes its name, icon and line from the feature itself, so staff's words and "not for everyone yet" stand here too. A third word is the page's own switch: listed only while the server says it is on. */
type Row = string | [to: string, name: string, icon: string, line: string, live?: string];
export const MENUS: [string, Row[]][] = [
  ['The app', ['glow', 'hush', 'loops', 'blinks', 'hoods', 'moods', 'hangout', 'watch-together', 'games', 'pets', 'my-day']],
  ['Out there', ['shop', 'home-services', 'lift', 'travel', 'vibe-map', 'jobs', 'bills', 'colleges', 'passport']],
  ['Make', ['vibe-studio', 'festcraft', 'echo', 'shared-board', ['/creators', 'For creators', 'creator', 'Try ideas, then show your best']]],
  ['Grow', [['/business', 'For business', 'store', 'Your shop and your regulars'], ['/advertisers', 'Advertise', 'megaphone', 'The right town, clear rules'], 'post-planner', 'creator-campaigns', 'business-api', 'deliver', ['/partners', 'Partner with us', 'people', 'Work with our team', 'landingPartners'], ['/enterprise', 'Enterprise', 'store', 'For larger companies', 'enterprise']]],
  ['RAJI', ['raji']],
  ['In your hands', [['/safety', 'Safety and privacy', 'shield', 'How we guard it'], 'vault', 'personas', 'wellbeing', 'feed-dial', 'circuit-mode', 'scam-shield', 'elder-mode']],
  ['Help', [['/help', 'Help centre', 'help', 'Short answers'], ['/about', 'About', 'pin', 'Made in Dharmapuri'], ['/contact', 'Contact', 'mail', 'Write to us'], ['/download', 'Get the app', 'download', 'For your phone'],
    ['/stories', 'Creator stories', 'spark', 'From people who make things', 'landingStories'], ['/compare', 'Why LoopVib', 'check', 'What is different here', 'landingCompare'], ['/press', 'Press kit', 'flag', 'Logo and facts', 'landingPress'],
    ['/accessibility', 'Accessibility', 'user', 'For every eye, ear and hand', 'landingA11y'], ['/status', 'Is LoopVib working?', 'info', 'Look here first', 'landingStatus']]],
];
export function menusFor(look: SiteLook | null): Group[] {
  return MENUS.map(([title, rows]) => ({ title, links: rows.flatMap((r): Entry[] => {
    if (typeof r !== 'string') return (r[4] && (r[4] === 'enterprise' ? look?.enterprise : look?.live?.[r[4]]) !== true) || pathHidden(look, r[0]) ? [] : [{ to: r[0], name: r[1], icon: r[2], line: r[3] }];
    const built = FEATURES.find(x => x.slug === r); if (!built || pathHidden(look, `/features/${r}`)) return [];
    const f = withText(look, built); return [{ to: `/features/${r}`, name: f.name, icon: f.icon, line: f.tagline, soon: f.soon }];
  }) })).filter(g => g.links.length);
}

/** Header on a wide screen. One menu open at a time; Escape, a tap outside or leaving with Tab closes it. */
export function RingNav({ look }: { look: SiteLook | null }) {
  const [open, setOpen] = useState(''); const nav = useRef<HTMLElement>(null); const { pathname } = useLocation();
  useEffect(() => { setOpen(''); }, [pathname]);
  useEffect(() => {
    if (!open) return; const away = (e: PointerEvent) => { if (!nav.current?.contains(e.target as Node)) setOpen(''); };
    document.addEventListener('pointerdown', away); return () => document.removeEventListener('pointerdown', away);
  }, [open]);
  return <nav className="nav rnav" aria-label="Main" ref={nav}
    onKeyDown={e => { if (e.key === 'Escape' && open) { nav.current?.querySelector<HTMLElement>('[aria-expanded="true"]')?.focus(); setOpen(''); } }}
    onBlur={e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node)) setOpen(''); }}>
    <ul>
      {pathHidden(look, '/features') ? null : <li><NavLink to="/features" end>Features</NavLink></li>}
      {menusFor(look).map((g, i) => <li key={g.title} className="rnav__item">{g.links.length === 1 ? <NavLink to={g.links[0].to}>{g.title}</NavLink> : <>
        <button type="button" aria-expanded={open === g.title} aria-controls={`mega-${i}`} onClick={() => setOpen(o => (o === g.title ? '' : g.title))}>{g.title}<span className="rnav__v" aria-hidden="true" /></button>
        <ul id={`mega-${i}`} className={`mega ${g.links.length > 5 ? 'mega--two' : ''}`} hidden={open !== g.title}>{g.links.map(l => <li key={l.to}><Link to={l.to} onClick={() => setOpen('')}><Icon name={l.icon} size={22} /><span><strong>{l.name}</strong><small>{l.line}</small>{l.soon ? <em>Not for everyone yet</em> : null}</span></Link></li>)}</ul></>}</li>)}
      {look?.header.map(l => <li key={l.link + l.text}><a href={l.link}>{l.text}</a></li>)}
    </ul>
  </nav>;
}

/** The same list in the phone menu. */
export function RingSheet({ look, onClose }: { look: SiteLook | null; onClose: () => void }) {
  return <>{menusFor(look).map(g => <section key={g.title} className="rsheet"><h2>{g.title}</h2><ul>{g.links.map(l => <li key={l.to}><NavLink to={l.to} onClick={onClose}><Icon name={l.icon} size={22} /><span>{l.name}</span></NavLink></li>)}</ul></section>)}</>;
}
