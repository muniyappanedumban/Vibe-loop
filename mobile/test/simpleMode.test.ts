// Simple LoopVib (owner 13 Dec): the shared shell. OFF = today's app.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { simpleOn, SIMPLE_GLOW, SIMPLE_HUSH, SIMPLE_CREATE, simpleTabFor, showFloatingChat } from '../src/lib/simpleMode.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('off by default; on for everyone; More tools gives one person the full app back', () => {
  assert.equal(simpleOn({}, {}), false); assert.equal(simpleOn(undefined, undefined), false); assert.equal(simpleOn({ simpleMode: 'yes' }, {}), false);
  assert.equal(simpleOn({ simpleMode: true }, {}), true); assert.equal(simpleOn({ simpleMode: true }, { moreTools: true }), false);
  assert.equal(simpleOn({ simpleMode: false }, { moreTools: false }), false);
});
test('Glow has five tabs, Hush has four, each opens a screen that already exists', () => {
  assert.deepEqual(SIMPLE_GLOW.map(t => t.label), ['Home', 'Search', 'New', 'Videos', 'Profile']); assert.deepEqual(SIMPLE_GLOW.map(t => t.route), ['Home', 'Explore', 'Create', 'Motion', 'Profile']);
  assert.deepEqual(SIMPLE_HUSH.map(t => t.label), ['Chats', 'Updates', 'Calls', 'Me']); assert.deepEqual(SIMPLE_HUSH.map(t => t.route), ['Chats', 'Vibes', 'CallLog', 'ChatMe']);
  assert.equal(SIMPLE_GLOW.filter(t => t.centre).length, 1);
  const app = src('App.tsx'); const tabs = app.slice(app.indexOf('const SOCIAL_TABS'), app.indexOf('const SOCIAL_TABS') + 600);
  for (const t of SIMPLE_GLOW) assert.match(tabs, new RegExp(`\\b${t.route}\\b`));
  for (const t of SIMPLE_HUSH) assert.match(app, new RegExp(`\\b${t.route}\\b`));
  assert.equal(simpleTabFor(SIMPLE_GLOW, 'Motion').key, 'videos'); assert.equal(simpleTabFor(SIMPLE_GLOW, 'Nowhere').key, 'home');
  assert.deepEqual([...SIMPLE_CREATE], ['Post', 'Story', 'Video', 'Live']);
});
test('no floating chat button in Simple; unchanged when off', () => {
  assert.equal(showFloatingChat({ simpleMode: true }, {}, true), false); assert.equal(showFloatingChat({}, {}, true), true);
  assert.equal(showFloatingChat({ simpleMode: true }, { moreTools: true }, true), true); assert.equal(showFloatingChat({ chatBubble: false }, {}, true), false); assert.equal(showFloatingChat({}, {}, false), false);
  const app = src('App.tsx');
  assert.match(app, /chatBubble !== false && !simple \? <ChatBubble \/>/); assert.match(app, /simple \? <SimpleGlowBar/); assert.match(app, /simple \? <HushTabBar \{\.\.\.p\} simple \/>/);
});
test('one hook file, and the bell in the Hush header', () => {
  assert.match(src('src/lib/simple.ts'), /export const useSimple/); assert.match(src('src/chat/ui.tsx'), /simple \? <CIconBtn name="bell"/);
  assert.match(src('src/screens/Social.tsx'), /simpleShell \? null : <OurAppsTopButton \/>/);
});
test('owner rule: Simple deletes nothing. Every screen stays registered and reachable; every switch stays', () => {
  const app = src('App.tsx');
  // 1. the screens of the app are registered whatever Simple says: the word "simple" appears only on the tab-bar and floating-button lines
  const lines = app.split('\n').filter(l => /\bsimple\b/.test(l) && !l.trim().startsWith('import'));
  for (const l of lines) assert.ok(/useSimple\(\)|tabBar=|<ChatBubble|const items = simple/.test(l), `Simple must not gate a screen: ${l.trim().slice(0, 120)}`);
  assert.ok(!/GATED[^\n]*simple|STACK[^\n]*simple/.test(app));
  // 2. the tab navigators keep every tab the admin listed, behind the five (or four) shown in the bar
  assert.match(app, /const items = simple \? \[\.\.\.SIMPLE_GLOW[^\n]*\.\.\.listed\]/);
  assert.match(app, /const items = navItems\(cfg, 'chat'\)\.filter\(i => CHAT_TABS\[i\.key\]\)/, 'Hush keeps all its tab screens; Simple only draws four buttons');
  // 3. one switch gives a person the full app back, in Settings of both sides, and Settings search stays
  assert.match(src('src/screens/Extras.tsx'), /<SettingsFinder navigation=\{navigation\} side="glow" \/>\s*<MoreTools \/>/);
  assert.match(src('src/chat/screens/HushSettings.tsx'), /<SettingsFinder navigation=\{navigation\} side="hush" \/><MoreTools \/>/);
  assert.match(src('src/components/MoreTools.tsx'), /setMoreTools/);
  // 4. Simple adds one feature switch and takes none away
  const fc = src('../backend/app/feature_center.py'); assert.match(fc, /setdefault\("simpleMode", False\)/); assert.match(fc, /setdefault\("appLayoutV2", False\)/);
});
test('Glow has its own door to messages, with the unread count, beside the bell', () => {
  assert.match(src('src/screens/Social.tsx'), /simpleShell && msgsOn \? <IconBtn name="chat"[^\n]*badge=\{both\['chat'\]\}[^\n]*switchModule\(navigation, 'chat'\)/);
});
