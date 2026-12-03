// List E: planned messages apart from the chat, edit before their time, refused ones delete-only.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('rules', () => {
  const s = __RFS(new URL('../src/chat/PlannedStrip.tsx', import.meta.url), 'utf8');
  assert.match(s, /'GET', `\/conv\/\$\{convId\}\/planned`/); assert.match(s, /!m\.notSent && !m\.enc && m\.text != null \? <Pressable/); assert.match(s, /m\.notSent \? 'Delete' : 'Cancel'/);
  assert.match(__RFS(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'), /messages\?planned=apart&limit=/);
});
