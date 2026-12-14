// My Style (owner yes 14 Dec 2026; server switch myStyle, OFF; adults only). Pure: everything is worked out on the phone from a small copy of the person's
// own photo and what they type. Nothing here guesses age, weight or gender, and there is no mark for looks: only a colour match for the clothes.
import { cardLines } from './cardLines';
import type { Op } from './designKinds';
import type { Mask, Pixels } from './glBake';

export type RGB = [number, number, number]; export type Pt = { x: number; y: number };
export type Tone = 'Warm' | 'Cool' | 'Neutral'; export type Face = 'Oval' | 'Round' | 'Square' | 'Long' | 'Heart'; export type Who = 'Men' | 'Women'; export type Part = 'skin' | 'hair' | 'top' | 'bottom';
export const rgb = (h: string): RGB => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)) as RGB;
export const hex = (c: RGB) => '#' + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
export const lum = (a: RGB) => a[0] * 0.3 + a[1] * 0.59 + a[2] * 0.11;
export function lab(c: RGB): RGB {
  const [r, g, b] = c.map(v => ((v /= 255) > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92)), f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), y = f(0.2126 * r + 0.7152 * g + 0.0722 * b), z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883); return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}
export const far = (a: RGB, b: RGB) => { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); };
const NAMES: [string, RGB][] = [['Black', [20, 20, 24]], ['Dark grey', [70, 72, 78]], ['Grey', [140, 142, 146]], ['White', [235, 235, 232]], ['Navy', [28, 42, 88]], ['Blue', [40, 90, 200]], ['Light blue', [150, 190, 230]], ['Purple', [80, 42, 80]], ['Violet', [91, 63, 140]], ['Maroon', [115, 25, 45]], ['Red', [200, 35, 40]], ['Pink', [225, 130, 165]],
  ['Orange', [225, 120, 45]], ['Mustard', [210, 155, 45]], ['Yellow', [240, 215, 70]], ['Olive', [110, 108, 45]], ['Green', [35, 120, 75]], ['Teal', [30, 115, 120]], ['Brown', [100, 62, 40]], ['Dark brown', [48, 32, 27]], ['Cream', [238, 222, 192]], ['Off white', [233, 222, 208]]];
export const colourName = (c: RGB) => NAMES.reduce((a, n) => (far(c, n[1]) < far(c, a[1]) ? n : a))[0];

// ---- reading the photo
/** The middle colour of a small square around a spot (0..1 of the photo), so one odd point doesn't count. */
export function colourAt(p: Pixels, at: Pt, r = 3): RGB {
  const X = Math.round(at.x * (p.w - 1)), Y = Math.round(at.y * (p.h - 1)), ch: number[][] = [[], [], []];
  for (let y = Math.max(0, Y - r); y <= Math.min(p.h - 1, Y + r); y++) for (let x = Math.max(0, X - r); x <= Math.min(p.w - 1, X + r); x++) for (let k = 0; k < 3; k++) ch[k].push(p.d[(y * p.w + x) * 4 + k]);
  return ch.map(a => a.sort((m, n) => m - n)[a.length >> 1]) as RGB;
}
/** A first guess from the skin's colour; the light in a photo changes it, so the person can choose another one. */
export const toneOf = (skin: RGB): Tone => { const [, a, b] = lab(skin), hue = (Math.atan2(b, a) * 180) / Math.PI; return hue > 61 ? 'Warm' : hue < 50 ? 'Cool' : 'Neutral'; };
/** A first guess from the outline of the face (points in any unit). Null when the outline is too small or not there. */
export function faceOf(o: Pt[] | undefined): Face | null {
  if (!o || o.length < 12) return null; const ys = o.map(p => p.y), top = Math.min(...ys), H = Math.max(...ys) - top; if (!(H > 0)) return null;
  const wide = (at: number) => { const n = o.filter(p => Math.abs((p.y - top) / H - at) < 0.1).map(p => p.x); return n.length < 2 ? 0 : Math.max(...n) - Math.min(...n); };
  const cheek = Math.max(wide(0.4), wide(0.5), wide(0.3)), jaw = wide(0.8); if (!cheek || !jaw) return null; const r = H / cheek, j = jaw / cheek;
  return r > 1.42 ? 'Long' : j > 0.86 ? 'Square' : j < 0.75 ? 'Heart' : r < 1.17 ? 'Round' : 'Oval';
}
/** Where skin, hair, top and bottom usually are for a face in the photo (all 0..1). A spot outside the photo is left out; every spot can be changed by a tap. */
export function spots(f: { x: number; y: number; w: number; h: number }): Partial<Record<Part, Pt>> {
  const cx = f.x + f.w / 2, all: Record<Part, Pt> = { skin: { x: f.x + f.w * 0.3, y: f.y + f.h * 0.62 }, hair: { x: cx, y: f.y - f.h * 0.06 }, top: { x: cx + f.w * 0.45, y: f.y + f.h * 1.9 }, bottom: { x: cx + f.w * 0.25, y: f.y + f.h * 4.3 } };
  return Object.fromEntries(Object.entries(all).filter(([, p]) => p.x > 0.01 && p.x < 0.99 && p.y > 0.01 && p.y < 0.99));
}
export const AREA = { small: 11, normal: 17, large: 26 } as const; export type Area = keyof typeof AREA;
export type Seeds = Partial<Record<Part, Pt[]>>;
const PAINT = ['top', 'bottom', 'hair'] as const;
/** The points of each tapped part. It grows from the taps and stops at an edge: the wall (from the top and upper sides of the photo), the skin and the other
 *  parts grow at the same time, so a white shirt in front of a white wall stays apart. Light and shade count less than colour, so folds stay in. */
export function maskOf(p: Pixels, seeds: Seeds, area: Area = 'normal'): Mask {
  const { w, h } = p, n = w * h, raw = new Float32Array(n * 3), L = new Float32Array(n * 3), out = new Uint8Array(n * 4); for (let i = 0; i < n; i++) raw.set(lab([p.d[i * 4], p.d[i * 4 + 1], p.d[i * 4 + 2]]), i * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let k = 0; k < 3; k++) { let t = 0, c = 0; for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) if (x + a >= 0 && x + a < w && y + b >= 0 && y + b < h) { t += raw[((y + b) * w + x + a) * 3 + k]; c++; } L[(y * w + x) * 3 + k] = t / c; }
  const cols = PAINT.map(k => (seeds[k] ?? []).map(s => lab(colourAt(p, s)))), most = AREA[area], STEPS = 60, rows: number[][] = Array.from({ length: STEPS + 1 }, () => []), owner = new Uint8Array(n);
  const add = (i: number, who: number) => { if (!owner[i]) { owner[i] = who; rows[0].push(i); } }; const spot = (s: Pt) => Math.round(s.y * (h - 1)) * w + Math.round(s.x * (w - 1));
  PAINT.forEach((k, ch) => seeds[k]?.forEach(s => add(spot(s), ch + 1))); seeds.skin?.forEach(s => add(spot(s), 4));
  if (PAINT.some(k => seeds[k]?.length)) { for (let x = 0; x < w; x++) add(x, 5); for (let y = 0; y < h * 0.4; y++) { add(y * w, 5); add(y * w + w - 1, 5); } }
  for (let lv = 0; lv <= STEPS; lv++) { const q = rows[lv]; for (let a = 0; a < q.length; a++) { const i = q[a], x = i % w; const go = (j: number) => { if (owner[j]) return; owner[j] = owner[i]; const g = Math.hypot((L[i * 3] - L[j * 3]) * 0.8, L[i * 3 + 1] - L[j * 3 + 1], L[i * 3 + 2] - L[j * 3 + 2]); rows[Math.max(lv, Math.min(STEPS, Math.round(g * 3)))].push(j); };
    if (x) go(i - 1); if (x < w - 1) go(i + 1); if (i >= w) go(i - w); if (i < n - w) go(i + w); } rows[lv] = []; }
  for (let i = 0; i < n; i++) { const o = owner[i]; if (o < 1 || o > 3) continue; let m = 1e9; for (const c of cols[o - 1]) m = Math.min(m, Math.hypot((L[i * 3] - c[0]) * 0.45, L[i * 3 + 1] - c[1], L[i * 3 + 2] - c[2])); if (m <= most) out[i * 4 + o - 1] = 255; }
  for (let t = 0; t < 2; t++) { const a = out.slice(); for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) for (let ch = 0; ch < 3; ch++) { const i = (y * w + x) * 4 + ch; out[i] = (a[i] * 2 + a[i - 4] + a[i + 4] + a[i - w * 4] + a[i + w * 4]) / 6; } }
  return { data: out, w, h };
}
/** New colours on the real photo: the folds and light stay. Red of the mask is the top, green the bottom, blue the hair. */
export const TINT = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform sampler2D m; uniform float tr,tg,tb,tl,br,bg,bb,bl,hr,hg,hb,hl; float lum(vec3 c){ return dot(c,vec3(0.3,0.59,0.11)); }
vec3 re(vec3 c, vec3 n, float l, float a){ if(l<0.0||a<=0.0) return c; float r=(lum(c)+0.055)/(l+0.055); float f=clamp(r,0.3,1.7); vec3 v=f<=1.0?n*f:n+(vec3(1.0)-n)*(f-1.0)*0.45; float keep=(r>2.6&&l<0.43)?min(1.0,(r-2.6)*1.6):0.0; return mix(c,v,a*(1.0-keep)); }
void main(){ vec3 c=texture2D(t,uv).rgb; vec3 k=texture2D(m,uv).rgb; c=re(c,vec3(tr,tg,tb),tl,k.r); c=re(c,vec3(br,bg,bb),bl,k.g); c=re(c,vec3(hr,hg,hb),hl,k.b*0.72); gl_FragColor=vec4(clamp(c,0.0,1.0),1.0); }`;
export type Wear = Partial<Record<'top' | 'bottom' | 'hair', string>>;
/** The numbers the shader asks for. A part with no new colour keeps its own (its light is -1). */
export function tintOf(wear: Wear, seen: Partial<Record<Part, RGB>>): Record<string, number> {
  const o: Record<string, number> = {}; for (const [k, p] of [['top', 't'], ['bottom', 'b'], ['hair', 'h']] as const) { const c = wear[k], s = seen[k]; const v = c ? rgb(c) : [0, 0, 0]; o[p + 'r'] = v[0] / 255; o[p + 'g'] = v[1] / 255; o[p + 'b'] = v[2] / 255; o[p + 'l'] = c && s ? lum(s) / 255 : -1; } return o;
}

// ---- colours
export const TONES: Record<Tone, { good: string[]; less: string[]; metal: string; strap: string; shoes: string }> = {
  Cool: { good: ['#1c2f5e', '#7a1f3d', '#0f6b57', '#3d3f46', '#ffffff', '#5b3f8c'], less: ['#d99a2b', '#e8743b', '#b5b03c'], metal: 'Silver or steel', strap: 'Black or steel strap', shoes: 'Black, grey, white' },
  Warm: { good: ['#b4532a', '#7b6a2d', '#8c2f2f', '#f1e2c4', '#2f5d50', '#d99a2b'], less: ['#b9c7de', '#c96fa8', '#8e97a3'], metal: 'Gold or brass', strap: 'Brown leather strap', shoes: 'Brown, tan' },
  Neutral: { good: ['#2f6f73', '#a94a4f', '#394a6d', '#e9ded0', '#5f6b4a', '#8a5a7a'], less: ['#e3ef3a', '#ff5ec4', '#ff8a1f'], metal: 'Silver, gold or rose gold', strap: 'Any plain strap', shoes: 'White, brown, black' } };
export const HAIR_COLOURS: Record<string, string> = { '#17130f': 'Natural black', '#3b2418': 'Dark brown', '#5a1f2a': 'Burgundy', '#7a4526': 'Chestnut', '#9a5a2c': 'Copper' };
export const BOTTOMS: [string, string][] = [['#26304a', 'navy trousers'], ['#e9ded0', 'cream chinos'], ['#4a4d55', 'grey trousers'], ['#2f3f63', 'blue jeans'], ['#fbf6ea', 'white trousers'], ['#5c4030', 'brown trousers']];
export type Match = 'very good' | 'good' | 'fine' | 'better away from the face';
export function matchOf(c: RGB, tone: Tone): Match { const g = Math.min(...TONES[tone].good.map(x => far(c, rgb(x)))), b = Math.min(...TONES[tone].less.map(x => far(c, rgb(x)))); return g < 14 ? 'very good' : g < 26 && g < b ? 'good' : b < 18 ? 'better away from the face' : 'fine'; }
const goes = (top: RGB) => (lum(top) < 110 ? [1, 2, 4] : [0, 3, 5]);
export const pairsFor = (top: string) => goes(rgb(top)).map(i => BOTTOMS[i]);

// ---- the week
export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']; const DOES = ['Work', 'Work', 'Easy', 'Work', 'Temple or family', 'Outing', 'Rest'];
const TOPS: Record<Who, string[]> = { Men: ['Shirt', 'Polo', 'Tee', 'Shirt', 'Kurta', 'Overshirt', 'Tee'], Women: ['Kurti', 'Shirt', 'Saree', 'Kurti', 'Saree', 'Top', 'Tee'] };
export type Day = { day: string; does: string; top: string; topName: string; bottom: string; bottomName: string };
export const weekNo = (ms: number) => Math.floor((ms + 19_800_000 - 4 * 86_400_000) / (7 * 86_400_000));      // a new plan each Monday in India
export function weekOf(tone: Tone, who: Who, shift: number): Day[] {
  const g = TONES[tone].good; return DAYS.map((day, i) => { const top = g[(i + shift) % 6], b = BOTTOMS[goes(rgb(top))[(i + shift) % 3]], saree = TOPS[who][i] === 'Saree'; return { day, does: DOES[i], top, topName: TOPS[who][i], bottom: saree ? top : b[0], bottomName: saree ? 'matching blouse' : b[1] }; });
}
export type Kind = 'shirt' | 'kurta' | 'kurti' | 'saree';
export const OCCASIONS: Record<string, Record<Who, [Kind, string][]>> = {
  Work: { Men: [['shirt', 'Shirt, trousers'], ['shirt', 'Polo, chinos'], ['kurta', 'Short kurta']], Women: [['kurti', 'Kurti, trousers'], ['shirt', 'Shirt, trousers'], ['saree', 'Cotton saree']] },
  Festival: { Men: [['kurta', 'Kurta, dhoti or pyjama'], ['kurta', 'Silk kurta'], ['shirt', 'Shirt, jeans']], Women: [['saree', 'Silk saree'], ['kurti', 'Long kurti'], ['kurti', 'Salwar suit']] },
  Wedding: { Men: [['kurta', 'Silk kurta set'], ['shirt', 'Suit colours'], ['kurta', 'Long kurta']], Women: [['saree', 'Silk saree'], ['saree', 'Light saree'], ['kurti', 'Anarkali']] },
  Trip: { Men: [['shirt', 'Tee, jeans'], ['shirt', 'Overshirt'], ['shirt', 'Hoodie']], Women: [['shirt', 'Tee, jeans'], ['kurti', 'Short kurti'], ['shirt', 'Hoodie']] } };
const dot = (x: number, y: number, r: number, fill: string, ry = r): Op => ({ t: 'path', d: `M${x - r} ${y} a${r} ${ry} 0 1 0 ${r * 2} 0 a${r} ${ry} 0 1 0 ${-r * 2} 0 Z`, fill });
const P = (d: string, fill: string): Op => ({ t: 'path', d, fill });
/** A small drawing (100 by 170) of clothes in two colours. It is a drawing, never the person. */
export function outfit(kind: Kind, t: string, b: string): Op[] {
  const sk = '#9a6544', hr = '#1d1a1c', gold = '#c9962f', body: Op[] = kind === 'saree' ? [P('M36 40h28l4 34H32z', b), P('M33 72h34l9 86H25z', t), P('M62 39 34 78l4 12 32-40z', gold), P('M62 42 36 79l3 8 30-38z', t), P('M26 150h49l1 8H25z', gold)]
    : kind === 'kurti' ? [P('M36 40h28l10 74H26z', t), P('M38 112h10v44H38zM52 112h10v44H52z', b), P('M49 40h2v24h-2z', gold)] : kind === 'kurta' ? [P('M34 104h32l3 54H31z', b), P('M34 40h32l5 66H29z', t), P('M49 40h2v22h-2z', gold)]
    : [P('M33 86h34l-2 72H53l-3-52-3 52H35z', b), P('M34 40h32l3 48H31z', t), P('M49.5 40h1v46h-1z', '#00000033')];
  const arm = kind === 'saree' ? b : t; return [dot(50, 163, 26, '#0e183822', 4), P('M39 28V22q0-15 11-15t11 15v6z', hr), dot(50, 24, 10, sk), P('M40 20q10-9 20 0l-1-7q-9-8-18 0z', hr), P('M46 32h8v9h-8z', '#86553a'), ...body, P('M34 41 24 84l6 2 9-34zM66 41l10 43-6 2-9-34z', arm), dot(27, 88, 4, sk), dot(73, 88, 4, sk)];
}

// ---- hair
export const FACES: Face[] = ['Oval', 'Round', 'Square', 'Long', 'Heart']; export const HAIR_TYPES = ['Straight', 'Wavy', 'Curly', 'Thin'] as const; export type HairType = typeof HAIR_TYPES[number];
const CUT: Record<Face, [men: string, beard: string, glasses: string, women: string]> = {
  Oval: ['Most cuts work: side part or textured top.', 'Light stubble or a short, even beard.', 'Rectangle or round frames.', 'Most lengths work: try long layers.'], Round: ['More height on top, shorter at the sides.', 'Beard a little longer at the chin.', 'Rectangle or square frames.', 'Layers below the chin, side part.'],
  Square: ['Soft texture on top, not too flat.', 'Short, rounded beard.', 'Round or oval frames.', 'Soft waves near the jaw.'], Long: ['Keep some width at the sides, less height on top.', 'Short beard, fuller at the sides.', 'Deep, wide frames.', 'Shoulder length with soft volume at the sides.'],
  Heart: ['Side part, medium length at the sides.', 'Fuller beard along the jaw.', 'Light or rimless frames.', 'Chin length or waves at the ends.'] };
const TYPE: Record<HairType, string> = { Straight: 'Straight hair: ask for texture, use a little matte cream.', Wavy: 'Wavy hair: let it dry by itself and cut in soft layers.', Curly: 'Curly hair: shape it, do not thin it. Use a wide comb.', Thin: 'Thin hair: shorter looks fuller. Avoid heavy oil before a photo.' };
export const hairLines = (f: Face, w: Who, h: HairType) => [w === 'Women' ? CUT[f][3] : CUT[f][0], TYPE[h], ...(w === 'Women' ? [] : [CUT[f][1]]), CUT[f][2]];
const STYLES: Record<Who, [string, string][]> = {
  Men: [['Side part', 'M24 46q-4-32 26-34 34 0 27 35-3-14-12-20-18 6-32 2-7 6-9 17z'], ['Textured crop', 'M24 44q-2-26 10-30l4 5 5-9 6 8 7-9 5 9 8-4q10 8 7 30-3-12-8-16-18 4-36 0-5 5-8 16z'], ['Short fade', 'M28 40q0-24 22-25 23 1 22 25-3-9-7-12-15-4-30 0-4 3-7 12z'], ['Medium waves', 'M22 60q-8-44 28-48 36 4 28 48-5-4-5-18-4-12-14-15-14 8-28 8-4 6-4 14 0 8-5 11z']],
  Women: [['Long layers', 'M18 98q-6-84 32-86 38 2 32 86l-12 4q4-40-2-58-12-4-18-12-8 10-20 14-4 20 0 56z'], ['Chin bob', 'M22 70q-8-56 28-58 36 2 28 58l-9 4q3-22-1-34-12-3-18-12-8 10-18 13-4 14-1 33z'], ['Low bun', 'M24 48q-4-34 26-36 30 2 26 36-4-12-12-18-14 2-28 0-8 6-12 18zM74 60a11 11 0 1 1 .1 0z'], ['Side braid', 'M24 50q-4-36 26-38 32 2 28 40 4 20-2 30 5 10-3 20l-7-4q6-30 0-56-14-2-18-12-8 10-18 12-4 4-6 8z']] };
const FIRST: Record<Face, number[]> = { Oval: [0, 1, 2, 3], Round: [1, 0, 2, 3], Square: [3, 1, 0, 2], Long: [0, 3, 1, 2], Heart: [0, 3, 1, 2] };
/** Four drawn styles (100 by 108), the first one to try first. */
export const hairStyles = (f: Face, w: Who, hair: string, skin: string): { name: string; ops: Op[] }[] => FIRST[f].map(i => ({ name: STYLES[w][i][0], ops: [P('M40 78h20v20q20 2 24 10H16q4-8 24-10z', skin), dot(50, 52, { Round: 27, Square: 26, Long: 22, Heart: 25, Oval: 24 }[f], skin, f === 'Long' ? 36 : 31), P(STYLES[w][i][1], hair), dot(41.5, 52, 2.5, '#1a1414'), dot(58.5, 52, 2.5, '#1a1414'), P('M43 67q7 5 14 0q-7 8-14 0z', '#7a3b30')] }));

// ---- sizes: only from what the person types
export type Fit = 'Slim' | 'Regular' | 'Relaxed'; const num = (s: string) => { const v = Number(String(s).replace(',', '.')); return Number.isFinite(v) ? v : 0; };
export function sizes(ht: string, wt: string, fit: Fit, who: Who): [string, string][] | null {
  const H = num(ht), W = num(wt); if (H < 120 || H > 220 || W < 30 || W > 200) return null; const chest = (52 + 0.65 * W - 0.18 * (H - 170)) / 2.54, g = Math.round((chest + { Slim: 2, Regular: 4, Relaxed: 6 }[fit]) / 2) * 2, inch = (x: number) => `${Math.round(x / 2.54)} in`;
  return [['Shirt or kurta size', `about ${g} (${g <= 38 ? 'S' : g <= 40 ? 'M' : g <= 42 ? 'L' : g <= 44 ? 'XL' : g <= 46 ? 'XXL' : '3XL or more'})`], [who === 'Women' ? 'Kurti to the knee' : 'Kurta to the knee', inch(H * 0.54)], [who === 'Women' ? 'Saree petticoat length' : 'Waist to floor', inch(H * 0.6)], ['Trouser inside leg', inch(H * 0.45)],
    ['Length tip', H < 163 ? 'A shorter kurta or top, one colour from top to bottom' : H > 178 ? 'A longer kurta; two colours work well' : 'Any length works; start at the knee']];
}

// ---- season, place and state, in the staff's words
export type Texts = { parts: Record<string, boolean>; seasons: Record<string, { name: string; wear: string; shoes: string; carry: string }>; places: Record<string, { name: string; wear: string; watch: string; safety: string }>; months: Record<string, string>; local: Record<string, { men: string; women: string }> };
export const stateCode = (c: string | null | undefined) => (c === 'TS' ? 'TG' : c === 'OR' ? 'OD' : c || '');      // a profile's codes for Telangana and Odisha are not the map's
export const profileCode = (c: string) => (c === 'TG' ? 'TS' : c === 'OD' ? 'OR' : c);
export const seasonOf = (t: Texts, state: string, month: number): string => ({ h: 'hot', r: 'rainy', c: 'cold', m: 'mild' } as Record<string, string>)[(t.months[state] ?? t.months.IN ?? '')[month - 1]] ?? 'mild';
export function wearLines(t: Texts, season: string, place: string, state: string, who: Who, tone: Tone): [string, string][] {
  const s = t.seasons[season], p = t.places[place], m = TONES[tone]; if (!s || !p) return []; const l = t.parts.local !== false ? t.local[state]?.[who === 'Men' ? 'men' : 'women'] : '';
  return ([['Clothes', `${s.wear} ${p.wear}`], ...(l ? [['Local dress', l]] : []), ['Shoes', `${s.shoes} Colours: ${m.shoes.toLowerCase()}.`], ['Watch', `${p.watch} ${m.strap}.`], ['Jewellery', `${m.metal} tone.`], ['Carry', s.carry], ['Safety', p.safety]] as [string, string][]).filter(x => x[1].trim());
}

// ---- the page to keep (A4): height, weight and sizes are never on it
export const PAGE = { w: 420, h: 594 }, PAGE_PX = { width: 1260, height: 1782 };
export type PageIn = { photo: boolean; tone: Tone; week: Day[] | null; lines: [string, string][]; hair: string[]; when: string; words: { title: string; good: string; less: string; week: string; hair: string } };
export function pageOps(a: PageIn): Op[] {
  const ink = '#0E1838', soft = '#5B6480', o: Op[] = [{ t: 'rect', x: 0, y: 0, w: PAGE.w, h: PAGE.h, fill: '#FFFFFF' }], tx = (x: number, y: number, size: number, text: string, weight: '400' | '700' | '800' = '400', fill = ink) => o.push({ t: 'text', x, y, size, text, weight, fill });
  const para = (x: number, y: number, size: number, text: string, wide: number, max: number) => { const L = cardLines(text, Math.floor(wide / (size * 0.52)), max); L.forEach((l, i) => tx(x, y + i * size * 1.35, size, l)); return y + L.length * size * 1.35; };
  tx(24, 40, 22, a.words.title, '800'); tx(24, 56, 10, a.when, '400', soft); let x = 24; if (a.photo) { o.push({ t: 'photo', x: 24, y: 70, w: 130, h: 168, top: true }); x = 172; }
  tx(x, 82, 11, a.words.good, '700'); TONES[a.tone].good.forEach((c, i) => { o.push({ t: 'rect', x: x + i * 36, y: 90, w: 31, h: 31, r: 7, fill: '#C9CEE0' }, { t: 'rect', x: x + i * 36 + 1, y: 91, w: 29, h: 29, r: 6, fill: c }); });
  tx(x, 142, 11, a.words.less, '700'); TONES[a.tone].less.forEach((c, i) => { o.push({ t: 'rect', x: x + i * 36, y: 150, w: 22, h: 22, r: 5, fill: c }); });
  let y = a.photo ? 294 : 200; if (a.hair.length && a.photo) { tx(x, 192, 11, a.words.hair, '700'); let q = 205; for (const h of a.hair.slice(0, 3)) q = para(x, q, 8.5, h, PAGE.w - x - 20, 2) + 2; }
  if (a.week) { tx(24, y, 13, a.words.week, '700'); y += 10; a.week.forEach((d, i) => { const X = 24 + i * 53.5; o.push({ t: 'rect', x: X, y, w: 48, h: 30, r: 5, fill: '#C9CEE0' }, { t: 'rect', x: X + 0.7, y: y + 0.7, w: 46.6, h: 28.6, r: 4.5, fill: d.top }, { t: 'rect', x: X, y: y + 33, w: 48, h: 18, r: 5, fill: '#C9CEE0' }, { t: 'rect', x: X + 0.7, y: y + 33.7, w: 46.6, h: 16.6, r: 4.5, fill: d.bottom }); tx(X, y + 63, 9, d.day, '700'); cardLines(`${d.topName}, ${colourName(rgb(d.top)).toLowerCase()}`, 12, 2).forEach((l, n) => tx(X, y + 74 + n * 9, 7.5, l, '400', soft)); }); y += 108; }
  for (const [k, v] of a.lines) { if (y > PAGE.h - 34) break; tx(24, y, 10, k, '700'); y = Math.max(y + 14, para(112, y, 10, v, PAGE.w - 136, 3)) + 5; } return o;
}
