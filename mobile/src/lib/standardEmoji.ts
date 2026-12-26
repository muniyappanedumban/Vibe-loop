/** The standard emoji tab of the picker (features.chatMoodSet, OFF): 1,906 emoji (Emoji 16 and earlier), 328 of them take a skin tone.
 *  The list is data/standardEmoji.json, read only when the tab is first opened (never at app start). Pure apart from loadStd: test/standardEmoji.test.ts. */
export type StdEmoji = { ch: string; name: string; g: string; tone: boolean };
export type StdData = { groups: [string, string][] };
/** Default, then light to dark. */
export const TONES = ['', '\u{1F3FB}', '\u{1F3FC}', '\u{1F3FD}', '\u{1F3FE}', '\u{1F3FF}'];
export const TONE_COLOURS = ['#ffcf3f', '#f7dcc4', '#e6bd95', '#c18c5d', '#96613a', '#573f33'];
/** Rows are "glyph name words"; a + right after the glyph marks one that takes a skin tone. */
export function parseStd(d: StdData): StdEmoji[] {
  return d.groups.flatMap(([g, s]) => s.split('|').map(r => { const i = r.indexOf(' '); const plus = r[i - 1] === '+'; return { ch: r.slice(0, plus ? i - 1 : i), name: r.slice(i + 1), g, tone: plus }; }));
}
let BASE_RE: RegExp | null | undefined;
const baseRe = () => { if (BASE_RE === undefined) { try { BASE_RE = new RegExp('(\\p{Emoji_Modifier_Base})\\uFE0F?', 'gu'); } catch { BASE_RE = null; } } return BASE_RE; };
/** The emoji in a skin tone (0 = default). Every person in a group takes the same tone. */
export function toned(e: StdEmoji, tone: number): string {
  const t = TONES[tone] ?? ''; if (!t || !e.tone) return e.ch;
  const re = baseRe(); if (re) return e.ch.replace(re, '$1' + t);
  const [first, ...rest] = [...e.ch]; return first + t + rest.join('').replace(/^\uFE0F/, '');      // an engine without emoji properties: the first one only
}
export const stdGroups = (l: StdEmoji[]): string[] => [...new Set(l.map(e => e.g))];
/** Search by name and words (a word's start), one group or all, without the groups the admin switched off. Names that start with it come first. */
export function stdFilter(l: StdEmoji[], q: string, group: string, off: string[] = []): StdEmoji[] {
  const n = q.trim().toLowerCase();
  const out = l.filter(e => !off.includes(e.g) && (!group || e.g === group) && (!n || (' ' + e.name.toLowerCase()).includes(' ' + n)));
  return n ? out.sort((a, b) => Number(b.name.toLowerCase().startsWith(n)) - Number(a.name.toLowerCase().startsWith(n))) : out;
}
let cache: StdEmoji[] | null = null;
/** Read the list on first use. */
export function loadStd(): StdEmoji[] { if (!cache) cache = parseStd(require('../data/standardEmoji.json') as StdData); return cache; }
/** The grid adds this many cells at a time. */
export const GRID_STEP = 168;
