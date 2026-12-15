import { test } from 'node:test'; import assert from 'node:assert/strict'; import { dropRow, overSpot } from '../src/lib/dragShare.ts'; import { readFileSync } from 'node:fs';
test('the friend under the finger, a little outside counts, and nobody elsewhere', () => {
  const s = [{ id: 'a', x: 10, y: 100, w: 80, h: 90 }, { id: 'b', x: 110, y: 100, w: 80, h: 90 }, { id: 'gone', x: 0, y: 0, w: 0, h: 0 }];
  assert.equal(overSpot(s, 50, 150), 'a'); assert.equal(overSpot(s, 115, 95), 'b'); assert.equal(overSpot(s, 50, 300), null); assert.equal(overSpot(s, 0, 0), null); assert.deepEqual(dropRow([1, 2, 3, 4, 5]), [1, 2, 3, 4]);
});
test('every part is behind its own switch', () => {
  const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  assert.match(src('chat/screens/People.tsx'), /useFeature\('moodByHand'\)/); assert.match(src('chat/screens/Mood.tsx'), /useFeature\('moodReplies'\)/); assert.match(src('chat/screens/Chats.tsx'), /useFeature\('dragShare'\)/);
});
