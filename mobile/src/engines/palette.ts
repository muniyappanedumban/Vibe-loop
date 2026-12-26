// Colours from a photo (features.photoColours, OFF; owner yes 26 Dec 2026): the main colours of one's own photo become a whole look that can always be read.
// The photo is looked at on the phone (lib/glBake readPhoto) and never sent. Colours are worked with in OKLab, where the same step looks the same to the eye. Pure (test/engines26c.test.ts).
import { contrast, type Pal5 } from '../lib/contrast';

export type Main = { hex: string; share: number };
type Lab = [L: number, a: number, b: number];
const lin = (v: number) => { const c = v / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const gam = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
export function toLab(r: number, g: number, b: number): Lab {
  const R = lin(r), G = lin(g), B = lin(b), l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B), m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B), s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
function back([L, a, b]: Lab): number[] {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
}
/** Lightness, strength and hue as #RRGGBB. A colour no screen can show gets weaker, never another hue. */
export function hexOf(L: number, c: number, h: number): string {
  for (let i = 0; i <= 20; i++) { const k = c * (1 - i / 20), rgb = back([L, k * Math.cos(h), k * Math.sin(h)]); if (rgb.every(v => v >= -0.002 && v <= 1.002) || i === 20) return '#' + rgb.map(v => Math.round(Math.max(0, Math.min(1, gam(Math.max(0, Math.min(1, v))))) * 255).toString(16).padStart(2, '0')).join('').toUpperCase(); }
  return '#808080';
}
const labOf = (hex: string) => toLab(parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16));
const strong = ([, a, b]: Lab) => Math.hypot(a, b), hue = ([, a, b]: Lab) => Math.atan2(b, a);
const apart = (x: number, y: number) => Math.abs(Math.atan2(Math.sin(x - y), Math.cos(x - y)));
/** The main colours of a picture, the biggest part first. The same picture always gives the same colours. */
export function mainColours(d: ArrayLike<number>, w: number, h: number, k = 6): Main[] {
  const px: Lab[] = [], skip = Math.max(1, Math.floor(w * h / 2400)); for (let i = 0; i < w * h; i += skip) if (d[i * 4 + 3] === undefined || d[i * 4 + 3] > 40) px.push(toLab(d[i * 4], d[i * 4 + 1], d[i * 4 + 2])); if (!px.length) return [];
  const d2 = (x: Lab, y: Lab) => (x[0] - y[0]) ** 2 * 0.6 + (x[1] - y[1]) ** 2 * 2 + (x[2] - y[2]) ** 2 * 2;      // the hue counts more than light and shadow on it
  let mid: Lab[] = [px[Math.floor(px.length / 2)]]; while (mid.length < k) { let best = px[0], most = -1; for (const p of px) { const n = Math.min(...mid.map(m => d2(p, m))); if (n > most) { most = n; best = p; } } if (most < 0.0006) break; mid.push(best); }
  let own = new Array<number>(px.length).fill(0);
  for (let round = 0; round < 12; round++) { own = px.map(p => { let b = 0, n = Infinity; mid.forEach((m, i) => { const v = d2(p, m); if (v < n) { n = v; b = i; } }); return b; }); mid = mid.map((m, i) => { const mine = px.filter((_, j) => own[j] === i); return mine.length ? [0, 1, 2].map(x => mine.reduce((a, p) => a + p[x], 0) / mine.length) as Lab : m; }); }
  const all = mid.map((m, i) => ({ m, n: own.filter(o => o === i).length })).filter(x => x.n).sort((a, b) => b.n - a.n), out: typeof all = [];
  for (const x of all) { const same = out.find(o => d2(o.m, x.m) < 0.0035); if (same) same.n += x.n; else out.push(x); }
  return out.map(({ m, n }) => ({ hex: hexOf(m[0], strong(m), hue(m)), share: n / px.length }));
}
/** The same colour, darker or lighter in small steps until it can be read on the other one. */
export function readable(hex: string, on: string, need: number): string {
  if (contrast(hex, on) >= need) return hex; const x = labOf(hex), dark = contrast('#000000', on) >= contrast('#FFFFFF', on);
  for (let i = 1; i <= 60; i++) { const L = dark ? x[0] * (1 - i / 60) : x[0] + (1 - x[0]) * i / 60, c = hexOf(L, strong(x) * (dark ? 1 : 1 - i / 80), hue(x)); if (contrast(c, on) >= need) return c; }
  return dark ? '#000000' : '#FFFFFF';
}
export const LOOKS = ['soft', 'strong', 'night'] as const;
export type Look = typeof LOOKS[number];
/** `lead`: the colour the person chose to begin with, by its place in the list. The two colours that carry the look: the strongest one that takes up some room, and one of another hue beside it. A black and white photo stays calm: no colour is made up. */
export function pair(list: Main[], lead = -1): { a: number; ca: number; b: number; cb: number } {
  const all = list.map(m => ({ m, lab: labOf(m.hex) })).map(x => ({ h: hue(x.lab), c: strong(x.lab), n: Math.sqrt(x.m.share) * strong(x.lab) })), l = [...all].sort((x, y) => y.n - x.n), one = all[lead] ?? l[0] ?? { h: 4.8, c: 0, n: 0 };
  if (one.c < 0.02) return { a: 4.8, ca: 0.012, b: 4.8, cb: 0.02 }; const two = l.find(x => x !== one && x.c > 0.035 && apart(x.h, one.h) > 0.6); return { a: one.h, ca: Math.max(0.06, Math.min(0.2, one.c)), b: two ? two.h : one.h + 2.4, cb: two ? Math.max(0.07, Math.min(0.19, two.c)) : Math.max(0.07, one.c * 0.8) };
}
/** A whole look: ground, cards, words, buttons and highlights. `need` is the admin's lowest contrast for words (4.5 to 7). */
export function lookOf(list: Main[], look: Look, need = 4.5, lead = -1): Pal5 {
  const p = pair(list, lead), n = Math.max(4.5, Math.min(7, need)), tint = Math.min(1, p.ca / 0.08); const [bg, surface] = look === 'night' ? [hexOf(0.18, 0.022 * tint, p.a), hexOf(0.24, 0.026 * tint, p.a)] : look === 'strong' ? [hexOf(0.93, 0.045 * tint, p.a), hexOf(0.985, 0.012 * tint, p.a)] : [hexOf(0.972, 0.012 * tint, p.a), '#FFFFFF'];
  const words = look === 'night' ? hexOf(0.95, 0.012 * tint, p.a) : hexOf(0.24, 0.04 * tint, p.a); const ink = readable(readable(words, bg, n), surface, n);
  return { bg, surface, ink, primary: readable(hexOf(look === 'night' ? 0.55 : 0.48, p.ca, p.a), '#FFFFFF', n), accent: readable(hexOf(look === 'night' ? 0.74 : 0.58, p.cb, p.b), bg, 3.05) };
}
/** Two colours for one's own message bubbles. The words on them are white. */
export const bubbleOf = (list: Main[], need = 4.5, lead = -1): [string, string] => { const p = pair(list, lead), n = Math.max(4.5, Math.min(7, need)); return [readable(hexOf(0.5, p.ca, p.a), '#FFFFFF', n), readable(hexOf(0.46, (p.ca + p.cb) / 2, p.a + Math.max(-0.7, Math.min(0.7, Math.atan2(Math.sin(p.b - p.a), Math.cos(p.b - p.a))))), '#FFFFFF', n)]; };
/** As it is kept: `photo:#112233-#445566`. null for everything else, so an old app or a changed value shows the usual colours. */
export const bubbleKey = ([a, b]: [string, string]) => `photo:${a}-${b}`;
export function readBubble(v: string | null | undefined): [string, string] | null { const m = /^photo:(#[0-9A-F]{6})-(#[0-9A-F]{6})$/i.exec(v ?? ''); return m && contrast(m[1], '#FFFFFF') >= 4.45 && contrast(m[2], '#FFFFFF') >= 4.45 ? [m[1], m[2]] : null; }
/** A few colours of the photo as they are, no two alike, for words and signs drawn on a story. */
export function toneRow(list: Main[]): string[] { const out: string[] = []; for (const m of [...list].sort((a, b) => strong(labOf(b.hex)) - strong(labOf(a.hex)))) { const x = labOf(m.hex); if (out.every(o => { const y = labOf(o); return Math.hypot(x[0] - y[0], (x[1] - y[1]) * 2, (x[2] - y[2]) * 2) > 0.14; })) out.push(m.hex); if (out.length === 4) break; } return out; }
/** Colours for a design (ad pictures) out of the kept pair: a light ground, words that can be read on it, the photo's own colour for what stands out. */
export function designOf(v: string | null | undefined): { key: string; name: string; bg: string; ink: string; soft: string; accent: string; onAccent: string } | null { const p = readBubble(v); if (!p) return null; const x = labOf(p[0]), c = strong(x), h = hue(x), bg = hexOf(0.975, Math.min(0.018, c * 0.12), h); return { key: v!, name: '', bg, ink: readable(hexOf(0.26, Math.min(0.06, c * 0.4), h), bg, 7), soft: readable(hexOf(0.46, Math.min(0.05, c * 0.3), h), bg, 4.6), accent: p[0], onAccent: '#FFFFFF' }; }
