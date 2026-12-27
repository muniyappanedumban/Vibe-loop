// C/79: the banner, extra links, footer note and search details staff set for this website (admin "Websites", GET /web-properties → look).
// Nothing set, no API or it fails: the site stays exactly as built. Staff can only add: the menu, the legal links and the credit stay.
import type React from 'react';
import { useEffect, useState } from 'react';
import { config } from '../config';
import { MAKER, TAGLINE } from '../content/company';
import { appSwitches } from './assistant';

/** R160: pages staff may hide (admin Websites). Legal, safety, help, contact and sign-in pages always stay. */
export const HIDEABLE = ['features', 'products', 'creators', 'business', 'advertisers', 'about'];
/** Is this page hidden by staff? While the answer hasn't come, nothing is hidden. */
export const pageHidden = (look: SiteLook | null, page: string) => !!look?.hidePages.includes(page) || (SECTION_PAGES.includes(page) && sectionOff(look, page));
/** Admin Switch Desk (features.landing*, released, ON): parts of this website the admin switched off. While the answer hasn't come, all show. */
export const SECTIONS = ['contact', 'login', 'signup', 'tour', 'faq', 'otherApps'];
/** The products behind the admin's main switches, with the pages that belong to each. Off: no menu entry, card, picture or page. Same list in server/index.mjs. */
export const PRODUCTS: Record<string, string[]> = {
  glow: ['/features/glow', '/features/blinks', '/features/loops', '/features/vibe-studio', '/features/festcraft', '/features/feed-dial', '/creators', '/login/glow'],
  hush: ['/features/hush', '/features/vault', '/features/moods', '/features/hoods', '/login/hush'],
  raji: ['/features/raji'],
  myDay: ['/features/my-day'],
  ads: ['/advertisers'],
  adsApp: [],
  adsWeb: [],
  statePages: ['/in'],      // next phase 57: one page per state, OFF
  // pages with a switch of their own, all OFF
  compare: ['/compare'],
  press: ['/press'],
  status: ['/status'],
  accessibility: ['/accessibility'],
  stories: ['/stories'],
  partners: ['/partners'],
  search: ['/find'],
  enterprise: ['/enterprise'],
};
const under = (path: string, page: string) => path === page || path.startsWith(page + '/');
/** Is this address hidden: its page by staff, or its product switched off? */
export const pathHidden = (look: SiteLook | null, to: string): boolean => {
  const path = to.split(/[?#]/)[0];
  return pageHidden(look, path.split('/')[1] ?? '') || Object.entries(PRODUCTS).some(([k, pages]) => (sectionOff(look, k) || !answered) && pages.some(p => under(path, p)));
};
const SECTION_PAGES = ['contact', 'login', 'signup'];
/** Owner 19 Dec "not shown by default": until the server has answered, every product behind a main switch is hidden (menu, cards, links). */
// The built page (no browser) and a copy without an admin address show every part; a live page shows a product only after the admin's answer.
// A prerendered page starts as it was rendered (the server's data-off already hides closed products), so hydration matches; deep test 20 Dec: React #418 on every page
let answered = typeof window === 'undefined' || !config.apiBaseUrl || !!document.getElementById('root')?.firstElementChild;
export const _setAnswered = (v: boolean) => { answered = v; };
export const sectionOff = (look: SiteLook | null, part: string) => !!look?.off.includes(part);
/** The parts of the home page in the order they were built; its first screen always stays on top. Same list in backend/app/site_look.py and server/index.mjs. */
export const HOME_PARTS = ['inside', 'main', 'who', 'safety', 'travel', 'ads', 'learn', 'offers', 'how', 'values', 'lang', 'faq', 'get', 'join'];
/** The home page's parts as staff ordered them, without the hidden ones. A part that is newer than staff's order stands after the part it was built behind. */
export function homeParts(look: SiteLook | null): string[] {
  const out = (look?.homeOrder ?? []).filter(x => HOME_PARTS.includes(x));
  HOME_PARTS.forEach((p, i) => { if (!out.includes(p)) { const before = HOME_PARTS.slice(0, i).reverse().find(x => out.includes(x)); out.splice(before ? out.indexOf(before) + 1 : 0, 0, p); } });
  return out.filter(x => !look?.homeHide?.includes(x) && !(x === 'faq' && sectionOff(look, 'faq')));      // the switch "questions" of the Switch Desk covers this page too
}
export type OwnQuestion = { q: string; a: string; link: string; linkText: string; page: string };
export type PageWords = { title: string; description: string; hide: boolean };
type Asked = { id?: string; q: string; a: string; link?: { to: string; label: string } };
/** The questions of one page: the built-in ones in staff's words and without the hidden ones, then staff's own. */
export function questionsFor(look: SiteLook | null, page: string, built: readonly Asked[]): Asked[] {
  const own = (look?.questions ?? []).filter(x => x.page === page).map(x => ({ q: x.q, a: x.a, ...(x.link ? { link: { to: x.link, label: x.linkText || 'Read more' } } : {}) }));
  const mine = built.filter(i => !i.id || !look?.hideFaq?.includes(i.id)).map(i => { const w = i.id ? look?.faqWords?.[i.id] : undefined; return w ? { ...i, q: w.q || i.q, a: w.a || i.a } : i; });
  return [...mine.filter(i => !own.some(o => o.q.toLowerCase() === i.q.toLowerCase())), ...own];
}
/** What search results say about one page, where staff wrote something. */
export const pageWords = (look: SiteLook | null, path: string): PageWords | null => (!look ? null : path === '/' ? { title: look.title, description: look.description, hide: false } : look.pages?.[path] ?? null);
export type LookLink = { text: string; link: string };
export type FeatureText = { tagline: string; summary: string };
export type SiteLook = { /** staff's looks for visitors */ themes?: Theme[]; theme?: 'system' | Theme; homeHide?: string[]; homeOrder?: string[]; faqWords?: Record<string, { q: string; a: string }>; hideFaq?: string[]; questions?: OwnQuestion[]; pages?: Record<string, PageWords>; pay?: string[]; texts?: Record<string, string>; features?: Record<string, FeatureText>; hideFeatures?: string[]; /** staff: always "step by step", also while its switch is on */ stepFeatures?: string[]; /** the app's switches that are on now (GET /app-config); no answer = none */ live?: Record<string, boolean>; banner: LookLink | null; header: LookLink[]; footer: LookLink[]; note: string; title: string; description: string; hideFromSearch: boolean; hidePages: string[]; off: string[]; enterprise?: true; stores?: { play: string; appStore: string }; /** R190: the admin switched the Skyline design on for this website */ skyline?: boolean };

const words = (v: unknown, max: number) => (typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '');
/** A page of this website or an https address; anything else is no link at all. The server checks this too. */
export const safeLink = (v: unknown): string => (typeof v === 'string' && /^(\/(?![/\\])[^\s\\"'<>]*|https:\/\/[a-z0-9.-]+(\/[^\s\\"'<>]*)?)$/.test(v) ? v : '');
/** A store page: only the two official stores, https. The server checks this too. */
export const storeLink = (v: unknown, host: string): string => {
  if (typeof v !== 'string' || v.length > 300) return '';
  try {
    const u = new URL(v), rest = u.pathname + u.search + u.hash;
    return u.protocol === 'https:' && u.host === host && !u.username && !u.password && rest.length > 1 && v === `https://${host}${rest}` && /^\/[A-Za-z0-9@._~/%?=&#-]{1,250}$/.test(rest) ? v : '';
  } catch { return ''; }
};
const links = (v: unknown, max: number): LookLink[] => (Array.isArray(v) ? v : []).map(x => ({ text: words(x?.text, 30), link: safeLink(x?.link) })).filter(x => x.text && x.link).slice(0, max);

const names = (v: unknown, ok: (x: string) => boolean) => (Array.isArray(v) ? v : []).filter((x: unknown): x is string => typeof x === 'string' && ok(x));
const each = (v: unknown): [string, Record<string, unknown>][] => (v && typeof v === 'object' && !Array.isArray(v) ? Object.entries(v as Record<string, unknown>).filter((e): e is [string, Record<string, unknown>] => !!e[1] && typeof e[1] === 'object') : []);
/** The home page's parts, the questions and each page's search words: only what staff set, only the names we know. */
function own(l: Record<string, unknown>): Partial<SiteLook> {
  const home = (x: string) => HOME_PARTS.includes(x); const short = (x: string) => /^[a-z0-9-]{2,41}$/.test(x);
  const homeHide = names(l.homeHide, home), homeOrder = names(l.homeOrder, home), hideFaq = names(l.hideFaq, short);
  const faqWords = each(l.faqWords).map(([k, v]) => [k, { q: words(v.q, 160), a: words(v.a, 900) }] as const).filter(([k, v]) => short(k) && (v.q || v.a));
  const questions = (Array.isArray(l.questions) ? l.questions : []).map(x => ({ q: words(x?.q, 160), a: words(x?.a, 900), link: safeLink(x?.link), linkText: words(x?.linkText, 40), page: x?.page === 'help' ? 'help' : 'home' })).filter(x => x.q && x.a).slice(0, 30);
  const pages = each(l.pages).map(([k, v]) => [k, { title: words(v.title, 70), description: words(v.description, 300), hide: v.hide === true }] as const).filter(([k, v]) => k.startsWith('/') && (v.title || v.description || v.hide));
  return { ...(homeHide.length ? { homeHide } : {}), ...(homeOrder.length ? { homeOrder } : {}), ...(hideFaq.length ? { hideFaq } : {}), ...(faqWords.length ? { faqWords: Object.fromEntries(faqWords) } : {}),
    ...(questions.length ? { questions } : {}), ...(pages.length ? { pages: Object.fromEntries(pages) } : {}) };
}

/** The look of one website in the server's answer, or null. `now`: a banner whose time is over is gone, also on a page that was left open. */
export const THEMES = ['light', 'dark', 'glass'] as const;
export type Theme = typeof THEMES[number];
/** The looks staff let visitors pick (admin Websites → Looks for visitors; backend site_look.Look.themes / theme). As built: light and dark, by the visitor's device. */
export function themesOf(l: { themes?: unknown; theme?: unknown } | null | undefined): { themes: Theme[]; theme: 'system' | Theme } {
  const asked = Array.isArray(l?.themes) ? (l!.themes as unknown[]) : [];
  const t: Theme[] = THEMES.filter(x => asked.includes(x)); const themes: Theme[] = t.length ? t : ['light', 'dark'];
  const theme = l?.theme === 'system' || themes.includes(l?.theme as Theme) ? (l!.theme as 'system' | Theme) : 'system';
  return { themes, theme };
}
/** The look a visitor sees: their own pick while staff allow it, else staff's first look, else their device's light or dark, else the first one allowed. Same rule as the start-up script in index.html. */
export function pickTheme(own: string | null, allowed: Theme[], first: 'system' | Theme, systemDark: boolean): Theme {
  if (own && (allowed as string[]).includes(own)) return own as Theme;
  if (first !== 'system' && allowed.includes(first)) return first;
  const sys: Theme = systemDark ? 'dark' : 'light';
  return allowed.includes(sys) ? sys : allowed[0];
}
/** Keeps staff's looks for the next visit's first paint and puts the right one on now; the theme button hears 'vl-theme'. */
export function applyThemes(look: SiteLook | null): void {
  if (typeof document === 'undefined') return;
  const { themes, theme } = themesOf(look); let own: string | null = null;
  try { localStorage.setItem('vl-themes', JSON.stringify(themes)); localStorage.setItem('vl-theme-first', theme); own = localStorage.getItem('vl-theme'); } catch { /* private window: this visit only */ }
  const t = pickTheme(own, themes, theme, typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = t; window.dispatchEvent(new CustomEvent('vl-theme', { detail: { themes, theme: t } }));
}

export function readLook(answer: unknown, site: string, now: number, switches?: Record<string, unknown> | null): SiteLook | null {
  const p = Array.isArray(answer) ? answer.find(x => x?.key === site) : null;
  const off = (Array.isArray(p?.off) ? p.off : []).filter((x: unknown): x is string => typeof x === 'string' && SECTIONS.includes(x));
  const gone = (Array.isArray(p?.modulesOff) ? p.modulesOff : []).filter((x: unknown): x is string => typeof x === 'string' && Object.hasOwn(PRODUCTS, x));
  const slugs = gone.flatMap((k: string) => PRODUCTS[k]).filter((x: string) => x.startsWith('/features/')).map((x: string) => x.slice(10));
  const sky = p?.skyline === true; const ent = p?.enterprise === true;
  const pay = (Array.isArray(p?.pay) ? p.pay : []).filter((x: unknown): x is string => typeof x === 'string').slice(0, 60);
  const l = p?.look && typeof p.look === 'object' ? p.look : off.length || gone.length || sky || ent || pay.length || switches ? {} : null;
  if (!l) return null;
  const text = words(l.banner?.text, 160); const until = l.banner?.until;
  return { banner: text && !(typeof until === 'number' && until > 0 && until <= now) ? { text, link: safeLink(l.banner?.link) } : null, header: links(l.header, 4), footer: links(l.footer, 8),
    note: words(l.note, 200), title: words(l.title, 70), description: words(l.description, 300), hideFromSearch: l.hideFromSearch === true,
    hidePages: (Array.isArray(l.hidePages) ? l.hidePages : []).filter((x: unknown): x is string => typeof x === 'string' && HIDEABLE.includes(x)),
    ...(l.texts && typeof l.texts === 'object' ? { texts: Object.fromEntries(Object.entries(l.texts).map(([k, v]) => [k, words(v, 600)]).filter(([, v]) => v)) } : {}),      // B30: only when staff set some
    ...(l.features && typeof l.features === 'object' ? { features: Object.fromEntries(Object.entries(l.features).map(([k, v]) => [k, { tagline: words((v as FeatureText)?.tagline, 140), summary: words((v as FeatureText)?.summary, 600) }])) } : {}),
    ...(Array.isArray(l.hideFeatures) || slugs.length ? { hideFeatures: [...(Array.isArray(l.hideFeatures) ? l.hideFeatures : []).filter((x: unknown): x is string => typeof x === 'string'), ...slugs] } : {}), off: [...off, ...gone], ...(pay.length ? { pay } : {}), ...(Array.isArray(l.stepFeatures) && l.stepFeatures.length ? { stepFeatures: l.stepFeatures.filter((x: unknown): x is string => typeof x === 'string') } : {}), ...(switches ? { live: Object.fromEntries(Object.entries(switches).filter(([, v]) => v === true)) as Record<string, boolean> } : {}), ...(sky ? { skyline: true } : {}), ...(ent ? { enterprise: true } : {}),
    ...own(l), ...(Array.isArray(l.themes) || typeof l.theme === 'string' ? themesOf(l) : {}),
    ...(storeLink(l.stores?.play, 'play.google.com') || storeLink(l.stores?.appStore, 'apps.apple.com') ? { stores: { play: storeLink(l.stores?.play, 'play.google.com'), appStore: storeLink(l.stores?.appStore, 'apps.apple.com') } } : {}) };
}

let pending: Promise<SiteLook | null> | null = null;
function load(): Promise<SiteLook | null> {
  if (!config.apiBaseUrl) return Promise.resolve(null);
  return pending ??= answer().catch(() => null).then(async j => readLook(j, 'landing', Date.now(), await appSwitches())).catch(() => null);
}
let asked: Promise<unknown> | null = null;
const answer = (): Promise<unknown> => asked ??= fetch(`${config.apiBaseUrl}/web-properties`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(j => { if (Array.isArray(j)) answered = true; return j; });
/** Is another of our websites switched on? The server lists only those that are. No answer = no: a link must not lead to a closed site. */
export const siteOpen = (list: unknown, key: string): boolean => Array.isArray(list) && list.some(x => x?.key === key);
export function useSiteOpen(key: string): boolean {
  const [open, setOpen] = useState(false);
  useEffect(() => { let live = true; if (config.apiBaseUrl) answer().then(j => { if (live) setOpen(siteOpen(j, key)); }).catch(() => undefined); return () => { live = false; }; }, [key]);
  return open;
}
/** R190: <html data-skyline> while the admin has the website's Skyline design on; removed otherwise (tokens.css reads it). */
export function applySkyline(look: SiteLook | null, root: { dataset: Record<string, string | undefined> } | undefined = typeof document === 'undefined' ? undefined : document.documentElement): void {
  if (!root) return;
  if (look?.skyline) root.dataset.skyline = 'on'; else delete root.dataset.skyline;
}
/** Owner 26 Dec (features.landingRing, OFF): the new look, <html data-ring> (styles/ring.css). Its first screen shows Glow beside Hush, so with one of them switched off the present page stays. */
export const ringOn = (look: SiteLook | null): boolean => look?.live?.landingRing === true && !sectionOff(look, 'glow') && !sectionOff(look, 'hush');
function applyRing(look: SiteLook | null): void {
  if (typeof document === 'undefined') return; if (!ringOn(look)) { delete document.documentElement.dataset.ring; return; }
  document.documentElement.dataset.ring = 'on'; void import('../styles/ring.css');
}
export function useSiteLook(): SiteLook | null {
  const [look, setLook] = useState<SiteLook | null>(null); const [, setKnown] = useState(answered);
  useEffect(() => { let live = true; load().then(l => { if (live) { applySkyline(l); applyRing(l); applyThemes(l); setLook(l); setKnown(answered); } }); return () => { live = false; }; }, []);
  return look;
}

/** B30: the landing's own words from admin (site look), else the text as built. Plain text only; the server checks the keys. */
/** landingLanguages (OFF, owner 22 Dec): a reviewed language staff listed in texts "languages.reviewed"; its words are texts "<code>:<key>". */
export const LANG_KEY = 'lv.site.lang';
export const reviewedLangs = (look: SiteLook | null): string[] => look?.live?.landingLanguages ? (look?.texts?.['languages.reviewed'] || '').split(',').map(x => x.trim()).filter(x => /^[a-z]{2}$/.test(x)) : [];
export const siteLang = (look: SiteLook | null): string => { let c = ''; try { c = typeof localStorage === 'undefined' ? '' : localStorage.getItem(LANG_KEY) || ''; } catch { /* private mode */ } return reviewedLangs(look).includes(c) ? c : 'en'; };
const told = { lang: 'en', words: new Set<string>() };      // the words that came in the picked language, so that only those parts are marked with it
export const say = (look: SiteLook | null, key: string, built: string): string => {
  const l = siteLang(look), own = l !== 'en' ? look?.texts?.[`${l}:${key}`] : '';
  if (own) { if (told.lang !== l) { told.lang = l; told.words.clear(); } told.words.add(own.trim()); }
  return own || look?.texts?.[key] || built;
};
/** Menu and footer words (landingLanguages, OFF): every English label has the key "nav.<label>", so a reviewed language can give its own word for it. English stays as built. */
export const navKey = (label: string): string => 'nav.' + label.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
export const NAV_WORDS = ['Home', 'Features', 'Creators', 'Business', 'Safety', 'Our other apps', 'About', 'Advertisers', 'Help', 'Contact', 'Privacy', 'Search', 'Product', 'Download the app', 'All features', 'Glow', 'Hush', 'Videos',
  'Local groups', 'Stories', 'RAJI', 'My Day', 'For you', 'Safety & privacy', 'Wellbeing', 'Enterprise', 'NXA Ride', 'NXA Ride Partner', 'All our apps', 'Company', 'About LoopVib', 'Legal', 'Terms', 'House rules', 'Grievance Officer',
  'Refunds & cancellation', 'Shipping & delivery', 'Cookies', 'Delete your account', 'Child safety standards', 'Why LoopVib', 'Creator stories', 'Partner with us', 'Press kit', 'Accessibility', 'Is LoopVib working?', 'Get LoopVib for Android', 'Get LoopVib for iPhone'];
export const word = (look: SiteLook | null, label: string): string => say(look, navKey(label), label);
/** The page stays lang="en": only some of its words are in the picked language. Each element whose whole text is one of those words gets that language, so a screen reader
 *  reads it with the right voice and the English around it as English. An element with other words beside it, or with a language of its own, is left alone. */
export function markLang(root: ParentNode, look: SiteLook | null): void {
  const l = siteLang(look); if (l === 'en' || told.lang !== l || !told.words.size || typeof document === 'undefined') return;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    const p = n.parentElement, t = (n.nodeValue || '').trim();
    if (p && t && !p.hasAttribute('lang') && told.words.has(t) && (p.textContent || '').trim() === t) p.setAttribute('lang', l);
  }
}
/** A line of our brand: staff's words, "-" = not shown, empty = as built. */
export const brandLine = (look: SiteLook | null, key: 'brand.maker' | 'brand.tagline'): string => { const v = say(look, key, key === 'brand.maker' ? MAKER : TAGLINE); return v === '-' ? '' : v; };
/** Is this part still "being switched on step by step"? Only the server's yes makes it a part that works today: no answer, or a switch that is off, never does. */
export const stepNow = (look: SiteLook | null, f: { slug: string; needs?: string }): boolean => !!f.needs && (!!look?.stepFeatures?.includes(f.slug) || !f.needs.split('|').some(k => look?.live?.[k] === true));
/** A feature with staff's tagline/summary where set, and `soon` from its switch; hidden features are left out of lists. */
export const withText = <T extends { slug: string; tagline: string; summary: string; needs?: string; soon?: boolean }>(look: SiteLook | null, g: T): T => {
  const f = g.needs ? { ...g, soon: stepNow(look, g) } : g; const t = look?.features?.[f.slug]; return t ? { ...f, tagline: t.tagline || f.tagline, summary: t.summary || f.summary } : f;
};
export const shownFeatures = <T extends { slug: string; tagline: string; summary: string }>(look: SiteLook | null, fs: readonly T[]): T[] =>
  fs.filter(f => !look?.hideFeatures?.includes(f.slug)).map(f => withText(look, f));

/** A part of a page the admin can switch off (SECTIONS): shown while the answer is on its way, and whenever it isn't switched off. */
export function On({ part, children }: { part: string; children: React.ReactElement }) { return sectionOff(useSiteLook(), part) ? null : children; }

/** Words about paying (owner 17 Dec): seen only once the admin switched that kind on for everybody. No answer yet, or an older server: not seen. Invoices and refunds are never behind this. */
export const payShown = (look: SiteLook | null, kind: string): boolean => !!look?.pay?.includes(kind);
