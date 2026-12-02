import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// Owner 1 Dec design pass: main lists show a skeleton while loading, an empty state and an error with Retry.
const L = [['src/chat/screens/Chats.tsx', 'Loading chats'], ['src/chat/screens/Channels.tsx', 'Loading channels'], ['src/chat/screens/GroupInvites.tsx', 'Loading invitations'],
  ['src/screens/PostMedia.tsx', 'Loading scheduled Drops'], ['src/screens/Payments.tsx', 'Loading payments']] as const;
test('main lists load with a skeleton, never a bare spinner', () => {
  for (const [f, label] of L) assert.match(__RFS(f, 'utf8'), new RegExp(`<ListSkeleton rows=\\{\\d\\} label="${label}" />`), f);
});
test('the chat list keeps its error-with-Retry and empty states', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /title="Retry"/); assert.match(s, /No message requests/);
});
test('ListSkeleton is announced to screen readers and capped', () => {
  const m = __RFS('src/lib/motion.tsx', 'utf8');
  assert.match(m, /accessibilityRole="progressbar" accessibilityLabel=\{label\}/); assert.match(m, /Math\.min\(8, rows\)/);
});
