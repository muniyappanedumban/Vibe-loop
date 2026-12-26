import { test } from 'node:test'; import assert from 'node:assert/strict';
import { dayWord, incomeWord, reachWord } from '../src/lib/finalLabel';

test('final only where the server closed it', () => {
  assert.equal(dayWord('2026-12-25', '2026-12-26'), 'final'); assert.equal(dayWord('2026-12-26', '2026-12-26'), 'estimated'); assert.equal(dayWord('2026-12-25', null), null);
  assert.equal(reachWord('active', '2026-12-26'), 'estimated'); assert.equal(reachWord('completed', '2026-12-26'), 'final'); assert.equal(reachWord('completed', undefined), null);
  assert.equal(incomeWord(true), 'final'); assert.equal(incomeWord(false), 'estimated'); assert.equal(incomeWord(undefined), null);
});
