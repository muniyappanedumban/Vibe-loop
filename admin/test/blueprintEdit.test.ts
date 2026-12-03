import { test } from 'node:test';
import assert from 'node:assert/strict';
import { add, copy, move, remove, setProp, show, words } from '../src/blueprintEdit.ts';

test('blocks: every change gives unique ids the server accepts and leaves the old list alone', () => {
  let b = add(add([], 'contentCard'), 'contentCard'); const first = b;
  assert.deepEqual(b.map(x => x.id), ['contentcard', 'contentcard-2']);
  b = copy(setProp(b, 0, 'postId', 'p1'), 0);
  assert.deepEqual(b.map(x => [x.id, x.props?.postId]), [['contentcard', 'p1'], ['contentcard-3', 'p1'], ['contentcard-2', undefined]]);
  assert.ok(b.every(x => /^[a-z0-9_-]{1,32}$/.test(x.id)));
  assert.deepEqual(move(b, 0, 1).map(x => x.id), ['contentcard-3', 'contentcard', 'contentcard-2']); assert.equal(move(b, 0, -1), b);
  assert.equal(show(b, 1, false)[1].visible, false); assert.equal(remove(b, 1).length, 2);
  assert.deepEqual(setProp(b, 0, 'postId', undefined)[0].props, {}); assert.deepEqual(first[0].props, {});
});
test('names are words', () => assert.equal(words('contentCard'), 'Content card'));
