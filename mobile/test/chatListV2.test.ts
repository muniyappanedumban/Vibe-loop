// The modern chat list (owner order, 7 Dec) is shown only while appLayoutV2 is ON; the classic list is unchanged and reachable.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('ChatList shows the modern list only while appLayoutV2 is ON, else the classic list', () => {
  const s = src('chat/screens/Chats.tsx');
  assert.match(s, /features as any\)\?\.appLayoutV2 === true/);
  assert.match(s, /if \(v2 && !classic && online\(\)\) return <ChatListV2/);
  assert.match(s, /return <ChatListClassic \{\.\.\.props\} \/>/);
});

test('the modern list reuses the chat data and the existing room route, and has a way back to the classic list', () => {
  const s = src('chat/screens/ChatListV2.tsx');
  assert.match(s, /from '\.\.\/useChat'/);
  assert.match(s, /from '\.\.\/vault'/);
  assert.match(s, /navigate\('ChatRoom'/);
  assert.match(s, /onClassic/);
});

test('no emoji or © in the new list', () => {
  assert.doesNotMatch(src('chat/screens/ChatListV2.tsx'), /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}©]/u);
});
