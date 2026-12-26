import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { nextRate, stepLook } from '../src/lib/rateRing.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the ring goes 1 to 5 and starts again, never back to nothing', () => {
  const seen: number[] = []; let v = 0; for (let i = 0; i < 7; i++) seen.push(v = nextRate(v));
  assert.deepEqual(seen, [1, 2, 3, 4, 5, 1, 2]); assert.equal(nextRate(NaN), 1); assert.equal(nextRate(9), 1);
});
test('a row of steps: done, now, later; the last one is done when it is reached', () => {
  assert.deepEqual([0, 1, 2].map(i => stepLook(i, 1, 3)), ['done', 'now', 'later']);
  assert.deepEqual([0, 1, 2].map(i => stepLook(i, 2, 3)), ['done', 'done', 'done']);
  assert.deepEqual([0, 1, 2].map(i => stepLook(i, -1, 3)), ['later', 'later', 'later']);
});
test('look off: every page keeps the stars and steps it had; a screen reader gets one control', () => {
  assert.match(src('components/RateRing.tsx'), /if \(!on\) return children;/); assert.match(src('components/RateRing.tsx'), /accessibilityRole="adjustable"/);
  for (const f of ['screens/shop/Product.tsx', 'screens/Lift.tsx', 'screens/HomeServices.tsx', 'screens/LoopSessions.tsx', 'screens/Compare.tsx', 'components/PlaceReviews.tsx']) assert.match(src(f), /<RateRing [^>]*><View[\s\S]{0,900}\[1, 2, 3, 4, 5\]\.map[\s\S]{0,700}<\/RateRing>/, f);
  assert.match(src('lib/motionKit.tsx'), /const loop = useSwitch\('loopLook'\);/);
});
