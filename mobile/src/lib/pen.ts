// A small drawing pen for the phone's graphics chip: shapes, lines, dots and glows become coloured triangles, which lib/penStage draws in one go, also over the live
// camera and into a finished photo. Same words as a canvas (moveTo, arc, fill, clip, save…). Pure: no app imports, so test/pen.test.ts covers it.
// A point is 9 numbers: x, y (in the view's own points), u, v (place in the snapshot), r, g, b, a (colour times its own opacity), k (0 = in front, 1 = behind the
// person: the shader leaves the person's head and shoulders free, 2 = a piece of the snapshot, 3 = a piece of it behind the person, 4 = only on the face, 5 = a piece in black and white, 6 = a see-through picture as it is).
export type Pt = [number, number]; export type Mat = [number, number, number, number, number, number]; type V = number[]; type Stop = [number, number[]];
export type Grad = { x0: number; y0: number; x1: number; y1: number; stops: Stop[] };
export const TAU = Math.PI * 2, STRIDE = 9;
export const clamp = (x: number, a = 0, b = 1) => (x < a ? a : x > b ? b : x), lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); }, back = (t: number) => { const q = clamp(t) - 1; return 1 + 2.7 * q * q * q + 1.7 * q * q; };
export const near = (a: number, b: number, k: number, dt: number) => lerp(a, b, 1 - Math.exp(-dt * k));
export const hash2 = (x: number, y: number) => { let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };

const COLOURS = new Map<string, number[]>();
/** '#rgb', '#rrggbb', 'rgba(1,2,3,.4)', 'hsl(20 90% 60% / .5)' → 0 to 1 each. */
export function colour(s: string): number[] {
  const have = COLOURS.get(s); if (have) return have; let o: number[];
  if (s[0] === '#') { const h = s.length === 4 ? s.slice(1).split('').map(c => c + c).join('') : s.slice(1); o = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255); o.push(h.length > 6 ? parseInt(h.slice(6, 8), 16) / 255 : 1); }
  else { const n = (s.match(/-?[\d.]+/g) ?? ['0', '0', '0']).map(Number); const a = n[3] ?? 1;
    if (s.startsWith('hsl')) { const [h, sat, l] = [((n[0] % 360) + 360) % 360, n[1] / 100, n[2] / 100]; const f = (k: number) => { const q = (k + h / 30) % 12; return l - sat * Math.min(l, 1 - l) * Math.max(-1, Math.min(q - 3, 9 - q, 1)); }; o = [f(0), f(8), f(4), a]; } else o = [n[0] / 255, n[1] / 255, n[2] / 255, a]; }
  if (COLOURS.size > 1500) COLOURS.clear(); COLOURS.set(s, o); return o;
}
export const rgba = (r: number, g: number, b: number, a = 1) => `rgba(${r},${g},${b},${a})`;
export const mixHex = (a: string, b: string, t: number) => { const x = colour(a), y = colour(b); return `#${[0, 1, 2].map(i => Math.round(clamp(lerp(x[i], y[i], t)) * 255).toString(16).padStart(2, '0')).join('')}`; };

const cross = (a: Pt, b: Pt, c: Pt) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
const area = (p: Pt[]) => { let s = 0; for (let i = 0, j = p.length - 1; i < p.length; j = i++) s += (p[j][0] - p[i][0]) * (p[j][1] + p[i][1]); return s / 2; };
const clean = (p: Pt[]) => { const o = p.filter((q, i) => { const r = p[(i + p.length - 1) % p.length]; return Math.abs(q[0] - r[0]) + Math.abs(q[1] - r[1]) > 1e-4; }); return o; };
/** Bent inwards somewhere (or crossing itself, like a star drawn in one go). */
function bends(p: Pt[]) { const w = area(p) < 0 ? -1 : 1; let turn = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length], c = p[(i + 2) % p.length]; const x = cross(a, b, c) * w; if (x < -1e-6) return true; turn += Math.atan2(x, (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])); } return turn > TAU * 1.5; }
/** A closed shape (it may be bent inwards) as triangles. */
export function triangles(src: Pt[]): [Pt, Pt, Pt][] {
  let p = clean(src); if (p.length < 3) return []; if (area(p) < 0) p = p.slice().reverse(); 
  const out: [Pt, Pt, Pt][] = []; if (!bends(p)) { for (let i = 1; i < p.length - 1; i++) out.push([p[0], p[i], p[i + 1]]); return out; }
  const q = p.slice(); let guard = q.length * q.length;
  while (q.length > 3 && guard-- > 0) { let cut = false;
    for (let i = 0; i < q.length; i++) { const a = q[(i + q.length - 1) % q.length], b = q[i], c = q[(i + 1) % q.length]; if (cross(a, b, c) <= 1e-9) continue;
      if (q.some(d => d !== a && d !== b && d !== c && !(d[0] === a[0] && d[1] === a[1]) && !(d[0] === c[0] && d[1] === c[1]) && !(d[0] === b[0] && d[1] === b[1]) && cross(a, b, d) >= 0 && cross(b, c, d) >= 0 && cross(c, a, d) >= 0)) continue;
      out.push([a, b, c]); q.splice(i, 1); cut = true; break; }
    if (!cut) q.splice(q.findIndex((b, i) => Math.abs(cross(q[(i + q.length - 1) % q.length], b, q[(i + 1) % q.length])) < 1e-6) >= 0 ? q.findIndex((b, i) => Math.abs(cross(q[(i + q.length - 1) % q.length], b, q[(i + 1) % q.length])) < 1e-6) : 0, 1); }
  if (q.length === 3) out.push([q[0], q[1], q[2]]); return out;
}
/** One shape with a hole in it, cut open along the shortest way in. */
export function holed(outer: Pt[], hole: Pt[]): Pt[] {
  const o = area(outer) < 0 ? outer.slice().reverse() : outer.slice(), h = area(hole) > 0 ? hole.slice().reverse() : hole.slice(); let best = [0, 0, Infinity];
  o.forEach((a, i) => h.forEach((b, j) => { const d = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2; if (d < best[2]) best = [i, j, d]; })); const [i, j] = best;
  return [...o.slice(0, i + 1), ...h.slice(j), ...h.slice(0, j + 1), ...o.slice(i)];
}
type Sub = { p: Pt[]; closed: boolean }; type Cut = { t: [Pt, Pt, Pt][]; rims: [Pt[], boolean][] };
/** A line of points: straight pieces, curves, arcs. Written as an SVG path (M L C Q Z, large letters) or piece by piece. */
export class Shape {
  subs: Sub[] = []; private n: number; /** A shape that is drawn again and again is cut into triangles once. */ kept?: Cut;
  constructor(d?: string, bends = 12) { this.n = bends; if (!d) return; const t = d.match(/[MLCQZ]|-?(?:\d+\.?\d*|\.\d+)/g) ?? []; let i = 0, c = 'M'; const x = () => Number(t[i++]);
    while (i < t.length) { if (/[A-Z]/.test(t[i])) c = t[i++]; if (c === 'Z') { this.closePath(); continue; } if (c === 'M') { this.moveTo(x(), x()); c = 'L'; } else if (c === 'L') this.lineTo(x(), x()); else if (c === 'Q') this.quadraticCurveTo(x(), x(), x(), x()); else this.bezierCurveTo(x(), x(), x(), x(), x(), x()); } }
  private get last(): Pt { const s = this.subs[this.subs.length - 1]; return s ? s.p[s.p.length - 1] : [0, 0]; }
  moveTo(x: number, y: number) { this.subs.push({ p: [[x, y]], closed: false }); }
  lineTo(x: number, y: number) { const s = this.subs[this.subs.length - 1]; if (!s) return this.moveTo(x, y); if (s.closed) this.subs.push({ p: [s.p[0], [x, y]], closed: false }); else s.p.push([x, y]); }
  quadraticCurveTo(a: number, b: number, x: number, y: number) { const [p, q] = this.last; for (let i = 1; i <= this.n; i++) { const t = i / this.n, u = 1 - t; this.lineTo(u * u * p + 2 * u * t * a + t * t * x, u * u * q + 2 * u * t * b + t * t * y); } }
  bezierCurveTo(a: number, b: number, c: number, d: number, x: number, y: number) { const [p, q] = this.last, n = this.n + 4; for (let i = 1; i <= n; i++) { const t = i / n, u = 1 - t; this.lineTo(u * u * u * p + 3 * u * u * t * a + 3 * u * t * t * c + t * t * t * x, u * u * u * q + 3 * u * u * t * b + 3 * u * t * t * d + t * t * t * y); } }
  ellipse(x: number, y: number, rx: number, ry: number, rot = 0, a0 = 0, a1 = TAU, steps = 32, back = false) {
    let d = a1 - a0; if (back ? d > 0 : d < 0) d += back ? -TAU : TAU; const whole = Math.abs(d) >= TAU - 1e-6; const n = Math.max(3, Math.ceil((steps * Math.min(TAU, Math.abs(d))) / TAU)); const C = Math.cos(rot), S = Math.sin(rot);
    if (whole) this.subs.push({ p: [], closed: true }); const to = whole ? this.subs[this.subs.length - 1].p : null;
    for (let i = 0; i <= n - (whole ? 1 : 0); i++) { const a = a0 + (d * i) / n, p = Math.cos(a) * rx, q = Math.sin(a) * ry; const P: Pt = [x + p * C - q * S, y + p * S + q * C]; if (to) to.push(P); else this.lineTo(P[0], P[1]); }
  }
  closePath() { const s = this.subs[this.subs.length - 1]; if (s) s.closed = true; }
}
type State = { m: Mat; alpha: number; fill: string | Grad; stroke: string; width: number; cap: string; add: boolean; k: number; clip: Piece[][] };
type Piece = { e: number[]; box: [number, number, number, number]; r: number; x: number; y: number };
/** Triangles that never change: drawn by the graphics chip with a matrix, so moving them costs nothing here. */
export type Mesh = { data: Float32Array; n: number };
/** What to draw, in order: a stretch of this picture's own triangles, or a ready shape with its place and strength. */
export type Run = { from: number; to: number; mesh?: Mesh; m?: Mat; a?: number; tint?: number[] };
const EDGE = (P: Pt[]): Piece => { const e = P.flat(); let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity, x = 0, y = 0; for (const [p, q] of P) { a = Math.min(a, p); b = Math.min(b, q); c = Math.max(c, p); d = Math.max(d, q); x += p / P.length; y += q / P.length; } let r = Infinity; P.forEach((p, i) => { const q = P[(i + 1) % P.length], l = Math.hypot(q[0] - p[0], q[1] - p[1]); if (l > 1e-9) r = Math.min(r, ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / l); }); return { e, box: [a, b, c, d], r: Math.max(0, r), x, y }; };
const CIRCLE = new Map<number, Float32Array>(); const circle = (n: number) => { let c = CIRCLE.get(n); if (!c) { c = new Float32Array((n + 1) * 2); for (let i = 0; i <= n; i++) { c[i * 2] = Math.cos((i / n) * TAU); c[i * 2 + 1] = Math.sin((i / n) * TAU); } CIRCLE.set(n, c); } return c; };
export class Pen {
  data = new Float32Array(STRIDE * 3000); n = 0; runs: Run[] = []; private from = 0; private s: State; private ink: number[] = [0, 0, 0, 1]; private inkOf = ''; readonly kept = new Map<string, Mesh>(); private stack: State[] = []; private path = new Shape(); private px: number;
  /** px: one real point of the screen, in the view's own points: the width of a soft edge. */
  constructor(px = 1) { this.px = px; this.s = { m: [1, 0, 0, 1, 0, 0], alpha: 1, fill: '#000', stroke: '#000', width: 1, cap: 'butt', add: false, k: 0, clip: [] }; }
  reset() { this.n = 0; this.runs = []; this.from = 0; this.stack = []; this.s = { m: [1, 0, 0, 1, 0, 0], alpha: 1, fill: '#000', stroke: '#000', width: 1, cap: 'butt', add: false, k: 0, clip: [] }; }
  save() { this.stack.push({ ...this.s, m: [...this.s.m] as Mat, clip: this.s.clip.slice() }); } restore() { const s = this.stack.pop(); if (s) this.s = s; }
  translate(x: number, y: number) { const m = this.s.m; this.s.m = [m[0], m[1], m[2], m[3], m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }
  rotate(a: number) { const m = this.s.m, C = Math.cos(a), S = Math.sin(a); this.s.m = [m[0] * C + m[2] * S, m[1] * C + m[3] * S, m[2] * C - m[0] * S, m[3] * C - m[1] * S, m[4], m[5]]; }
  scale(x: number, y: number) { const m = this.s.m; this.s.m = [m[0] * x, m[1] * x, m[2] * y, m[3] * y, m[4], m[5]]; }
  set globalAlpha(a: number) { this.s.alpha = clamp(a); } get globalAlpha() { return this.s.alpha; }
  set fillStyle(f: string | Grad) { this.s.fill = f; } set strokeStyle(f: string) { this.s.stroke = f; } set lineWidth(w: number) { this.s.width = w; } set lineCap(c: string) { this.s.cap = c; }
  /** Light on light. */ set light(on: boolean) { this.s.add = on; } /** Behind the person. */ set behind(on: boolean) { this.s.k = on ? 1 : 0; } /** Only on the face: the shader cuts it to the head. */ set inside(on: boolean) { this.s.k = on ? 4 : 0; }
  /** Everything to draw, in order. */ list(): Run[] { if (this.n > this.from) this.runs.push({ from: this.from, to: this.n }); this.from = this.n; return this.runs; }
  /** Draws f once and keeps it: from then on only its place, turn, size and strength change. The key must name everything else that changes it. Not under a clip.
   *  tint: a colour the whole shape is mixed with this time (draw it in white). */
  once(key: string, f: (c: Pen) => void, tint?: string) { const z = 2 ** (Math.round(Math.log2(this.size / this.px) * 2) / 2), id = `${key}|${z}|${this.s.k}`; let mesh = this.kept.get(id);
    if (!mesh) { if (this.kept.size > 240) this.kept.clear(); const q = new Pen(1 / z); q.s.k = this.s.k; f(q); mesh = { data: q.data.slice(0, q.n * STRIDE), n: q.n }; this.kept.set(id, mesh); }
    if (!mesh.n) return; if (this.n > this.from) this.runs.push({ from: this.from, to: this.n }); this.from = this.n; this.runs.push({ from: 0, to: mesh.n, mesh, m: [...this.s.m] as Mat, a: this.s.alpha, tint: tint ? colour(tint) : undefined }); }
  gradient(list: string[], y0: number, y1: number, x0 = 0, x1 = 0): Grad { return { x0, y0, x1, y1, stops: list.map((c, i) => [i / (list.length - 1), colour(c)]) }; }
  /** Where a point of the drawing lands on the view. */ at(x: number, y: number): Pt { const m = this.s.m; return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }
  private get size() { const m = this.s.m; return Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])) || 1e-6; }
  beginPath() { this.path = new Shape(undefined, 8); } moveTo(x: number, y: number) { this.path.moveTo(x, y); } lineTo(x: number, y: number) { this.path.lineTo(x, y); }
  quadraticCurveTo(a: number, b: number, x: number, y: number) { this.path.quadraticCurveTo(a, b, x, y); } bezierCurveTo(a: number, b: number, c: number, d: number, x: number, y: number) { this.path.bezierCurveTo(a, b, c, d, x, y); }
  private steps(r: number) { const q = (r * this.size) / this.px; return q < 2 ? 6 : q < 5 ? 8 : q < 14 ? 12 : q < 40 ? 20 : q < 120 ? 32 : 48; }
  arc(x: number, y: number, r: number, a0: number, a1: number, back = false) { this.path.ellipse(x, y, r, r, 0, a0, a1, this.steps(r), back); }
  ellipse(x: number, y: number, a: number, b: number, rot = 0, a0 = 0, a1 = TAU) { this.path.ellipse(x, y, Math.max(0, a), Math.max(0, b), rot, a0, a1, this.steps(Math.max(a, b))); }
  roundRect(x: number, y: number, w: number, h: number, r: number) { r = Math.max(0, Math.min(r, w / 2, h / 2)); const P = this.path; P.moveTo(x + r, y); const n = Math.max(8, this.steps(r)); if (r) { P.lineTo(x + w - r, y); P.ellipse(x + w - r, y + r, r, r, 0, -TAU / 4, 0, n); P.ellipse(x + w - r, y + h - r, r, r, 0, 0, TAU / 4, n); P.ellipse(x + r, y + h - r, r, r, 0, TAU / 4, TAU / 2, n); P.ellipse(x + r, y + r, r, r, 0, TAU / 2, TAU * 0.75, n); } else { P.lineTo(x + w, y); P.lineTo(x + w, y + h); P.lineTo(x, y + h); } P.closePath(); }
  closePath() { this.path.closePath(); }

  private room(n: number) { if ((this.n + n) * STRIDE > this.data.length) { const d = new Float32Array(Math.max(this.data.length * 2, (this.n + n) * STRIDE)); d.set(this.data); this.data = d; } }
  /** Three finished points, cut to the clips. */
  private tri(a: V, b: V, c: V) {
    let polys: V[][] = [[a, b, c]];
    for (const clip of this.s.clip) { const next: V[][] = []; for (const p of polys) { let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity; for (const v of p) { x0 = Math.min(x0, v[0]); y0 = Math.min(y0, v[1]); x1 = Math.max(x1, v[0]); y1 = Math.max(y1, v[1]); }
      for (const w of clip) { if (x1 < w.box[0] || x0 > w.box[2] || y1 < w.box[1] || y0 > w.box[3]) continue; if (p.every(v => (v[0] - w.x) ** 2 + (v[1] - w.y) ** 2 < w.r * w.r)) { next.push(p); continue; }
        let q = p; const E = w.e, n = E.length; for (let i = 0; i < n && q.length; i += 2) { const ex = E[i], ey = E[i + 1], j = (i + 2) % n, dx = E[j] - ex, dy = E[j + 1] - ey; const D = q.map(v => dx * (v[1] - ey) - dy * (v[0] - ex)); if (D.every(d => d >= 0)) continue;
          const o: V[] = []; for (let k = 0; k < q.length; k++) { const g = q[k], h = q[(k + 1) % q.length], dg = D[k], dh = D[(k + 1) % q.length]; if (dg >= 0) o.push(g); if (dg >= 0 !== dh >= 0) { const t = dg / (dg - dh); o.push(g.map((x, z) => (z === 8 ? x : x + (h[z] - x) * t))); } } q = o; }
        if (q.length > 2) next.push(q); } } polys = next; if (!polys.length) return; }
    for (const p of polys) { this.room((p.length - 2) * 3); for (let i = 1; i < p.length - 1; i++) for (const v of [p[0], p[i], p[i + 1]]) { this.data.set(v, this.n * STRIDE); this.n++; } }
  }
  private vert(p: Pt, c: number[], a: number): V { const [x, y] = this.at(p[0], p[1]); const q = c[3] * a * this.s.alpha; return [x, y, 0, 0, c[0] * q, c[1] * q, c[2] * q, this.s.add ? 0 : q, this.s.k]; }
  private put(o: number, x: number, y: number, q: number) { const d = this.data, m = this.s.m, c = this.ink; d[o] = m[0] * x + m[2] * y + m[4]; d[o + 1] = m[1] * x + m[3] * y + m[5]; d[o + 2] = 0; d[o + 3] = 0; d[o + 4] = c[0] * q; d[o + 5] = c[1] * q; d[o + 6] = c[2] * q; d[o + 7] = this.s.add ? 0 : q; d[o + 8] = this.s.k; }
  private flat(ax: number, ay: number, aa: number, bx: number, by: number, ba: number, cx: number, cy: number, ca: number) { const c = this.ink;
    if (this.s.clip.length) { this.tri(this.vert([ax, ay], c, aa), this.vert([bx, by], c, ba), this.vert([cx, cy], c, ca)); return; } this.room(3); const q = c[3] * this.s.alpha, o = this.n * STRIDE; this.put(o, ax, ay, aa * q); this.put(o + STRIDE, bx, by, ba * q); this.put(o + STRIDE * 2, cx, cy, ca * q); this.n += 3; }
  /** Picks the colour; false when nothing of it would be seen. */
  private pick(f: string) { if (f !== this.inkOf) { this.ink = colour(f); this.inkOf = f; } return this.ink[3] * this.s.alpha >= 0.002; }
  private paint(t: [Pt, Pt, Pt], al: [number, number, number], f: string | Grad) {
    if (typeof f === 'string') { if (this.pick(f)) this.flat(t[0][0], t[0][1], al[0], t[1][0], t[1][1], al[1], t[2][0], t[2][1], al[2]); return; }
    // a gradient: the triangle is cut where one colour ends and the next begins, so each piece is one even change
    const dx = f.x1 - f.x0, dy = f.y1 - f.y0, L = dx * dx + dy * dy || 1; type G = { p: Pt; a: number; g: number }; const whole: G[] = t.map((p, i) => ({ p, a: al[i], g: ((p[0] - f.x0) * dx + (p[1] - f.y0) * dy) / L }));
    const part = (list: G[], at: number, below: boolean) => { const o: G[] = []; for (let i = 0; i < list.length; i++) { const u = list[i], w = list[(i + 1) % list.length]; const iu = below ? u.g <= at : u.g >= at, iw = below ? w.g <= at : w.g >= at; if (iu) o.push(u); if (iu !== iw) { const k = (at - u.g) / (w.g - u.g); o.push({ p: [lerp(u.p[0], w.p[0], k), lerp(u.p[1], w.p[1], k)], a: lerp(u.a, w.a, k), g: at }); } } return o; };
    const S = f.stops; const col = (g: number, i: number) => { const [p, a] = S[i], [q, b] = S[i + 1]; const k = clamp((g - p) / (q - p || 1)); return a.map((x, j) => lerp(x, b[j], k)); };
    for (let i = 0; i < S.length - 1; i++) { let q = whole; if (i > 0) q = part(q, S[i][0], false); if (i < S.length - 2) q = part(q, S[i + 1][0], true); for (let j = 1; j < q.length - 1; j++) this.tri(this.vert(q[0].p, col(q[0].g, i), q[0].a), this.vert(q[j].p, col(q[j].g, i), q[j].a), this.vert(q[j + 1].p, col(q[j + 1].g, i), q[j + 1].a)); }
  }
  /** Soft edge: one screen point that fades out. */
  private fringe(src: Pt[], f: string | Grad, hole = false) { const p = clean(src); if (p.length < 3) return; const w = (this.px / this.size) * (area(p) > 0 !== hole ? -1 : 1), n = p.length;
    const nor = p.map((q, i) => { const r = p[(i + 1) % n]; const dx = r[0] - q[0], dy = r[1] - q[1], l = Math.hypot(dx, dy) || 1; return [-dy / l, dx / l] as Pt; }); const out = p.map((q, i) => { const a = nor[(i + n - 1) % n], b = nor[i]; const x = a[0] + b[0], y = a[1] + b[1], l = Math.max(0.5, (x * x + y * y) / 2); return [q[0] + (x / l) * w, q[1] + (y / l) * w] as Pt; });
    for (let i = 0; i < n; i++) { const j = (i + 1) % n; this.paint([p[i], p[j], out[j]], [1, 1, 0], f); this.paint([p[i], out[j], out[i]], [1, 0, 0], f); } }
  private pieces(sh: Shape, rule?: string): Cut { return sh === this.path ? this.cut(sh, rule) : (sh.kept ??= this.cut(sh, rule)); }
  private cut(sh: Shape, rule?: string): Cut {
    const S = sh.subs.map(s => s.p).filter(p => p.length > 2); if (rule === 'evenodd' && S.length === 2) { const [o, h] = Math.abs(area(S[0])) > Math.abs(area(S[1])) ? S : [S[1], S[0]]; return { t: triangles(holed(clean(o), clean(h))), rims: [[o, false], [h, true]] }; }
    return { t: S.flatMap(triangles), rims: S.map(p => [p, false]) };
  }
  fill(sh: Shape = this.path, rule?: string) { const { t, rims } = this.pieces(sh, rule); for (const q of t) this.paint(q, [1, 1, 1], this.s.fill); for (const [p, h] of rims) this.fringe(p, this.s.fill, h); }
  clip(sh: Shape = this.path, rule?: string) { const S = sh.subs.map(s => clean(s.p)).filter(p => p.length > 2); const one = S.length === 1 && !bends(S[0]) ? [S[0]] : this.pieces(sh, rule).t; this.s.clip = [...this.s.clip, one.map(q => { const d = q.map(p => this.at(p[0], p[1])); return EDGE(area(d) < 0 ? d.reverse() : d); })]; }
  fillRect(x: number, y: number, w: number, h: number) { if (w <= 0 || h <= 0) return; const P: Pt[] = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]; this.paint([P[0], P[1], P[2]], [1, 1, 1], this.s.fill); this.paint([P[0], P[2], P[3]], [1, 1, 1], this.s.fill); }
  stroke(sh: Shape = this.path) {
    const f = this.s.stroke, e = this.px / this.size; const w = this.s.width, thin = Math.min(1, w / e); const inn = Math.max(0, w / 2 - e / 2), out = Math.max(w / 2 + e / 2, e);
    for (const s of sh.subs) { const p = s.closed ? clean(s.p) : s.p.filter((q, i) => !i || Math.hypot(q[0] - s.p[i - 1][0], q[1] - s.p[i - 1][1]) > 1e-4), n = p.length; if (n < 2) { if (n && this.s.cap === 'round') this.dot(p[0][0], p[0][1], w / 2, f); continue; }
      const seg = s.closed ? n : n - 1; const nor: Pt[] = []; for (let i = 0; i < seg; i++) { const a = p[i], b = p[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; nor.push([-(b[1] - a[1]) / l, (b[0] - a[0]) / l]); }
      const mit = p.map((_q, i) => { const a = s.closed ? nor[(i + seg - 1) % seg] : nor[Math.max(0, i - 1)], b = s.closed ? nor[i] : nor[Math.min(seg - 1, i)]; const x = a[0] + b[0], y = a[1] + b[1], l = Math.max(0.35, (x * x + y * y) / 2); return [x / l, y / l] as Pt; });
      const off = (i: number, d: number): Pt => [p[i][0] + mit[i][0] * d, p[i][1] + mit[i][1] * d];
      for (let i = 0; i < seg; i++) { const j = (i + 1) % n; const row = [-out, -inn, inn, out].map(d => [off(i, d), off(j, d)] as const); const al = [0, thin, thin, 0]; for (let k = 0; k < 3; k++) { if (k === 1 && !inn) continue; this.paint([row[k][0], row[k][1], row[k + 1][1]], [al[k], al[k], al[k + 1]], f); this.paint([row[k][0], row[k + 1][1], row[k + 1][0]], [al[k], al[k + 1], al[k + 1]], f); } }
      if (this.s.cap === 'round' && !s.closed && w / e > 1.6) for (const [i, d, m] of [[0, -1, nor[0]], [n - 1, 1, nor[seg - 1]]] as [number, number, Pt][]) { const a0 = Math.atan2(m[1], m[0]) + (d > 0 ? -Math.PI : 0), N = 6; const q = (a: number, r: number): Pt => [p[i][0] + Math.cos(a) * r, p[i][1] + Math.sin(a) * r];
        for (let k = 0; k < N; k++) { const a = a0 + (Math.PI * k) / N, b = a0 + (Math.PI * (k + 1)) / N; this.paint([p[i], q(a, inn), q(b, inn)], [thin, thin, thin], f); this.paint([q(a, inn), q(b, inn), q(b, out)], [thin, thin, 0], f); this.paint([q(a, inn), q(b, out), q(a, out)], [thin, 0, 0], f); } } }
  }
  dot(x: number, y: number, r: number, f: string) { if (r <= 0 || !this.pick(f)) return; const n = this.steps(r), e = this.px / this.size, soft = r > e * 1.5; const o = soft ? r + e / 2 : r + e * 0.3, i = soft ? r - e / 2 : 0; const thin = soft ? 1 : Math.min(1, (r / e) * 1.2), T = circle(n);
    for (let k = 0; k < n; k++) { const a = T[k * 2], b = T[k * 2 + 1], c = T[k * 2 + 2], d = T[k * 2 + 3]; if (!soft) { this.flat(x, y, thin, x + a * o, y + b * o, thin * 0.7, x + c * o, y + d * o, thin * 0.7); continue; }
      if (k && k < n - 1) this.flat(x + i, y, 1, x + a * i, y + b * i, 1, x + c * i, y + d * i, 1); this.flat(x + a * i, y + b * i, 1, x + c * i, y + d * i, 1, x + c * o, y + d * o, 0); this.flat(x + a * i, y + b * i, 1, x + c * o, y + d * o, 0, x + a * o, y + b * o, 0); } }
  /** A soft light: full in the middle, nothing at r. */
  glow(x: number, y: number, r: number, f: string, a = 1) { if (!this.pick(f)) return; const n = 20, T = circle(n); for (let k = 0; k < n; k++) this.flat(x, y, a, x + T[k * 2] * r, y + T[k * 2 + 1] * r, 0, x + T[k * 2 + 2] * r, y + T[k * 2 + 3] * r, 0); }
  // the short words the lenses use
  ell(x: number, y: number, a: number, b: number, f: string, r = 0) { const s = this.s.fill; this.beginPath(); this.ellipse(x, y, a, b, r); this.s.fill = f; this.fill(); this.s.fill = s; }
  line(x: number, y: number, X: number, Y: number, w: number, f: string) { this.beginPath(); this.moveTo(x, y); this.lineTo(X, Y); this.s.stroke = f; this.s.width = w; this.stroke(); }
  lines(P: Pt[], w: number, f: string, close = false) { this.beginPath(); P.forEach((p, i) => (i ? this.lineTo(p[0], p[1]) : this.moveTo(p[0], p[1]))); if (close) this.closePath(); this.s.stroke = f; this.s.width = w; this.s.cap = 'round'; this.stroke(); }
  poly(P: Pt[], f: string | Grad) { this.beginPath(); P.forEach((p, i) => (i ? this.lineTo(p[0], p[1]) : this.moveTo(p[0], p[1]))); this.closePath(); this.s.fill = f; this.fill(); }
  box(x: number, y: number, w: number, h: number, r: number, f: string | Grad) { this.beginPath(); this.roundRect(x, y, Math.max(0, w), Math.max(0, h), r); this.s.fill = f; this.fill(); }
  ring(x: number, y: number, r: number, w: number, f: string, a = 0, b = TAU) { this.beginPath(); this.arc(x, y, Math.max(0, r), a, b); this.s.stroke = f; this.s.width = w; this.stroke(); }
  mark(sh: Shape, x: number, y: number, s: number, f: string, rot = 0, a = 1) { this.save(); this.s.alpha *= a; this.translate(x, y); this.rotate(rot); this.scale(s, s); this.s.fill = f; this.fill(sh); this.restore(); }
  /** A piece of the snapshot: points of the drawing, their places in the snapshot (0 to 1), how strong each is, and a colour it is mixed with. */
  piece(P: Pt[], uv: Pt[], al: number[], tris: [number, number, number][], tint = '#ffffff', behind: boolean | 5 | 6 = false) { const c = colour(tint); const v = P.map((p, i): V => { const [x, y] = this.at(p[0], p[1]); const q = al[i] * this.s.alpha; return [x, y, uv[i][0], uv[i][1], c[0] * q, c[1] * q, c[2] * q, q, behind === true ? 3 : behind || 2]; }); for (const [a, b, d] of tris) this.tri(v[a], v[b], v[d]); }
}
