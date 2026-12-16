import test from 'node:test';
import assert from 'node:assert/strict';
import { monthNow, monthStep, share } from '../src/lib/myBills';
test('months go over the year, and the month is India’s', () => {
  assert.equal(monthStep('2026-01', -1), '2025-12'); assert.equal(monthStep('2026-12', 1), '2027-01'); assert.equal(monthStep('2026-05', 0), '2026-05');
  assert.equal(monthNow(Date.parse('2026-11-30T19:00:00Z')), '2026-12');
});
test('a bar is never longer than the card', () => { assert.equal(share(50, 200), 25); assert.equal(share(5, 0), 0); assert.equal(share(-5, 10), 0); assert.equal(share(30, 20), 100); });
