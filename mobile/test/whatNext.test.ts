import { test } from 'node:test';
import assert from 'node:assert/strict';
import { withChoice } from '../src/lib/whatNext.ts';
test('choices: a tap adds, a second tap removes, never more than 3', () => {
  let c = withChoice([], 'a', ' Open the door '); assert.deepEqual(c, [{ post: 'a', label: 'Open the door' }]);
  for (const x of ['b', 'c', 'd']) c = withChoice(c, x, x); assert.deepEqual(c.map(x => x.post), ['a', 'b', 'c']);
  assert.deepEqual(withChoice(c, 'b', '').map(x => x.post), ['a', 'c']);
});
