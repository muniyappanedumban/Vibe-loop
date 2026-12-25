// Collage: every photo gets a place, nothing overlaps, nothing is thin, the same number gives the same sheet.
import test from 'node:test'; import assert from 'node:assert/strict';
import { coverPart, plan } from '../src/lib/collagePlan';
test('the places fill the sheet exactly, without overlap and without thin strips', () => {
  for (const [W, H] of [[300, 300], [300, 375], [225, 400]]) for (let n = 1; n <= 8; n++) for (let seed = 0; seed < 60; seed++) {
    const l = plan(seed, n, W, H); assert.equal(l.length, n); let area = 0;
    for (const b of l) { area += b.w * b.h; assert.ok(b.x >= -1e-6 && b.y >= -1e-6 && b.x + b.w <= W + 1e-6 && b.y + b.h <= H + 1e-6); assert.ok(Math.min(b.w, b.h) > Math.min(W, H) * 0.05, `${n} photos, ${seed}: ${b.w} x ${b.h}`); }
    assert.ok(Math.abs(area - W * H) < 0.01);
    for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) { const a = l[i], b = l[j]; assert.ok(a.x + a.w <= b.x + 1e-6 || b.x + b.w <= a.x + 1e-6 || a.y + a.h <= b.y + 1e-6 || b.y + b.h <= a.y + 1e-6, `${n} photos, ${seed}: two overlap`); }
  }
  assert.deepEqual(plan(4, 5, 300, 300), plan(4, 5, 300, 300)); assert.notDeepEqual(plan(4, 5, 300, 300), plan(5, 5, 300, 300)); assert.deepEqual(plan(1, 0, 10, 10), []);
});
test('a photo fills its place and is never stretched', () => {
  for (const [pw, ph, w, h] of [[4000, 3000, 100, 200], [3000, 4000, 200, 100], [500, 500, 100, 100]]) { const [l, t, r, b] = coverPart(pw, ph, w, h); assert.ok(l >= 0 && t >= 0 && r <= 1 && b <= 1); assert.ok(Math.abs(((r - l) * pw) / ((b - t) * ph) - w / h) < 1e-9); assert.ok(r - l > 0.999 || b - t > 0.999); }
});
