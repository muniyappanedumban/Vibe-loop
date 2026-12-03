import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { hasOwnControls, pressableWords } from '../src/chat/ownControls.ts';
test('a message with a button inside is not a button itself; plain words are', () => {
  for (const m of [{ kind: 'file' }, { kind: 'snap' }, { kind: 'viewonce' }, { kind: 'poll', poll: {} }, { kind: 'post', ref: {} }, { kind: 'voice', attachment: { url: '/media/a' } }]) assert.equal(hasOwnControls(m, false), true, m.kind);
  for (const m of [{ kind: 'text' }, { kind: 'call' }, { kind: 'voice', pending: true, attachment: { url: '/media/a' } }]) assert.equal(hasOwnControls(m, false), false, m.kind); assert.equal(hasOwnControls({ kind: 'text' }, true), true);
});
test('its actions are still reachable without a long press', () => {
  const s = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); assert.match(s, /ownControls \? <Pressable onPress=\{onLong\}/); assert.match(s, /tabIndex=\{ownControls \? -1 : undefined\}/);
});
test('links, names and hidden words count; plain, bold and half-typed ones do not', () => {
  for (const t of ['see https://vibeloop.example/a', 'hi @asha_1', 'it is ||Tom||']) assert.equal(pressableWords(t), true, t);
  for (const t of ['see you at 5', '*bold*', 'a || b', '@ab', 'http']) assert.equal(pressableWords(t), false, t);
});
test('hidden words are not in the text before they are opened', () => {
  const l = readFileSync('src/chat/smart.tsx', 'utf8').split('\n').find(x => x.includes('hidden_words'))!; assert.equal(l.split('p.slice(2, -2)').length, 2); assert.match(l, /shown\[i \+ p\] \? <Text key=\{i\}>\{p\.slice\(2, -2\)\}<\/Text> :/);
});
