// appLayoutV2: the Hush bottom bar is drawn only while the switch is ON; the classic bar stays otherwise.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
test('the Hush tab bar is behind features.appLayoutV2, and the classic bar is the fallback', () => {
  assert.match(app, /appLayoutOn \? <HushTabBar \{\.\.\.p\} \/> : <ChatTabBar \{\.\.\.p\} \/>/);
  assert.match(app, /features as any\)\?\.appLayoutV2 === true/);
});
test('the bar shows the five tabs in order', async () => {
  const { HUSH_TABS } = await import('../src/chat/hushTabs.ts');
  assert.deepEqual(HUSH_TABS.map(t => t.label), ['Chats', 'Updates', 'Calls', 'Communities', 'You']);
});
