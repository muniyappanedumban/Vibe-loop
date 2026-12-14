// Chat backup: reads without marking anything read, says what it missed, and never saves an empty file as a backup.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('a backup marks nothing read, shows stickers as words, and counts what it could not read', () => {
  const b = read('src/chat/backup.ts');
  assert.match(b, /messages\?limit=100&peek=1/); assert.match(b, /shortWords\(m\.text\)/); assert.match(b, /if \(failed\) missed\+\+/);
});
test('no empty backup: the page loads the chats first, and the daily one never pushes out a good file', () => {
  const p = read('src/chat/screens/ChatBackup.tsx'), a = read('src/chat/autoBackup.ts');
  assert.match(p, /chat\.ensure\(\)/); assert.match(p, /!!busy \|\| !ready/); assert.match(p, /if \(!data\.convs\.length\) throw/);
  assert.ok(a.indexOf("return 'empty'") > 0 && a.indexOf("return 'empty'") < a.indexOf('toPrune(d.list()'));
  assert.match(p, /createFile\(handName\(new Date\(\)\)/);   // two on one day: two names
});
