// Writing with a finger (features.handWrite): from the lines of one letter to the letter. The same sums as the script that measured the fonts (see writeData.ts): the ink is set on a small grid, the direction of its edges is
// counted in 64 fields, and two small tables say which letter looks like that. All on the phone. Pure, tested in test/write.test.ts.
import type { Script } from './writeData';
const G = 48, F = 8;
export type Pt = { x: number; y: number };

function mirror(i: number, n: number): number { while (i < 0 || i >= n) i = i < 0 ? -i : 2 * n - 2 - i; return i; }
const bell = (s: number, r: number): number[] => { const k = Array.from({ length: 2 * r + 1 }, (_, i) => Math.exp(-((i - r) ** 2) / (2 * s * s))), t = k.reduce((a, b) => a + b, 0); return k.map(x => x / t); };
const SOFT = bell(1, 2), WIDE = bell(3, 12);
function blur(a: Float32Array, k: number[]): Float32Array {
  const r = (k.length - 1) / 2, b = new Float32Array(G * G), c = new Float32Array(G * G);
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { let s = 0; for (let i = -r; i <= r; i++) s += k[i + r]! * a[y * G + mirror(x + i, G)]!; b[y * G + x] = s; }
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { let s = 0; for (let i = -r; i <= r; i++) s += k[i + r]! * b[mirror(y + i, G) * G + x]!; c[y * G + x] = s; }
  return c;
}
/** 256 numbers for the points of the ink; x, y, x, y, … */
export function shapeOf(p: number[]): Float32Array {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity; for (let i = 0; i < p.length; i += 2) { x0 = Math.min(x0, p[i]!); x1 = Math.max(x1, p[i]!); y0 = Math.min(y0, p[i + 1]!); y1 = Math.max(y1, p[i + 1]!); }
  const w = Math.max(x1 - x0, 1), h = Math.max(y1 - y0, 1), m = Math.max(w, h), k = (G - 9) / m, ax = (m / w) ** 0.35, ay = (m / h) ** 0.35, ink = new Uint8Array(G * G), cell = (v: number) => Math.max(0, Math.min(G - 1, Math.round(v)));
  for (let i = 0; i < p.length; i += 2) ink[cell((p[i + 1]! - (y0 + y1) / 2) * k * ay + G / 2 - 0.5) * G + cell((p[i]! - (x0 + x1) / 2) * k * ax + G / 2 - 0.5)] = 1;
  const fat = new Float32Array(G * G); for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) if (ink[y * G + x]) for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) if (y + b >= 0 && y + b < G && x + a >= 0 && x + a < G) fat[(y + b) * G + x + a] = 1;
  const im = blur(fat, SOFT), at = (x: number, y: number) => im[mirror(y, G) * G + mirror(x, G)]!, way = [0, 1, 2, 3].map(() => new Float32Array(G * G));
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
    const gx = at(x + 1, y - 1) + 2 * at(x + 1, y) + at(x + 1, y + 1) - at(x - 1, y - 1) - 2 * at(x - 1, y) - at(x - 1, y + 1), gy = at(x - 1, y + 1) + 2 * at(x, y + 1) + at(x + 1, y + 1) - at(x - 1, y - 1) - 2 * at(x, y - 1) - at(x + 1, y - 1), mag = Math.hypot(gx, gy); if (mag < 1e-6) continue;
    const an = ((Math.atan2(gy, gx) + 2 * Math.PI) % Math.PI) / (Math.PI / 4), i = Math.floor(an), t = an - i; way[i % 4]![y * G + x]! += mag * (1 - t); way[(i + 1) % 4]![y * G + x]! += mag * t;
  }
  const out = new Float32Array(4 * F * F), q = G / F; let sum = 0;
  way.forEach((a, d) => { const b = blur(a, WIDE); for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) out[d * F * F + Math.floor(y / q) * F + Math.floor(x / q)]! += b[y * G + x]! / (q * q); });
  for (let i = 0; i < out.length; i++) { out[i] = Math.sqrt(out[i]!); sum += out[i]! ** 2; } const n = Math.sqrt(sum) + 1e-6; return out.map(v => v / n);
}

const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
export function bytes(s: string): Int8Array { const c = s.replace(/=+$/, ''), out = new Int8Array(Math.floor((c.length * 3) / 4)); let v = 0, b = 0, n = 0; for (const x of c) { v = (v << 6) | ABC.indexOf(x); b += 6; if (b >= 8) { b -= 8; out[n++] = (v >> b) & 255; v &= (1 << b) - 1; } } return out; }
type Tables = { a: Int8Array; b: Int8Array }; const kept = new WeakMap<Script, Tables>();
/** The letters it looks like, the likeliest first, with how sure (0 to 1). */
export function guess(s: Script, ink: number[], most = 6): { c: string; p: number }[] {
  if (ink.length < 6) return []; let t = kept.get(s); if (!t) kept.set(s, (t = { a: bytes(s.a), b: bytes(s.b) })); const x = shapeOf(ink), H = s.ba.length, N = s.letters.length, h = new Float32Array(H), z = new Float32Array(N);
  for (let j = 0; j < H; j++) { let v = s.ba[j]!; for (let i = 0; i < x.length; i++) v += x[i]! * t.a[i * H + j]! * s.sa; h[j] = Math.max(0, v); }
  for (let j = 0; j < N; j++) { let v = s.bb[j]!; for (let i = 0; i < H; i++) v += h[i]! * t.b[i * N + j]! * s.sb; z[j] = v; }
  const top = Math.max(...z), e = Array.from(z, v => Math.exp(v - top)), sum = e.reduce((a, b) => a + b, 0), by = new Map<string, number>(); e.forEach((v, i) => by.set(s.letters[i]!, (by.get(s.letters[i]!) ?? 0) + v / sum));      // A and a are one letter with two shapes
  return [...by].map(([c, p]) => ({ c, p })).sort((a, b) => b.p - a.p).slice(0, most);
}
/** The lines of the finger as close points, as the fonts were measured. A tap alone is no letter. */
export function inkOf(lines: Pt[][]): number[] {
  const all = lines.flat(); if (all.length < 3) return []; const xs = all.map(p => p.x), ys = all.map(p => p.y), m = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)); if (m < 14) return []; const step = m / 96, out: number[] = [];
  for (const l of lines) for (let i = 0; i < l.length; i++) { const b = l[i]!, a = l[Math.max(0, i - 1)]!, n = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / step)); for (let j = i ? 1 : n; j <= n; j++) out.push(a.x + ((b.x - a.x) * j) / n, a.y + ((b.y - a.y) * j) / n); } return out;
}

/** The dot that may follow a vowel sign (am): it is added behind, the others take each other's place. */
const DOTS = '\u0902\u0982\u0a82\u0c02\u0c82\u0d02', low = (c: string) => c.codePointAt(0)! & 0x7f;
const takes = (l: string, sign: string): boolean => { const n = low(l); return l.codePointAt(0)! > 0x900 && ((n >= 0x15 && n <= 0x39) || (n >= 0x58 && n <= 0x5f) || (DOTS.includes(sign) && n >= 5 && n <= 0x14)); };
/** The text is a list of letters, each with what was added to it, so that "delete" takes one of them. A new sign takes the place of the old one; null when this letter takes no such sign. */
export function withSign(l: string | undefined, sign: string, signs: string[]): string | null {
  if (!l || !takes(l, sign)) return null; const ends = (x: string, dot: boolean) => signs.some(s => DOTS.includes(s) === dot && x.length > s.length && x.endsWith(s)), cut = ends(l, true) ? l.slice(0, -1) : l;
  if (DOTS.includes(sign)) return (cut.length > 1 && low(cut.slice(-1)) === 0x4d ? cut.slice(0, -1) : cut) + sign; return (ends(cut, false) ? cut.slice(0, -1) : cut) + sign;
}
/** Zero and one are drawn like o and l: they stand behind them. */
export const alike = (c: string[]): string[] => c.flatMap(x => (x === 'o' ? ['o', '0'] : x === 'l' ? ['l', '1'] : [x]));
export const SCRIPT_OF: Record<string, string> = { en: 'en', ta: 'ta', hi: 'hi', mr: 'hi', ne: 'hi', te: 'te', kn: 'kn', ml: 'ml', bn: 'bn', as: 'bn', gu: 'gu' };
