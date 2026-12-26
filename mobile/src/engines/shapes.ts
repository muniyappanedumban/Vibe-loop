// Clean shapes (features.doodleSnap, OFF; owner yes 26 Dec 2026): a rough finger line becomes the shape it was meant to be: a straight line, an arrow, a circle, a box, a triangle or a smooth curve.
// Worked out on the phone, nothing is sent. Pure (test/engines26c.test.ts). The three features that tell shapes apart are the hull's share of its smallest box, the biggest triangle's share of the hull, and how long the line is beside its hull.
import type { Pt } from '../lib/drawPath';

export const SNAPS = ['light', 'middle', 'strong'] as const;
export type Snap = typeof SNAPS[number];
export type ShapeKind = 'line' | 'arrow' | 'circle' | 'box' | 'triangle' | 'smooth' | 'same';
export type Shape = { kind: ShapeKind; pts: Pt[] };
/** How sure we must be. light changes only what is very clear, strong changes more. */
const NEED: Record<Snap, { line: number; box: number; tri: number; gap: number; smooth: number; level: number }> = {
  light: { line: 0.965, box: 0.9, tri: 0.82, gap: 0.14, smooth: 1, level: 5 }, middle: { line: 0.94, box: 0.865, tri: 0.76, gap: 0.2, smooth: 2, level: 8 }, strong: { line: 0.9, box: 0.845, tri: 0.71, gap: 0.28, smooth: 4, level: 12 } };

const far = (a: Pt, b: Pt) => Math.hypot(a[0] - b[0], a[1] - b[1]);
export const lengthOf = (p: Pt[]) => { let n = 0; for (let i = 1; i < p.length; i++) n += far(p[i], p[i - 1]); return n; };
/** `n` points at the same distance from each other along the line. */
export function evenly(p: Pt[], n: number): Pt[] {
  const all = lengthOf(p); if (!all || p.length < 2) return p.slice(); const gap = all / (n - 1), out: Pt[] = [p[0]]; let left = gap, at = p[0], i = 1;
  while (i < p.length && out.length < n - 1) { const d = far(at, p[i]); if (d >= left && d > 0) { const k = left / d; at = [at[0] + (p[i][0] - at[0]) * k, at[1] + (p[i][1] - at[1]) * k]; out.push(at); left = gap; } else { left -= d; at = p[i]; i++; } }
  while (out.length < n) out.push(p[p.length - 1]); return out;
}
/** The outer points of a cloud, in order. */
export function hullOf(p: Pt[]): Pt[] {
  const s = [...p].sort((a, b) => a[0] - b[0] || a[1] - b[1]), cross = (o: Pt, a: Pt, b: Pt) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (q: Pt[]) => { const o: Pt[] = []; for (const x of q) { while (o.length > 1 && cross(o[o.length - 2], o[o.length - 1], x) <= 0) o.pop(); o.push(x); } o.pop(); return o; };
  return [...half(s), ...half(s.reverse())];
}
const areaOf = (p: Pt[]) => { let a = 0; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; a += p[i][0] * q[1] - q[0] * p[i][1]; } return Math.abs(a) / 2; };
type Box = { c: Pt; w: number; h: number; turn: number };
/** The smallest box around the hull: one of its sides always lies on a side of the hull. */
function boxOf(h: Pt[]): Box {
  let best: Box | null = null;
  for (let i = 0; i < h.length; i++) {
    const q = h[(i + 1) % h.length], turn = Math.atan2(q[1] - h[i][1], q[0] - h[i][0]), c = Math.cos(turn), s = Math.sin(turn); let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const [x, y] of h) { const u = x * c + y * s, v = y * c - x * s; if (u < x0) x0 = u; if (u > x1) x1 = u; if (v < y0) y0 = v; if (v > y1) y1 = v; }
    const w = x1 - x0, k = y1 - y0; if (!best || w * k < best.w * best.h) { const u = (x0 + x1) / 2, v = (y0 + y1) / 2; best = { c: [u * c - v * s, u * s + v * c], w, h: k, turn }; }
  }
  return best!;
}
function biggestTriangle(h: Pt[]): { area: number; at: [Pt, Pt, Pt] } {
  let area = 0, at: [Pt, Pt, Pt] = [h[0], h[0], h[0]];
  for (let i = 0; i < h.length; i++) for (let j = i + 1; j < h.length; j++) for (let k = j + 1; k < h.length; k++) { const a = Math.abs((h[j][0] - h[i][0]) * (h[k][1] - h[i][1]) - (h[k][0] - h[i][0]) * (h[j][1] - h[i][1])) / 2; if (a > area) { area = a; at = [h[i], h[j], h[k]]; } }
  return { area, at };
}
const DEG = Math.PI / 180;
/** An angle that is nearly level, upright or half way between becomes exactly that. */
const level = (a: number, within: number, step = 45) => { const near = Math.round(a / (step * DEG)) * step * DEG; return Math.abs(a - near) <= within * DEG ? near : a; };
const spin = (c: Pt, u: number, v: number, turn: number): Pt => [c[0] + u * Math.cos(turn) - v * Math.sin(turn), c[1] + u * Math.sin(turn) + v * Math.cos(turn)];

/** How long the way is without the shaking: measured over a few points of the calmed line. */
const way = (p: Pt[], n = 13) => lengthOf(evenly(p.map((x, i) => { const a = p[Math.max(0, i - 2)], b = p[Math.max(0, i - 1)], c = p[Math.min(p.length - 1, i + 1)], d = p[Math.min(p.length - 1, i + 2)]; return [(a[0] + b[0] + x[0] + c[0] + d[0]) / 5, (a[1] + b[1] + x[1] + c[1] + d[1]) / 5] as Pt; }), n));
function straight(p: Pt[], n: typeof NEED[Snap]): Pt[] { const a = p[0], b = p[p.length - 1], d = far(a, b), t = level(Math.atan2(b[1] - a[1], b[0] - a[0]), n.level); return [a, [a[0] + d * Math.cos(t), a[1] + d * Math.sin(t)]]; }
/** A line that goes out straight and then turns back beside its own end: the head of an arrow, drawn without lifting the finger. */
function arrow(p: Pt[], n: typeof NEED[Snap], how: Snap): Pt[] | null {
  const out = p.map(x => far(p[0], x)), top = Math.max(...out); let tip = out.findIndex(d => d >= top * 0.955); while (tip < p.length - 1 && out[tip + 1] > out[tip]) tip++;      // the first time it is reached: the finger comes back there between the two barbs
  const len = far(p[0], p[tip]), rest = lengthOf(p.slice(tip)); if (tip < 6 || len / (way(p.slice(0, tip + 1), 9) || 1) < n.line - 0.02 || rest < len * 0.16 || rest > len * 1.9) return null;
  const ux = (p[tip][0] - p[0][0]) / len, uy = (p[tip][1] - p[0][1]) / len; let left = 0, right = 0, back = 0, most = 0, k = 0;
  for (const q of p.slice(tip + 1)) { const dx = q[0] - p[tip][0], dy = q[1] - p[tip][1], along = dx * ux + dy * uy, side = dy * ux - dx * uy; if (Math.hypot(dx, dy) > len * 0.62) return null; back += along; most = Math.max(most, Math.hypot(dx, dy)); left = Math.min(left, side); right = Math.max(right, side); k++; }
  if (!k || most < len * 0.07 || back / k > -most * 0.2) return null; const both = left < -len * 0.035 && right > len * 0.035; if (!both && how !== 'strong') return null;
  const [a, e] = straight([p[0], p[tip]], n), t = Math.atan2(e[1] - a[1], e[0] - a[0]), h = Math.max(0.035, Math.min(0.13, len * 0.24)); const barb = (s: number): Pt => [e[0] - h * Math.cos(t + s * 28 * DEG), e[1] - h * Math.sin(t + s * 28 * DEG)];
  return [a, e, barb(1), e, barb(-1)];
}
/** The same curve without the shaking of the finger. The two ends of an open line stay where they were put. */
function smooth(p: Pt[], times: number, closed: boolean): Pt[] {
  let q = evenly(p, 56); if (closed) q = q.slice(0, -1); const m = q.length;
  for (let t = 0; t < times; t++) q = q.map((x, i) => { if (!closed && (i === 0 || i === m - 1)) return x; const g = (d: number) => q[closed ? (i + d + m) % m : Math.max(0, Math.min(m - 1, i + d))]; const a = g(-2), b = g(-1), c = g(1), d = g(2); return [(a[0] + 4 * b[0] + 6 * x[0] + 4 * c[0] + d[0]) / 16, (a[1] + 4 * b[1] + 6 * x[1] + 4 * c[1] + d[1]) / 16] as Pt; });
  return closed ? [...q, q[0]] : q;
}
/** `ratio` is the height of the box beside its width: a circle must look round on the screen, not in the numbers. The points go in and come out between 0 and 1. */
export function tidy(raw: Pt[], ratio = 1, how: Snap = 'middle'): Shape {
  const same: Shape = { kind: 'same', pts: raw }, n = NEED[how]; if (raw.length < 4) return same; const real = raw.map(([x, y]) => [x, y * ratio] as Pt), all = lengthOf(real); if (all < 0.04) return same;
  const give = (kind: ShapeKind, pts: Pt[]): Shape => ({ kind, pts: pts.map(([x, y]) => [Math.max(0, Math.min(1, x)), Math.max(0, Math.min(1, y / ratio))] as Pt) }); const p = evenly(real, 64), ends = far(p[0], p[63]);
  if (ends / way(p) >= n.line) return give('line', straight(p, n));
  const hull = hullOf(p), A = areaOf(hull), wide = Math.max(...hull.flatMap(a => hull.map(b => far(a, b)))), round = lengthOf([...hull, hull[0]]); const closed = ends <= wide * n.gap + 0.004;
  if (!closed) { const a = arrow(p, n, how); return a ? give('arrow', a) : give('smooth', smooth(real, n.smooth, false)); }
  if (A < wide * wide * 0.03 || all > round * 1.32) return give('smooth', smooth(real, n.smooth, true));      // a flat loop, or a scribble that fills something in
  const box = boxOf(hull), full = A / (box.w * box.h), tri = biggestTriangle(hull); if (box.w < box.h) { [box.w, box.h] = [box.h, box.w]; box.turn += 90 * DEG; }
  if (tri.area / A >= n.tri) { const v = tri.at.map(x => [...x] as Pt); for (let i = 0; i < 3; i++) { const a = v[i], b = v[(i + 1) % 3]; if (Math.abs(a[1] - b[1]) < far(a, b) * Math.tan(n.level * DEG)) { a[1] = b[1] = (a[1] + b[1]) / 2; break; } } return give('triangle', [...v, v[0]]); }
  if (full >= n.box) {
    const turn = level(box.turn, n.level + 2, 90), sq = box.h / box.w > 0.86, w = (sq ? (box.w + box.h) / 2 : box.w) / 2, h = (sq ? (box.w + box.h) / 2 : box.h) / 2, c = [[-w, -h], [w, -h], [w, h], [-w, h]].map(([u, v]) => spin(box.c, u, v, turn)); return give('box', [...c, c[0]]);
  }
  if (full >= 0.68 && tri.area / A <= 0.56) {
    const ball = box.h / box.w > 0.8, a = (ball ? (box.w + box.h) / 2 : box.w) / 2, b = (ball ? (box.w + box.h) / 2 : box.h) / 2, turn = ball ? 0 : level(box.turn, n.level + 6, 90); return give('circle', Array.from({ length: 49 }, (_, i) => spin(box.c, a * Math.cos(i / 48 * 2 * Math.PI), b * Math.sin(i / 48 * 2 * Math.PI), turn)));
  }
  return give('smooth', smooth(real, n.smooth, true));
}
/** The line on its way to the shape, for a short moment of movement: t 0 = as it was drawn, 1 = the shape. A closed shape begins where the finger began and runs the same way round, so nothing twists. */
export function onTheWay(raw: Pt[], clean: Pt[], ratio = 1, n = 48): (t: number) => Pt[] {
  const tall = (p: Pt[]) => p.map(([x, y]) => [x, y * ratio] as Pt), a = evenly(tall(raw), n), c = evenly(tall(clean), n); let b = c;
  if (far(clean[0], clean[clean.length - 1]) < 1e-9 && clean.length > 2) { const ring = c.slice(0, -1), m = ring.length; let best = Infinity; for (const q of [ring, [...ring].reverse()]) for (let s = 0; s < m; s++) { let sum = 0; for (let i = 0; i < m; i += 3) sum += far(a[i], q[(i + s) % m]); if (sum < best) { best = sum; b = Array.from({ length: n }, (_, i) => q[(i + s) % m]); } } }
  return t => a.map((p, i) => [p[0] + (b[i][0] - p[0]) * t, (p[1] + (b[i][1] - p[1]) * t) / ratio] as Pt);
}
