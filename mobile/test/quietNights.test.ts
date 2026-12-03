import { test } from 'node:test'; import assert from 'node:assert/strict';
import { DAYS, nightWords } from '../src/chat/quietRules';
test('E/039: the words for one night; Monday is 0 as on the server', () => {
  assert.equal(DAYS[0], 'Monday'); assert.equal(DAYS.length, 7);
  assert.deepEqual([undefined, { off: true as const }, { from: 23, to: 8 }].map(nightWords), ['As usual', 'No quiet hours', '23:00–8:00']);
});
