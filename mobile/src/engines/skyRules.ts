// The live sky (features.liveSky, OFF; owner yes 26 Dec 2026): the real sky over the person's state behind the greeting: the sun where it stands, the moon with its true face, at night the stars that are up right now.
// All of it comes from the time and the middle of the state, on the phone; the place of the person is never asked. Weather is only drawn when staff (or a free source the admin switched on) says so. Pure.
import { crossings, lifted, moon, moonFace, seen, sun, SUN_EDGE } from './astro';
import { decode, type Star } from './starsRules';

/** The middle of each state, by its code: near enough for the light of the day (a degree is four minutes). */
export const STATE_POINT: Record<string, [number, number]> = { JK: [33.8, 75.0], HP: [31.8, 77.3], PB: [31.0, 75.4], CH: [30.73, 76.78], UK: [30.1, 79.2], HR: [29.2, 76.3], DL: [28.65, 77.2], RJ: [26.6, 73.9], UP: [27.0, 80.8], BR: [25.7, 85.6], SK: [27.5, 88.5], AR: [28.0, 94.5], NL: [26.1, 94.4], MN: [24.7, 93.9], MZ: [23.3, 92.8], TR: [23.8, 91.6], ML: [25.5, 91.3], AS: [26.3, 92.8],
  WB: [23.5, 87.9], JH: [23.6, 85.5], OD: [20.5, 84.4], CG: [21.3, 82.0], MP: [23.5, 78.3], GJ: [22.6, 71.7], DH: [20.3, 73.0], MH: [19.5, 75.9], KA: [14.8, 75.9], GA: [15.4, 74.0], LD: [10.6, 72.6], KL: [10.3, 76.4], TN: [11.0, 78.4], PY: [11.94, 79.8], AN: [11.7, 92.7], TG: [17.8, 79.1], AP: [15.9, 79.9], LA: [34.4, 77.4] };
export const INDIA: [number, number] = [22, 79];
export const pointOf = (state?: string | null): [number, number] => STATE_POINT[String(state ?? '').toUpperCase()] ?? INDIA;
/** The state whose middle is nearest to a point; null outside India (a trip abroad has no such land in front of its sky). */
export function stateNear(lat: number, lng: number): string | null { if (!(lat > 6 && lat < 37.5 && lng > 67.5 && lng < 98)) return null; const k = Math.cos((lat * Math.PI) / 180); return Object.entries(STATE_POINT).map(([s, [a, b]]) => [s, Math.hypot(a - lat, (b - lng) * k)] as const).sort((x, y) => x[1] - y[1])[0][0]; }

export type RGB = [number, number, number];
const hex = (h: string): RGB => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)) as RGB, str = (c: RGB) => '#' + c.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('').toUpperCase();
const lum = (c: RGB) => { const f = (v: number) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
export const contrast = (a: string, b: string) => { const x = lum(hex(a)), y = lum(hex(b)); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
// The sun's height → the sky above, in the middle and at the edge. Two sets for the low sun: mornings are cool and rosy, evenings are warm.
const KEYS: [number, string, string, string][] = [[-18, '#050A1F', '#0A1435', '#131F4A'], [-12, '#0A1236', '#16225A', '#2B2F6B'], [-6, '#141E54', '#3B3A7E', '#7A4A79'], [-1, '#1F3A7A', '#6C4C86', '#C2604F'], [4, '#1D4F96', '#5B7DB4', '#E09A5B'], [12, '#125FAE', '#3F8CCB', '#A9CBE0'], [35, '#0B63B5', '#2F87D0', '#8FC3EA'], [90, '#0A5CAD', '#2B82CE', '#86BDE8']];
const DAWN: Record<number, [string, string, string]> = { [-6]: ['#16235C', '#45468C', '#8C5A86'], [-1]: ['#22427F', '#7462A0', '#D0796E'], [4]: ['#1F579C', '#6A8FC4', '#EDB184'] };
/** A sky, and ink that can be read on it (4.5 to 1 or better on the upper two thirds, where the words stand). */
export function colours(up: number, rising: boolean, kind: Weather | null = null): { top: string; mid: string; low: string; ink: string } {
  const k = KEYS.map(([h, ...c]) => [h, ...((rising && DAWN[h]) || c)] as [number, string, string, string]); let i = 0; while (i < k.length - 2 && up > k[i + 1][0]) i++; const a = k[i], b = k[i + 1], t = Math.max(0, Math.min(1, (up - a[0]) / (b[0] - a[0])));
  const grey: RGB | null = kind === 'rain' ? [70, 86, 104] : kind === 'storm' ? [44, 52, 70] : kind === 'fog' ? [96, 106, 118] : null, day = Math.max(0, Math.min(1, (up + 8) / 14)); let c = [1, 2, 3].map(n => { const p = hex(a[n] as string), q = hex(b[n] as string); return p.map((v, j) => { const x = v + (q[j] - v) * t; return grey ? x + (grey[j] * (0.35 + 0.65 * day) - x) * 0.7 : x; }) as RGB; });
  for (let g = 0; g < 40 && (contrast('#FFFFFF', str(c[0])) < 4.6 || contrast('#FFFFFF', str(c[1])) < 4.6); g++) c = [c[0].map(v => v * 0.965) as RGB, c[1].map(v => v * 0.965) as RGB, c[2]]; return { top: str(c[0]), mid: str(c[1]), low: str(c[2]), ink: '#FFFFFF' };
}
export const WEATHERS = ['clear', 'cloud', 'rain', 'storm', 'fog', 'hot', 'cold'] as const; export type Weather = typeof WEATHERS[number];
export type Part = 'night' | 'dawn' | 'morning' | 'noon' | 'evening' | 'dusk';
export type Sky = { up: number; part: Part; rising: boolean; colours: ReturnType<typeof colours>; sun: { x: number; y: number } | null; moon: { x: number; y: number; lit: number; grows: boolean } | null; stars: { x: number; y: number; r: number; c: number }[]; next: { what: 'rise' | 'set'; ms: number } | null };
let cache: { key: string; next: Sky['next'] } | null = null; let all: Star[] | null = null;
/** We look south, as one does in India: the east on the left, where the sun comes up, the west on the right. x and y run from 0 to 1. */
const place = (v: { up: number; dir: number }) => { const d = v.dir < 0 ? v.dir + 360 : v.dir, x = d < 10 || d > 350 ? 0.5 : d < 90 ? 0.04 * (d / 90) + 0.03 : d > 270 ? 0.97 - 0.04 * ((360 - d) / 90) : 0.07 + 0.86 * ((d - 90) / 180); return { x, y: 1 - Math.max(0, Math.min(1, v.up / 90)) * 0.86 - 0.04 }; };
export function skyAt(ms: number, at: [number, number], kind: Weather | null = null, most = 60): Sky {
  const [lat, lon] = at, s = sun(ms, lat, lon), later = sun(ms + 240_000, lat, lon).up, rising = later > s.up, m = moon(ms, lat, lon), f = moonFace(ms), hour = Math.floor(ms / 1_800_000), key = `${hour}:${lat}:${lon}`;
  if (cache?.key !== key || (cache.next && cache.next.ms <= ms)) { const c = crossings(t => sun(t, lat, lon).up, ms, SUN_EDGE)[0]; cache = { key, next: c ? { what: c.rising ? 'rise' : 'set', ms: c.ms } : null }; }
  const part: Part = s.up < -12 ? 'night' : s.up < SUN_EDGE ? (rising ? 'dawn' : 'dusk') : s.up > 58 || (s.up > 20 && Math.abs(s.dir - 180) < 26) ? 'noon' : rising ? 'morning' : 'evening', dark = Math.max(0, Math.min(1, (-s.up - 5) / 9)), hidden = kind === 'rain' || kind === 'storm' || kind === 'fog' || kind === 'cloud';
  const stars: Sky['stars'] = []; if (dark > 0 && !hidden) { all ??= decode(); for (const q of all) { if (stars.length >= most * dark || q.m > 3.2) break; const v = seen(q, ms, lat, lon); if (v.up < 6 || v.dir < 80 || v.dir > 280) continue; stars.push({ ...place(v), r: Math.max(0.5, 1.9 - q.m * 0.42), c: q.c }); } }
  return { up: s.up, part, rising, colours: colours(s.up, rising, kind), sun: lifted(s.up) > -0.6 && !hidden ? place(s) : null, moon: lifted(m.up) > 0 && f.lit > 0.015 && !hidden && s.up < 25 ? { ...place(m), lit: f.lit, grows: f.grows } : null, stars, next: cache.next };
}
/** The lit part of the moon as a path in a circle of radius r around 0,0; seen from the north of the earth the right side is lit while it grows, and in India it lies over like a boat: `lean` turns it. */
export function moonShape(r: number, lit: number, grows: boolean): string { const k = Math.max(0, Math.min(1, lit)), w = Math.abs(1 - 2 * k) * r, side = grows ? 1 : 0, back = k > 0.5 ? side : 1 - side; return `M 0 ${-r} A ${r} ${r} 0 0 ${side} 0 ${r} A ${Math.round(w * 100) / 100} ${r} 0 0 ${back} 0 ${-r} Z`; }
/** The leaves of mist, drops and heat for the drawing: the same each time, so that nothing jumps when the page is drawn again. */
export function drops(n: number, seed = 7): { x: number; y: number; l: number; w: number }[] { let a = seed; const r = () => { a = (a * 1103515245 + 12345) & 0x7fffffff; return a / 0x7fffffff; }; return Array.from({ length: n }, () => ({ x: r(), y: r(), l: 0.06 + r() * 0.08, w: 0.6 + r() * 0.7 })); }
