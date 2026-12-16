// VibeMap in 3D (owner 16 Dec 2026; server switch travelCity3d, OFF). Pure part: our own cut of the open map (GET /travel/map/city3d) becomes one
// list of triangles, and the camera's numbers. Nothing is asked from anybody's map server and no model is used. Where the map gives no height it is
// a guess; trees, cars and trains are decoration and never live. Drawn by lib/city3dGl.ts.
import type { At } from './cityMap';

export type City3dData = { area: string; credit: string; date: string; moving: boolean; b: [number, number[]][]; r: [number, number, number, number, string, number[]][]; m: [number, number, string, number[]][]; g: [number, number[]][] };
export type City3dInfo = { moving: boolean; video: boolean; cities: { name: string; box: [number, number, number, number] }[] };
export type V2 = [number, number]; export type V3 = [number, number, number];
/** Along a road or rail: x, y, height, direction x, direction y. */
export type Step = [number, number, number, number, number];
export type Run = { kind: 'road' | 'metro' | 'rail'; wide: number; one: boolean; name: string; steps: Step[] };
export type City = { buf: ArrayBuffer; count: number; runs: Run[]; buildings: number; trees: number };
export type LookPrefs = { buildings: boolean; moving: boolean; trees: boolean; flatLow: boolean };
export const LOOK0: LookPrefs = { buildings: true, moving: false, trees: true, flatLow: true };
export const lookFrom = (raw: string | null): LookPrefs => { try { const v = JSON.parse(raw ?? '{}'); const b = (k: keyof LookPrefs) => (typeof v?.[k] === 'boolean' ? v[k] : LOOK0[k]); return { buildings: b('buildings'), moving: b('moving'), trees: b('trees'), flatLow: b('flatLow') }; } catch { return LOOK0; } };
/** The open 3D city a point lies in. */
export const cityAt = (i: City3dInfo | null | undefined, p: At) => i?.cities.find(c => p.lat >= c.box[0] && p.lat <= c.box[2] && p.lng >= c.box[1] && p.lng <= c.box[3]) ?? null;
export const middleOf = (box: [number, number, number, number]): At => ({ lat: (box[0] + box[2]) / 2, lng: (box[1] + box[3]) / 2 });

const KY = 110574; const kx = (lat: number) => 111320 * Math.cos(lat * Math.PI / 180);
export const metres = (c: At, p: At): V2 => [(p.lng - c.lng) * kx(c.lat), (p.lat - c.lat) * KY];
export const degrees = (c: At, v: V2): At => ({ lat: c.lat + v[1] / KY, lng: c.lng + v[0] / kx(c.lat) });
/** lng, lat in millionths, the first whole, then steps -> metres from the middle. */
export function unpack(a: number[], c: At): V2[] { const out: V2[] = []; let x = 0, y = 0; const k = kx(c.lat); for (let i = 0; i + 1 < a.length; i += 2) { x += a[i]; y += a[i + 1]; out.push([(x / 1e6 - c.lng) * k, (y / 1e6 - c.lat) * KY]); } return out; }

// ---- one growing list of corners, 28 bytes each: place (3 floats), normal and kind (4 bytes), colour (4 bytes), two numbers for the pattern
export const STRIDE = 28;
export class Corners { f: Float32Array; i8: Int8Array; u8: Uint8Array; n = 0; max: number;
  constructor(max = 4096) { this.max = max; const b = new ArrayBuffer(max * STRIDE); this.f = new Float32Array(b); this.i8 = new Int8Array(b); this.u8 = new Uint8Array(b); }
  put(x: number, y: number, z: number, nx: number, ny: number, nz: number, c: number, kind: number, u: number, v: number) {
    if (this.n === this.max) { const o = this.u8; const g = new Corners(this.max * 2); g.u8.set(o); this.f = g.f; this.i8 = g.i8; this.u8 = g.u8; this.max = g.max; }
    const k = this.n++ * STRIDE, w = k >> 2; this.f[w] = x; this.f[w + 1] = y; this.f[w + 2] = z;
    this.i8[k + 12] = nx * 127; this.i8[k + 13] = ny * 127; this.i8[k + 14] = nz * 127; this.u8[k + 15] = kind;
    this.u8[k + 16] = c >> 16 & 255; this.u8[k + 17] = c >> 8 & 255; this.u8[k + 18] = c & 255; this.u8[k + 19] = 255; this.f[w + 5] = u; this.f[w + 6] = v; }
  quad(a: V3, b: V3, c: V3, d: V3, n: V3, col: number, u0 = 0, u1 = 0, v0 = 0, v1 = 0, kind = 0) {
    this.put(...a, ...n, col, kind, u0, v0); this.put(...b, ...n, col, kind, u1, v0); this.put(...c, ...n, col, kind, u1, v1);
    this.put(...a, ...n, col, kind, u0, v0); this.put(...c, ...n, col, kind, u1, v1); this.put(...d, ...n, col, kind, u0, v1); }
  box(x: number, y: number, z: number, dx: number, dy: number, l: number, w: number, h: number, col: number, kind = 0) {
    const q = (s: number, t: number): V2 => [x + dx * s * l / 2 - dy * t * w / 2, y + dy * s * l / 2 + dx * t * w / 2]; const P = [q(-1, -1), q(1, -1), q(1, 1), q(-1, 1)];
    for (let i = 0; i < 4; i++) { const p = P[i], r = P[(i + 1) % 4], L = Math.hypot(r[0] - p[0], r[1] - p[1]) || 1; this.quad([p[0], p[1], z], [r[0], r[1], z], [r[0], r[1], z + h], [p[0], p[1], z + h], [(r[1] - p[1]) / L, -(r[0] - p[0]) / L, 0], col, 0, L, 0, h, kind); }
    this.quad([...P[0], z + h], [...P[1], z + h], [...P[2], z + h], [...P[3], z + h], [0, 0, 1], col); }
  bytes(): ArrayBuffer { return this.u8.buffer.slice(0, this.n * STRIDE) as ArrayBuffer; }
}
/** What the pattern numbers mean to the shader. 4 and 8 stay bright when "Metro" is picked, 2 and 5 when "Roads" is. */
export const KIND = { plain: 0, wall: 1, wideRoad: 2, ground: 3, rail: 4, road: 5, bus: 6, train: 7, metroDeck: 8 } as const;

export const areaOf = (P: V2[]) => { let s = 0; for (let i = 0; i < P.length; i++) { const a = P[i], b = P[(i + 1) % P.length]; s += a[0] * b[1] - b[0] * a[1]; } return s / 2; };
const turn = (a: V2, b: V2, c: V2) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
/** A closed outline (counter-clockwise) cut into triangles. */
export function ears(P: V2[]): number[][] { const I = P.map((_, i) => i), T: number[][] = []; let guard = 0;
  while (I.length > 3 && guard++ < 3000) { let ok = false;
    for (let i = 0; i < I.length; i++) { const a = I[(i + I.length - 1) % I.length], b = I[i], c = I[(i + 1) % I.length]; if (turn(P[a], P[b], P[c]) <= 0) continue;
      if (I.some(j => j !== a && j !== b && j !== c && turn(P[a], P[b], P[j]) >= 0 && turn(P[b], P[c], P[j]) >= 0 && turn(P[c], P[a], P[j]) >= 0)) continue;
      T.push([a, b, c]); I.splice(i, 1); ok = true; break; }
    if (!ok) break; }
  if (I.length === 3) T.push(I); return T; }
const within = (x: number, y: number, P: V2[]) => { let r = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) if ((P[i][1] > y) !== (P[j][1] > y) && x < (P[j][0] - P[i][0]) * (y - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) r = !r; return r; };

const WIDE = [15, 13, 12, 10, 8.5, 8, 8, 8, 7, 7, 6, 6, 4.5, 5];      // the road kinds of scripts/osm_city3d.py, in its order
const WALL = [0xefe6d6, 0xe9d9bf, 0xd8e3e6, 0xf0ded2, 0xdfe7d5, 0xf2efe8, 0xe3cfb8, 0xcfdde8, 0xe8c9b4, 0xf4ead0], ROOF = [0xc9c3b6, 0xb9b5ab, 0xa65a44, 0xd8d3c7, 0x7fa3b5, 0xc2b59b, 0x5f9aa8, 0xb96f52], LEAF = [0x2f6424, 0x3b7429, 0x285722, 0x477d33, 0x224d1e];
const DECK = 0xc9c4b8, ASPHALT = 0x4c4e52, RAIL = 0xb7b4ab, PILLAR = 0xbdb8ac;
export type BuildOpts = { radius: number; buildings: boolean; trees: number };
export const PHONE: BuildOpts = { radius: 850, buildings: true, trees: 2600 }, BROWSER: BuildOpts = { radius: 1300, buildings: true, trees: 7000 };

/** The whole city round `c`. It stops for breath between the parts, so the phone stays alive: run it with built() or finish(). */
export function* build(d: Pick<City3dData, 'b' | 'r' | 'm' | 'g'>, c: At, o: BuildOpts): Generator<number, City> {
  let seed = 7; const rnd = () => { seed = seed * 16807 % 2147483647; return seed / 2147483647; }; const pick = <T,>(a: T[]) => a[Math.floor(rnd() * a.length)];
  const V = new Corners(1 << 17), R = o.radius, up: V3 = [0, 0, 1]; const near = (P: V2[], k = 1) => P.some(p => Math.hypot(p[0], p[1]) < R * k);
  const G = 3, N = Math.ceil(R * 2.2 / G), taken = new Uint8Array(N * N); const cell = (x: number, y: number) => { const i = Math.floor(x / G + N / 2), j = Math.floor(y / G + N / 2); return i < 0 || j < 0 || i >= N || j >= N ? -1 : j * N + i; };
  const mark = (x: number, y: number, r: number) => { for (let a = -r; a <= r; a += G) for (let b = -r; b <= r; b += G) { const k = cell(x + a, y + b); if (k >= 0) taken[k] = 1; } };
  const span = (P: V2[]) => [Math.min(...P.map(p => p[0])), Math.min(...P.map(p => p[1])), Math.max(...P.map(p => p[0])), Math.max(...P.map(p => p[1]))];
  const fill = (P: V2[], f: (x: number, y: number) => void) => { const b = span(P); for (let x = Math.max(b[0], -R); x <= Math.min(b[2], R); x += G) for (let y = Math.max(b[1], -R); y <= Math.min(b[3], R); y += G) if (within(x, y, P)) f(x, y); };
  const ring = (a: number[]) => { const P = unpack(a, c).slice(0, -1); if (areaOf(P) < 0) P.reverse(); return P; };
  V.quad([-9e3, -9e3, -0.3], [9e3, -9e3, -0.3], [9e3, 9e3, -0.3], [-9e3, 9e3, -0.3], up, 0x6d7f47, 0, 1, 0, 1, KIND.ground);
  const parks: V2[][] = [];
  for (const [kind, a] of d.g) { const P = ring(a); if (P.length < 3 || P.length > 400 || !near(P, 1.6)) continue; const col = kind === 1 ? 0x5f8f3c : kind === 2 ? 0x4f93a8 : 0xa39a84, z = kind === 2 ? 0.05 : 0.02;
    for (const t of ears(P)) for (const i of t) V.put(P[i][0], P[i][1], z, 0, 0, 1, col, KIND.ground, 0, 0); if (kind === 1) parks.push(P); else if (kind === 2) fill(P, (x, y) => mark(x, y, 0)); }
  yield 0.1;
  const block = (P: V2[], z: number, h: number, wc: number, rc: number, roof = true) => { let u = 0; for (let i = 0; i < P.length; i++) { const a = P[i], b = P[(i + 1) % P.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l < 0.1) continue;
    V.quad([a[0], a[1], z], [b[0], b[1], z], [b[0], b[1], z + h], [a[0], a[1], z + h], [(b[1] - a[1]) / l, -(b[0] - a[0]) / l, 0], wc, u, u + l, 0, h, KIND.wall); u += l; }
    if (roof) for (const t of ears(P)) for (const i of t) V.put(P[i][0], P[i][1], z + h, 0, 0, 1, rc, KIND.plain, 0, 0); };
  let nb = 0, done = 0;
  for (const [tenths, a] of o.buildings ? d.b : []) { if (++done % 400 === 0) yield 0.1 + 0.4 * done / d.b.length; const P = ring(a); if (P.length < 3 || P.length > 200 || !near(P)) continue; const A = areaOf(P); if (A < 12) continue;
    const H = Math.min(90, tenths / 10 || (A > 3000 ? 13 : A > 600 ? 8 + rnd() * 8 : 4 + Math.floor(rnd() * 3) * 3.1)); nb++; block(P, 0, H, pick(WALL), pick(ROOF));
    if (A > 60 && near(P, 0.6)) { const b = span(P), x = (b[0] + b[2]) / 2, y = (b[1] + b[3]) / 2, s = 1.6 + rnd(); if (within(x, y, P)) block([[x - s, y - s], [x + s, y - s], [x + s, y + s], [x - s, y + s]], H, 2.4, 0xe8e4da, 0x9aa5a8); }
    fill(P, (x, y) => mark(x, y, 3)); }
  yield 0.5;
  // roads and rails: a bridge keeps its height, and the roads that touch it climb to it
  type Node = { x: number; y: number; z: number; t: number; c: number; w: number; a: Node[] }; const nodes = new Map<string, Node>();
  const node = (x: number, y: number) => { const k = `${x.toFixed(1)},${y.toFixed(1)}`; let n = nodes.get(k); if (!n) nodes.set(k, n = { x, y, z: 0, t: 0, c: 0, w: 0, a: [] }); return n; };
  const ways: { ns: Node[]; wide: number; kind: Run['kind']; one: boolean; name: string }[] = [];
  const add = (a: number[], wide: number, kind: Run['kind'], z: number, one: boolean, name: string) => { const P = unpack(a, c); if (!near(P, 1.25)) return; const Q: V2[] = [];
    for (let i = 0; i < P.length - 1; i++) { const p = P[i], q = P[i + 1], n = Math.max(1, Math.round(Math.hypot(q[0] - p[0], q[1] - p[1]) / 10)); for (let j = 0; j < n; j++) Q.push([p[0] + (q[0] - p[0]) * j / n, p[1] + (q[1] - p[1]) * j / n]); } Q.push(P[P.length - 1]);
    const ns = Q.map(q => node(q[0], q[1])); ns.forEach((n, i) => { n.t += z; n.c++; if (i) { n.a.push(ns[i - 1]); ns[i - 1].a.push(n); } }); ways.push({ ns, wide, kind, one, name }); };
  for (const [cls, layer, lanes, one, name, a] of d.r) add(a, Math.max(WIDE[cls] ?? 5, lanes * 3.4), 'road', Math.max(0, layer) * 7.5, one === 1, name);
  for (const [kind, layer, name, a] of d.m) add(a, kind === 1 ? 5 : 4, kind === 1 ? 'metro' : 'rail', kind === 1 ? 20 : Math.max(0, layer) * 7.5, false, name);
  for (const n of nodes.values()) { n.t /= n.c; n.z = n.t; }
  for (let i = 0; i < 60; i++) { for (const n of nodes.values()) { if (!n.a.length) continue; let s = 0; for (const q of n.a) s += q.z; n.w = n.z * 0.25 + 0.75 * (0.965 * s / n.a.length + 0.035 * n.t); } for (const n of nodes.values()) if (n.a.length) n.z = n.w; if (i % 15 === 14) yield 0.5 + i / 400; }
  const runs: Run[] = []; let order = 0;
  for (const w of ways) { if (++order % 200 === 0) yield 0.65 + 0.2 * order / ways.length; const n = w.ns, h = w.wide / 2, metro = w.kind === 'metro', deck = metro ? KIND.metroDeck : KIND.plain; let u = 0;
    const E: Step[] = n.map((p, i) => { const a = n[Math.max(0, i - 1)], b = n[Math.min(n.length - 1, i + 1)], l = Math.hypot(b.x - a.x, b.y - a.y) || 1; return [p.x, p.y, p.z + 0.12 + order % 40 * 0.004 + (w.wide > 7 ? 0.08 : 0), (b.x - a.x) / l, (b.y - a.y) / l]; });
    for (const e of E) if (e[2] < 3) mark(e[0], e[1], h + (w.kind === 'rail' ? 4 : 2));
    const p = (e: Step, s: number, z = 0): V3 => [e[0] - e[4] * s, e[1] + e[3] * s, e[2] + z];
    for (let i = 0; i < E.length - 1; i++) { const a = E[i], b = E[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (Math.hypot(a[0], a[1]) > R * 1.4) { u += l; continue; }
      V.quad(p(a, -h), p(b, -h), p(b, h), p(a, h), up, w.kind === 'road' ? ASPHALT : RAIL, u, u + l, -h, h, w.kind !== 'road' ? KIND.rail : w.wide > 6.5 ? KIND.wideRoad : KIND.road);
      if (a[2] > 1.2 && b[2] > 1.2) for (const s of [-1, 1]) { const t = metro ? 1.3 : 1, nn: V3 = [-a[4] * s, a[3] * s, 0]; V.quad(p(a, h * s, -1.5), p(b, h * s, -1.5), p(b, h * s, t), p(a, h * s, t), nn, DECK, 0, 1, 0, 1, deck);
        V.quad(p(a, (h - 0.35) * s), p(b, (h - 0.35) * s), p(b, (h - 0.35) * s, t), p(a, (h - 0.35) * s, t), [-nn[0], -nn[1], 0], DECK, 0, 1, 0, 1, deck); V.quad(p(a, (h - 0.35) * s, t), p(b, (h - 0.35) * s, t), p(b, h * s, t), p(a, h * s, t), up, DECK, 0, 1, 0, 1, deck); }
      if (a[2] > 4 && i % 3 === 1) V.box(a[0], a[1], 0, a[3], a[4], 2, metro ? 2.2 : Math.min(3, w.wide * 0.35), a[2] - 1.4, PILLAR, deck); u += l; }
    if (E.length > 3) runs.push({ kind: w.kind, wide: w.wide, one: w.one, name: w.name, steps: E }); }
  yield 0.85;
  let nt = 0; const ball: V3[] = []; { const n = 6, m = 4, f = (i: number, j: number): V3 => { const a = Math.PI * i / m, b = 2 * Math.PI * j / n; return [Math.sin(a) * Math.cos(b), Math.sin(a) * Math.sin(b), Math.cos(a)]; };
    for (let i = 0; i < m - 1; i++) for (let j = 0; j < n; j++) { const a = f(i, j), b = f(i + 1, j), e = f(i + 1, j + 1), g = f(i, j + 1); if (i) ball.push(a, e, g); ball.push(a, b, e); } }      // the underside is never seen
  const tree = (x: number, y: number) => { const s = 2.6 + rnd() * 2.4, col = pick(LEAF); nt++; for (const q of ball) V.put(x + q[0] * s, y + q[1] * s, s * 1.2 + q[2] * s, q[0], q[1], q[2], col, KIND.plain, 0, 0); };
  if (o.trees) { for (const P of parks) fill(P, (x, y) => { if (nt < o.trees / 2 && Math.hypot(x, y) < R && rnd() < 0.16 && taken[cell(x, y)] === 0) { tree(x, y); mark(x, y, 3); } });
    for (let i = 0; i < o.trees * 6 && nt < o.trees; i++) { const x = (rnd() - 0.5) * 2 * R, y = (rnd() - 0.5) * 2 * R, k = cell(x, y); if (i % 2000 === 1999) yield 0.9; if (k < 0 || taken[k]) continue; tree(x, y); mark(x, y, rnd() < 0.75 ? 3 : 6); } }
  return { buf: V.bytes(), count: V.n, runs, buildings: nb, trees: nt };
}
export function finish(g: Generator<number, City>): City { for (;;) { const r = g.next(); if (r.done) return r.value; } }
export async function built(g: Generator<number, City>, stopped: () => boolean, step?: (part: number) => void): Promise<City | null> { let at = Date.now();
  for (;;) { const r = g.next(); if (r.done) return r.value; if (stopped()) return null; step?.(r.value); if (Date.now() - at > 24) { await new Promise(ok => setTimeout(ok, 0)); at = Date.now(); if (stopped()) return null; } } }

// ---- cars and trains: decoration on the roads and metro lines of the map. Never live.
export type Mover = { run: Run; at: number; way: 1 | -1; side: number; speed: number; kind: 'car' | 'bus' | 'train'; col: number };
const PAINT = [0xf5f5f2, 0xf5f5f2, 0xd9dbdc, 0x33373c, 0x9c2f2a, 0x2d5c93, 0xe0b12c, 0x8a8f94];
export function movers(runs: Run[], most = 260): Mover[] { let s = 11; const rnd = () => { s = s * 16807 % 2147483647; return s / 2147483647; }; const out: Mover[] = [];
  for (const run of runs.filter(r => r.kind === 'metro' && r.steps.length > 8).sort((a, b) => b.steps.length - a.steps.length).slice(0, 4)) out.push({ run, at: rnd() * run.steps.length * 10, way: 1, side: 0, speed: 13, kind: 'train', col: 0xdfe6ea });
  const cars: Mover[] = []; for (const run of runs) { if (run.kind !== 'road' || run.wide < 7) continue; const len = (run.steps.length - 1) * 10; for (let d = rnd() * 20; d < len; d += 18 + rnd() * 40) cars.push({ run, at: d, way: run.one || rnd() < 0.5 ? 1 : -1, side: run.one ? (rnd() - 0.5) * (run.wide - 4) : run.wide * 0.25, speed: 9 + rnd() * 5, kind: rnd() < 0.08 ? 'bus' : 'car', col: PAINT[Math.floor(rnd() * PAINT.length)] }); }
  const every = Math.max(1, Math.ceil(cars.length / most)); return [...out, ...cars.filter((_, i) => i % every === 0)]; }
export function alongRun(E: Step[], d: number): Step { const i = Math.max(0, Math.min(E.length - 2, Math.floor(d / 10))), f = Math.max(0, Math.min(1, d / 10 - i)), a = E[i], b = E[i + 1]; return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3], a[4]]; }
export function drawMovers(ms: Mover[], sec: number, V: Corners): number { V.n = 0;
  for (const m of ms) { const len = (m.run.steps.length - 1) * 10; const go = (d: number) => alongRun(m.run.steps, ((d + m.way * m.speed * sec) % len + len) % len);
    if (m.kind === 'train') { for (let j = 0; j < 4; j++) { const e = go(m.at + j * 21.5); V.box(e[0], e[1], e[2] + 0.5, e[3], e[4], 20.5, 2.9, 3.4, m.col, KIND.train); } continue; }
    const e = go(m.at), o = -m.side * m.way, x = e[0] - e[4] * o, y = e[1] + e[3] * o; if (m.kind === 'bus') V.box(x, y, e[2] + 0.3, e[3], e[4], 10, 2.6, 2.9, 0x2f7fb5, KIND.bus); else { V.box(x, y, e[2] + 0.25, e[3], e[4], 4.2, 1.8, 0.8, m.col); V.box(x, y, e[2] + 1.05, e[3], e[4], 2.3, 1.6, 0.6, 0x23282e); } }
  return V.n; }

// ---- camera
const unit = (v: V3): V3 => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; }, cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const mul = (a: ArrayLike<number>, b: ArrayLike<number>) => { const r = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) for (let k = 0; k < 4; k++) r[j * 4 + i] += a[k * 4 + i] * b[j * 4 + k]; return r; };
export const lookAt = (e: V3, t: V3) => { const f = unit([t[0] - e[0], t[1] - e[1], t[2] - e[2]]), s = unit(cross(f, [0, 0, 1])), u = cross(s, f); return new Float32Array([s[0], u[0], -f[0], 0, s[1], u[1], -f[1], 0, s[2], u[2], -f[2], 0, -dot(s, e), -dot(u, e), dot(f, e), 1]); };
export const lens = (fov: number, ratio: number, n: number, f: number) => { const t = 1 / Math.tan(fov / 2); return new Float32Array([t / ratio, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]); };
export const flatLens = (s: number, n: number, f: number) => new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);
/** Where the camera is: what it looks at (metres), how it is turned, how steep (0 flat, 90 from above), how far. */
export type Cam = { x: number; y: number; z: number; turn: number; tilt: number; far: number; /** how wide it sees; none = FOV */ fov?: number };
export const CAM0: Cam = { x: 0, y: 0, z: 6, turn: 2.2, tilt: 36, far: 620 }; export const FOV = 0.8;
export const eyeOf = (c: Cam): V3 => { const t = c.tilt * Math.PI / 180; return [c.x + Math.cos(c.turn) * Math.cos(t) * c.far, c.y + Math.sin(c.turn) * Math.cos(t) * c.far, c.z + Math.sin(t) * c.far]; };
export const viewOf = (c: Cam, ratio: number) => mul(lens(c.fov ?? FOV, ratio, 3, 9000), lookAt(eyeOf(c), [c.x, c.y, c.z]));
const lim = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
/** One finger moves the ground under it; with "Turn" picked it turns and tilts. */
export const dragCam = (c: Cam, dx: number, dy: number, h: number, turning: boolean): Cam => { if (turning) return { ...c, turn: c.turn - dx * 0.006, tilt: lim(c.tilt + dy * 0.2, 12, 85) };
  const k = 2 * Math.tan(FOV / 2) * c.far / h, s = Math.sin(c.turn), q = Math.cos(c.turn), up = dy * k / Math.max(0.35, Math.sin(c.tilt * Math.PI / 180)); return { ...c, x: c.x + s * dx * k - q * up, y: c.y - q * dx * k - s * up }; };
export const nearer = (c: Cam, k: number): Cam => ({ ...c, far: lim(c.far * k, 90, 1600) });
/** A place on the ground -> a place on the screen, or null behind the camera or outside the picture. */
export function onScreen(view: ArrayLike<number>, p: V3, w: number, h: number): { left: number; top: number } | null { const q = (i: number) => view[i] * p[0] + view[4 + i] * p[1] + view[8 + i] * p[2] + view[12 + i], k = q(3); if (k <= 1) return null;
  const x = q(0) / k, y = q(1) / k; return Math.abs(x) > 1 || Math.abs(y) > 1 ? null : { left: (x + 1) / 2 * w, top: (1 - y) / 2 * h }; }
/** The middle of the nearest metro line or wide road, for "Nearest". */
export function nearestRun(runs: Run[], kind: 'metro' | 'road', x: number, y: number): Step | null { let best: Step | null = null, far = Infinity; for (const r of runs) if (r.kind === kind && (kind === 'metro' || r.wide >= 8)) for (const e of r.steps) { const d = Math.hypot(e[0] - x, e[1] - y); if (d < far) { far = d; best = e; } } return best; }

// ---- light
export type Light = 'morning' | 'evening' | 'night'; export const LIGHTS: Light[] = ['morning', 'evening', 'night'];
export const SKY: Record<Light, { sun: V3; warm: V3; low: V3; high: V3; fog: V3; lit: number }> = {
  morning: { sun: unit([-0.55, -0.45, 0.72]), warm: [2.5, 2.2, 1.75], low: [0.30, 0.27, 0.22], high: [0.50, 0.60, 0.76], fog: [0.62, 0.74, 0.86], lit: 0 },
  evening: { sun: unit([0.75, -0.35, 0.42]), warm: [2.9, 1.7, 0.9], low: [0.30, 0.22, 0.22], high: [0.46, 0.42, 0.58], fog: [0.86, 0.62, 0.48], lit: 0.35 },
  night: { sun: unit([-0.3, 0.5, 0.8]), warm: [0.22, 0.28, 0.45], low: [0.07, 0.07, 0.11], high: [0.10, 0.13, 0.24], fog: [0.05, 0.07, 0.14], lit: 1 } };

// ---- map video: the flight, and when each point's words are on the screen
export type Flight = 'circle' | 'down' | 'along'; export const FLIGHTS: Flight[] = ['circle', 'down', 'along'];
const ease = (f: number) => f * f * (3 - 2 * f);
/** The stops are the points in their order (metres from the middle); the camera spends the same time at each. f: 0 to 1. */
export function flightCam(kind: Flight, f: number, stops: V2[]): Cam { const s = ease(lim(f, 0, 1)); const P = stops.length ? stops : [[0, 0] as V2]; const at = lim(f, 0, 1) * (P.length - 1), i = Math.min(P.length - 2, Math.floor(at)), q = P.length > 1 ? ease(at - i) : 0;
  const a = P[Math.max(0, i)], b = P[Math.min(P.length - 1, Math.max(0, i) + 1)] ?? a, x = a[0] + (b[0] - a[0]) * q, y = a[1] + (b[1] - a[1]) * q;
  if (kind === 'down') return { x, y, z: 6, turn: 2.2 + s * 1.7, tilt: 42 - s * 20, far: 900 - s * 500 };
  if (kind === 'along') return { x, y, z: 6, turn: 2.5 + s * 0.5, tilt: 26, far: 430 };
  return { x, y, z: 6, turn: 2.2 + lim(f, 0, 1) * Math.PI * 1.6, tilt: 34, far: 560 }; }
export const wordTimes = (n: number, sec: number): { start: number; end: number }[] => Array.from({ length: n }, (_, i) => ({ start: +(i * sec / n + 0.2).toFixed(2), end: +((i + 1) * sec / n - 0.15).toFixed(2) }));
export const pointNow = (n: number, f: number) => Math.min(n - 1, Math.max(0, Math.floor(f * n)));
