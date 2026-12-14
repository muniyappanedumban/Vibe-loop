import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sortBoard, boardFull, canManageBoard, canRemoveComment } from '../src/lib/townBoard.ts';
test('pinned first, newest pin first, then newest', () => {
  const xs = [{ id: 'a', text: '', at: 1, pinned: false, comments: 0 }, { id: 'b', text: '', at: 2, pinned: true, pinnedAt: 5, comments: 0 }, { id: 'c', text: '', at: 3, pinned: false, comments: 0 }, { id: 'd', text: '', at: 0, pinned: true, pinnedAt: 9, comments: 0 }];
  assert.deepEqual(sortBoard(xs).map(x => x.id), ['d', 'b', 'c', 'a']);
});
test('who may manage and remove', () => {
  assert.equal(boardFull(20, 20), true); assert.equal(boardFull(3, 20), false);
  assert.equal(canManageBoard('admin'), true); assert.equal(canManageBoard('moderator'), false); assert.equal(canManageBoard(null), false);
  assert.equal(canRemoveComment('member', true), true); assert.equal(canRemoveComment('member', false), false); assert.equal(canRemoveComment('moderator', false), true);
});
