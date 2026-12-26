// The round Loop code (features.loopCode, OFF): a friend code of up to eight letters as five rings. Pure (test/friendParts.test.ts).
// Ten bytes (length, eight letters, a check) are a curve; 30 points of that curve are drawn, eight bits each. Any ten clean points give the curve back,
// so up to two thirds of the code may be covered. `readLoop` finds the code in a photo by itself: its middle, its size and how it is turned.
import { chance } from './crumbs';
const EXP = new Uint8Array(512), LOG = new Uint8Array(256);
{ let x = 1; for (let i = 0; i < 255; i++) { EXP[i] = EXP[i + 255] = x; LOG[x] = i; x = (x << 1) ^ (x & 128 ? 0x11d : 0); } }
const mul = (a: number, b: number) => (a && b ? EXP[LOG[a] + LOG[b]] : 0);
const curve = (P: number[], x: number) => { let s = 0; for (let i = P.length - 1; i >= 0; i--) s = mul(s, x) ^ P[i]; return s; };
const check = (B: number[]) => { let c = 0x5a; for (const b of B) { c ^= b; for (let i = 0; i < 8; i++) c = c & 128 ? ((c << 1) ^ 0x07) & 255 : c << 1; } return c; };
export const POINTS = 30, NEED = 10, BITS = POINTS * 8, RINGS = 5, AROUND = 48, R0 = 46, STEP = 10.5, LINE = 6.6, DOT = 99, DISC = 104;
const MASK = Array.from({ length: POINTS }, (_, i) => Math.floor(chance(i, 77) * 256));
/** 240 bits for up to eight plain letters or digits. */
export function codeBits(name: string): number[] {
  const B = [...name].map(c => c.charCodeAt(0)).filter(c => c > 32 && c < 127).slice(0, 8), D = [B.length, ...B]; while (D.length < 9) D.push(0); D.push(check(D));
  return MASK.flatMap((m, i) => { const v = curve(D, i + 1) ^ m; return Array.from({ length: 8 }, (_, k) => (v >> (7 - k)) & 1); });
}
/** `on`: 1 drawn, 0 empty, -1 can't be seen. null: not a code, or too covered. `need`: how many clean points it asks for. */
export function codeRead(on: ArrayLike<number>, need = NEED): string | null {
  const G: [number, number][] = [];
  for (let i = 0; i < POINTS; i++) { let v = 0, ok = true; for (let k = 0; k < 8; k++) { const b = on[i * 8 + k]; if (b < 0) { ok = false; break; } v = (v << 1) | b; } if (ok) G.push([i + 1, v ^ MASK[i]]); }
  if (G.length < Math.max(NEED, need)) return null;
  const M = G.slice(0, NEED).map(([x, y]) => { const r = [1]; for (let k = 1; k < NEED; k++) r.push(mul(r[k - 1], x)); return [...r, y]; });
  for (let c = 0; c < NEED; c++) {
    const p = M.findIndex((r, i) => i >= c && r[c]); if (p < 0) return null; [M[c], M[p]] = [M[p], M[c]]; const v = EXP[255 - LOG[M[c][c]]]; M[c] = M[c].map(a => mul(a, v));
    for (let r = 0; r < NEED; r++) if (r !== c && M[r][c]) { const f = M[r][c]; M[r] = M[r].map((a, k) => a ^ mul(f, M[c][k])); }
  }
  const D = M.map(r => r[NEED]); if (!D[0] || D[0] > 8 || check(D.slice(0, 9)) !== D[9] || G.some(([x, y]) => curve(D, x) !== y)) return null;
  const s = String.fromCharCode(...D.slice(1, 1 + D[0])); return /^[\x21-\x7e]+$/.test(s) ? s : null;
}
const angle = (i: number) => (((i % AROUND) + 0.5) / AROUND) * Math.PI * 2 - Math.PI / 2;
export const place = (i: number): [number, number] => { const r = R0 + Math.floor(i / AROUND) * STEP, a = angle(i); return [Math.cos(a) * r, Math.sin(a) * r]; };
/** The drawn lines round 0,0: neighbours on a ring run together. Line width LINE, round ends. */
export function codePath(bits: number[]): string {
  const out: string[] = [], f = (v: number) => v.toFixed(2);
  for (let r = 0; r < RINGS; r++) {
    const R = R0 + r * STEP, on = (i: number) => bits[r * AROUND + (((i % AROUND) + AROUND) % AROUND)]; let s = 0; while (s < AROUND && on(s - 1) && on(s)) s++;
    for (let i = s; i < s + AROUND;) { if (!on(i)) { i++; continue; } let j = i; while (on(j + 1) && j < i + AROUND - 1) j++; const a = angle(i) + Math.floor(i / AROUND) * Math.PI * 2, b = a + ((j - i) / AROUND) * Math.PI * 2 + 0.008, m = (a + b) / 2;
      const p = (q: number) => `${f(Math.cos(q) * R)} ${f(Math.sin(q) * R)}`; out.push(`M${p(a - 0.004)}A${R} ${R} 0 0 1 ${p(m)}A${R} ${R} 0 0 1 ${p(b)}`); i = j + 1; }
  }
  return out.join('');
}
export type Look = { cx: number; cy: number; s: number };
// Where to look round the middle: ten dots on each of n spokes, five in the white between the rings and five on them. Worked out once: a phone reads many frames.
const spokes = (n: number) => { const X = new Float32Array(n * 10), Y = new Float32Array(n * 10); const r = [0.5, 1.5, 2.5, 3.5].map(k => R0 + k * STEP).concat(94.5, [0, 1, 2, 3, 4].map(k => R0 + k * STEP)); for (let k = 0; k < n; k++) for (let q = 0; q < 10; q++) { const a = (k / n) * Math.PI * 2 + 0.03 + (q % 5) * 0.21; X[k * 10 + q] = Math.cos(a) * r[q]; Y[k * 10 + q] = Math.sin(a) * r[q]; } return { n, X, Y }; };
const FEW = spokes(8), SOME = spokes(20), MANY = spokes(48);
/** The code in a photo of w by h, brightness 0 to 255, top row first. It should fill most of the middle square. `cover`: the share (0 to 0.6) that may be hidden. */
export function readLoop(g: ArrayLike<number>, w: number, h: number, cover = 0.6): string | null {
  const side = Math.min(w, h), at = (x: number, y: number) => { const a = Math.round(x), b = Math.round(y); return a < 0 || b < 0 || a >= w || b >= h ? 128 : g[b * w + a]; };
  const need = Math.max(NEED, Math.ceil(POINTS * (1 - Math.max(0, Math.min(0.66, cover)))));
  // white between the rings, darker on them: highest when the middle and the size are right, however the code is turned
  const fit = (cx: number, cy: number, s: number, t: typeof FEW) => { let v = 0; const { X, Y } = t, all = t.n * 10; for (let i = 0; i < all; i++) { const a = (cx + X[i] * s + 0.5) | 0, b = (cy + Y[i] * s + 0.5) | 0, c = a < 0 || b < 0 || a >= w || b >= h ? 128 : g[b * w + a]; if (i % 10 < 5) v += c; else v -= c; } return v / (t.n * 5); };
  const s0 = (side * 0.42) / DISC, best: (Look & { v: number })[] = [], near = side * 0.1, step = Math.max(1.5, 2.8 * s0), keep = (o: Look & { v: number }, most: number) => { if (best.length === most && o.v <= best[most - 1].v) return; let i = best.length; while (i && best[i - 1].v < o.v) i--; best.splice(i, 0, o); if (best.length > most) best.pop(); };
  for (let s = s0 * 0.7; s < s0 * 1.2; s *= 1.045) for (let y = -near; y <= near; y += step) for (let x = -near; x <= near; x += step) { const cx = w / 2 + x, cy = h / 2 + y; keep({ cx, cy, s, v: fit(cx, cy, s, FEW) }, 24); }
  const first = best.splice(0).map(b => ({ ...b, v: fit(b.cx, b.cy, b.s, MANY) })); for (const b of first) keep(b, 4);
  for (const b of best) {
    if (b.v < 8) break; let o: Look & { v: number } = { ...b, v: fit(b.cx, b.cy, b.s, SOME) };
    for (let d = step * 0.6; d > 0.25; d *= 0.55) { const t = d < 0.7 ? MANY : SOME; o.v = fit(o.cx, o.cy, o.s, t); for (let go = true, k = 0; go && k < 6; k++) { go = false; for (const [x, y, z] of [[d, 0, 0], [-d, 0, 0], [0, d, 0], [0, -d, 0], [0, 0, d / 70], [0, 0, -d / 70]]) { const c = { cx: o.cx + x, cy: o.cy + y, s: o.s * (1 + z) }, v = fit(c.cx, c.cy, c.s, t); if (v > o.v) { o = { ...c, v }; go = true; } } } }
    if (o.v < 14) continue; const text = turned(at, o, need); if (text) return text;
  }
  return null;
}
function turned(at: (x: number, y: number) => number, o: Look, need: number): string | null {
  const N = 240, mark = new Float32Array(N); for (let k = 0; k < N; k++) { const a = (k / N) * Math.PI * 2, c = Math.cos(a) * o.s, d = Math.sin(a) * o.s; mark[k] = (at(o.cx + c * (DOT - 1.5), o.cy + d * (DOT - 1.5)) + at(o.cx + c * DOT, o.cy + d * DOT) + at(o.cx + c * (DOT + 1.5), o.cy + d * (DOT + 1.5))) / 3; }
  const soft = (k: number) => mark[(k + N - 1) % N] + 2 * mark[k % N] + mark[(k + 1) % N], order = Array.from({ length: N }, (_, k) => k).sort((a, b) => soft(a) - soft(b)), tries: number[] = [];
  for (const k of order) { if (tries.length >= 5) break; if (tries.every(q => Math.min(Math.abs(q - k), N - Math.abs(q - k)) > 5)) tries.push(k); }
  tries.push((N * 3) / 4);      // the dot is covered: upright, as people hold it
  const all: number[] = []; for (let i = 0; i < BITS; i += 3) { const [x, y] = place(i); all.push(at(o.cx + x * o.s, o.cy + y * o.s)); } all.sort((a, b) => a - b); const dark = all[Math.floor(all.length * 0.12)], light = all[Math.floor(all.length * 0.9)], span = light - dark; if (span < 30) return null;
  const v = new Float32Array(BITS);
  for (const k of tries) for (const more of [0, -0.022, 0.022, -0.045, 0.045]) {
    const t = (k / N) * Math.PI * 2 + Math.PI / 2 + more, c = Math.cos(t) * o.s, d = Math.sin(t) * o.s, e = 1.2;
    for (let i = 0; i < BITS; i++) { const [x, y] = place(i); let sum = 0; for (const [p, q] of [[0, 0], [e, 0], [-e, 0], [0, e], [0, -e]]) sum += at(o.cx + (x + p) * c - (y + q) * d, o.cy + (x + p) * d + (y + q) * c); v[i] = (sum / 5 - dark) / span; }
    const sure = Array.from({ length: POINTS }, (_, i) => { let m = 1; for (let b = 0; b < 8; b++) m = Math.min(m, Math.abs(v[i * 8 + b] - 0.5)); return m; }), rank = sure.map((_, i) => i).sort((a, b) => sure[b] - sure[a]);
    for (let n = POINTS; n >= need; n -= 2) { const on = new Int8Array(BITS).fill(-1); for (const i of rank.slice(0, n)) if (sure[i] > 0.06) for (let b = 0; b < 8; b++) on[i * 8 + b] = v[i * 8 + b] < 0.5 ? 1 : 0; const s = codeRead(on, Math.min(n, need)); if (s) return s; }
  }
  return null;
}
/** Brightness of a photo's colours (4 numbers a dot). */
export function greyOf(d: ArrayLike<number>, w: number, h: number): Uint8Array { const o = new Uint8Array(w * h); for (let i = 0; i < o.length; i++) o[i] = (d[i * 4] * 77 + d[i * 4 + 1] * 150 + d[i * 4 + 2] * 29) >> 8; return o; }
export const TINTS: Record<string, [string, string]> = { Coral: ['#FF5D5A', '#B3123F'], Ink: ['#E9E4F7', '#1C1330'], Lagoon: ['#19B8A6', '#053B3F'] };
export const dotOf = (tint: string) => (tint === 'Ink' ? '#FF3D6E' : TINTS[tint]?.[0] ?? '#FF5D5A');
