// appLayoutV2 (R179): the Glow bar has five tabs in the owner's order, each on an existing screen, behind the switch.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { GLOW_TABS, glowTabFor } from '../src/navigation/glowTabs.ts';
const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');

test('five Glow tabs in the R179 order: Home, Videos, Create, Messages, Library', () => {
  assert.deepEqual(GLOW_TABS.map(t => t.label), ['Home', 'Videos', 'Create', 'Messages', 'Library']);
});
test('Videos opens Flicks (Motion); Messages opens the Hush chat list; Library opens Profile', () => {
  assert.equal(GLOW_TABS.find(t => t.key === 'videos')!.route, 'Motion');
  assert.equal(GLOW_TABS.find(t => t.key === 'messages')!.route, 'Chats');
  assert.equal(GLOW_TABS.find(t => t.key === 'library')!.route, 'Profile');
});
test('every tab route is a real screen in App.tsx', () => {
  for (const t of GLOW_TABS) assert.match(app, new RegExp(`\\b${t.route}\\b`), `${t.route} missing`);
});
test('the Glow bar is behind features.appLayoutV2; the classic TabBar is the fallback', () => {
  assert.match(app, /appLayoutOnGlow \? <GlowBar \{\.\.\.p\} \/> : <TabBar \{\.\.\.p\} \/>/);
});
test('an unknown route lands on Home', () => { assert.equal(glowTabFor('Nope').key, 'home'); });

test('both new bars send tabPress, so re-tapping a tab scrolls to the top like the classic bar', () => {
  const t = readFileSync(new URL('../src/navigation/tabPress.ts', import.meta.url), 'utf8');
  assert.match(t, /navigation\.emit\(\{ type: 'tabPress', target: r\.key, canPreventDefault: true \}\)/);
  assert.match(readFileSync(new URL('../src/navigation/GlowBar.tsx', import.meta.url), 'utf8'), /pressTab\(state, navigation/);
  assert.match(readFileSync(new URL('../src/chat/HushTabBar.tsx', import.meta.url), 'utf8'), /pressTab\(state, navigation/);
});
