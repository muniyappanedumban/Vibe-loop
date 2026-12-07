import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cardLines } from '../src/lib/cardLines.ts';
test('text for a drawing: wraps at spaces, cuts long words and the end, never inside a letter', () => {
  assert.deepEqual(cardLines('  clay cups in Pune ', 9, 3), ['clay cups', 'in Pune']); assert.deepEqual(cardLines('', 9, 3), []);
  assert.deepEqual(cardLines('abcdefgh ij', 3, 9), ['abc', 'def', 'gh', 'ij']);
  assert.deepEqual(cardLines('aa bb cc dd', 2, 2), ['aa', 'b…']);
  assert.deepEqual(cardLines('ரியா', 1, 5), ['ரி', 'யா']);
});
