import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LIGHT_KEYS, PLAIN_LIGHT, SLIDES, bestSlides, isPlain, lit, signed, slideAt, slideSize, strip, tooSmall, uniforms } from '../src/lib/photoLight.ts';
import { isLevel, lightGraph, lightWord, loud, soundWord, tilt } from '../src/lib/proCamera.ts';

const near = (a: number[], b: number[]) => a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) < 0.002, `${a} ${b}`));
test('sliders at zero change nothing; each slider does what its name says', () => {
  for (const p of [[0, 0, 0], [0.2, 0.5, 0.9], [1, 1, 1]] as [number, number, number][]) near(lit(p, PLAIN_LIGHT), p);
  const y = (c: number[]) => c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11, grey = (v: number): [number, number, number] => [v, v, v];
  assert.ok(y(lit(grey(0.4), { ...PLAIN_LIGHT, ex: 50 })) > 0.5); const c = { ...PLAIN_LIGHT, co: 60 }; assert.ok(y(lit(grey(0.8), c)) > 0.8 && y(lit(grey(0.2), c)) < 0.2); near(lit(grey(0.5), c), grey(0.5));
  const h = { ...PLAIN_LIGHT, hi: -80 }; assert.ok(y(lit(grey(0.9), h)) < 0.75); near(lit(grey(0.3), h), grey(0.3)); const s = { ...PLAIN_LIGHT, sh: 80 }; assert.ok(y(lit(grey(0.15), s)) > 0.25); near(lit(grey(0.8), s), grey(0.8));
  const w = lit(grey(0.5), { ...PLAIN_LIGHT, wa: 100 }); assert.ok(w[0] > 0.5 && w[2] < 0.5);
  assert.deepEqual(Object.keys(uniforms(PLAIN_LIGHT)), LIGHT_KEYS); assert.equal(uniforms({ ...PLAIN_LIGHT, ex: 500 }).ex, 1); assert.ok(isPlain(PLAIN_LIGHT)); assert.deepEqual([signed(16), signed(-32), signed(0)], ['+16', '−32', '0']);
});
test('slides go on from one to the next, in the photo’s own shape, and never past its edge', () => {
  for (const [w, h] of [[4000, 1000], [3000, 2000], [1000, 3000]]) for (const n of SLIDES) for (const r of [0.8, 1, 0.75]) {
    const s = strip(w, h, n, r); assert.ok(s.x >= 0 && s.y >= 0 && s.x + s.w <= 1.0001 && s.y + s.h <= 1.0001); assert.ok(Math.abs((s.w * w) / (s.h * h) - n * r) < 0.001);
    for (let i = 0; i + 1 < n; i++) { const a = slideAt(w, h, n, r, i), b = slideAt(w, h, n, r, i + 1); assert.ok(Math.abs(a.sx + a.sw - b.sx) < 1e-9); } const z = slideSize(w, h, n, r); assert.ok(z.h <= 1350 && Math.abs(z.w / z.h - r) < 0.02); }
  assert.equal(bestSlides(4000, 1000, 1), 4); assert.equal(tooSmall(800, 600, 10, 0.8), true); assert.equal(tooSmall(4000, 2000, 2, 0.8), false);
});
test('pro view: level, light and sound', () => {
  assert.equal(tilt({ x: 0, y: -9.8 }), 0); assert.equal(tilt({ x: 9.8, y: 0 }), 0); assert.ok(isLevel(tilt({ x: 0.1, y: -9.8 }))); const a = tilt({ x: 1.7, y: -9.6 })!; assert.ok(a > 9 && a < 11); assert.equal(tilt({ x: 0.2, y: 0.3 }), null); assert.equal(isLevel(null), false);
  const px = (v: number, n = 100) => Array.from({ length: n * 4 }, (_, i) => (i % 4 === 3 ? 255 : v)); const b = lightGraph(px(128)); assert.equal(b.length, 32); assert.equal(b[16], 1); assert.equal(lightWord(px(255)), 'bright'); assert.equal(lightWord(px(0)), 'dark'); assert.equal(lightWord(px(120)), 'good');
  assert.equal(loud(undefined), 0); assert.equal(loud(0), 1); assert.equal(soundWord(loud(-50)), 'quiet'); assert.equal(soundWord(loud(-20)), 'good'); assert.equal(soundWord(loud(-1)), 'loud');
});
