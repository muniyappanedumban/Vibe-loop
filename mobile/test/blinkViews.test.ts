import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('looking at a Blink is told to the server: its ids begin with s_, so no id is left out', () => {
  assert.match(read('../../backend/app/models.py'), /__tablename__ = "sparks"\n.*nid\("s"\)/); const line = read('../src/chat/screens/Parity.tsx').split('\n').find(l => l.includes('/view`'))!; assert.ok(line.includes('!mine)') && !line.includes('startsWith'));
});
test('a friend can be removed from the Squad list, after a question', () => assert.match(read('../src/chat/screens/People.tsx'), /\.then\(yes => \{ if \(yes && !going\.has\(f\.id\)\) leave\(f\.id, \(\) => run\(chat\.unfriend\(f\.id\)/));
