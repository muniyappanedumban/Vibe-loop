import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addPoint, clock, km, lengthOf, metresBetween, shape, thin, totals, whole, type Pt } from '../src/lib/myDayMove.ts';

const at = (n: number, s: number, acc = 10): Pt => ({ lat: 12.12 + n / 111_195, lng: 78.16, at: s * 1000, acc });
test('distance: 100 m north is about 100 m', () => assert.ok(Math.abs(metresBetween(at(0, 0), at(100, 0)) - 100) < 1));
test('a trip keeps only believable points', () => {
  let l: Pt[] = []; for (const p of [at(0, 0), at(2, 2), at(10, 8), at(900, 9), at(20, 16, 80), at(21, 17)]) l = addPoint(l, p, 'walk');
  assert.deepEqual(l.map(p => p.at / 1000), [0, 8, 17]);      // standing still, a jump and an unsure point are left out
  assert.ok(Math.abs(lengthOf(l) - 21) < 1); assert.equal(addPoint(l, { ...at(60, 22) }, 'cycle').length, 4);
});
test('the drawing stays in its box', () => {
  const n = shape([[12, 78], [12.001, 78.002], [12.002, 78]], 100, 60).match(/[\d.]+ [\d.]+/g)!.map(x => x.split(' ').map(Number));
  assert.ok(n.length === 3 && n.every(([x, y]) => x >= 0 && x <= 100 && y >= 0 && y <= 60)); assert.equal(shape([[12, 78]], 10, 10), '');
  assert.deepEqual([thin([1, 2, 3]).length, thin(Array.from({ length: 999 }, (_, i) => i), 5)], [3, [0, 250, 499, 749, 998]]);
});
test('words', () => { assert.deepEqual([clock(65), clock(3661), km(950), km(1500)], ['1:05', '1:01:01', '950 m', '1.50 km']); assert.deepEqual([whole('30', 1, 60), whole('0', 1, 60), whole('3.5', 1, 60), whole('', 1, 60)], [30, null, null, null]); });
test('totals add days and skip broken values', () => {
  const e = (kind: any, value: any) => ({ id: kind + Math.random(), kind, at: 1, value });
  assert.deepEqual(totals([[e('steps', { n: 4000 }), e('route', { sec: 600, metres: 800 }), e('water', 5)], [], [e('yoga', { minutes: 12 }), e('activity', { minutes: NaN }), e('meal', {}), e('workout', null)]]),
    { steps: 4000, metres: 800, minutes: 22, trips: 1, workouts: 1, yoga: 1, activities: 1, water: 5, meals: 1, days: 2 });
});

test('steps: the iPhone says why it asks, the Ads app never asks, and a missing birth date can be added on the spot', async () => {
  const { readFileSync } = await import('node:fs'); const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
  assert.match(JSON.parse(src('app.json')).expo.ios.infoPlist.NSMotionUsageDescription, /My Day/);
  assert.match(src('app.config.js'), /blockedPermissions: .*'android\.permission\.ACTIVITY_RECOGNITION'/);   // 21 Dec first Play release: no app build asks for the step counter
  for (const f of ['src/components/MyDayPart.tsx', 'src/screens/MyDay.tsx']) assert.match(src(f), /p\.why === 'age'.*<BirthDateCard show=\{show\} saved=\{g\.load\}/);
});
