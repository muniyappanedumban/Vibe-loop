// "Priya joined" is a note about the group: a quiet line, not a bubble, and never "You: Priya joined" in the list.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('group notes are not drawn as messages', () => {
  const c = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.match(c, /m\.kind === 'system' \? <SystemLine text=\{m\.text\}( word=\{sky2\?\.word\})? \/> :/); assert.match(c, /c\.last\.kind !== 'system' \? 'You: '/);
  const l = readFileSync(new URL('../src/chat/screens/ChatListV2.tsx', import.meta.url), 'utf8'); assert.doesNotMatch(l, /\{c\.last\?\.text \?\?/);   // a sticker's code
});
