import test from 'node:test'; import assert from 'node:assert/strict';
import { aboutMin, ageOf, choices, kmBetween, minutesLeft, running } from '../src/lib/liveLocation';
test('only the times the admin allows, and a share that is over is not running', () => {
  assert.deepEqual(choices(480), [15, 60, 480]); assert.deepEqual(choices(60), [15, 60]); assert.deepEqual(choices(15), [15]);
  assert.deepEqual(running([{ id: 'a', convId: 'c', until: 10 }, { id: 'b', convId: 'd', until: 30 }], 20).map(s => s.id), ['b']);
  assert.equal(minutesLeft(61_000, 0), 2); assert.equal(minutesLeft(0, 5), 0);
});
test('an old point is called old', () => { assert.equal(ageOf(0, 30_000).kind, 'now'); assert.deepEqual(ageOf(0, 180_000), { kind: 'min', n: 3 }); assert.equal(ageOf(0, 600_000).kind, 'old'); });
test('distance', () => { const d = kmBetween({ lat: 13.0827, lng: 80.2707 }, { lat: 12.9716, lng: 77.5946 }); assert.ok(d > 285 && d < 295); });
test('on my way: about how long', () => { assert.deepEqual([50, 1000, 11000].map(aboutMin), [1, 4, 39]); });
