import { test } from 'node:test';
import assert from 'node:assert/strict';
import { whole } from '../src/adView.ts';

test('ad view limits take whole numbers in range only', () => {
  assert.equal(whole('0', 0, 1000), true); assert.equal(whole('1000', 0, 1000), true);
  assert.equal(whole('1001', 0, 1000), false); assert.equal(whole('-1', 0, 10), false); assert.equal(whole('2.5', 0, 10), false); assert.equal(whole('', 0, 10), false);
});
