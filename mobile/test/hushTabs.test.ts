// appLayoutV2: the five Hush tabs open existing screens (nothing removed), in the owner's order.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { HUSH_TABS, tabFor } from '../src/chat/hushTabs.ts';

test('five tabs in the owner order: Chats, Updates, Calls, Communities, You', () => {
  assert.deepEqual(HUSH_TABS.map(t => t.label), ['Chats', 'Updates', 'Calls', 'Communities', 'You']);
});

test('every tab opens a screen that exists in the app', () => {
  const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  for (const t of HUSH_TABS) assert.match(app, new RegExp(`\\b${t.route}\\b`), `${t.route} is not in App.tsx`);
});

test('an unknown route lands on Chats, so the bar always has a tab selected', () => {
  assert.equal(tabFor('Nope').key, 'chats');
  assert.equal(tabFor('CallLog').key, 'calls');
});
