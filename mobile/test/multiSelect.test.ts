import { test } from 'node:test';
import assert from 'node:assert/strict';
import { forEach, outcome, stillThere, toggle } from '../src/lib/multiSelect';
test('picking starts, adds, removes, and ends with the last one', () => {
  assert.deepEqual(toggle(null, 'a'), ['a']);
  assert.deepEqual(toggle(['a'], 'b'), ['a', 'b']);
  assert.deepEqual(toggle(['a', 'b'], 'a'), ['b']);
  assert.equal(toggle(['a'], 'a'), null);
});
test('chats that left the list drop out', () => {
  assert.deepEqual(stillThere(['a', 'b'], ['b', 'c']), ['b']);
  assert.equal(stillThere(['a'], ['c']), null);
  assert.equal(stillThere(null, ['a']), null);
});
test('one failure does not stop the rest, and it is said', async () => {
  const r = await forEach(['a', 'b', 'c'], async id => { if (id === 'b') throw new Error('no'); });
  assert.deepEqual(r, { done: 2, failed: 1 });
  assert.equal(outcome(2, 1, 'Archived').bad, true);
  assert.deepEqual(outcome(1, 0, 'Archived'), { text: 'Archived: 1 chat', bad: false });
});
