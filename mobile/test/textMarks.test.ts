import test from 'node:test';
import assert from 'node:assert/strict';
import { changes, joined, moved, pickSome, type Mark } from '../src/lib/textMarks';

const M: Mark[] = [{ op: 'gone', was: 'the', now: '' }, { op: 'same', was: ' the shop', now: ' the shop' }, { op: 'change', was: ' opens', now: ' is open' }, { op: 'add', was: '', now: ' today' }];
test('all changes taken is the new text, all left out is the own text', () => {
  assert.equal(joined(M, []), 'the shop is open today'); assert.equal(joined(M, [0, 2, 3]), 'the the shop opens'); assert.equal(joined(M, [2]), 'the shop opens today');
  assert.equal(changes(M), 3); assert.equal(joined([], []), ''); assert.equal(changes([]), 0);
});
test('languages: each once, never more than the most', () => {
  assert.deepEqual(pickSome(['hi'], 'ta'), ['hi', 'ta']); assert.deepEqual(pickSome(['hi', 'ta'], 'hi'), ['ta']); assert.deepEqual(pickSome(['a', 'b'], 'c', 2), ['a', 'b']);
});
test('a step moves by one and never out of the list', () => {
  assert.deepEqual(moved(['a', 'b', 'c'], 1, -1), ['b', 'a', 'c']); assert.deepEqual(moved(['a', 'b'], 1, 1), ['a', 'b']); assert.deepEqual(moved(['a'], 5, -1), ['a']);
});
