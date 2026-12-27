import test from 'node:test'; import assert from 'node:assert/strict';
import { lastLine } from '../src/chat/lastLine';
const t = (_: string, w: string) => w, L = (what?: string, text = '') => ({ text, at: 5, what });
test('the chat list names a message without words for what it is', () => {
  assert.equal(lastLine(L(undefined, 'hello'), undefined, t), 'hello');
  assert.equal(lastLine(L('post'), undefined, t), 'Shared a post'); assert.equal(lastLine(L('thing'), undefined, t), 'Shared a card'); assert.equal(lastLine(L('voice'), undefined, t), 'Voice message'); assert.equal(lastLine(L('image'), undefined, t), 'Photo');
  assert.equal(lastLine(L(), undefined, t), 'Open to see this message', 'an older server says nothing: never "a post"'); assert.equal(lastLine(L('constructor'), undefined, t), 'Open to see this message');
});
test('a locked message shows its words only when this phone opened that very message', () => {
  const no = 'Locked message. Open to read it', h = { at: 5, plain: 'see you', kind: 'text' };
  assert.equal(lastLine(L('sealed'), h, t, 'CANT'), 'see you'); assert.equal(lastLine(L('sealed'), undefined, t, 'CANT'), no);
  assert.equal(lastLine(L('sealed'), { ...h, at: 4 }, t, 'CANT'), no); assert.equal(lastLine(L('sealed'), { ...h, plain: 'CANT' }, t, 'CANT'), no);
  assert.equal(lastLine(L('sealed'), { ...h, sealedOnce: true }, t, 'CANT'), no); assert.equal(lastLine(L('once'), h, t, 'CANT'), 'To open once'); assert.equal(lastLine(L('deleted'), h, t, 'CANT'), 'Message deleted');
});
