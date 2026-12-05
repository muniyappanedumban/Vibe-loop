import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mergeMedia, canSetCover, canRemoveMedia, isShareableMedia } from '../src/lib/townMedia.ts';
const it = (id: string, at: number) => ({ id, kind: 'image', url: '/media/x', caption: '', at, mine: false });
test('pages merge without repeats', () => { assert.deepEqual(mergeMedia([it('a', 3)], [it('a', 3), it('b', 2)]).map(x => x.id), ['a', 'b']); });
test('who may', () => {
  assert.equal(canSetCover('admin'), true); assert.equal(canSetCover('member'), false);
  assert.equal(canRemoveMedia({ mine: true }, false), true); assert.equal(canRemoveMedia({ mine: false }, false), false); assert.equal(canRemoveMedia({ mine: false }, true), true);
  assert.equal(isShareableMedia('video'), true); assert.equal(isShareableMedia('file'), false);
});
