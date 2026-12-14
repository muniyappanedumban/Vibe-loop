import { test } from 'node:test';
import assert from 'node:assert/strict';
import { batchItems, multiMax, photoQuality, sortOf } from '../src/lib/multiSend';
test('the max follows the admin within 2..50, else 10', () => {
  assert.equal(multiMax(undefined), 10);
  assert.equal(multiMax(1), 10);
  assert.equal(multiMax(5), 5);
  assert.equal(multiMax(500), 50);
});
test('mixed types are told apart', () => {
  assert.deepEqual(['image/jpeg', 'video/mp4', 'audio/mpeg', 'application/pdf', 'application/msword', ''].map(sortOf), ['photo', 'video', 'audio', 'pdf', 'document', 'document']);
});
test('original quality skips our compression only when on', () => {
  assert.equal(photoQuality(true, 0.75), 1);
  assert.equal(photoQuality(false, 0.75), 0.75);
});
test('one item per file, in order, caption and reply on the first', () => {
  const r = batchItems(['/media/a.jpg', '/media/b.pdf'], ['i1', 'i2'], { caption: ' hi ', replyTo: 'm9', expireAfterSec: 3600 });
  assert.deepEqual(r, [
    { id: 'i1', kind: 'file', text: 'hi', attachment: { url: '/media/a.jpg' }, replyTo: 'm9', expireAfterSec: 3600 },
    { id: 'i2', kind: 'file', text: '', attachment: { url: '/media/b.pdf' }, expireAfterSec: 3600 },
  ]);
});
