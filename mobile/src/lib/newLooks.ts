// The filter list of 26 Dec 2026 (features.trueFilters, OFF): real colour instead of the old see-through tints. Pure, so test/newLooks.test.ts covers it.
// A look is brightness, contrast, saturation, hue, sepia and grey (one colour matrix), then washes that multiply or screen, dark edges, film grain and
// maybe a frame. Android and the web take the CSS words; iPhone photos take the same thing as a matrix. Where a picture can't be recoloured (a live
// camera, an old Android) `tint` gives the nearest plain see-through colour.
// Old keys are not in any picker any more, but posts saved with them are drawn as the look OLD names.
import { GONE, LOOK_CATS, OFF, OLD, ROWS, type LookRow } from './newLooks.data';
export { GONE, LOOK_CATS };
export type Wash = { color: string; alpha: number; blend: 'multiply' | 'screen' };
export type NewLook = { id: string; name: string; cat: string; b: number; c: number; s: number; h: number; sp: number; gr: number; washes: Wash[]; vig: number; grain: number; frame: string; fx: string };
/** The admin's own weakening for everybody, 0 to 1 each (GET /filters → look). */
export type Tune = { amt: number; grain: number; vig: number };
export const FULL: Tune = { amt: 1, grain: 1, vig: 1 };
const toLook = (r: LookRow): NewLook => ({ id: r[0], name: r[1], cat: r[2], b: r[3], c: r[4], s: r[5], h: r[6], sp: r[7], gr: r[8],
  washes: r[9] ? r[9].split('+').map(w => { const [color, a, blend] = w.split('@'); return { color, alpha: Number(a), blend: blend as Wash['blend'] }; }) : [], vig: r[10], grain: r[11], frame: r[12], fx: r[13] });
export const LOOKS: NewLook[] = ROWS.map(toLook);
/** What a picker may offer: everything but the retired groups. */
export const OFFERED = LOOKS.filter(l => !GONE.includes(l.cat));
export const startsOff = (cat: string) => GONE.includes(cat) || OFF.includes(cat);
const BY = new Map(LOOKS.map(l => [l.id, l]));
export const isNewKey = (k?: string | null) => !!k && k !== 'none' && BY.has(k);
/** The look to draw for a key without its "@strength". `old`: draw retired keys with their new look too. Null: not one of ours (or no look at all). */
export function newLook(key: string | null | undefined, old: boolean): NewLook | null {
  if (!key || key === 'none') return null;
  const own = BY.get(key); if (own) return own;
  const to = old && Object.prototype.hasOwnProperty.call(OLD, key) ? OLD[key] : null; if (!to) return null;
  const [id, frame] = to.split('+'); const l = BY.get(id); return l && (l.id !== 'none' || frame) ? { ...l, frame: frame ?? l.frame } : null;
}
/** What a retired key is called now, for the pickers (a preset, a draft or a ready look may still name one). */
export const nowKey = (key: string): string => (BY.has(key) ? key : (OLD[key] ?? key).split('+')[0]);

const mix = (from: number, to: number, t: number) => from + (to - from) * t;
const r3 = (n: number) => Math.round(n * 1000) / 1000;
const cl = (n: number) => Math.min(1, Math.max(0, n));
const amt = (t: number) => cl(Number.isFinite(t) ? t : 1);
type Six = { b: number; c: number; s: number; h: number; sp: number; gr: number };
export const six = (l: NewLook, t = 1): Six => { const k = amt(t); return { b: mix(1, l.b, k), c: mix(1, l.c, k), s: mix(1, l.s, k), h: l.h * k, sp: l.sp * k, gr: l.gr * k }; };
/** "brightness(1.08) contrast(1.1)…", or null when the colours stay as they are. `last`: Android joins the words from the last to the first
 *  (FilterHelper.parseColorMatrixFilters), so there they are written the other way round and the picture comes out the same. */
export function cssFilter(l: NewLook, t = 1, last = false): string | null {
  const v = six(l, t); const w: string[] = [];
  if (Math.abs(v.b - 1) > 0.004) w.push(`brightness(${r3(v.b)})`); if (Math.abs(v.c - 1) > 0.004) w.push(`contrast(${r3(v.c)})`);
  if (Math.abs(v.s - 1) > 0.004) w.push(`saturate(${r3(v.s)})`); if (Math.abs(v.h) > 0.4) w.push(`hue-rotate(${r3(v.h)}deg)`);
  if (v.sp > 0.004) w.push(`sepia(${r3(v.sp)})`); if (v.gr > 0.004) w.push(`grayscale(${r3(v.gr)})`);
  return w.length ? (last ? w.reverse() : w).join(' ') : null;
}
type Mat = number[][];   // 3 rows of r, g, b and what is added
const mul = (A: Mat, B: Mat): Mat => A.map(r => [0, 1, 2, 3].map(j => r[0] * B[0][j] + r[1] * B[1][j] + r[2] * B[2][j] + (j === 3 ? r[3] : 0)));
/** The same six as one matrix, by the CSS definitions, in that order. */
export function matrix(l: NewLook, t = 1): Mat {
  const v = six(l, t); const o = 0.5 - 0.5 * v.c; const s = v.s; const a = (v.h * Math.PI) / 180, C = Math.cos(a), S = Math.sin(a); const p = 1 - v.sp, g = 1 - v.gr;
  let m: Mat = [[v.b, 0, 0, 0], [0, v.b, 0, 0], [0, 0, v.b, 0]];
  m = mul([[v.c, 0, 0, o], [0, v.c, 0, o], [0, 0, v.c, o]], m);
  m = mul([[0.213 + 0.787 * s, 0.715 - 0.715 * s, 0.072 - 0.072 * s, 0], [0.213 - 0.213 * s, 0.715 + 0.285 * s, 0.072 - 0.072 * s, 0], [0.213 - 0.213 * s, 0.715 - 0.715 * s, 0.072 + 0.928 * s, 0]], m);
  m = mul([[0.213 + C * 0.787 - S * 0.213, 0.715 - C * 0.715 - S * 0.715, 0.072 - C * 0.072 + S * 0.928, 0], [0.213 - C * 0.213 + S * 0.143, 0.715 + C * 0.285 + S * 0.14, 0.072 - C * 0.072 - S * 0.283, 0], [0.213 - C * 0.213 - S * 0.787, 0.715 - C * 0.715 + S * 0.715, 0.072 + C * 0.928 + S * 0.072, 0]], m);
  m = mul([[0.393 + 0.607 * p, 0.769 - 0.769 * p, 0.189 - 0.189 * p, 0], [0.349 - 0.349 * p, 0.686 + 0.314 * p, 0.168 - 0.168 * p, 0], [0.272 - 0.272 * p, 0.534 - 0.534 * p, 0.131 + 0.869 * p, 0]], m);
  return mul([[0.2126 + 0.7874 * g, 0.7152 - 0.7152 * g, 0.0722 - 0.0722 * g, 0], [0.2126 - 0.2126 * g, 0.7152 + 0.2848 * g, 0.0722 - 0.0722 * g, 0], [0.2126 - 0.2126 * g, 0.7152 - 0.7152 * g, 0.0722 + 0.9278 * g, 0]], m);
}
/** For an SVG feColorMatrix: 4 rows of 5. */
export const svgMatrix = (l: NewLook, t = 1): number[] => [...matrix(l, t).flatMap(r => [r3(r[0]), r3(r[1]), r3(r[2]), 0, r3(r[3])]), 0, 0, 0, 1, 0];
const rgb = (x: string) => [1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16) / 255);
export const washesOf = (l: NewLook, t = 1): Wash[] => l.washes.map(w => ({ ...w, alpha: r3(w.alpha * amt(t)) })).filter(w => w.alpha > 0);
/** One colour through a look, 0 to 1 each. */
export function shade(l: NewLook, c: number[], t = 1, washesOnly = false): number[] {
  let o = washesOnly ? c : matrix(l, t).map(r => cl(r[0] * c[0] + r[1] * c[1] + r[2] * c[2] + r[3]));
  for (const w of washesOf(l, t)) { const k = rgb(w.color); o = o.map((x, i) => x + ((w.blend === 'multiply' ? x * k[i] : x + k[i] - x * k[i]) - x) * w.alpha); }
  return o;
}
/** The nearest plain see-through colour: a middle grey comes out exactly right. Null: no tint needed. */
export function tint(l: NewLook, t = 1, washesOnly = false): { backgroundColor: string; opacity: number } | null {
  const m = shade(l, [0.5, 0.5, 0.5], t, washesOnly); const a = Math.min(0.6, Math.max(...m.map(x => Math.abs(x - 0.5) * 2)) + 0.03); if (a < 0.045) return null;
  return { backgroundColor: `#${m.map(x => Math.round(cl((x - 0.5 * (1 - a)) / a) * 255).toString(16).padStart(2, '0')).join('')}`, opacity: r3(a) };
}
/** Colours that fade towards grey, for places that can't recolour: a grey veil. */
export const veil = (l: NewLook, t = 1): number => { const v = six(l, t); return r3(Math.min(0.5, Math.max(Math.max(0, 1 - v.s) * 0.35, v.gr * 0.5))); };
export const edges = (l: NewLook, t = 1, k = 1) => r3(Math.min(0.8, l.vig * amt(t) * cl(k)));
export const grainOf = (l: NewLook, t = 1, k = 1) => r3(Math.min(0.5, l.grain * amt(t) * cl(k)));
/** The next one when the photo is swiped: left goes on, right goes back, round and round. */
export function swiped(keys: string[], now: string, dir: 1 | -1): string { const i = Math.max(0, keys.indexOf(now)); return keys.length ? keys[(i + dir + keys.length) % keys.length] : now; }
/** Let go: far enough (a fifth of the photo) or fast enough changes the look. 0: it slides back. */
export const letGo = (dx: number, vx: number, width: number): 1 | -1 | 0 => (Math.abs(dx) > width * 0.2 || (Math.abs(vx) > 0.35 && Math.abs(dx) > 14) ? (dx < 0 ? 1 : -1) : 0);
/** Blur and movement work on a photo; a playing video keeps only the colours. */
export const forKind = (l: NewLook, kind?: string) => kind !== 'video' || (l.fx !== 'blur' && l.fx !== 'portrait');
