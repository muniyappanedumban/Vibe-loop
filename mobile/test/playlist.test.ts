import test from 'node:test';
import assert from 'node:assert/strict';
import { leftOf, moved, partOf } from '../src/lib/playlist.ts';
test('how far and how long still', () => {
  assert.equal(partOf(30, 120), 0.25); assert.equal(partOf(500, 120), 1); assert.equal(partOf(5, null), null);
  assert.equal(leftOf(60, 600), 9); assert.equal(leftOf(590, 600), 1); assert.equal(leftOf(5, null), null); assert.equal(leftOf(700, 600), null);
});
test('moving an entry never loses one', () => {
  const l = ['a', 'b', 'c']; assert.deepEqual(moved(l, 'b', -1), ['b', 'a', 'c']); assert.deepEqual(moved(l, 'b', 1), ['a', 'c', 'b']);
  for (const [id, by] of [['a', -1], ['c', 1], ['x', 1]] as const) assert.deepEqual(moved(l, id, by), l); assert.deepEqual(l, ['a', 'b', 'c']);
});
