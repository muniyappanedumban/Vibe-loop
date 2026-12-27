import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');

test('a chat row is read out with its unread count and last words, never those of a locked chat or a hidden message', () => {
  const said = /const said = \[(.*)\]\.filter/.exec(s)?.[1] ?? '';
  assert.match(said, /^c\.title, fresh && .*c\.unread/); assert.match(said, /c\.locked \? '[^']+' : c\.request \? '[^']+' : hushed \? '' : lastSays/);
  assert.match(s, /<PressScale accessibilityRole="button" accessibilityLabel=\{said\} onPress=\{onPress\}/);
});
test("the hour on the ring of stories has a number a screen reader can say", () => assert.match(readFileSync(new URL('../src/engines/DayArc.tsx', import.meta.url), 'utf8'), /accessibilityValue=\{\{ min: 0, max: 23, now: /));
