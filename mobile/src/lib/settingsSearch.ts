// Settings search (owner, 30 Nov): one local index for Glow and Hush, no server call per keystroke. Pure: build once, search many times.
// Ranking: exact title > title prefix > a word starting with it > keyword or synonym > contains > one typo (words of 5+ letters).
// Favourites and recent uses are boosted. Own side first, then the other side (marked). Sections switched off never show.
import { sectionOn } from './sectionSwitches';
import { ROUTE_NEEDS } from './meGate';
import { hushShown } from './sides';
import { sectionShownByAdmin, type SectionCfg } from './sectionsOpen';

export type Side = 'glow' | 'hush';
/** reveal: [screen, section] of the collapsible section that holds the result; it is opened before navigating (useSectionsOpen.reveal). */
export type SettingEntry = { id: string; t: string; d: string; route: string; params?: any; side: Side; words?: string; syn?: string; reveal?: [string, string]; tab?: string };
// tab: a tab inside `route`, opened through tabAlias (never by its bare name: tabs.test).
type Indexed = { e: SettingEntry; title: string; titleWords: string[]; words: string[]; all: string };
export type Index = Indexed[];
export type Hit = { e: SettingEntry; score: number; other: boolean };

const DIGITS: Record<string, string> = {};
'०१२३४५६७८९'.split('').forEach((c, i) => { DIGITS[c] = String(i); });   // Devanagari
'௦௧௨௩௪௫௬௭௮௯'.split('').forEach((c, i) => { DIGITS[c] = String(i); });   // Tamil
/** Lower case, no accents, Hindi and Tamil digits as 0-9, one space between words. */
export const normalize = (s: string): string =>
  (s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[०-९௦-௯]/g, c => DIGITS[c] ?? c).replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const split = (s: string) => (s ? s.split(' ') : []);

export function build(entries: SettingEntry[]): Index {
  return entries.map(e => {
    const title = normalize(e.t); const words = [...new Set([...split(title), ...split(normalize(`${e.d} ${e.words ?? ''} ${e.syn ?? ''}`))])];
    return { e, title, titleWords: split(title), words, all: `${title} ${words.join(' ')}` };
  });
}

/** At most one edit (insert, delete or change) apart. Only called for words of 5+ letters. */
export function oneEdit(a: string, b: string): boolean {
  if (a === b) return true;
  const la = a.length, lb = b.length; if (Math.abs(la - lb) > 1) return false;
  let i = 0, j = 0, d = 0;
  while (i < la && j < lb) {
    if (a[i] === b[j]) { i++; j++; continue; }
    if (++d > 1) return false;
    if (la > lb) i++; else if (lb > la) j++; else { i++; j++; }
  }
  return d + (la - i) + (lb - j) <= 1;
}

const S = { exact: 1000, prefix: 800, wordStart: 600, keyword: 400, contains: 200, typo: 100 };
function score(x: Indexed, q: string, qWords: string[]): number {
  if (x.title === q) return S.exact;
  if (x.title.startsWith(q)) return S.prefix;
  let total = 0;
  for (const w of qWords) {      // every word of the query must be found somewhere: the weakest one decides
    let best = 0;
    if (x.titleWords.some(t => t.startsWith(w))) best = S.wordStart;
    else if (x.words.some(t => t === w || t.startsWith(w))) best = S.keyword;
    else if (x.all.includes(w)) best = S.contains;
    else if (w.length >= 5 && x.words.concat(x.titleWords).some(t => t.length >= 4 && (oneEdit(w, t) || (t.length > w.length && oneEdit(w, t.slice(0, w.length)))))) best = S.typo;
    if (!best) return 0;
    total = total ? Math.min(total, best) : best;
  }
  return total;
}

// Routes App.tsx wraps in needs(flag) that are not in SECTION_SWITCH (vibeloop4, 30 Nov): hidden from search when the flag is off.
const HUSH_SETTINGS = ['HushSettings', 'HushProfile', 'HushPrivacy', 'HushBlocked', 'HushNotifications', 'HushChats', 'HushArchive', 'HushCalls', 'HushSecurity', 'HushStorage', 'HushAbout'];
export const NEEDS: Record<string, string> = { ...Object.fromEntries(ROUTE_NEEDS), ...Object.fromEntries(HUSH_SETTINGS.map(r => [r, 'hushSettings'])), SoundSettings: 'clearSound' };      // every page that has its own switch: a row never leads to "Switched off" (Elder Mode did, on the phone)
const routeOn = (route: string, f?: Record<string, boolean>) => sectionOn(route, f) && !(NEEDS[route] && f?.[NEEDS[route]] === false);
// Hush switched off: the chat list and the chat lock have nothing left to set. Hush privacy stays (what others see is still the person's own).
const sideOk = (e: SettingEntry) => hushShown() || !['ChatMain', 'HushSecurity', 'ChatSecurity'].includes(e.route);

/** Whether an entry may be listed at all for this person: its screen and its own switch are on, and the admin has not hidden the section it opens. */
export const entryShown = (e: SettingEntry, features?: Record<string, boolean>, sections?: SectionCfg) =>
  sideOk(e) && routeOn(e.route, features) && features?.[e.id] !== false && !(e.reveal && !sectionShownByAdmin(sections, e.reveal[0], e.reveal[1]));

export type Opts = { side: Side; features?: Record<string, boolean>; sections?: SectionCfg; favs?: string[]; recent?: string[]; limit?: number };
export function search(index: Index, query: string, o: Opts): Hit[] {
  const q = normalize(query).slice(0, 80); if (!q) return [];
  const qWords = split(q).slice(0, 6); const out: Hit[] = [];
  for (const x of index) {
    if (!sideOk(x.e) || !routeOn(x.e.route, o.features) || o.features?.[x.e.id] === false) continue;
    if (x.e.reveal && !sectionShownByAdmin(o.sections, x.e.reveal[0], x.e.reveal[1])) continue;      // its group is hidden by the admin: the hit would land on nothing
    let s = score(x, q, qWords); if (!s) continue;
    if (o.favs?.includes(x.e.id)) s += 60;
    const r = o.recent?.indexOf(x.e.id) ?? -1; if (r >= 0) s += 40 - Math.min(r, 9) * 4;
    const other = x.e.side !== o.side;
    out.push({ e: x.e, score: s, other });
  }
  return out.sort((a, b) => Number(a.other) - Number(b.other) || b.score - a.score || a.e.t.localeCompare(b.e.t))      // own side first, then the other side
    .slice(0, o.limit ?? 20);
}

/** The two switches: the admin's (features.settingsSearch, default on) and the person's own (settings.showSettingsSearch, default on). */
export const searchShown = (features: Record<string, boolean> | undefined, mine: { showSettingsSearch?: boolean } | undefined) => features?.settingsSearch !== false && mine?.showSettingsSearch !== false;

/** Opening a hit: first open the collapsible section that holds it, then navigate. Pure (the store and navigator are passed in), so it is tested. */
export function openEntry(e: SettingEntry, nav: { navigate: (r: string, p?: any) => void }, reveal: (screen: string, section: string) => void, alias: (k: string) => string = k => k) {
  if (e.reveal) reveal(e.reveal[0], e.reveal[1]);
  const p = e.tab ? { ...e.params, screen: alias(e.tab) } : e.params;
  nav.navigate(e.route, p);
}

/** Favourites and recent hits are per account (owner §5/§16): one device key pair per account id, dropped at sign-out (sync.signOut). */
export const searchKeys = (account: string | null | undefined) => { const a = account || '-'; return { favs: `vl.settings.favs.${a}`, recent: `vl.settings.recent.${a}` }; };
