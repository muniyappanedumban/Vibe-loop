import { test } from 'node:test';
import assert from 'node:assert/strict';
import { paise } from '../src/tierLimits.ts';
test('membership price limits go out in paise, only when the server would take them', () => {
  assert.deepEqual(paise('10', '100000'), { tierMin: 1000, tierMax: 10_000_000 }); assert.deepEqual(paise(' 49.5 ', '499.99'), { tierMin: 4950, tierMax: 49_999 });
  for (const [a, b] of [['9', '100'], ['200', '100'], ['10', '100001'], ['', '100'], ['10', '1e5'], ['ten', '20']]) assert.equal(paise(a, b), null);
});
