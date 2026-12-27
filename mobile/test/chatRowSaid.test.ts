import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');

test('a chat row is read out with its unread count and last words, never those of a locked chat or a hidden message', () => {
  const said = /const said = \[(.*)\]\.filter/.exec(s)?.[1] ?? '';
  assert.match(said, /^c\.title, fresh && .*c\.unread/); assert.match(said, /c\.locked \? '[^']+' : c\.request \? '[^']+' : hushed \? '' : lastSays/);
  assert.match(s, /<PressScale accessibilityRole="button" accessibilityLabel=\{said\} onPress=\{onPress\}/);
});
test("the hour on the ring of stories has a number a screen reader can say", () => assert.match(readFileSync(new URL('../src/engines/DayArc.tsx', import.meta.url), 'utf8'), /accessibilityValue=\{\{ min: 0, max: 23, now: /));
test('the modern list keeps the words of a locked chat and of a hidden message to itself, and is read out in full', () => {
  const v = readFileSync(new URL('../src/chat/screens/ChatListV2.tsx', import.meta.url), 'utf8');
  assert.match(v, /const preview = [^\n]*=> \(c\.locked \? [^:]+ : fx && c\.last && isHideFx\(c\.last\.effect\) && c\.last\.from !== 'me' \? [^:]+ : c\.last \? lastLine/);
  assert.equal(v.split('accessibilityLabel={said(c)}').length, 3); assert.doesNotMatch(v, /accessibilityLabel=\{c\.title\}/);
});
