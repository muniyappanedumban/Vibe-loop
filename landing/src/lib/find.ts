/** Search on the website (features.landingSearch, OFF): the pages and the questions this site already has, looked through in the browser. Nothing typed here is sent anywhere.
 *  Pure rules; tested in tests/unit/find.test.ts. */
import routes from '../content/routes.json';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT } from '../content/faqText';

export type Found = { to: string; title: string; text: string; ask?: boolean };
/** the words of other apps and everyday words for the same thing */
const ALSO: Record<string, string> = { '/features/loops': 'reels shorts clips short video', '/features/blinks': 'status story', '/features/hush': 'message messages messenger call calls video call voice group chat', '/features/glow': 'post posts photo photos feed',
  '/features/raji': 'assistant ai agent', '/features/hoods': 'community communities groups', '/features/shop': 'store shopping buy sell order', '/features/lift': 'carpool ride share', '/features/vibe-map': 'map maps places directions', '/features/bills': 'payment payments receipt invoice',
  '/advertisers': 'ads ad advertise advertising campaign promote', '/business': 'shop owner company', '/download': 'install app apk android iphone', '/delete-account': 'remove close account', '/help': 'support problem question', '/contact': 'email phone support complaint grievance', '/safety': 'privacy block report', '/refund': 'money back cancel' };
const NOT_HERE = new Set(['/', '/find']);
const short = (t: string) => t.replace(/\s*[—|]\s*LoopVib$/, '').replace(/^LoopVib\s*[—|]\s*/, '');
const clean = (t: string) => t.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim();
export const PAGES: Found[] = (routes as { path: string; title: string; description: string }[]).filter(r => !NOT_HERE.has(r.path)).map(r => ({ to: r.path, title: short(r.title), text: r.description }));
export const ASKED: Found[] = [...HELP_FAQ_TEXT, ...HOME_FAQ_TEXT].filter((x, i, a) => a.findIndex(y => y.q === x.q) === i).map(x => ({ to: x.link?.to ?? '/help', title: x.q, text: x.a, ask: true }));

/** one letter wrong, missing or too many, in words of five letters or more */
export function near(a: string, b: string): boolean {
  if (a === b) return true; if (Math.min(a.length, b.length) < 5 || Math.abs(a.length - b.length) > 1) return false;
  let i = 0; while (i < a.length && a[i] === b[i]) i++;
  const x = a.slice(i), y = b.slice(i); return x.slice(1) === y.slice(1) || x.slice(1) === y || x === y.slice(1) || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
}
const hit = (word: string, words: string[]) => (words.some(w => w === word) ? 3 : words.some(w => w.startsWith(word)) ? 2 : words.some(w => near(word, w)) ? 1 : 0);
/** Every word must be found; a word in the title counts most, then the everyday words, then the text. Pages before questions when equal. `shown`: staff may have hidden a page. */
export function find(q: string, shown: (to: string) => boolean = () => true, max = 12): Found[] {
  const words = clean(q).split(' ').filter(Boolean).slice(0, 8); if (!words.length) return [];
  return [...PAGES, ...ASKED].filter(p => shown(p.to)).map((p, i) => { const t = clean(p.title).split(' '), a = clean(p.ask ? '' : ALSO[p.to] ?? '').split(' '), d = clean(p.text).split(' ');
    let sum = 0; for (const w of words) { const s = Math.max(hit(w, t) * 10, hit(w, a) * 6, hit(w, d) * 2); if (!s) return null; sum += s; } return { p, s: sum - (p.ask ? 1 : 0) - i / 1000 }; })
    .filter((x): x is { p: Found; s: number } => !!x).sort((x, y) => y.s - x.s).slice(0, max).map(x => x.p);
}
