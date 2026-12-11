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
