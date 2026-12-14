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
test('with navV2 on (Towns is called Rooms, ChatMe is HushMe) every tab still opens and lights up', () => {
  const bar = readFileSync(new URL('../src/chat/HushTabBar.tsx', import.meta.url), 'utf8');
  assert.match(bar, /const at = \(r: string\) => \(has\(r\) \? r : tabAlias\(r\)\)/);
  assert.match(bar, /pressTab\(state, navigation, at\(t\.route\)/); assert.match(bar, /navigate\(at\(t\.route\)\)/); assert.match(bar, /at\(t\.route\) === here/);
});
test('the floating chat button is not on Create: it lay over Publish and its messages', () => {
  const m = readFileSync(new URL('../src/components/ModuleSwitch.tsx', import.meta.url), 'utf8'); assert.match(m, /tab === 'Create'\) return null/); assert.match(app, /<ChatBubble start=\{deepTab\(items, 'social'\)\} \/>/);
});
