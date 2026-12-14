import { test } from 'node:test';
import assert from 'node:assert/strict';
import { istDay, monthGrid, shiftMonth } from '../src/lib/dropCalendar';

const IST = (y: number, mo: number, d: number, h = 12, mi = 0) => Date.UTC(y, mo - 1, d, h, mi) - (5 * 60 + 30) * 60_000;

test('a Drop at 00:30 India time belongs to that India day, not the UTC day before', () => {
  assert.equal(istDay(IST(2026, 12, 8, 0, 30)), '2026-12-08');
});

test('December 2026: whole weeks from Monday, the right counts, days outside the month marked', () => {
  const g = monthGrid(IST(2026, 12, 15), [IST(2026, 12, 8, 9), IST(2026, 12, 8, 21), IST(2026, 12, 31, 23, 30), IST(2027, 1, 1, 0, 10)]);
  assert.match(g.title, /December 2026/);
  assert.ok(g.weeks.every(w => w.length === 7));
  const all = g.weeks.flat();
  assert.equal(all[0].key, '2026-11-30');                  // 1 Dec 2026 is a Tuesday: Monday 30 Nov leads
  assert.equal(all[0].inMonth, false);
  assert.equal(all.find(d => d.key === '2026-12-08')!.count, 2);
  assert.equal(all.find(d => d.key === '2026-12-31')!.count, 1);
  assert.equal(all.filter(d => d.inMonth).length, 31);
  assert.equal(all.reduce((n, d) => n + (d.inMonth ? d.count : 0), 0), 3);   // the 1 January one is not December's
});

test('the arrows move one month in India time', () => {
  const dec = IST(2026, 12, 31, 23, 30);
  assert.match(monthGrid(shiftMonth(dec, 1), []).title, /January 2027/);
  assert.match(monthGrid(shiftMonth(dec, -1), []).title, /November 2026/);
});
