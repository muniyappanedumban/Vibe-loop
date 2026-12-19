// The same rules as landing/src/lib/siteLook.ts (two packages, no shared code).
// C/79: the banner, extra links, footer note and search details staff set for this website (admin "Websites", GET /web-properties → look).
// Nothing set, no API or it fails: the site stays exactly as built. Staff can only add: the menu, the legal links and the credit stay.

/** The Ads Manager's pages are hash addresses, and the site isn't at the root of its host: /help is #/help here. */
export const here = (link: string) => (link.startsWith('/') ? `#${link}` : link);
export type LookLink = { text: string; link: string };
export type SiteLook = { banner: LookLink | null; header: LookLink[]; footer: LookLink[]; note: string; title: string; description: string; hideFromSearch: boolean; maker: string | null; tagline: string | null };
/** Owner, 17 Dec: beside the logo. Admin > Websites can change it; "-" = not shown. */
export const MAKER = 'A product of DENDO';
export const MADE_IN = 'Made in India · Crafted in Dharmapuri';
export const brandLine = (staff: string | null | undefined, built: string): string => (staff === '-' ? '' : staff || built);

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
    note: words(l.note, 200), title: words(l.title, 70), description: words(l.description, 300), hideFromSearch: l.hideFromSearch === true, maker: words(l.texts?.['brand.maker'], 80) || null, tagline: words(l.texts?.['brand.tagline'], 80) || null };
}
