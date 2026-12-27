/* S9.41, S9.43, S9.46 (26 Dec): what staff decide about the public website beyond its words: the parts of its home page, its questions and what search results say about
   a page. The fields are Look in backend/app/site_look.py; the website reads them in landing/src/lib/siteLook.ts. No React here, so that the tests can read it. */
export type OwnQuestion = { q: string; a: string; link: string; linkText: string; page: 'home' | 'help' };
export type PageWords = { title: string; description: string; hide: boolean };
export type SiteFields = { homeHide?: string[]; homeOrder?: string[]; faqWords?: Record<string, { q: string; a: string }>; hideFaq?: string[]; questions?: OwnQuestion[]; pages?: Record<string, PageWords> };

/** The parts of the home page in the order they were built: the name the website knows, its name here, and what a visitor finds in it. */
export const HOME_PARTS: [string, string, string][] = [
  ['inside', 'Inside LoopVib', 'every part of the app by what it is for'], ['main', 'The main parts', 'Glow, Hush, Videos, Local groups, RAJI and My Day in words'], ['who', 'Makers, businesses and brands', 'three cards that lead to their pages'],
  ['safety', 'Safety, privacy and wellbeing', 'what people can decide themselves'], ['travel', 'Travel guide', 'a map of India and what the guide does'], ['ads', 'Ads Manager', 'shown while the app\'s Ads Manager is on'],
  ['learn', 'Learn Route', 'shown while its switch is on and a category is published'], ['offers', 'Promotions', 'what is live for the website in Promotion Centre'], ['how', 'How it works', 'four steps from an account to the first post'],
  ['values', 'Promises', 'three promises we design around'], ['lang', 'Languages', 'the app\'s languages, and the number of people while its switch is on'], ['faq', 'Questions and answers', 'the questions below'],
  ['get', 'Get the app', 'the store buttons'], ['join', 'Last line', 'the invitation to join, at the end']];
const KEYS = HOME_PARTS.map(p => p[0]);
/** The order visitors see, hidden parts included: a part that is newer than staff's order stands behind the part it was built behind (the website does the same). */
export function inOrder(saved: string[] | undefined): string[] {
  const out = (saved ?? []).filter(x => KEYS.includes(x));
  KEYS.forEach((p, i) => { if (!out.includes(p)) { const before = KEYS.slice(0, i).reverse().find(x => out.includes(x)); out.splice(before ? out.indexOf(before) + 1 : 0, 0, p); } });
  return out;
}
/** 27 Dec: the order of the newest design (what the app is, what it holds, its promises, then the rest). Staff put it in with one button; nothing changes by itself. */
export const NEW_LOOK_ORDER = ['main', 'inside', 'values', 'safety', 'who', 'travel', 'ads', 'learn', 'offers', 'how', 'lang', 'faq', 'get', 'join'];
/** One part moved up (-1) or down (1). The built order is saved as nothing, so that the website stays "as built". */
export function moved(saved: string[] | undefined, key: string, by: -1 | 1): string[] {
  const l = inOrder(saved); const i = l.indexOf(key), j = i + by; if (i < 0 || j < 0 || j >= l.length) return saved ?? [];
  [l[i], l[j]] = [l[j], l[i]]; return l.every((x, n) => x === KEYS[n]) ? [] : l;
}
/** What must be put right before saving, in one sentence, or null. The server checks the same and more. */
export function siteProblem(v: SiteFields): string | null {
  const own = v.questions ?? []; const half = own.findIndex(x => x.q.trim().length < 3 || x.a.trim().length < 3);
  if (half >= 0) return `Your question ${half + 1} needs a question and an answer, or remove it.`;
  const seen = new Set<string>(); for (const x of own) { const k = `${x.page} ${x.q.trim().toLowerCase()}`; if (seen.has(k)) return `“${x.q.trim()}” is there twice.`; seen.add(k); }
  const link = own.find(x => x.link.trim() && !/^(\/(?![/\\])|https:\/\/)/.test(x.link.trim())); if (link) return `The link of “${link.q.trim()}” starts with / (a page of this website) or https://`;
  return null;
}
type LinkRow = { text: string; link: string };
/** Extra links as they are saved: a row nobody filled in is left out. */
export const linksReady = <R extends LinkRow>(rows: R[]): R[] => rows.filter(r => r.text.trim() || r.link.trim());
/** The first extra link that can't be saved yet, in one sentence, or null. */
export function linkProblem(rows: LinkRow[]): string | null {
  const half = linksReady(rows).find(r => !r.text.trim() || !r.link.trim()); if (half) return `The link “${(half.text || half.link).trim()}” needs both its words and its address, or remove it.`;
  const bad = linksReady(rows).find(r => !/^(\/(?![/\\])|https:\/\/)/.test(r.link.trim())); return bad ? `The link “${bad.text.trim()}” starts with / (a page of this website) or https://` : null;
}
/** Search results show about this much; what is longer ends in three dots there. */
export const TITLE_SEEN = 60, TEXT_SEEN = 155;
export const asSeen = (words: string, n: number): string => { const w = words.trim(); return w.length <= n ? w : w.slice(0, n).replace(/\s+\S*$/, '') + ' …'; };
