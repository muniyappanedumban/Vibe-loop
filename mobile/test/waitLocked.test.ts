// Words in an encrypted chat written without a connection: kept locked on the phone, encrypted for the others when they go, never sent as plain text.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8'), chat = src('chat/useChat.ts'), box = src('lib/outbox.ts'), room = src('chat/screens/Chats.tsx');
test('the queue holds the locked words only: no text, no words in its label', () => {
  const keep = chat.slice(chat.indexOf('const keep = () =>'), chat.indexOf('return true; };')); assert.match(keep, /body: \{ id, kind: 'text', lock/); assert.match(keep, /label: 'Message' \}/); assert.doesNotMatch(keep, /\btext[,:](?! string)/);
});
test('a locked message goes through the encrypted way or not at all', () => {
  assert.match(box, /it\.body\?\.lock \? await outGate\.locked\(it\) : await call/); const f = chat.slice(chat.indexOf('outGate.locked ='), chat.indexOf('outGate.no =')); assert.match(f, /chat\.sendSealed/); assert.match(f, /chat\.sendEncrypted/); assert.doesNotMatch(f, /chat\.send\(|call\(/);
});
test('both encrypted ways of the chat room keep the words when there is no connection; view-once and planned ones are not kept', () => {
  assert.equal(room.split('chat.sendOrKeep(').length - 1, 2); assert.match(chat, /may = !meta\.sendAt && !meta\.viewOnce/);
});
