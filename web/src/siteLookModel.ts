// The same rules as landing/src/lib/siteLook.ts (two packages, no shared code).
// C/79: the banner, extra links, footer note and search details staff set for this website (admin "Websites", GET /web-properties → look).
// Nothing set, no API or it fails: the site stays exactly as built. Staff can only add: the menu, the legal links and the credit stay.

/** The Ads Manager's pages are hash addresses, and the site isn't at the root of its host: /help is #/help here. */
export const here = (link: string) => (link.startsWith('/') ? `#${link}` : link);
export type LookLink = { text: string; link: string };
export type SiteLook = { banner: LookLink | null; header: LookLink[]; footer: LookLink[]; note: string; title: string; description: string; hideFromSearch: boolean; maker: string | null; tagline: string | null; /** webLanguages: codes a native speaker checked, and their words "<code>:<key>" */ langs?: string[]; words?: Record<string, string> };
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
    note: words(l.note, 200), title: words(l.title, 70), description: words(l.description, 300), hideFromSearch: l.hideFromSearch === true, maker: words(l.texts?.['brand.maker'], 80) || null, tagline: words(l.texts?.['brand.tagline'], 80) || null, ...langWords(l.texts) };
}

/** webLanguages (OFF): the server sends other languages only while the switch is on. Words are typed by staff; nothing is translated here. */
export const LANG_KEY = 'lv.ads.lang';
export const LANG_NAMES: Record<string, string> = { en: 'English', ta: 'தமிழ்', hi: 'हिन्दी', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം', bn: 'বাংলা', mr: 'मराठी', gu: 'ગુજરાતી', pa: 'ਪੰਜਾਬੀ', or: 'ଓଡ଼ିଆ' };
function langWords(t: unknown): { langs?: string[]; words?: Record<string, string> } {
  if (!t || typeof t !== 'object') return {};
  const x = t as Record<string, unknown>;
  const langs = words(x['languages.reviewed'], 60).split(',').map(c => c.trim()).filter(c => c in LANG_NAMES && c !== 'en');
  const said = Object.fromEntries(Object.entries(x).filter(([k]) => /^[a-z]{2}:(web\.|brand\.)/.test(k) && langs.includes(k.slice(0, 2))).map(([k, v]) => [k, words(v, 80)]).filter(([, v]) => v));
  return langs.length ? { langs, words: said } : {};
}
/** The language picked on this computer, if staff still list it; else English. */
export const pickedLang = (look: SiteLook | null, store?: Pick<Storage, 'getItem'>): string => { let c = ''; try { c = store?.getItem(LANG_KEY) ?? ''; } catch { /* private mode */ } return look?.langs?.includes(c) ? c : 'en'; };
/** A word of the Ads Manager in the picked language, else as built. */
export const sayWeb = (look: SiteLook | null, lang: string, key: string, built: string): string => (lang !== 'en' && look?.words?.[`${lang}:${key}`]) || built;
/** The nav key of a page address: "/" is the overview. */
export const navKey = (path: string): string => `web.nav.${path === '/' ? 'overview' : path.slice(1)}`;
