import test from 'node:test'; import assert from 'node:assert/strict';
import { Pen, STRIDE, Shape, triangles, holed } from '../src/lib/pen.ts';
import { LENS30, drawLens, lens30, type LensIn } from '../src/lib/lens30.ts';
import { follow, headOf, newFollow, pair } from '../src/lib/faceTrack.ts';
const area = (_p: unknown, t: any[]) => t.reduce((s, [a, b, c]) => s + Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2, 0);
const face = (over: any = {}) => ({ x: 100, y: 150, width: 160, height: 200, leftEye: { x: 145, y: 220 }, rightEye: { x: 215, y: 220 }, nose: { x: 180, y: 270 }, mouth: { x: 180, y: 305 }, ...over });
const head = { x: 180, y: 224, rot: 0, z: 3.9, ox: 0, oy: 0, m: 0, b: 0, my: 18, v: 1.14 };
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const k = (S: any, t: number, m = 0, b = 0, snap = true): LensIn => ({ t, f: 2, S, rnd, snap: snap ? (x, y) => [0.5 + x / 100, 0.5 + y / 130] : null, head: { ...head, m, b }, W: 360, H: 640 });

test('the page has 30 lenses, each with its own id, name and line, and every one draws something', () => {
  assert.equal(LENS30.length, 30); assert.equal(new Set(LENS30.map(l => l.id)).size, 30); assert.equal(new Set(LENS30.map(l => l.name)).size, 30);
  for (const l of LENS30) { assert.ok(l.does.length > 9 && l.does.length < 80, l.id); assert.ok(l.back || l.front || l.page, l.id); } assert.equal(lens30('nothing'), null); assert.equal(lens30(LENS30[4].id), LENS30[4]);
});
test('every lens draws clean numbers for ten seconds, talking, blinking and quiet, inside what a phone can draw', () => {
  const most: [string, number][] = [];
  for (const l of LENS30) { const S: any = {}; let top = 0, own = 0; const p = new Pen(1 / 3); for (let i = 0; i < 100; i++) { const t = i / 10; p.reset(); drawLens(p, l, k(S, t, t % 3 > 1.6 ? 0.9 : 0, t % 4 < 0.2 ? 1 : 0, i % 2 === 0)); const runs = p.list(), n = p.n; top = Math.max(top, runs.reduce((x, r) => x + r.to - r.from, 0)); own = Math.max(own, n); for (const r of runs) if (r.mesh) { assert.ok(r.m!.every(Number.isFinite) && r.mesh.data.every(Number.isFinite), `${l.id} ready shape`); assert.equal(r.mesh.data.length, r.mesh.n * STRIDE); }
      for (let j = 0; j < n * STRIDE; j++) if (!Number.isFinite(p.data[j])) assert.fail(`${l.id} at ${t}: value ${j % STRIDE}`); } assert.ok(top > 30, `${l.id} draws ${top}`); assert.ok(own < 18000, `${l.id} makes ${own} by itself`); assert.ok(p.kept.size < 60, `${l.id} keeps ${p.kept.size}`); most.push([l.id, top]); }
  console.log(most.sort((a, b) => b[1] - a[1]).slice(0, 5).map(x => x.join(' ')).join(', '));
});
test('a shape is filled once: no holes and nothing outside, also a bent one and one with a hole', () => {
  const L = [[0, 0], [10, 0], [10, 4], [4, 4], [4, 10], [0, 10]]; assert.ok(Math.abs(area(L, triangles(L as any)) - 64) < 1e-6); const R = [...L].reverse(); assert.ok(Math.abs(area(R, triangles(R as any)) - 64) < 1e-6);
  const out = [[0, 0], [10, 0], [10, 10], [0, 10]], hole = [[3, 3], [7, 3], [7, 7], [3, 7]]; const h = holed(out as any, hole as any) as any; const pts = Array.isArray(h) ? h : h.pts ?? h; assert.ok(Math.abs(area(pts, triangles(pts)) - 84) < 1e-3);
});
test('a face becomes a head: eyes at -9 and 9, a turned face and a tilted one', () => {
  const h = headOf(face()); assert.ok(Math.abs(h.x - 180) < 0.5 && Math.abs(h.rot) < 1e-6); assert.ok(Math.abs(h.z - 70 / 18) < 0.01); assert.ok(Math.abs(h.y - (220 + h.z * (1 - h.oy))) < 0.01); assert.equal(h.m, 0); assert.ok(h.my > 16 && h.my < 20 && h.v > 1.05 && h.v < 1.2);
  const turned = headOf(face({ nose: { x: 196, y: 270 } })); assert.ok(turned.ox > 2); assert.ok(headOf(face({ leftEye: { x: 145, y: 210 }, rightEye: { x: 215, y: 230 } })).rot > 0.2);
  assert.ok(headOf(face({ mouth: { x: 180, y: 334 } })).m > 0.8); assert.ok(headOf(face(), { left: 0.1, right: 0.1 }).b > 0.8); assert.equal(headOf(face(), {}).b, 0);
  const bare = headOf({ x: 100, y: 150, width: 160, height: 200, roll: 10 } as any); assert.ok(Number.isFinite(bare.x + bare.y + bare.z) && bare.rot > 0.1);
});
test('the lens holds on to the face: firm is quicker than loose, and it stays when the face is lost', () => {
  const go = (grip: number) => { let s = follow(newFollow(), face(), undefined, grip, 1 / 30); for (let i = 0; i < 3; i++) s = follow(s, face({ x: 140, leftEye: { x: 185, y: 220 }, rightEye: { x: 255, y: 220 }, nose: { x: 220, y: 270 }, mouth: { x: 220, y: 305 } }), undefined, grip, 1 / 30); return s.head!.x; };
  assert.ok(go(100) > go(5)); assert.ok(go(100) > 210 && go(100) <= 220.01); const s = follow(newFollow(), face(), undefined, 80, 0.03); const lost = follow(s, null, undefined, 80, 0.03); assert.equal(lost.head!.x, s.head!.x); assert.equal(follow(newFollow(), null, undefined, 80, 0.03).head, null);
});
test('a closed mouth stays closed for a long and a short face, and opening it opens the lens', () => {
  for (const lip of [19, 22, 25]) { const z = 70 / 18, at = (d: number) => face({ mouth: { x: 180, y: 220 + d * z } }); let s = newFollow(); for (let i = 0; i < 60; i++) s = follow(s, at(lip), undefined, 80, 1 / 30); assert.ok(s.head!.m < 0.25, `${lip}: ${s.head!.m}`); for (let i = 0; i < 12; i++) s = follow(s, at(lip + 7), undefined, 80, 1 / 30); assert.ok(s.head!.m > 0.75, `${lip} open: ${s.head!.m}`); }
});
test('each face keeps its own lens when two people move', () => {
  const a = headOf(face()), b = headOf(face({ x: 300, leftEye: { x: 345, y: 220 }, rightEye: { x: 415, y: 220 }, nose: { x: 380, y: 270 }, mouth: { x: 380, y: 305 } })); assert.deepEqual(pair([a, b], [face({ x: 290 }), face({ x: 110 })]), [1, 0]); assert.deepEqual(pair([a], [face({ x: 700 })]), [-1]); assert.deepEqual(pair([], [face()]), [-1]);
});
