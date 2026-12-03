import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { hasOwnControls } from '../src/chat/ownControls.ts';
test('a message with a button inside is not a button itself; plain words are', () => {
  for (const m of [{ kind: 'file' }, { kind: 'snap' }, { kind: 'viewonce' }, { kind: 'poll', poll: {} }, { kind: 'post', ref: {} }, { kind: 'voice', attachment: { url: '/media/a' } }]) assert.equal(hasOwnControls(m, false), true, m.kind);
  for (const m of [{ kind: 'text' }, { kind: 'call' }, { kind: 'voice', pending: true, attachment: { url: '/media/a' } }]) assert.equal(hasOwnControls(m, false), false, m.kind); assert.equal(hasOwnControls({ kind: 'text' }, true), true);
});
test('its actions are still reachable without a long press', () => {
  const s = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); assert.match(s, /ownControls \? <Pressable onPress=\{onLong\}/); assert.match(s, /tabIndex=\{ownControls \? -1 : undefined\}/);
});
