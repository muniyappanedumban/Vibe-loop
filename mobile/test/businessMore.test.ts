import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ago, bars, dayLabel, stars, waitingFirst, type Numbers } from '../src/lib/businessMore';

test('numbers: labels and bars come from the counts only', () => {
  const z = { visit: 0, call: 0, directions: 0, message: 0 };
  const n: Numbers = { days: 2, total: { ...z, visit: 6 }, perDay: [{ day: '20261213', ...z, visit: 2 }, { day: '20261214', ...z, visit: 4 }], followers: 0, note: '' };
  assert.deepEqual(bars(n, 'visit'), [0.5, 1]); assert.deepEqual(bars(n, 'call'), [0, 0]); assert.equal(dayLabel('20261214'), '14 Dec');
});
test('stars, waiting first, and time ago', () => {
  assert.equal(stars(4), '★★★★☆'); assert.equal(stars(9), '★★★★★');
  const c = (id: string, answered: boolean, lastAt: number) => ({ id, name: id, handle: id, convId: id, messages: 1, lastAt, answered });
  assert.deepEqual(waitingFirst([c('a', true, 9), c('b', false, 1), c('c', false, 5)]).map(x => x.id), ['c', 'b', 'a']);
  assert.equal(ago(0, 30 * 60000), '30 min'); assert.equal(ago(0, 5 * 3600000), '5 h'); assert.equal(ago(0, 3 * 86400000), '3 d');
});
