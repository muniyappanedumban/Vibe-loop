// Festivals that dress the app by themselves (features.festivalLooks, OFF; server backend/app/festival_looks.py). Pure: which festival is on at this moment and its colours.
// The settings carry today's festival and tomorrow's with their first and last moment in India, so the look changes at midnight without asking the server again.
import { readOn } from '../lib/contrast';
export type Festival = { id: string; name: string; kind: string; calm: boolean; colors: string[]; night: string[]; fall: string; art: string; pat: number[]; scene: string; frame: string; icon: string;
  greet: string; own?: string; lang?: string; part?: string; main?: boolean; also?: string[]; startAt: number; endAt: number; hand?: boolean };
export type Festivals = { now: Festival | null; next: Festival | null };
const HEX = /^#[0-9a-fA-F]{6}$/;
const fine = (f: any): f is Festival => !!f && typeof f.id === 'string' && typeof f.name === 'string' && Number.isFinite(f.startAt) && Number.isFinite(f.endAt) && [f.colors, f.night].every(c => Array.isArray(c) && c.length >= 2 && c.every((x: unknown) => HEX.test(String(x))));
/** The festival of this moment. Its time is over, or not come yet: none, the usual look. */
export function pickFestival(f: unknown, t = Date.now()): Festival | null { const v = f as Festivals | null | undefined; return [v?.next, v?.now].find((x): x is Festival => fine(x) && x.startAt <= t && t < x.endAt) ?? null; }
/** From the settings: only while the switch is on for this person. */
export const festivalOf = (cfg: any, t = Date.now()): Festival | null => (cfg?.features?.festivalLooks === true ? pickFestival(cfg.festival, t) : null);
/** What a festival changes of a module's colours: the accents and the blend of headers and buttons. Ground, text, lines, danger and warnings stay. */
export type FestColors = { accent: string; accent2: string; onAccent: string; gradient: readonly [string, string] };
export function festColors(f: Pick<Festival, 'colors' | 'night'>, dark: boolean, ground: string, swap = false): FestColors {
  const [a, b] = (dark ? f.night : f.colors).slice(0, 2).map(x => readOn(x, ground)), g = swap ? [b, a] : [a, b];
  const ink = dark ? '#0B1022' : '#FFFFFF', on = g.map(x => readOn(x, ink));      // words on both ends of the blend can be read
  return { accent: readOn(on[0], ground), accent2: readOn(on[1], ground), onAccent: ink, gradient: [on[0], on[1]] };
}
/** What goes before a festival: own colours, a design they chose, strong contrast or safe colours. `own` counts for one side only. */
export type Before = { own?: boolean; design?: boolean; contrast?: boolean; safe?: boolean };
export const mayDress = (b: Before) => !b.own && !b.design && !b.contrast && !b.safe;
/** One light effect when the home opens: once a day, never on a quiet day, not with less motion, a weak phone, a low battery or while something else has the page. */
export const mayFall = (f: Festival | null, b: { seen: string | null; still: boolean; low: boolean; weak: boolean; quiet: boolean }): boolean => !!f && !!f.fall && !f.calm && b.seen !== fallKey(f) && !b.still && !b.low && !b.weak && !b.quiet;
export const fallKey = (f: Festival, t = Date.now()) => `${f.id}:${new Date(t + 19_800_000).toISOString().slice(0, 10)}`;      // the day in India
