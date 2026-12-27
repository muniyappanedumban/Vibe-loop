// The live engines (owner 26 Dec 2026, backend app/engines27.py; all OFF): what the page of an engine is told and what it may answer. Pure (test/liveEngines.test.ts).
import { CLIP, LIVE } from './liveEngines.data';
import { CITY } from './live27/city'; import { CRAFT } from './live27/craft'; import { CROWD } from './live27/crowd'; import { FEST } from './live27/fest'; import { HOME } from './live27/home'; import { MOVE } from './live27/move'; import { ROAD } from './live27/road'; import { SHOP } from './live27/shop';
const PARTS = [CROWD, SHOP, ROAD, CRAFT, FEST, HOME, CITY, MOVE];
export type LiveKey = keyof typeof LIVE;
export type Own = { s: string; c: string; t: 'int' | 'enum' | 'bool'; def: number | string | boolean; min?: number; max?: number; by?: number; options?: readonly string[] };
export const ownOf = (key: LiveKey): Own[] => LIVE[key].own as unknown as Own[];
/** Drawn from words alone: no photo is needed. */
export const WORDS_ONLY: readonly LiveKey[] = ['struckMedal', 'chromeName', ...PARTS.flatMap(p => p.wordsOnly) as LiveKey[]];
/** Works from words, and takes a photo too if the person wants. */
/** Engines that need no photo but draw people: the page says they are drawings (a photo engine says so already). */
export const DRAWN_PEOPLE: readonly LiveKey[] = ['crowdLights', 'thirdUmpire', 'nextBall', 'foleyPads', 'frontRow'];
export const MAY_PHOTO: readonly LiveKey[] = ['sceneWords', 'weekAura', ...PARTS.flatMap(p => p.mayPhoto) as LiveKey[]];
/** Takes several photos: the fewest and the most. */
export const ALBUM: Partial<Record<LiveKey, [number, number]>> = { photoTrailer: [4, 12], photoTable: [2, 12], photoCuts: [2, 8], ...Object.assign({}, ...PARTS.map(p => p.album)) };
/** What the person types: the control on the page and its most letters. */
export const TYPED: Partial<Record<LiveKey, { c: string; n: number; what: string; from?: string }[]>> = {
  titleBehind: [{ c: 'w', n: 8, what: 'word' }], filmPoster: [{ c: 'w', n: 18, what: 'film' }, { c: 'n', n: 22, what: 'star' }], struckMedal: [{ c: 'w', n: 14, what: 'medal' }], holoPass: [{ c: 't', n: 16, what: 'card' }], chromeName: [{ c: 'w', n: 12, what: 'name' }],
  sceneWords: [{ c: 'w', n: 52, what: 'line' }], photoTrailer: [{ c: 'c1', n: 24, what: 'first' }, { c: 'c2', n: 24, what: 'second' }, { c: 'c3', n: 24, what: 'last' }, { c: 'w', n: 20, what: 'title' }],
  ...Object.assign({}, ...PARTS.map(p => p.typed)),
};
/** They draw nobody until a photo is chosen: no example. */
export const BLANK: readonly LiveKey[] = PARTS.flatMap(p => p.blank ?? []) as LiveKey[];
/** The engines that cut the person out: only there is "Fix the cut" of use. */
export const NO_CUT: readonly LiveKey[] = ['lightMixer', 'cinemagraph', 'timeSlice', 'longExposure', 'colourWheels', 'signGlass', 'photoTrailer', 'photoTable', 'photoCuts', 'wallPaint', 'livingTicket', 'voiceSculpture', 'photoTunnel', ...WORDS_ONLY, ...PARTS.flatMap(p => p.noCut) as LiveKey[]];
const good = (o: Own, v: unknown): boolean => o.t === 'int' ? typeof v === 'number' && Number.isFinite(v) && v >= o.min! && v <= o.max! : o.t === 'bool' ? typeof v === 'boolean' : typeof v === 'string' && !!o.options?.includes(v);
/** The admin's values, each only if it has the right kind and lies inside its limits, else the one it ships with. */
export function startValues(key: LiveKey, sent: unknown): Record<string, number | string | boolean> { const s = (sent && typeof sent === 'object' ? sent : {}) as Record<string, unknown>; return Object.fromEntries(ownOf(key).map(o => [o.c, (good(o, s[o.s]) ? s[o.s] : o.def) as any])); }
export function clipSecs(sent: unknown): number { const v = (sent as any)?.[CLIP.s]; return typeof v === 'number' && v >= CLIP.min && v <= CLIP.max ? v : CLIP.def; }
/** The same values in the numbers the page counts in. */
export function forPage(key: LiveKey, v: Record<string, unknown>): Record<string, unknown> { const by = Object.fromEntries(ownOf(key).map(o => [o.c, o.by || 1])); return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, typeof x === 'number' ? x / (by[k] ?? 1) : x])); }
export const pageAddress = (server: string, key: LiveKey) => `${server.replace(/\/$/, '')}/live-engine?k=${key}`;
/** One call into the page. The two line ends that JSON allows and a script does not are written out. */
export const tell = (m: unknown) => `window.LVin&&window.LVin(${JSON.stringify(m).replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029')});true;`;
export type Said = { ready?: boolean; clips?: boolean; /** a clip can carry a voice */ sound?: boolean; /** the clip that begins now will be so many seconds */ film?: number; /** the voice is in the clip */ voice?: boolean; gl?: boolean; cut?: boolean; used?: boolean; shot?: string; clip?: string; w?: number; h?: number; sec?: number; err?: string; act?: string; val?: string | number | boolean };
/** What the page answered. Only our own fields, only pictures and clips of the right kind. */
export function heard(text: unknown): Said | null {
  if (typeof text !== 'string' || text.length > 60_000_000) return null; let m: any; try { m = JSON.parse(text); } catch { return null; } if (!m || typeof m !== 'object') return null;
  if (m.shot !== undefined && !/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(m.shot)) return null; if (m.clip !== undefined && !/^data:video\/mp4[^,]{0,60};base64,[A-Za-z0-9+/=]+$/.test(m.clip)) return null;
  if (m.film !== undefined && !(typeof m.film === 'number' && m.film > 0 && m.film <= 60)) return null;
  if (m.act !== undefined && (typeof m.act !== 'string' || m.act.length > 24 || !['string', 'number', 'boolean'].includes(typeof m.val) || (typeof m.val === 'string' && m.val.length > 200))) return null; return m;
}
/** Some values are kept in tenths, so that they stay whole numbers; a person reads a clock or seconds. */
export const readable = (setting: string, v: unknown): string | undefined => {
  if (typeof v !== 'number') return undefined; const m = Math.round(v * 6);
  return /^(keyHour|dreamHour|filmStartHour)$/.test(setting) ? `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}` : /^(filmDaySecs|touchSecs)$/.test(setting) ? (v / 10).toFixed(1) : undefined;
};
