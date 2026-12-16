import test from 'node:test';
import assert from 'node:assert/strict';
import { dateIn, dayOf, daysFrom } from '../src/lib/shopBookRules';
test('days are India’s days', () => {
  assert.equal(dayOf(Date.parse('2026-12-16T18:29:00Z')), '2026-12-16'); assert.equal(dayOf(Date.parse('2026-12-16T18:31:00Z')), '2026-12-17');
  assert.deepEqual(daysFrom(Date.parse('2026-12-30T10:00:00Z'), 3, ['2026-12-31']), ['2026-12-30', '2027-01-01', '2027-01-02']);
});
test('a closed day as people write it', () => { assert.equal(dateIn('25/12/2026'), '2026-12-25'); assert.equal(dateIn('2026-12-25'), '2026-12-25'); assert.equal(dateIn('31-02-2026'), null); assert.equal(dateIn('tomorrow'), null); });
