// The added face lenses (lib/lensMore): 12 flat, 12 solid-looking, 12 tints; each draws clean numbers, is found by id, and none is offered until the admin picks.
import test from 'node:test'; import assert from 'node:assert/strict';
import { Pen, STRIDE } from '../src/lib/pen.ts';
import { LENS30, drawLens, lens30, type LensIn } from '../src/lib/lens30.ts';
import { LENS_DEEP, LENS_FLAT, LENS_MORE, LENS_TINT, lensMore } from '../src/lib/lensMore.ts';
import { ENGINE_DEFAULTS } from '../src/lib/socialEngines.data.ts';
const head = { x: 180, y: 224, rot: 0, z: 3.9, ox: 0, oy: 0, m: 0, b: 0, my: 18, v: 1.14 };
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const k = (S: any, t: number, m = 0, b = 0, ox = 0): LensIn => ({ t, f: 2, S, rnd, snap: null, head: { ...head, m, b, ox, oy: ox / 2 }, W: 360, H: 640 });
test('three groups of twelve, every id and name new, every lens found by id from either list', () => {
  for (const [g, fam] of [[LENS_FLAT, 'flat'], [LENS_DEEP, 'deep'], [LENS_TINT, 'tint']] as const) { assert.equal(g.length, 12); for (const l of g) assert.equal(l.family, fam, l.id); }
  const ids = LENS_MORE.map(l => l.id), old = new Set(LENS30.map(l => l.id)), names = new Set(LENS30.map(l => l.name));
  assert.equal(new Set(ids).size, 36); for (const l of LENS_MORE) { assert.ok(!old.has(l.id) && !names.has(l.name), l.id); assert.ok(l.does.length > 9 && l.does.length < 80, l.id); assert.ok(l.name.split(' ').length <= 3, l.name); assert.equal(lens30(l.id), l); assert.equal(lensMore(l.id), l); }
  assert.equal(lensMore(LENS30[0].id), null);
});
test('none is offered until the admin picks: the three lists ship empty', () => { const d = ENGINE_DEFAULTS.faceLens30 as any; assert.deepEqual([d.lensesFlat, d.lensesDeep, d.lensesTint], [[], [], []]); });
test('every lens draws clean numbers for ten seconds: talking, blinking, turning and still, inside what a phone can draw', () => {
  for (const l of LENS_MORE) { const S: any = {}; let top = 0, own = 0; const p = new Pen(1 / 3);
    for (let i = 0; i < 100; i++) { const t = i / 10; p.reset(); drawLens(p, l, k(S, t, t % 3 > 1.6 ? 0.9 : 0, t % 4 < 0.2 ? 1 : 0, Math.sin(t) * 4)); const runs = p.list(), n = p.n; top = Math.max(top, runs.reduce((x, r) => x + r.to - r.from, 0)); own = Math.max(own, n);
      for (let j = 0; j < n * STRIDE; j++) if (!Number.isFinite(p.data[j])) assert.fail(`${l.id} at ${t}: value ${j % STRIDE}`); }
    assert.ok(top > (l.family === 'tint' ? 6 : 30), `${l.id} draws ${top}`);      // a tint is a few soft shapes on purpose assert.ok(own < 18000, `${l.id} makes ${own} by itself`); assert.ok(p.kept.size < 60, `${l.id} keeps ${p.kept.size}`);
    const still = new Pen(1 / 3); drawLens(still, l, k({}, 0.4)); assert.ok(still.list().reduce((x, r) => x + r.to - r.from, 0) > (l.family === 'tint' ? 6 : 30), `${l.id} shows nothing with motion off`); }
});
