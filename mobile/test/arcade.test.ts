import test from 'node:test';
import assert from 'node:assert/strict';
import { ROAD, RAIL, RING, BEATS, answer, boutNew, boutStep, points, railNew, railStep, railWay, roadNew, roadStep, secondsLeft, steer, type Bout } from '../src/lib/games16/arcade';
import { rng } from '../src/lib/games';
/** Goes for the lane with the longest free road, one lane at a time, and never into a car beside it. */
const clearLane = (s: ReturnType<typeof roadNew>) => {
  const d = (l: number) => Math.min(999, ...s.others.filter(o => o.lane === l && o.z > -6).map(o => o.z)); const to = [0, 1, 2].sort((a, b) => d(b) - d(a) || Math.abs(a - s.lane) - Math.abs(b - s.lane))[0];
  const step = s.lane + Math.sign(to - s.lane); return d(step) > 7 ? step : s.lane;
};
test('the road can always be driven to the end, and standing still in one lane can not', () => {
  for (let seed = 1; seed <= 30; seed++) {
    const r = rng(seed); let s = roadNew(), i = 0; while (!s.over && i++ < 20000) { const l = clearLane(s); if (l !== s.lane) s = steer(s, l > s.lane ? 1 : -1); s = roadStep(s, 16, r); for (const z of new Set(s.others.map(o => o.z))) assert.ok(s.others.filter(o => o.z === z).length < 3, 'a lane stays free'); }
    assert.equal(s.over, 'won', `seed ${seed}`);
  }
  const r = rng(5); let s = roadNew(); for (let i = 0; i < 20000 && !s.over; i++) s = roadStep(s, 16, r); assert.equal(s.over, 'lost'); assert.equal(s.bumps, ROAD.lives); assert.equal(steer(s, 1), s);
});
test('the car stays on the road', () => { let s = roadNew(); for (let i = 0; i < 5; i++) s = steer(s, -1); assert.equal(s.lane, 0); for (let i = 0; i < 5; i++) s = steer(s, 1); assert.equal(s.lane, 2); });
test('each train reaches its platform when the points are set in time; three wrong ones end it', () => {
  assert.deepEqual([railWay(0, 0), railWay(0, 1), railWay(1, 0), railWay(1, 1)], [0, 0, 1, 2]);
  const r = rng(3); let s = railNew(), i = 0;
  while (!s.over && i++ < 20000) { const a = s.trains.find(t => t.x < RAIL.a), b = s.trains.find(t => t.a === 1 && t.b === undefined); if (a && (a.want === 0 ? 0 : 1) !== s.a) s = points(s, 'a'); if (b && (b.want === 1 ? 0 : 1) !== s.b) s = points(s, 'b'); s = railStep(s, 16, r); }
  assert.equal(s.over, 'won'); assert.equal(s.right, RAIL.trains); assert.equal(s.lives, RAIL.lives);
  let w = railNew(); for (let k = 0; k < 20000 && !w.over; k++) w = railStep(w, 16, () => 0.99); assert.equal(w.over, 'lost'); assert.equal(w.right, 0);
});
test('the bout: right answers win it, late and wrong ones lose it, and a tap before the move is nothing', () => {
  const r = rng(9); let s: Bout = boutNew(); assert.equal(answer(s, 'push'), s);
  while (!s.over) { s = boutStep(s, 16, r); if (s.cue) s = answer(s, BEATS[s.cue]); } assert.equal(s.over, 'won'); assert.equal(s.mine, RING.rounds); assert.equal(s.last, 'great');
  let l: Bout = boutNew(); for (let i = 0; i < 20000 && !l.over; i++) l = boutStep(l, 16, r); assert.equal(l.over, 'lost'); assert.equal(l.last, 'late');
  const c: Bout = { ...boutNew(), cue: 'rush', left: 100, full: 1000 }; assert.equal(answer(c, 'side').pos, 1); assert.equal(answer(c, 'push').pos, -1);
});
test('the time a day: none set is no limit', () => { assert.equal(secondsLeft(null, 50), null); assert.equal(secondsLeft({ open: true, why: null, minutesADay: null }, 50), null); assert.equal(secondsLeft({ open: true, why: null, minutesADay: 1 }, 50), 10); assert.equal(secondsLeft({ open: true, why: null, minutesADay: 1 }, 500), 0); });
