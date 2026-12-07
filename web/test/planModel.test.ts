import { test } from 'node:test';
import assert from 'node:assert/strict';
import { plannerOn, istDay, dayStart, monthOf, shift, weeks, runningOn, inMonth, monthName } from '../src/planModel.ts';

test('off unless the server says exactly true', () => {
  assert.equal(plannerOn(undefined), false); assert.equal(plannerOn({ 'adworks.planner': 'true' }), false); assert.equal(plannerOn({ 'adworks.planner': true }), true);
});
test('days are India days', () => {
  const t = Date.parse('2026-12-05T19:00:00Z');      // 00:30 on 6 Dec in India
  assert.equal(istDay(t), '2026-12-06'); assert.equal(istDay(dayStart('2026-12-06')), '2026-12-06'); assert.equal(istDay(dayStart('2026-12-06') - 1), '2026-12-05');
  assert.deepEqual(monthOf(t), { y: 2026, m: 12 }); assert.deepEqual(shift({ y: 2026, m: 12 }, 1), { y: 2027, m: 1 }); assert.deepEqual(shift({ y: 2027, m: 1 }, -1), { y: 2026, m: 12 });
  assert.equal(monthName({ y: 2026, m: 12 }), 'December 2026');
});
test('weeks start on Monday and cover the month', () => {
  const w = weeks({ y: 2026, m: 12 });      // 1 Dec 2026 is a Tuesday
  assert.equal(w[0][0], null); assert.equal(w[0][1], '2026-12-01'); assert.ok(w.every(x => x.length === 7));
  assert.equal(w.flat().filter(Boolean).length, 31); assert.equal(w.flat().filter(Boolean).at(-1), '2026-12-31');
});
test('a campaign shows on each India day it runs, and in its months', () => {
  const c = { id: 'c1', name: 'Diwali', status: 'approved', startAt: dayStart('2026-11-30') + 10 * 3_600_000, endAt: dayStart('2026-12-02') };
  assert.equal(runningOn([c], '2026-11-30').length, 1); assert.equal(runningOn([c], '2026-12-01').length, 1);
  assert.equal(runningOn([c], '2026-12-02').length, 0);      // ends at the start of the 2nd: not that day
  assert.equal(inMonth([c], { y: 2026, m: 11 }).length, 1); assert.equal(inMonth([c], { y: 2026, m: 12 }).length, 1); assert.equal(inMonth([c], { y: 2027, m: 1 }).length, 0);
});
