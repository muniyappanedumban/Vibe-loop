import test from 'node:test';
import assert from 'node:assert/strict';
import { typedNumbers } from '../src/lib/typedNumbers';

test('typed numbers: lines, commas, spaces inside a number, no duplicates', () => {
  assert.deepEqual(typedNumbers('98765 43210\n+91 91234-56789, 98765 43210;12345\n\nhello'), ['98765 43210', '+91 91234-56789']);
  assert.deepEqual(typedNumbers(''), []);
  assert.equal(typedNumbers(Array.from({ length: 600 }, (_, i) => String(9000000000 + i)).join('\n')).length, 500);
});
