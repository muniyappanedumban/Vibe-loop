// Audit-A H11: automatic Unread / Muted folders, OFF unless the admin AND the person turn them on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { inSmart, smartOn, isSmart } from '../src/chat/smartFolders';
test('Unread holds unread or marked-unread chats; Muted holds muted chats', () => {
  assert.equal(inSmart({ unread: 2 }, 's_unread', false), true);
  assert.equal(inSmart({ unread: 0 }, 's_unread', true), true);
  assert.equal(inSmart({ unread: 0 }, 's_unread', false), false);
  assert.equal(inSmart({ muted: true }, 's_muted', false), true);
  assert.equal(inSmart({ muted: false, unread: 3 }, 's_muted', false), false);
});
test('needs the admin switch, and the person can turn it off', () => {
  assert.equal(smartOn({}, true), false); assert.equal(smartOn({ smartFolders: 'yes' }, true), false);
  assert.equal(smartOn({ smartFolders: true }, undefined), true); assert.equal(smartOn({ smartFolders: true }, false), false);
  assert.equal(isSmart('s_muted'), true); assert.equal(isSmart('work'), false);
});
test('the chat list and Hush settings use it behind the switch', () => {
  const list = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.match(list, /smartOn\(/); assert.match(list, /isSmart\(f\) \? inSmart\(/);
  const set = readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8');
  assert.match(set, /smartFolders === true\)/); assert.match(set, /smartAdmin \? <CRow/);
});
