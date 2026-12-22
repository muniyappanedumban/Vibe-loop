import { test } from 'node:test';
import assert from 'node:assert/strict';
import { leaveBy, spendLeft, studyPlan } from '../src/lib/myDayExtra';

test('study plan spreads topics over days left', () => {
  const p = studyPlan([{ name: 'Maths', topics: 10, done: 4, exam: '2026-12-24' }, { name: 'Old', topics: 3, done: 1, exam: '2026-12-01' }], '2026-12-21');
  assert.deepEqual(p, [{ name: 'Maths', today: 2, daysLeft: 3 }]);
});
test('spend limit for today', () => {
  const r = spendLeft(3100, [{ day: '2026-12-01', amount: 100 }, { day: '2026-12-21', amount: 50 }], '2026-12-21');
  assert.equal(r.perDay, Math.floor(3000 / 11)); assert.equal(r.today, r.perDay - 50); assert.equal(r.spentToday, 50);
});
test('leave by', () => {
  assert.equal(leaveBy('09:30', 45, 10), '08:35'); assert.equal(leaveBy('00:10', 30, 0), '23:40'); assert.equal(leaveBy('25:00', 5, 0), null);
});
