import test from 'node:test';
import assert from 'node:assert/strict';
import { viewOnceChoice, isSealedOnce, canShowOnce, dropOnce, mayCopyOrForward, onceMediaHidden } from '../src/chat/sealedOnce';
import { CANT_OPEN } from '../src/lib/encryptionWords';

test('sealed chats never leave a view-once stuck: the button is hidden unless the switch is on (1:1 only)', () => {
  assert.equal(viewOnceChoice({ sealed: false, group: false, on: false }), 'plain');
  assert.equal(viewOnceChoice({ sealed: true, group: false, on: false }), 'hidden');
  assert.equal(viewOnceChoice({ sealed: true, group: false, on: true }), 'sealed');
  assert.equal(viewOnceChoice({ sealed: true, group: true, on: true }), 'hidden');
});

test('only an unopened sealed view-once from someone else, with something to show, opens', () => {
  const m = { id: 'a', kind: 'viewonce', sealedOnce: true, from: 'u1', plain: 'hi' };
  assert.ok(isSealedOnce(m) && canShowOnce(m));
  assert.ok(!canShowOnce({ ...m, from: 'me' }));
  assert.ok(!canShowOnce({ ...m, opened: true }));
  assert.ok(!canShowOnce({ ...m, plain: CANT_OPEN }));
  assert.ok(canShowOnce({ ...m, plain: '', media: [{}] }));
  assert.ok(!isSealedOnce({ id: 'b', kind: 'viewonce' }));
});

test('after the ack only the tombstone stays on this phone', () => {
  const out = dropOnce([{ id: 'a', kind: 'viewonce', sealedOnce: true, plain: 'secret', media: [{}], enc: { v: 2 } }, { id: 'b', plain: 'keep' }], 'a');
  assert.deepEqual([out[0].plain, out[0].media, out[0].enc, out[0].opened], [undefined, undefined, null, true]);
  assert.equal(out[1].plain, 'keep');
});

test('view-once is never copied or forwarded', () => {
  assert.ok(!mayCopyOrForward({ id: 'a', kind: 'viewonce' }));
  assert.ok(mayCopyOrForward({ id: 'b', kind: 'text' }));
});

test('v3 Sealed: photos and videos are hidden for view-once instead of failing on send', () => {
  assert.ok(onceMediaHidden({ viewOnce: true, once: 'sealed', sealedMedia: false }));
  assert.ok(!onceMediaHidden({ viewOnce: true, once: 'sealed', sealedMedia: true }));
  assert.ok(!onceMediaHidden({ viewOnce: false, once: 'sealed', sealedMedia: false }));
  assert.ok(!onceMediaHidden({ viewOnce: true, once: 'plain', sealedMedia: false }));
});
