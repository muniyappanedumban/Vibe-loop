// List E: planned messages apart from the chat, edit before their time, refused ones delete-only.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
test('rules', () => {
  const s = fs.readFileSync(new URL('../src/chat/PlannedStrip.tsx', import.meta.url), 'utf8');
  assert.match(s, /'GET', `\/conv\/\$\{convId\}\/planned`/); assert.match(s, /!m\.notSent && m\.text != null \? <Pressable/); assert.match(s, /m\.notSent \? 'Delete' : 'Cancel'/);
  assert.match(fs.readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'), /messages\?planned=apart&limit=/);
});
