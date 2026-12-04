// C/79: the banner, extra links, footer note and search details staff set for this website (admin "Websites", GET /web-properties → look).
// Nothing set, no API or it fails: the site stays exactly as built. Staff can only add: the menu, the legal links and the credit stay.
import { useEffect, useState } from 'react';
import { config } from '../config';

/** R160: pages staff may hide (admin Websites). Legal, safety, help, contact and sign-in pages always stay. */
export const HIDEABLE = ['features', 'products', 'creators', 'business', 'advertisers', 'about'];
/** Is this page hidden by staff? While the answer hasn't come, nothing is hidden. */
export const pageHidden = (look: SiteLook | null, page: string) => !!look?.hidePages.includes(page);
export type LookLink = { text: string; link: string };
export type SiteLook = { banner: LookLink | null; header: LookLink[]; footer: LookLink[]; note: string; title: string; description: string; hideFromSearch: boolean; hidePages: string[] };

const words = (v: unknown, max: number) => (typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '');
/** A page of this website or an https address; anything else is no link at all. The server checks this too. */
export const safeLink = (v: unknown): string => (typeof v === 'string' && /^(\/(?![/\\])[^\s\\"'<>]*|https:\/\/[a-z0-9.-]+(\/[^\s\\"'<>]*)?)$/.test(v) ? v : '');
const links = (v: unknown, max: number): LookLink[] => (Array.isArray(v) ? v : []).map(x => ({ text: words(x?.text, 30), link: safeLink(x?.link) })).filter(x => x.text && x.link).slice(0, max);

/** The look of one website in the server's answer, or null. `now`: a banner whose time is over is gone, also on a page that was left open. */
export function readLook(answer: unknown, site: string, now: number): SiteLook | null {
  const l = Array.isArray(answer) ? answer.find(p => p?.key === site)?.look : null;
  if (!l || typeof l !== 'object') return null;
  const text = words(l.banner?.text, 160); const until = l.banner?.until;
  return { banner: text && !(typeof until === 'number' && until > 0 && until <= now) ? { text, link: safeLink(l.banner?.link) } : null, header: links(l.header, 4), footer: links(l.footer, 8),
    note: words(l.note, 200), title: words(l.title, 70), description: words(l.description, 300), hideFromSearch: l.hideFromSearch === true,
    hidePages: (Array.isArray(l.hidePages) ? l.hidePages : []).filter((x: unknown): x is string => typeof x === 'string' && HIDEABLE.includes(x)) };
}

let pending: Promise<SiteLook | null> | null = null;
function load(): Promise<SiteLook | null> {
  if (!config.apiBaseUrl) return Promise.resolve(null);
  return pending ??= fetch(`${config.apiBaseUrl}/web-properties`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(j => readLook(j, 'landing', Date.now())).catch(() => null);
}
export function useSiteLook(): SiteLook | null {
  const [look, setLook] = useState<SiteLook | null>(null);
  useEffect(() => { let live = true; load().then(l => { if (live) setLook(l); }); return () => { live = false; }; }, []);
  return look;
}
