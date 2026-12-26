// Festivals that dress the app by themselves (features.festivalLooks, OFF; server backend/app/festival_looks.py). Pure: which festival is on at this moment and its colours.
// The settings carry today's festival and tomorrow's with their first and last moment in India, so the look changes at midnight without asking the server again.
import { contrast } from '../lib/contrast';
/** One festival's theme, made and mended by the server (festival_looks.tokens): the app only puts it on. */
export type Tones = Record<'bg' | 'card' | 'card2' | 'text' | 'soft' | 'main' | 'second' | 'line' | 'onMain' | 'danger', string>;
export type Festival = { id: string; name: string; kind: string; colors: string[]; look: string[]; theme: { dark: Tones; light: Tones }; fall: string; art: string; pat: number[]; scene: string; frame: string; icon: string; /** the letters of its greeting (lib/videoLook useLetters) */ type?: string;
  greet: string; own?: string; lang?: string; part?: string; /** the scene as a still picture, on our own server */ pic?: string; /** at most two small things drawn in 3D, on our own server too */ things?: string[]; why?: Why; main?: boolean; also?: string[]; startAt: number; endAt: number; /** when the whole festival is over; none: endAt */ until?: number; hand?: boolean; /** a day of the district they chose: it has no card, words or sticker of its own */ local?: boolean; /** RAJI opens with the greeting today (festivalRaji) */ raji?: boolean; /** how pages open on this day (festivalMotion) */ move?: string };
/** Why the app looks like this today: the kind of day, where its date was checked, and whether the moon may still move it. */
export type Why = { cls: string; states: string[]; source?: string; moon?: boolean };
export type Festivals = { now: Festival | null; next: Festival | null };
const HEX = /^#[0-9a-fA-F]{6}$/;
const NAMES = ['bg', 'card', 'card2', 'text', 'soft', 'main', 'second', 'line', 'onMain', 'danger'] as const;
const reads = (t: any) => !!t && NAMES.every(k => HEX.test(String(t[k]))) && contrast(t.text, t.card) >= 4.5 && contrast(t.text, t.bg) >= 4.5 && contrast(t.onMain, t.main) >= 4.4 && contrast(t.onMain, t.second) >= 4.4;
const fine = (f: any): f is Festival => !!f && typeof f.id === 'string' && typeof f.name === 'string' && Number.isFinite(f.startAt) && Number.isFinite(f.endAt) && Array.isArray(f.colors) && f.colors.every((x: unknown) => HEX.test(String(x))) && reads(f.theme?.dark) && reads(f.theme?.light);
/** The festival of this moment. Its time is over, or not come yet: none, the usual look. */
export function pickFestival(f: unknown, t = Date.now()): Festival | null { const v = f as Festivals | null | undefined; return [v?.next, v?.now].find((x): x is Festival => fine(x) && x.startAt <= t && t < x.endAt) ?? null; }
/** From the settings: only while the switch is on for this person. */
export const festivalOf = (cfg: any, t = Date.now()): Festival | null => (cfg?.features?.festivalLooks === true ? pickFestival(cfg.festival, t) : null);
/** What a festival changes of a module's colours: ground, cards, words, lines, accents and the blend of buttons. Danger stays red, only as light or dark as this ground needs. Hush has the two accents the other way round. */
export function festColors(f: Pick<Festival, 'theme'>, dark: boolean, swap = false) {
  const t = f.theme[dark ? 'dark' : 'light'], [a, b] = swap ? [t.second, t.main] : [t.main, t.second];
  return { bg: t.bg, surface: t.card, surface2: t.card2, ink: t.text, inkSoft: t.soft, line: t.line, accent: a, accent2: b, onAccent: t.onMain, gradient: [a, b] as const, danger: t.danger };
}
/** The festival's pair for grounds that carry white words, by night too: the day's colours, which white can always be read on. */
export const whiteOn = (f: Pick<Festival, 'theme'>, swap = false): [string, string] => { const t = f.theme.light; return swap ? [t.second, t.main] : [t.main, t.second]; };
const MOVES = ['fade', 'fade_from_bottom', 'slide_from_bottom'] as const;
/** How a page opens: this festival's way, only one the app's navigation knows; with less motion nothing moves. */
export const pageMove = (f: Festival | null, still: boolean): 'none' | 'slide_from_right' | (typeof MOVES)[number] => (still ? 'none' : MOVES.find(m => m === f?.move) ?? 'slide_from_right');
/** What goes before a festival: own colours, a design they chose, strong contrast or safe colours. `own` counts for one side only. */
export type Before = { own?: boolean; design?: boolean; contrast?: boolean; safe?: boolean };
export const mayDress = (b: Before) => !b.own && !b.design && !b.contrast && !b.safe;
/** One light effect when the home opens: once a day, not with less motion, a weak phone, a low battery or while something else has the page. */
export const mayFall = (f: Festival | null, b: { seen: string | null; still: boolean; low: boolean; weak: boolean; quiet: boolean }): boolean => !!f && !!f.fall && b.seen !== fallKey(f) && !b.still && !b.low && !b.weak && !b.quiet;
export const fallKey = (f: Festival, t = Date.now()) => `${f.id}:${new Date(t + 19_800_000).toISOString().slice(0, 10)}`;      // the day in India
