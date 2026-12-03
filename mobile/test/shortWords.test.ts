import { test } from 'node:test'; import assert from 'node:assert/strict';
import { shortWords } from '../src/chat/shortWords'; import { customToken } from '../src/lib/stickerRules';
test('codes and secrets never show in one-line views; ordinary text is untouched', () => {
  for (const [t, w] of [['[[b:7]]', 'Sticker'], [customToken({ shape: 0, paint: 3, words: 'வணக்கம் 5%]' }), 'Sticker'], ['[[mystery:my secret]]', 'Special card'], ['[[place:11.0,77.0|Home]]', 'Special card'], ['see [[b:7]]', 'see [[b:7]]'], ['hi', 'hi']]) assert.equal(shortWords(t), w);
});
